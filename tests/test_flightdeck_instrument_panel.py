"""The round gauges and drive trays."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "truepanel/web/static"
SOURCE = (STATIC / "flightdeck-instruments.js").read_text(encoding="utf-8")


def test_presentation_only():
    for forbidden in ("fetch(", "XMLHttpRequest", "localStorage"):
        assert forbidden not in SOURCE


def test_does_nothing_in_the_classic_skin():
    assert 'dataset.skin !== "flightdeck") return' in SOURCE


def test_loads_before_the_skin():
    server = (STATIC.parent / "pathfinder_server.py").read_text(encoding="utf-8")
    assert server.index("tags += _INSTRUMENTS_TAG") < server.index(
        "tags += _FLIGHTDECK_SKIN_TAG"
    )


def test_drive_limits_match_the_health_monitor():
    watcher = (
        STATIC.parents[1] / "mission_control/watchers/storage_health.py"
    ).read_text(encoding="utf-8")
    assert '"bay_led_temperature_immediate_c": 50' in watcher
    assert '"bay_led_temperature_off_c": 45' in watcher
    assert "caution: 45, warning: 50" in SOURCE


def test_script_parses():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    subprocess.run([node, "--check", STATIC / "flightdeck-instruments.js"], check=True)
