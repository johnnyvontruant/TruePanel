"""The Home Assistant link: its status and the YAML people paste."""

from __future__ import annotations

import http.client
import json
import re
import threading

import pytest
import yaml

from truepanel import homeassistant
from truepanel.guidance.sessions import RecoverySessionStore
from truepanel.web import pathfinder_server


def _card(code, severity="caution", **evidence):
    return {"code": code, "severity": severity,
            "runtime": {"active": True, "evidence": evidence}}


SNAPSHOT = {
    "health": {"state": "NOMINAL"},
    "operator_guidance": [],
    "system": {"cpu_percent": 23.44, "ram_percent": 61},
    "storage": {
        "temperatures": [{"drive": "sda", "temp": 34, "bay": 1}, {"drive": "sdc", "temp": 41, "bay": 3}],
        "pools": [{"name": "HDDs", "capacity": "72%"}, {"name": "boot-pool", "capacity": "90%"}],
    },
    "cargo_bay": {"waiting": {"tracked": True, "files": 10}},
}


def test_healthy():
    status = homeassistant.status_payload(SNAPSHOT)
    assert status["status"] == "ok" and status["problem"] is False
    assert status["cpu_percent"] == 23.4
    assert (status["hottest_drive_c"], status["hottest_drive_bay"]) == (41, 3)
    assert (status["fullest_pool_percent"], status["fullest_pool"]) == (72, "HDDs")
    assert status["waiting_for_usb"] == 10


def test_the_worst_fault_leads():
    snapshot = {
        **SNAPSHOT,
        "operator_guidance": [
            _card("cooling.fan_stall", fan_label="Rear Fan 1"),
            _card("storage.disk_faulted", bay=3),
        ],
    }
    status = homeassistant.status_payload(snapshot)
    assert status["status"] == "critical" and status["problem"] is True
    assert status["headline"] == "The hard drive in Bay 3 has failed"
    assert status["fault_count"] == 2


def test_missing_readings_are_null_not_zero_or_fine():
    status = homeassistant.status_payload({})
    assert status["status"] == "unknown" and status["problem"] is None
    for key in ("cpu_percent", "hottest_drive_c", "fullest_pool_percent", "waiting_for_usb"):
        assert status[key] is None


def test_yaml_reads_only_fields_that_exist():
    text = homeassistant.configuration("192.168.0.108:8787")
    entry = yaml.safe_load(text)["rest"][0]
    assert entry["resource"] == "http://192.168.0.108:8787/api/v1/home-assistant"
    fields = set(homeassistant.status_payload(SNAPSHOT))
    assert set(re.findall(r"value_json\.(\w+)", text)) <= fields
    assert set(entry["sensor"][0]["json_attributes"]) <= fields
    ids = [e["unique_id"] for e in entry["sensor"] + entry["binary_sensor"]]
    assert len(ids) == len(set(ids)) == 8


@pytest.mark.parametrize("host", ["", "a b", "x\n  evil: 1", "nas/../"])
def test_odd_host_headers_never_reach_the_yaml(host):
    assert "YOUR-NAS-ADDRESS" in homeassistant.configuration(host)


def test_automation_is_yaml():
    assert yaml.safe_load(homeassistant.AUTOMATION)["triggers"]


def test_served(tmp_path):
    class Snapshots:
        config = {}

        def status(self):
            return SNAPSHOT

    class Bays:
        def device_bay_map(self):
            return {"sdc": 3}

    server = pathfinder_server.MissionControlServer(
        ("127.0.0.1", 0), snapshot_service=Snapshots(),
        recovery_session_store=RecoverySessionStore(None), bay_mirror_provider=Bays(),
        lifeline_identify_service=object(), config_path=tmp_path / "truepanel.yaml",
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        def get(path):
            connection = http.client.HTTPConnection(*server.server_address, timeout=5)
            connection.request("GET", path)
            return connection.getresponse().read()

        assert json.loads(get("/api/v1/home-assistant"))["hottest_drive_bay"] == 3
        assert "http://127.0.0.1:" in json.loads(get("/api/v1/home-assistant/setup"))["configuration"]
        assert b"<title>Home Assistant" in get("/home-assistant")
    finally:
        server.shutdown()
        server.server_close()
