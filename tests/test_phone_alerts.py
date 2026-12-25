"""Phone alerts: when a message is sent, what it says, and the settings API."""

from __future__ import annotations

import http.client
import json
import threading
from datetime import datetime
from urllib.error import HTTPError

import pytest
import yaml

from truepanel.alerts import (
    AlertEngine,
    AlertSettings,
    AlertSettingsError,
    PhoneAlertService,
    SendError,
    describe,
    parse_settings,
    send,
)
from truepanel.guidance.catalog import guidance_codes, guidance_payload
from truepanel.guidance.sessions import RecoverySessionStore
from truepanel.web import pathfinder_server

ON = AlertSettings(enabled=True, topic="truepanel-test")
NOON = datetime(2026, 12, 25, 12, 0).timestamp()
MIDNIGHT = datetime(2026, 12, 25, 23, 59).timestamp()


def card(code, severity="caution", **evidence):
    return {
        "code": code,
        "severity": severity,
        "runtime": {"active": True, "evidence": evidence},
    }


def snapshot(*cards):
    return {
        "operator_guidance": list(cards),
        "storage": {"smart": [{}], "pools": [{}]},
        "fans": {"available": True},
        "network": [{}],
    }


SMART = card("storage.smart_warning", bay=3, pool="HDDs")
SMART_BAD = card("storage.smart_warning", "critical", bay=3, pool="HDDs")


class Phone:
    def __init__(self, fail=0):
        self.sent, self.fail = [], fail

    def __call__(self, settings, title, body, *, priority, tag):
        if self.fail:
            self.fail -= 1
            raise SendError("offline")
        self.sent.append((title, priority))


def engine(phone, settings=ON, now=NOON, path=None):
    clock = [now]
    made = AlertEngine(settings, state_path=path, sender=phone, clock=lambda: clock[0])
    made.now = clock
    return made


def test_one_message_per_fault_then_one_when_fixed():
    phone = Phone()
    alerts = engine(phone)
    alerts.observe(snapshot(SMART))
    assert phone.sent == []  # seen once: could be a blip
    for _ in range(5):
        alerts.observe(snapshot(SMART))
    assert phone.sent == [("The hard drive in Bay 3 is wearing out", 3)]
    for _ in range(4):
        alerts.observe(snapshot())
    assert phone.sent[1:] == [("Fixed: The hard drive in Bay 3 is wearing out", 3)]
    assert alerts.faults == {}


def test_getting_worse_is_sent_again():
    phone = Phone()
    alerts = engine(phone)
    for current in (SMART, SMART, SMART_BAD, SMART_BAD, SMART):
        alerts.observe(snapshot(current))
    assert [priority for _title, priority in phone.sent] == [3, 5]


def test_lost_readings_are_not_reported_as_fixed():
    phone = Phone()
    alerts = engine(phone)
    alerts.observe(snapshot(SMART))
    alerts.observe(snapshot(SMART))
    for _ in range(10):
        alerts.observe({"operator_guidance": [], "storage": {"smart": []}})
    assert len(phone.sent) == 1


def test_failed_drive_and_its_pool_are_one_message():
    phone = Phone()
    alerts = engine(phone)
    both = snapshot(
        card("storage.disk_faulted", bay=3, pool="HDDs"),
        card("storage.pool_degraded", pool="HDDs", pool_state="DEGRADED"),
    )
    alerts.observe(both)
    alerts.observe(both)
    assert phone.sent == [("The hard drive in Bay 3 has failed", 5)]


def test_quiet_hours_hold_ordinary_faults_but_not_critical_ones():
    phone = Phone()
    settings = AlertSettings(enabled=True, topic="truepanel-test", quiet=True)
    alerts = engine(phone, settings, now=MIDNIGHT)
    fan = card("cooling.fan_stall", fan_label="Rear Fan 1", fan_channel=1)
    for _ in range(3):
        alerts.observe(snapshot(fan, SMART_BAD))
    assert [title for title, _p in phone.sent] == [
        "The hard drive in Bay 3 is wearing out"
    ]
    alerts.now[0] = NOON
    alerts.observe(snapshot(fan, SMART_BAD))
    assert phone.sent[-1][0] == "Rear Fan 1 has stopped"


def test_critical_only():
    phone = Phone()
    settings = AlertSettings(enabled=True, topic="truepanel-test", send="critical")
    alerts = engine(phone, settings)
    for _ in range(3):
        alerts.observe(snapshot(SMART))
    assert phone.sent == []


def test_failed_send_is_retried_later_and_not_hammered():
    phone = Phone(fail=1)
    alerts = engine(phone)
    alerts.observe(snapshot(SMART))
    alerts.observe(snapshot(SMART))
    assert alerts.last_error == "offline"
    alerts.observe(snapshot(SMART))
    assert phone.sent == []
    alerts.now[0] += 61
    alerts.observe(snapshot(SMART))
    assert len(phone.sent) == 1 and alerts.last_error is None


def test_a_restart_does_not_repeat_messages(tmp_path):
    path = tmp_path / "state.json"
    phone = Phone()
    first = engine(phone, path=path)
    first.observe(snapshot(SMART))
    first.observe(snapshot(SMART))
    second = engine(phone, path=path)
    second.observe(snapshot(SMART))
    assert len(phone.sent) == 1


def test_damaged_state_file_starts_fresh(tmp_path):
    path = tmp_path / "state.json"
    path.write_text('{"faults": {"x": 3}}')
    assert engine(Phone(), path=path).faults == {}


def test_every_fault_has_a_plain_message_with_a_first_step():
    for code in guidance_codes():
        message = describe(guidance_payload(code))
        assert message.title and "First step:" in message.body
        assert len(message.title) < 80
        for jargon in ("SMART", "ZFS", "vdev", "telemetry"):
            assert jargon not in message.title + message.body


def test_messages_leave_out_identifying_details():
    message = describe(
        card("storage.disk_faulted", bay=3, serial_last4="WSD9", member_id="ata-ST8000")
    )
    assert "WSD9" not in message.title + message.body
    assert "ata-" not in message.title + message.body


@pytest.mark.parametrize(
    "section",
    [
        {"enabled": True},
        {"topic": "a b"},
        {"server": "file:///etc/passwd"},
        {"server": "https://user:pw@ntfy.sh"},
        {"quiet_start": "25:00"},
        {"enabled": "yes"},
        ["enabled"],
    ],
)
def test_bad_settings_are_refused(section):
    with pytest.raises(AlertSettingsError):
        parse_settings(section)


def test_settings_survive_yaml():
    saved = yaml.safe_load(yaml.safe_dump(ON.to_config()))
    assert parse_settings(saved) == ON
    by_hand = yaml.safe_load("quiet: true\nquiet_start: 22:00\nquiet_end: 6:30\n")
    assert parse_settings(by_hand).quiet_start == "22:00"
    assert parse_settings(by_hand).quiet_end == "06:30"


def test_send_builds_an_ntfy_request():
    seen = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def read(self, _n):
            return b"{}"

    def opener(request, timeout):
        seen["url"], seen["body"] = request.full_url, json.loads(request.data)
        seen["auth"] = request.get_header("Authorization")
        return Response()

    settings = AlertSettings(topic="truepanel-test", token="tk_1")
    send(settings, "Tïtle", "Body", priority=5, tag="warning", opener=opener)
    assert seen["url"] == "https://ntfy.sh"
    assert seen["body"]["topic"] == "truepanel-test"
    assert seen["body"]["title"] == "Tïtle"
    assert seen["auth"] == "Bearer tk_1"


def test_send_errors_are_readable():
    def opener(request, timeout):
        raise HTTPError(request.full_url, 429, "x", {}, None)

    with pytest.raises(SendError, match="too many messages"):
        send(ON, "a", "b", opener=opener)


def test_service_keeps_going_when_status_fails():
    def broken():
        raise RuntimeError("boom")

    service = PhoneAlertService(ON.to_config(), broken, state_path=None)
    service.check()
    assert PhoneAlertService({"topic": "!"}, dict, state_path=None).settings_error


class _Snapshots:
    def __init__(self):
        self.config = {}

    def status(self):
        return {}


@pytest.fixture
def api(tmp_path):
    path = tmp_path / "truepanel.yaml"
    path.write_text("# mine\nbuzzer: {}\n")
    server = pathfinder_server.MissionControlServer(
        ("127.0.0.1", 0),
        snapshot_service=_Snapshots(),
        recovery_session_store=RecoverySessionStore(None),
        bay_mirror_provider=object(),
        lifeline_identify_service=object(),
        config_path=path,
        allow_config_writes=True,
    )
    server.phone_alerts.engine.state_path = None
    server.phone_alerts.engine.sender = Phone()
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def request(method, target, body=None, intent=""):
        connection = http.client.HTTPConnection(*server.server_address, timeout=5)
        connection.request(
            method,
            target,
            json.dumps(body) if body is not None else None,
            {"X-TruePanel-Intent": intent},
        )
        response = connection.getresponse()
        raw = response.read()
        connection.close()
        return response.status, raw

    request.server, request.path = server, path
    yield request
    server.shutdown()
    server.server_close()


def test_save_applies_at_once_and_never_returns_the_token(api):
    body = {"enabled": True, "topic": "truepanel-abc", "token": "tk_secret"}
    status, raw = api("POST", "/api/v1/phone-alerts", body, "change-phone-alerts")
    assert status == 200 and b"tk_secret" not in raw
    assert b"tk_secret" not in api("GET", "/api/v1/phone-alerts")[1]
    assert api.server.phone_alerts.settings.enabled
    assert api.path.read_text().startswith("# mine")
    # Saving again without a token keeps the stored one.
    del body["token"]
    api("POST", "/api/v1/phone-alerts", body, "change-phone-alerts")
    assert api.server.phone_alerts.settings.token == "tk_secret"


def test_test_button_is_guarded_and_rate_limited(api):
    path = "/api/v1/phone-alerts/test"
    assert api("POST", path, {})[0] == 403
    assert api("POST", path, {}, "test-phone-alerts")[0] == 409
    api.server.phone_alerts.configure(ON)
    assert api("POST", path, {}, "test-phone-alerts")[0] == 200
    assert api("POST", path, {}, "test-phone-alerts")[0] == 429


def test_page_is_served(api):
    assert b"<title>Phone alerts" in api("GET", "/alerts")[1]
