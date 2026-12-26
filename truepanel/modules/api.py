"""What the Mission Control Modules page reads and saves."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from truepanel.config.loader import load_yaml
from truepanel.config.sections import write_section

from .catalog import CATALOG, MODULES
from .commands import RESTART_COMMAND
from .selection import ModuleSelection, resolve, selection_from_config


def catalog_payload(
    path: str | Path, running: ModuleSelection, *, writes_enabled: bool
) -> dict[str, Any]:
    saved = selection_from_config(load_yaml(path))
    return {
        "legacy": saved.legacy,
        "writes_enabled": bool(writes_enabled),
        "restart_needed": saved.installed != running.installed,
        "restart_command": RESTART_COMMAND,
        "unknown": list(saved.unknown),
        "modules": [
            {
                **module.to_dict(),
                "removable": module.removable,
                "installed": module.id in saved.installed,
                "running": module.id in running.installed,
            }
            for module in CATALOG
        ],
    }


def save_modules(path: str | Path, requested: Any) -> dict[str, Any]:
    """Validate and save a new installed list. Raises ValueError if it's bad."""
    if not isinstance(requested, list) or not all(
        isinstance(item, str) for item in requested
    ):
        raise ValueError("installed must be a list of module ids.")
    unknown = sorted({item for item in requested if item not in MODULES})
    if unknown:
        raise ValueError(f"Unknown module: {', '.join(unknown)}")
    before = selection_from_config(load_yaml(path))
    after = resolve(requested)
    backup = write_section(path, "modules", after.to_config())
    return {
        "saved": True,
        "added": [m.id for m in CATALOG if m.id in after.installed - before.installed],
        "removed": [
            m.id for m in CATALOG if m.id in before.installed - after.installed
        ],
        "auto_added": dict(after.auto_added),
        "installed_section": after.to_config(),
        "backup_path": backup or None,
        "restart_command": RESTART_COMMAND,
    }


__all__ = ["catalog_payload", "save_modules"]
