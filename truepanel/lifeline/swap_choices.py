"""The disks TrueNAS would offer when replacing a failed drive.

TrueNAS lists every unused disk by letter and size only, so a USB backup drive
that's still plugged in looks the same as the new drive. This tells them apart
for the repair guide. It only reads ``lsblk``; it never touches a disk.
"""

from __future__ import annotations

import json
import subprocess
import time
from collections.abc import Callable
from typing import Any

LSBLK = [
    "lsblk",
    "--json",
    "--bytes",
    "--output",
    "NAME,PKNAME,TYPE,TRAN,SIZE,MODEL,SERIAL,FSTYPE,PTTYPE,LABEL",
]
CACHE_SECONDS = 5.0


def _run() -> str:
    done = subprocess.run(
        LSBLK, check=True, capture_output=True, text=True, timeout=10.0
    )
    return done.stdout


def _text(value: Any) -> str:
    return str(value or "").strip()


def parse_swap_choices(text: str) -> list[dict[str, Any]]:
    """Every whole disk that no ZFS pool uses, described for the guide.

    Raises ``ValueError`` when the listing can't be read, so "couldn't look" is
    never reported as "nothing plugged in".
    """

    try:
        roots = json.loads(text)["blockdevices"]
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("could not read lsblk output") from error

    # TrueNAS prints partitions as a flat list, other systems nest them.
    disks: dict[str, dict[str, Any]] = {}
    parts: dict[str, list[dict[str, Any]]] = {}

    def collect(node: Any, disk: str) -> None:
        if not isinstance(node, dict):
            return
        name = _text(node.get("name"))
        if _text(node.get("type")) == "disk":
            disks[name] = node
            disk = name
        else:
            parts.setdefault(disk or _text(node.get("pkname")), []).append(node)
        for child in node.get("children") or []:
            collect(child, disk)

    for root in roots or []:
        collect(root, "")

    choices = []
    for name, disk in sorted(disks.items()):
        inside = parts.get(name, [])
        kinds = {_text(node.get("fstype")) for node in [disk, *inside]}
        size = int(disk.get("size") or 0)
        if not size or "zfs_member" in kinds:
            continue
        labels = sorted(
            (
                (int(node.get("size") or 0), _text(node.get("label")))
                for node in [disk, *inside]
                if _text(node.get("label"))
            ),
            reverse=True,
        )
        choices.append(
            {
                "device": name,
                "usb": _text(disk.get("tran")).lower() == "usb",
                "blank": not inside
                and not kinds - {""}
                and not _text(disk.get("pttype")),
                "model": _text(disk.get("model")),
                "serial_last4": _text(disk.get("serial"))[-4:],
                "size_bytes": size,
                "label": labels[0][1] if labels else "",
            }
        )
    return choices


class SwapChoiceProvider:
    """Cached, read-only view of the disks not in any pool."""

    def __init__(
        self,
        runner: Callable[[], str] = _run,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._runner = runner
        self._clock = clock
        self._checked: float | None = None
        self._value: dict[str, Any] = {}

    def snapshot(self) -> dict[str, Any]:
        now = self._clock()
        if self._checked is None or now - self._checked >= CACHE_SECONDS:
            try:
                disks = parse_swap_choices(self._runner())
                self._value = {"available": True, "disks": disks}
            except (OSError, ValueError, subprocess.SubprocessError):
                self._value = {"available": False, "disks": []}
            self._checked = now
        return self._value


__all__ = ["SwapChoiceProvider", "parse_swap_choices"]
