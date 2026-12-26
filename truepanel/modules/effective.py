"""Switch off the settings of features that aren't installed.

The LCD service reads one configuration at start-up and builds everything
from it. Rather than teach each part of that service about modules, it
starts from a copy of the configuration in which every switch belonging to
a missing module is off. The operator's file is never rewritten, so putting
a module back restores its own settings exactly as they were.
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any

from .selection import selection_from_config

# module id -> ((path to a switch, value that means "off"), ...)
OFF_SWITCHES: Mapping[str, tuple[tuple[tuple[str, ...], Any], ...]] = {
    "hardware_control": (
        (("hardware", "fan_control", "enabled"), False),
        (("hardware", "thermal_policy", "mode"), "disabled"),
        (("buzzer", "enabled"), False),
        (("mission_control", "storage_health", "bay_leds_enabled"), False),
        (("flightdeck", "startup", "bay_led_animation", "enabled"), False),
    ),
    "lcd_history": ((("history", "lcd", "enabled"), False),),
    "cargo_bay": ((("mission_control", "cargo_bay", "enabled"), False),),
    "loadmaster": ((("loadmaster", "enabled"), False),),
}


def effective_config(config: Mapping[str, Any] | None) -> dict[str, Any]:
    """A copy of ``config`` with missing modules switched off."""
    result = deepcopy(dict(config or {}))
    selection = selection_from_config(result)
    if selection.legacy:
        return result
    for module_id, switches in OFF_SWITCHES.items():
        if selection.is_installed(module_id):
            continue
        for path, off in switches:
            section = result
            for key in path[:-1]:
                child = section.get(key)
                if not isinstance(child, dict):
                    child = section[key] = {}
                section = child
            section[path[-1]] = off
    return result


__all__ = ["OFF_SWITCHES", "effective_config"]
