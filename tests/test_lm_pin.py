"""The PIN that guards Loadmaster's Mission Control buttons."""

from __future__ import annotations

import stat

import pytest
from test_lm_service import plug, put, svc  # noqa: F401

from truepanel.loadmaster import __main__ as cli
from truepanel.loadmaster.config import Settings
from truepanel.loadmaster.link import read_status, validate
from truepanel.loadmaster.pin import PinError, PinGate

PIN = "8264"


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def test_pin_is_stored_hashed_and_private(tmp_path):
    gate = PinGate(tmp_path)
    assert not gate.enabled and gate.check(None) is None
    gate.set(PIN)
    assert PIN not in gate.path.read_text()
    assert stat.S_IMODE(gate.path.stat().st_mode) == 0o600
    assert gate.check(PIN) is None
    assert gate.check(None)[0] == "pin_required"
    assert gate.check("8265")[0] == "pin_wrong"
    # A PIN set by another process is seen without a restart.
    assert PinGate(tmp_path).check(PIN) is None


@pytest.mark.parametrize("bad", ["", "123", "12a4", "1" * 13, "1111", "1234", "4321"])
def test_weak_or_invalid_pins_are_refused(tmp_path, bad):
    gate = PinGate(tmp_path)
    with pytest.raises(PinError):
        gate.set(bad)
    assert not gate.enabled


def test_guessing_is_locked_out_and_the_wait_grows(tmp_path):
    clock = Clock()
    gate = PinGate(tmp_path, clock=clock)
    gate.set(PIN)
    for _ in range(4):
        assert gate.check("0000")[0] == "pin_wrong"
    assert gate.check("0000")[0] == "pin_locked"
    assert gate.check(PIN)[0] == "pin_locked"  # even the right one waits
    clock.now = 301
    for _ in range(5):
        last = gate.check("0000")
    assert last[0] == "pin_locked"
    clock.now += 301
    assert gate.check(PIN)[0] == "pin_locked"  # ten minutes this time
    clock.now += 300
    assert gate.check(PIN) is None


def test_damaged_pin_file_never_opens_the_door(tmp_path):
    gate = PinGate(tmp_path)
    gate.set(PIN)
    gate.path.write_text("{")
    assert gate.check(PIN)[0] == "pin_unreadable"


def test_page_buttons_need_the_pin_and_copy_does_not(svc):  # noqa: F811
    svc.settings = Settings(**{**svc.settings.__dict__, "remote_start": False})
    svc.pin.set(PIN)
    put(svc.nas, "a.mkv", b"a")
    plug(svc)
    status = read_status(svc.settings.status_path)
    assert status["pin_required"] is True and status["remote_start"] is True

    for action in ("start", "stop", "eject", "rescan", "adopt"):
        request = {"action": action, "source": "web", "digest": svc.plan["digest"]}
        assert svc.handle(request)["status"] == "pin_required"
    assert svc.state == "READY"

    start = {"action": "start", "source": "web", "digest": svc.plan["digest"]}
    assert svc.handle({**start, "pin": "0000"})["status"] == "pin_wrong"
    assert svc.handle({**start, "pin": PIN})["ok"]
    svc.drain()
    assert svc.state == "DONE"
    assert (svc.usb / "a.mkv").exists()

    svc.fake.present = []
    svc.tick()
    put(svc.nas, "b.mkv", b"b")
    plug(svc)
    svc.press()
    svc.drain()
    assert svc.state == "DONE"


def test_request_pin_must_be_short_text():
    for bad in (1234, "1" * 33):
        clean, error = validate({"action": "stop", "source": "web", "pin": bad})
        assert clean is None and error["status"] == "invalid"
    assert validate({"action": "stop", "source": "web", "pin": PIN})[0]["pin"] == PIN


def test_command_line_sets_and_clears(tmp_path, monkeypatch, capsys):
    settings = Settings(drives=(), state_dir=tmp_path, remote_start=False)
    answers = iter([PIN, "9999", PIN, PIN])
    monkeypatch.setattr(cli.getpass, "getpass", lambda _: next(answers))
    assert cli._pin(settings, clear=False) == 1
    assert cli._pin(settings, clear=False) == 0
    assert PinGate(tmp_path).check(PIN) is None
    assert cli._pin(settings, clear=True) == 0
    assert not PinGate(tmp_path).enabled
    assert PIN not in capsys.readouterr().out
