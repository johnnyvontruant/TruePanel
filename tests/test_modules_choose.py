"""Choosing modules: comment-safe saves, the commands, the API and the LCD side."""

from __future__ import annotations

import http.client
import json
import threading
from argparse import Namespace

import pytest
import yaml

from truepanel.config.persistence import ConfigurationPersistenceError
from truepanel.config.sections import replace_section, write_section
from truepanel.guidance.sessions import RecoverySessionStore
from truepanel.modules import selection_from_config
from truepanel.modules.commands import handle_module_command, run_setup
from truepanel.modules.effective import effective_config
from truepanel.web import pathfinder_server

YAML = """# my notes
buzzer:
  enabled: true  # loud

modules:
  installed:
  - cargo_bay
# about history
history:
  enabled: true
"""


def test_section_replace_keeps_comments_and_neighbours():
    result = replace_section(YAML, "modules", {"installed": ["oracle"]})
    for kept in ("# my notes", "# loud", "# about history\nhistory:"):
        assert kept in result
    assert yaml.safe_load(result)["modules"] == {"installed": ["oracle"]}


def test_section_is_appended_when_missing():
    result = replace_section("a: 1", "modules", {"installed": []})
    assert result.startswith("a: 1\n")
    assert yaml.safe_load(result) == {"a": 1, "modules": {"installed": []}}


@pytest.mark.parametrize("text", ["- a\n- b\n", "a: [1\n"])
def test_unreadable_files_are_left_alone(tmp_path, text):
    path = tmp_path / "truepanel.yaml"
    path.write_text(text)
    with pytest.raises(ConfigurationPersistenceError):
        write_section(path, "modules", {"installed": []})
    assert path.read_text() == text
    assert list(tmp_path.iterdir()) == [path]


def test_write_makes_a_backup_and_skips_no_op_saves(tmp_path):
    path = tmp_path / "truepanel.yaml"
    path.write_text(YAML)
    backup = write_section(path, "modules", {"installed": []})
    assert open(backup).read() == YAML
    assert write_section(path, "modules", {"installed": []}) is None


def _run(path, action, **values):
    return handle_module_command(
        Namespace(modules_action=action, modules_config=str(path), **values)
    )


def _installed(path):
    return selection_from_config(yaml.safe_load(path.read_text())).installed


def test_add_and_remove_respect_requirements(tmp_path, capsys):
    path = tmp_path / "truepanel.yaml"
    path.write_text("modules:\n  installed: []\n")
    assert _run(path, "add", module_ids=["loadmaster"]) == 0
    assert {"loadmaster", "cargo_bay"} <= _installed(path)
    assert "needed by Loadmaster" in capsys.readouterr().out
    assert _run(path, "remove", module_ids=["cargo_bay"]) == 2
    assert "cargo_bay" in _installed(path)
    assert _run(path, "remove", module_ids=["cargo_bay", "loadmaster"]) == 0
    assert "cargo_bay" not in _installed(path)


def test_core_and_unknown_modules_are_refused(tmp_path):
    path = tmp_path / "truepanel.yaml"
    path.write_text("modules:\n  installed: []\n")
    assert _run(path, "remove", module_ids=["health"]) == 2
    assert _run(path, "add", module_ids=["warp_drive"]) == 2


def test_setup_menu(tmp_path):
    path = tmp_path / "truepanel.yaml"
    path.write_text("buzzer: {}\n")
    answers = iter(["9", "1"])
    assert run_setup(path, ask=lambda _q: next(answers), out=lambda _t: None) == 0
    assert "oracle" not in _installed(path)


def test_setup_menu_changes_nothing_when_input_ends(tmp_path):
    path = tmp_path / "truepanel.yaml"
    path.write_text("buzzer: {}\n")

    def ask(_question):
        raise EOFError

    assert run_setup(path, ask=ask, out=lambda _t: None) == 0
    assert path.read_text() == "buzzer: {}\n"


def test_effective_config_switches_off_missing_modules_only():
    config = {
        "buzzer": {"enabled": True},
        "hardware": {"fan_control": {"enabled": True, "profiles": {"quiet": {}}}},
        "loadmaster": {"enabled": True},
    }
    assert effective_config(config) == config  # no modules: section, no change
    config["modules"] = {"installed": ["loadmaster"]}
    result = effective_config(config)
    assert result["buzzer"]["enabled"] is False
    assert result["hardware"]["fan_control"] == {
        "enabled": False,
        "profiles": {"quiet": {}},
    }
    assert result["loadmaster"]["enabled"] is True
    assert config["buzzer"]["enabled"] is True  # the original is untouched


class _Snapshots:
    def __init__(self, config):
        self.config = config

    def status(self):
        return {}


@pytest.fixture
def call(tmp_path):
    path = tmp_path / "truepanel.yaml"
    path.write_text(YAML)
    servers = []

    def start(writes=True):
        snapshots = _Snapshots(yaml.safe_load(YAML))
        server = pathfinder_server.MissionControlServer(
            ("127.0.0.1", 0),
            snapshot_service=snapshots,
            recovery_session_store=RecoverySessionStore(None),
            bay_mirror_provider=object(),
            lifeline_identify_service=object(),
            config_path=path,
            allow_config_writes=writes,
        )
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)

        def request(method, target, body=None, intent="change-modules"):
            connection = http.client.HTTPConnection(*server.server_address, timeout=5)
            headers = {"X-TruePanel-Intent": intent} if intent else {}
            connection.request(
                method, target, json.dumps(body) if body is not None else None, headers
            )
            response = connection.getresponse()
            raw = response.read()
            connection.close()
            return response.status, raw

        request.path = path
        request.snapshots = snapshots
        return request

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def test_page_and_catalog_are_served(call):
    request = call()
    assert b"<title>Modules" in request("GET", "/modules")[1]
    assert request("GET", "/faceplate.css")[0] == 200
    payload = json.loads(request("GET", "/api/v1/modules")[1])
    assert payload["writes_enabled"] is True
    assert payload["restart_needed"] is False
    assert {m["id"] for m in payload["modules"] if m["installed"]} >= {"cargo_bay"}


def test_save_updates_file_memory_and_asks_for_a_restart(call):
    request = call()
    status, raw = request("POST", "/api/v1/modules", {"installed": ["loadmaster"]})
    assert status == 200
    assert json.loads(raw)["auto_added"] == {"cargo_bay": "needed by Loadmaster"}
    assert "# loud" in request.path.read_text()
    # A later Night Mode save writes this copy back, so it must match.
    assert request.snapshots.config["modules"]["installed"] == [
        "cargo_bay",
        "loadmaster",
    ]
    assert json.loads(request("GET", "/api/v1/modules")[1])["restart_needed"] is True


def test_save_is_guarded(call):
    request = call()
    body = {"installed": []}
    assert request("POST", "/api/v1/modules", body, intent=None)[0] == 403
    assert request("POST", "/api/v1/modules", {"installed": ["nope"]})[0] == 422
    assert request("POST", "/api/v1/modules", {"installed": "oracle"})[0] == 422
    assert call(writes=False)("POST", "/api/v1/modules", body)[0] == 403
    assert request.path.read_text() == YAML
