"""Mission Control integration for Project Pathfinder recovery workflow.

This module layers persistent recovery workflow metadata over the established
Mission Control server without changing any hardware, storage, fan, LCD, or
configuration authority. The only new POST surface advances bookkeeping state;
machine verification remains the sole path to ``resolved``.
"""

from __future__ import annotations

import json
import re
import time
from http import HTTPStatus
from urllib.parse import urlparse, parse_qs

from truepanel import homeassistant
from truepanel.alerts import (
    AlertSettingsError,
    PhoneAlertService,
    SendError,
    parse_settings,
)
from truepanel.alerts.settings import new_topic
from truepanel.config.persistence import ConfigurationPersistenceError
from truepanel.config.sections import write_section
from truepanel.flight_logs import recent as recent_flight_logs
from truepanel.guidance.checklist import checklists_for_guidance
from truepanel.guidance.sessions import RecoverySessionStore
from truepanel.logbook import Logbook
from truepanel.modules import selection_from_config
from truepanel.modules import api as _modules_api
from truepanel.modules import web as _modules_web

from . import server as _server

STATIC_DIR = _server.STATIC_DIR
_RECOVERY_SCRIPT = "recovery-workflow.js"
_RECOVERY_MARKER = b"<!-- truepanel-pathfinder-recovery -->"
_RECOVERY_TAG = (
    _RECOVERY_MARKER
    + b'\n<script src="/recovery-workflow.js" defer></script>\n'
)
_RECOVERY_TRANSITION_PATH = "/api/v1/recovery/transition"
_RECOVERY_TRANSITION_INTENT = "pathfinder-recovery-transition"
_RECOVERY_ACTIONS = {
    "begin_recovery": ("reviewing", "operator_began_recovery"),
    "begin_diagnosis": ("diagnosing", "operator_began_diagnosis"),
    "begin_repair": ("repairing", "operator_began_repair"),
    "begin_verification": ("verifying", "operator_began_verification"),
    "return_to_diagnosis": ("diagnosing", "operator_returned_to_diagnosis"),
}
_RELIABILITY_SCRIPT = "reliability-view.js"
_RELIABILITY_MARKER = b"<!-- truepanel-aegis-reliability -->"
_RELIABILITY_TAG = (
    _RELIABILITY_MARKER
    + b'\n<script src="/reliability-view.js" defer></script>\n'
)
_FAULT_VIEW_SCRIPT = "fault-view.js"
_FAULT_VIEW_MARKER = b"<!-- truepanel-fault-view -->"
_FAULT_VIEW_TAG = (
    _FAULT_VIEW_MARKER
    + b'\n<script src="/fault-view.js" defer></script>\n'
)
_THEME_BOOTSTRAP_MARKER = b"<!-- truepanel-theme-bootstrap -->"
_THEME_BOOTSTRAP_TAG = (
    _THEME_BOOTSTRAP_MARKER
    + b"\n<script>"
    + b"(function(){try{var t=localStorage.getItem('truepanel-theme');"
    + b"if(t==='light'||t==='dark'){document.documentElement.dataset.theme=t;}}"
    + b"catch(e){}}());"
    + b"</script>\n"
)
_FLIGHT_LOGS_SCRIPT = "flight-logs.js"
_FLIGHT_LOGS_TAG = b'<!-- truepanel-flight-logs -->\n<script src="/flight-logs.js" defer></script>\n'
_THEME_TOGGLE_SYNC_SCRIPT = "theme-toggle-sync.js"
_THEME_TOGGLE_SYNC_MARKER = b"<!-- truepanel-theme-toggle-sync -->"
_THEME_TOGGLE_SYNC_TAG = (
    _THEME_TOGGLE_SYNC_MARKER
    + b'\n<script src="/theme-toggle-sync.js" defer></script>\n'
)
_INSTRUMENTS_MARKER = b"<!-- truepanel-flightdeck-instruments -->"
_INSTRUMENTS_TAG = (
    _INSTRUMENTS_MARKER
    + b'\n<script src="/flightdeck-instruments.js" defer></script>\n'
)
_FLIGHTDECK_SKIN_SCRIPT = "flightdeck-skin.js"
_FLIGHTDECK_SKIN_MARKER = b"<!-- truepanel-flightdeck-skin -->"
_FLIGHTDECK_SKIN_TAG = (
    _FLIGHTDECK_SKIN_MARKER
    + b'\n<script src="/flightdeck-skin.js" defer></script>\n'
)
# Fonts for the Flightdeck skin are vendored (SIL OFL 1.1, see static/fonts)
# so the dashboard renders the same on a LAN or Tailscale with no internet.
_FONT_DIR = STATIC_DIR / "fonts"
# Stand-alone pages and the stylesheet they share.
_PAGES = {
    "/modules": "modules.html",
    "/alerts": "alerts.html",
    "/logbook": "logbook.html",
    "/home-assistant": "home-assistant.html",
}
_MODULES_PATH = "/api/v1/modules"
_MODULES_INTENT = "change-modules"
_ALERTS_PATH = "/api/v1/phone-alerts"
_ALERTS_INTENT = "change-phone-alerts"
_ALERTS_TEST_INTENT = "test-phone-alerts"
_FONT_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}\.woff2$")


class MissionControlRequestHandler(_server.MissionControlRequestHandler):
    """Add Pathfinder workflow UI and metadata transitions."""

    def _module_blocked(self, parsed) -> bool:
        """Answer 404 for a route owned by a module that isn't installed."""
        module_id = _modules_web.module_for_path(parsed.path)
        if module_id is None or self.server.module_selection.is_installed(module_id):
            return False
        self._json(
            _modules_web.not_installed_payload(module_id),
            status=HTTPStatus.NOT_FOUND,
        )
        return True

    def do_GET(self):
        parsed = urlparse(self.path)
        if self._module_blocked(parsed):
            return
        if parsed.path in _PAGES:
            self._page(_PAGES[parsed.path])
            return
        if parsed.path == "/faceplate.css":
            self._static_file("faceplate.css", "text/css; charset=utf-8")
            return
        if parsed.path == "/flightdeck-instruments.js":
            self._static_script("flightdeck-instruments.js", "instruments_unavailable")
            return
        if parsed.path == "/page-theme.js":
            self._static_script("page-theme.js", "page_theme_unavailable")
            return
        if parsed.path == _MODULES_PATH:
            self._json(
                _modules_api.catalog_payload(
                    self.server.config_path,
                    self.server.module_selection,
                    writes_enabled=self.server.allow_config_writes,
                )
            )
            return
        if parsed.path == "/api/v1/home-assistant":
            snapshot = self.snapshot_service.status()
            snapshot = dict(snapshot) if isinstance(snapshot, dict) else {}
            storage = dict(snapshot.get("storage") or {})
            storage["temperatures"] = _server.localize_drive_readings(
                storage.get("temperatures"), self._device_bay_map()
            )
            snapshot["storage"] = storage
            self._json(homeassistant.status_payload(snapshot))
            return
        if parsed.path == "/api/v1/home-assistant/setup":
            self._json(
                {
                    "configuration": homeassistant.configuration(
                        self.headers.get("Host", "")
                    ),
                    "automation": homeassistant.AUTOMATION,
                }
            )
            return
        if parsed.path == "/api/v1/logbook":
            try:
                month = parse_qs(parsed.query).get("month", [None])[0]
                self._json(self.server.logbook.month(month))
            except ValueError as error:
                self._json(
                    {"error": "invalid_month", "message": str(error)},
                    status=HTTPStatus.BAD_REQUEST,
                )
            return
        if parsed.path == _ALERTS_PATH:
            self._json(
                {
                    **self.server.phone_alerts.public(),
                    "writes_enabled": self.server.allow_config_writes,
                    "suggested_topic": new_topic(),
                }
            )
            return
        if parsed.path == "/api/v1/flight-logs":
            self._flight_logs(parsed)
            return
        if parsed.path == f"/{_FLIGHT_LOGS_SCRIPT}":
            self._static_script(_FLIGHT_LOGS_SCRIPT, "flight_logs_script_unavailable")
            return
        if parsed.path == f"/{_RECOVERY_SCRIPT}":
            self._static_script(_RECOVERY_SCRIPT, "pathfinder_recovery_unavailable")
            return
        if parsed.path == f"/{_RELIABILITY_SCRIPT}":
            self._static_script(_RELIABILITY_SCRIPT, "aegis_reliability_unavailable")
            return
        if parsed.path == f"/{_FAULT_VIEW_SCRIPT}":
            self._static_script(_FAULT_VIEW_SCRIPT, "fault_view_unavailable")
            return
        if parsed.path == f"/{_THEME_TOGGLE_SYNC_SCRIPT}":
            self._static_script(_THEME_TOGGLE_SYNC_SCRIPT, "theme_toggle_sync_unavailable")
            return
        if parsed.path == f"/{_FLIGHTDECK_SKIN_SCRIPT}":
            self._static_script(_FLIGHTDECK_SKIN_SCRIPT, "flightdeck_skin_unavailable")
            return
        if parsed.path.startswith("/fonts/"):
            self._font(parsed.path[len("/fonts/"):])
            return
        super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        if self._module_blocked(parsed):
            return
        if parsed.path == _MODULES_PATH:
            self._save_modules()
            return
        if parsed.path == _ALERTS_PATH:
            self._save_phone_alerts()
            return
        if parsed.path == _ALERTS_PATH + "/test":
            self._test_phone_alert()
            return
        if parsed.path == _RECOVERY_TRANSITION_PATH:
            self._recovery_transition(parsed)
            return
        super().do_POST()

    def _dashboard(self, parsed):
        del parsed
        candidate = STATIC_DIR / "index.html"
        try:
            body = candidate.read_bytes()
        except OSError:
            self._json(
                {"error": "dashboard_unavailable"},
                status=HTTPStatus.INTERNAL_SERVER_ERROR,
            )
            return

        if _THEME_BOOTSTRAP_MARKER not in body:
            if b"</head>" in body:
                body = body.replace(
                    b"</head>",
                    _THEME_BOOTSTRAP_TAG + b"</head>",
                    1,
                )
            else:
                body = _THEME_BOOTSTRAP_TAG + body

        tags = b""
        inherited = (
            (_server._FLIGHT_MANUAL_MARKER, _server._FLIGHT_MANUAL_TAG),
            (_server._COCKPIT_POLISH_MARKER, _server._COCKPIT_POLISH_TAG),
            (_server._GLASS_COCKPIT_MARKER, _server._GLASS_COCKPIT_TAG),
            (_server._COCKPIT_VARIANTS_MARKER, _server._COCKPIT_VARIANTS_TAG),
            (_server._LIFELINE_MARKER, _server._LIFELINE_TAG),
            (_server._LIFELINE_ACTIONS_MARKER, _server._LIFELINE_ACTIONS_TAG),
        )
        for marker, tag in inherited:
            if marker not in body:
                tags += tag
        modules = self.server.module_selection
        if _RECOVERY_MARKER not in body and modules.is_installed("guided_recovery"):
            tags += _RECOVERY_TAG
        if _RELIABILITY_MARKER not in body and modules.is_installed("reliability"):
            tags += _RELIABILITY_TAG
        if _FAULT_VIEW_MARKER not in body:
            tags += _FAULT_VIEW_TAG
        if _THEME_TOGGLE_SYNC_MARKER not in body:
            tags += _THEME_TOGGLE_SYNC_TAG
        if b"<!-- truepanel-flight-logs -->" not in body:
            tags += _FLIGHT_LOGS_TAG
        if _INSTRUMENTS_MARKER not in body:
            tags += _INSTRUMENTS_TAG
        # The skin goes last so its stylesheet lands after every companion's.
        if _FLIGHTDECK_SKIN_MARKER not in body:
            tags += _FLIGHTDECK_SKIN_TAG
        # Hide panels of modules that aren't installed (empty when all are).
        if _modules_web.MODULES_MARKER not in body:
            tags += _modules_web.dashboard_tag(modules)

        if tags:
            if b"</body>" in body:
                body = body.replace(b"</body>", tags + b"</body>", 1)
            else:
                body += tags

        self._send(body, content_type="text/html; charset=utf-8")

    def _static_file(self, filename, content_type):
        try:
            body = (STATIC_DIR / filename).read_bytes()
        except OSError:
            self._json({"error": "file_not_found"}, status=HTTPStatus.NOT_FOUND)
            return
        self._send(body, content_type=content_type)

    def _page(self, filename):
        self._static_file(filename, "text/html; charset=utf-8")

    def _guarded_settings_body(self, intent, *, maximum=8192):
        """Body of a settings change, or None once a refusal has been sent.

        Same two locks as every other save: the operator must have allowed
        configuration writes, and the page must say what it means to do.
        """
        if not self.server.allow_config_writes:
            self._json(
                {
                    "error": "configuration_writes_disabled",
                    "message": "Saving from the browser is switched off on this NAS.",
                },
                status=HTTPStatus.FORBIDDEN,
            )
            return None
        if self.headers.get("X-TruePanel-Intent", "") != intent:
            self._json(
                {
                    "error": "intent_required",
                    "message": "This change needs to come from its TruePanel page.",
                },
                status=HTTPStatus.FORBIDDEN,
            )
            return None
        return self._read_recovery_json(maximum=maximum)

    def _save_modules(self):
        body = self._guarded_settings_body(_MODULES_INTENT)
        if body is None:
            return
        try:
            result = _modules_api.save_modules(
                self.server.config_path, body.get("installed")
            )
        except ValueError as error:
            self._json(
                {"error": "modules_rejected", "message": str(error)},
                status=HTTPStatus.UNPROCESSABLE_ENTITY,
            )
            return
        except ConfigurationPersistenceError as error:
            self._json(
                {"error": "configuration_persistence_failed", "message": str(error)},
                status=HTTPStatus.INTERNAL_SERVER_ERROR,
            )
            return
        self._remember_section("modules", result["installed_section"])
        self._json(result)

    def _save_phone_alerts(self):
        body = self._guarded_settings_body(_ALERTS_INTENT)
        if body is None:
            return
        alerts = self.server.phone_alerts
        # The page never receives the token, so "not sent" means "unchanged".
        if "token" not in body:
            body["token"] = alerts.settings.token
        try:
            settings = parse_settings(body)
            write_section(
                self.server.config_path, "phone_alerts", settings.to_config()
            )
        except AlertSettingsError as error:
            self._json(
                {"error": "phone_alerts_rejected", "message": str(error)},
                status=HTTPStatus.UNPROCESSABLE_ENTITY,
            )
            return
        except ConfigurationPersistenceError as error:
            self._json(
                {"error": "configuration_persistence_failed", "message": str(error)},
                status=HTTPStatus.INTERNAL_SERVER_ERROR,
            )
            return
        self._remember_section("phone_alerts", settings.to_config())
        alerts.configure(settings)
        self._json(alerts.public())

    def _test_phone_alert(self):
        if self.headers.get("X-TruePanel-Intent", "") != _ALERTS_TEST_INTENT:
            self._json({"error": "intent_required"}, status=HTTPStatus.FORBIDDEN)
            return
        alerts = self.server.phone_alerts
        if not alerts.settings.topic:
            self._json(
                {"error": "not_set_up", "message": "Save a topic first."},
                status=HTTPStatus.CONFLICT,
            )
            return
        now = time.monotonic()
        if now - self.server.last_alert_test < 10:
            self._json(
                {"error": "too_soon", "message": "Wait a few seconds between tests."},
                status=HTTPStatus.TOO_MANY_REQUESTS,
            )
            return
        self.server.last_alert_test = now
        try:
            alerts.engine.test()
        except SendError as error:
            self._json(
                {"error": "not_sent", "message": str(error)},
                status=HTTPStatus.BAD_GATEWAY,
            )
            return
        self._json({"sent": True})

    def _remember_section(self, name, value):
        """Keep the in-memory settings in step with the file.

        Saving Night Mode writes the whole in-memory configuration back, so a
        stale copy there would undo this change.
        """
        config = getattr(self.snapshot_service, "config", None)
        if isinstance(config, dict):
            config[name] = value

    def _font(self, name):
        # Only bare, lowercase .woff2 names that exist in static/fonts are
        # served: no traversal, no other file types.
        if not _FONT_NAME.match(name):
            self._json({"error": "font_not_found"}, status=HTTPStatus.NOT_FOUND)
            return
        try:
            body = (_FONT_DIR / name).read_bytes()
        except OSError:
            self._json({"error": "font_not_found"}, status=HTTPStatus.NOT_FOUND)
            return
        self._send(body, content_type="font/woff2")

    def _flight_logs(self, parsed):
        query = parse_qs(parsed.query)
        try:
            limit = int(query.get("limit", ["100"])[0])
            if not 1 <= limit <= 500:
                raise ValueError("out of range")
        except (ValueError, TypeError):
            self._json({"error": "invalid_limit"}, status=HTTPStatus.BAD_REQUEST)
            return
        category = query.get("category", [""])[0][:32]
        severity = query.get("severity", [""])[0][:32]
        try:
            lines = recent_flight_logs(limit=limit, category=category, severity=severity)
        except OSError:
            self._json({"error": "flight_log_unavailable"}, status=HTTPStatus.SERVICE_UNAVAILABLE)
            return
        self._json({"read_only": True, "count": len(lines), "entries": lines})

    def _status(self, parsed):
        del parsed
        payload = self.snapshot_service.status()
        payload = {} if not isinstance(payload, dict) else dict(payload)

        modules = self.server.module_selection
        guidance = payload.get("operator_guidance")
        cards = guidance if isinstance(guidance, list) else []
        store = self.server.recovery_session_store
        if store is not None:
            cards = store.observe_snapshot(cards, payload)
        payload["operator_guidance"] = cards
        # Persistent SMART Lifeline and Pathfinder enrich guidance after the
        # core health snapshot first materializes CHECKLIST. Rebuild CHECKLIST
        # from the final guidance cards so both API surfaces describe the same
        # evidence-bound repair session in the same response.
        payload["operator_checklists"] = checklists_for_guidance(cards)
        if store is not None:
            payload["pathfinder_recovery"] = store.snapshot()
        payload["modules"] = _modules_web.status_payload(modules)

        storage = payload.get("storage")
        storage = {} if not isinstance(storage, dict) else dict(storage)

        try:
            mirror = self.server.bay_mirror_provider.snapshot()
        except (OSError, RuntimeError, TypeError, ValueError, AttributeError):
            mirror = {
                "schema_version": 1,
                "read_only_hardware": True,
                "privacy_safe": True,
                "available": False,
                "count": 0,
                "bays": [],
            }

        # Pathfinder owns the final /api/v1/status composition and therefore
        # cannot rely on the parent handler's _status() enrichment. Localize
        # drive telemetry here with the same pure join and inherited bay-map
        # resolver before AEGIS observes the payload.
        storage["temperatures"] = _server.localize_drive_readings(
            storage.get("temperatures"),
            self._device_bay_map(),
        )
        storage["bay_mirror"] = mirror
        payload["storage"] = storage
        if self.server.aegis_reliability is None:
            self._json(payload)
            return
        try:
            payload["reliability"] = self.server.aegis_reliability.observe(payload)
        except (TypeError, ValueError, ArithmeticError):
            payload["reliability"] = {
                "schema_version": 1,
                "project": "AEGIS",
                "read_only": True,
                "production_mutation": False,
                "state": "UNKNOWN",
                "active_incident": None,
                "unavailable": True,
            }
        self._json(payload)

    def _read_recovery_json(self, maximum=2048):
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except (TypeError, ValueError):
            content_length = 0
        if content_length < 1 or content_length > int(maximum):
            self._json(
                {
                    "error": "invalid_request",
                    "message": "Pathfinder workflow request body is invalid.",
                },
                status=HTTPStatus.BAD_REQUEST,
            )
            return None
        try:
            body = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json(
                {
                    "error": "invalid_json",
                    "message": "Pathfinder workflow request body must contain valid JSON.",
                },
                status=HTTPStatus.BAD_REQUEST,
            )
            return None
        if not isinstance(body, dict):
            self._json(
                {
                    "error": "invalid_request",
                    "message": "Pathfinder workflow request body must be a JSON object.",
                },
                status=HTTPStatus.BAD_REQUEST,
            )
            return None
        return body

    def _recovery_transition(self, parsed):
        del parsed
        if self.headers.get("X-TruePanel-Intent", "") != _RECOVERY_TRANSITION_INTENT:
            self._json(
                {
                    "error": "pathfinder_intent_required",
                    "message": "Recovery workflow changes require an explicit same-origin intent header.",
                },
                status=HTTPStatus.FORBIDDEN,
            )
            return

        body = self._read_recovery_json()
        if body is None:
            return
        if set(body) - {"incident_id", "action"}:
            self._json(
                {
                    "error": "pathfinder_transition_rejected",
                    "message": "Pathfinder workflow accepts only incident_id and a named workflow action.",
                },
                status=HTTPStatus.UNPROCESSABLE_ENTITY,
            )
            return

        incident_id = str(body.get("incident_id") or "").strip()
        action = str(body.get("action") or "").strip().lower()
        transition = _RECOVERY_ACTIONS.get(action)
        if not incident_id or transition is None:
            self._json(
                {
                    "error": "pathfinder_transition_rejected",
                    "message": "Unknown or incomplete recovery workflow action.",
                },
                status=HTTPStatus.UNPROCESSABLE_ENTITY,
            )
            return

        next_state, event = transition
        try:
            session = self.server.recovery_session_store.transition(
                incident_id,
                next_state,
                event,
            )
        except KeyError:
            self._json(
                {"error": "pathfinder_incident_not_found"},
                status=HTTPStatus.NOT_FOUND,
            )
            return
        except ValueError as error:
            self._json(
                {
                    "error": "pathfinder_transition_conflict",
                    "message": str(error),
                },
                status=HTTPStatus.CONFLICT,
            )
            return

        self._json(
            {
                "ok": True,
                "workflow_only": True,
                "hardware_mutation": False,
                "storage_mutation": False,
                "verification_override": False,
                "session": session,
            }
        )


class MissionControlServer(_server.MissionControlServer):
    """Use Pathfinder's handler while retaining established server state."""

    def __init__(
        self,
        address,
        snapshot_service=None,
        *,
        recovery_session_store=None,
        aegis_reliability=None,
        module_selection=None,
        **kwargs,
    ):
        super().__init__(
            address,
            snapshot_service=snapshot_service,
            **kwargs,
        )
        # Installed modules are read once at start-up; adding or removing a
        # module restarts Mission Control.
        self.module_selection = module_selection or selection_from_config(
            getattr(self.snapshot_service, "config", None)
        )
        self.recovery_session_store = None
        if self.module_selection.is_installed("guided_recovery"):
            self.recovery_session_store = (
                recovery_session_store or RecoverySessionStore()
            )
        self.aegis_reliability = None
        if self.module_selection.is_installed("reliability"):
            if aegis_reliability is None:
                # Imported here so AEGIS code never loads when not installed.
                from truepanel.aegis import AegisReliabilityEngine

                aegis_reliability = AegisReliabilityEngine()
            self.aegis_reliability = aegis_reliability
        self.logbook = None
        if self.module_selection.is_installed("logbook"):
            self.logbook = Logbook(
                getattr(self.snapshot_service, "config", None),
                bay_map=lambda: self.bay_mirror_provider.device_bay_map(),
            )
        self.phone_alerts = None
        self.last_alert_test = float("-inf")
        if self.module_selection.is_installed("phone_alerts"):
            self.phone_alerts = PhoneAlertService(
                (getattr(self.snapshot_service, "config", None) or {}).get(
                    "phone_alerts"
                ),
                lambda: self.snapshot_service.status(),
            )
        self.RequestHandlerClass = MissionControlRequestHandler

    def start_background(self):
        """Start work that carries on between page views."""
        if self.phone_alerts is not None:
            self.phone_alerts.start()
        if self.logbook is not None:
            self.logbook.start()

    def server_close(self):
        for name in ("phone_alerts", "logbook"):
            worker = getattr(self, name, None)
            if worker is not None:
                worker.stop()
        super().server_close()


def serve(
    host="127.0.0.1",
    port=8787,
    snapshot_service=None,
    *,
    allow_config_writes=False,
    config_path="truepanel.yaml",
    fan_command_client=None,
    lcd_command_client=None,
    lifeline_identify_service=None,
    bay_mirror_provider=None,
    recovery_session_store=None,
):
    server = MissionControlServer(
        (host, int(port)),
        snapshot_service=snapshot_service,
        allow_config_writes=allow_config_writes,
        config_path=config_path,
        fan_command_client=fan_command_client,
        lcd_command_client=lcd_command_client,
        lifeline_identify_service=lifeline_identify_service,
        bay_mirror_provider=bay_mirror_provider,
        recovery_session_store=recovery_session_store,
    )
    _server._base.LOGGER.info(
        "Mission Control listening on http://%s:%s",
        host,
        port,
    )
    server.start_background()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def build_parser():
    return _server.build_parser()


def main():
    args = build_parser().parse_args()
    _server._base.logging.basicConfig(
        level=_server._base.logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    serve(
        host=args.host,
        port=args.port,
        allow_config_writes=args.allow_config_writes,
        config_path=args.config_path,
    )


if __name__ == "__main__":
    main()
