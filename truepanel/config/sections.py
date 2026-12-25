"""Replace one top-level section of truepanel.yaml and leave the rest alone.

The rest of the file, comments included, is kept byte for byte. Before
anything is written the new text is parsed and compared with the old: if any
other setting would change, nothing is saved. A dated backup is kept beside
the file, as for every other guarded save.
"""

from __future__ import annotations

import re
import threading
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from .persistence import (
    ConfigurationPersistenceError,
    ConfigurationPersistenceService,
)

_NAME = re.compile(r"^[a-z][a-z0-9_]*$")
_LOCK = threading.Lock()


def _parse(text: str) -> dict[str, Any]:
    try:
        loaded = yaml.safe_load(text)
    except yaml.YAMLError as error:
        raise ConfigurationPersistenceError(
            f"truepanel.yaml can't be read, so it was left alone: {error}"
        ) from error
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise ConfigurationPersistenceError(
            "truepanel.yaml isn't a list of settings, so it was left alone."
        )
    return loaded


def replace_section(text: str, name: str, value: Mapping[str, Any]) -> str:
    """Return ``text`` with the top-level section ``name`` set to ``value``."""
    if not _NAME.match(name):
        raise ValueError(f"invalid section name: {name!r}")
    before = _parse(text)
    block = yaml.safe_dump({name: dict(value)}, sort_keys=False, allow_unicode=True)

    lines = text.splitlines(keepends=True)
    start = next(
        (i for i, line in enumerate(lines) if re.match(rf"{name}\s*:", line)), None
    )
    if start is None:
        head = text if not text or text.endswith("\n") else text + "\n"
        result = f"{head}\n{block}" if head else block
    else:
        end = start + 1
        while end < len(lines) and (
            not lines[end].strip() or lines[end][0] in " \t#-"
        ):
            end += 1
        # Comments and blank lines just above the next section belong to it.
        while end > start + 1 and (
            not lines[end - 1].strip() or lines[end - 1].startswith("#")
        ):
            end -= 1
        result = "".join(lines[:start]) + block + "".join(lines[end:])

    if _parse(result) != {**before, name: dict(value)}:
        raise ConfigurationPersistenceError(
            f"Could not update {name} without touching other settings, "
            "so nothing was saved."
        )
    return result


def write_section(
    path: str | Path, name: str, value: Mapping[str, Any]
) -> str | None:
    """Save one section. Returns the backup path, or None if nothing changed."""
    service = ConfigurationPersistenceService(path)
    with _LOCK:
        service._validate_destination()
        target = service.config_path
        try:
            text = target.read_text(encoding="utf-8") if target.exists() else ""
        except (OSError, UnicodeDecodeError) as error:
            raise ConfigurationPersistenceError(
                f"Could not read {target}: {error}"
            ) from error
        if _parse(text).get(name) == dict(value):
            return None
        updated = replace_section(text, name, value)
        backup = service._create_backup()
        service._atomic_write_text(updated)
        return str(backup) if backup is not None else ""


__all__ = ["replace_section", "write_section"]
