"""Home Assistant link: one small, flat status and the YAML that reads it.

Home Assistant asks for ``/api/v1/home-assistant`` once a minute with its
built-in RESTful integration. Nothing is pushed, nothing can be controlled,
and no extra add-on or broker is needed.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from truepanel.alerts import describe

_HOST = re.compile(r"^[A-Za-z0-9.-]+(:\d{1,5})?$")


def _dict(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        return round(float(str(value).rstrip("%")), 1)
    except (TypeError, ValueError):
        return None


def status_payload(snapshot: Mapping[str, Any]) -> dict[str, Any]:
    """Flatten a status snapshot. Unknown readings are null, never zero."""
    faults = [
        describe(card)
        for card in _list(snapshot.get("operator_guidance"))
        if isinstance(card, Mapping)
        and _dict(card.get("runtime")).get("active") is not False
    ]
    faults.sort(key=lambda fault: not fault.critical)
    health = str(_dict(snapshot.get("health")).get("state") or "").upper()
    if faults:
        status = "critical" if faults[0].critical else "caution"
        headline = faults[0].title
    elif health == "NOMINAL":
        status, headline = "ok", "Everything's working"
    elif health in {"", "UNKNOWN"}:
        status, headline = "unknown", "TruePanel can't tell yet"
    else:
        status = "critical" if health == "CRITICAL" else "caution"
        headline = str(_dict(snapshot.get("health")).get("summary") or "Check your NAS")

    system, storage = _dict(snapshot.get("system")), _dict(snapshot.get("storage"))
    drives = [
        (temp, _dict(d).get("bay"))
        for d in _list(storage.get("temperatures"))
        if (temp := _number(_dict(d).get("temp"))) is not None and temp > 0
    ]
    hottest = max(drives, key=lambda item: item[0], default=(None, None))
    pools = [
        (used, str(_dict(p).get("name") or ""))
        for p in _list(storage.get("pools"))
        if (used := _number(_dict(p).get("capacity"))) is not None
        and _dict(p).get("name") != "boot-pool"
    ]
    fullest = max(pools, key=lambda item: item[0], default=(None, None))
    waiting = _dict(_dict(snapshot.get("cargo_bay")).get("waiting"))
    return {
        "status": status,
        # Unknown isn't "no problem", so it is null and shows as unavailable.
        "problem": None if status == "unknown" else status != "ok",
        "headline": headline,
        "fault_count": len(faults),
        "cpu_percent": _number(system.get("cpu_percent")),
        "memory_percent": _number(system.get("ram_percent")),
        "hottest_drive_c": hottest[0],
        "hottest_drive_bay": hottest[1],
        "fullest_pool_percent": fullest[0],
        "fullest_pool": fullest[1],
        "waiting_for_usb": waiting.get("files") if waiting.get("tracked") else None,
    }


def configuration(host: str) -> str:
    """The text to paste into Home Assistant's configuration.yaml."""
    if not _HOST.match(host or ""):
        host = "YOUR-NAS-ADDRESS:8787"

    def sensor(name, key, unit="", kind="", extra=()):
        lines = [
            f'      - name: "TruePanel {name}"',
            f"        unique_id: truepanel_{key}",
            f'        value_template: "{{{{ value_json.{key} }}}}"',
            f'        availability: "{{{{ value_json.{key} is not none }}}}"',
        ]
        if unit:
            lines.append(f'        unit_of_measurement: "{unit}"')
            lines.append("        state_class: measurement")
        if kind:
            lines.append(f"        device_class: {kind}")
        lines.extend(f"        {line}" for line in extra)
        return "\n".join(lines)

    return "\n".join(
        [
            "rest:",
            f"  - resource: http://{host}/api/v1/home-assistant",
            "    scan_interval: 60",
            "    timeout: 20",
            "    binary_sensor:",
            '      - name: "TruePanel problem"',
            "        unique_id: truepanel_problem",
            "        device_class: problem",
            '        value_template: "{{ value_json.problem }}"',
            '        availability: "{{ value_json.problem is not none }}"',
            "    sensor:",
            sensor(
                "status",
                "status",
                extra=(
                    "json_attributes:",
                    "  - headline",
                    "  - fault_count",
                    "  - hottest_drive_bay",
                    "  - fullest_pool",
                ),
            ),
            sensor("message", "headline"),
            sensor("CPU", "cpu_percent", "%"),
            sensor("memory", "memory_percent", "%"),
            sensor("hottest drive", "hottest_drive_c", "°C", "temperature"),
            sensor("fullest pool", "fullest_pool_percent", "%"),
            sensor("files waiting for USB", "waiting_for_usb", "files"),
            "",
        ]
    )


AUTOMATION = """alias: NAS problem light
triggers:
  - trigger: state
    entity_id: binary_sensor.truepanel_problem
    to: "on"
    for: "00:02:00"
actions:
  - action: light.turn_on
    target:
      entity_id: light.YOUR_LIGHT
    data:
      color_name: red
"""


__all__ = ["AUTOMATION", "configuration", "status_payload"]
