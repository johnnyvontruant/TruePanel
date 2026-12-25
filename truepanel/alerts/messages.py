"""Turn a Mission Control fault card into a short phone message.

Same order as the fault view: what's wrong, what it affects, what to do
first. No serial numbers, addresses or file names: alerts may pass through a
public server.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

_LOST_POOL = {"FAULTED", "UNAVAIL", "UNAVAILABLE", "SUSPENDED"}


@dataclass(frozen=True)
class Message:
    key: str
    code: str
    title: str
    body: str
    critical: bool


def _dict(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def describe(card: Mapping[str, Any]) -> Message:
    code = str(card.get("code") or "unknown")
    evidence = _dict(_dict(card.get("runtime")).get("evidence"))
    critical = str(card.get("severity") or "").lower() == "critical"
    pool = str(evidence.get("pool") or "")
    bay = evidence.get("bay")
    drive = f"The hard drive in Bay {bay}" if bay else "A hard drive"
    storage = f"your {pool} storage" if pool else "your storage"
    subject = ""

    if code == "storage.smart_warning":
        subject = str(bay or evidence.get("device") or "")
        title = f"{drive} is wearing out"
        affects = "Your files are all still there. Replace it while you still have protection."
        first = "Leave every other drive where it is and open TruePanel for the steps."
    elif code == "storage.disk_faulted":
        critical = True
        subject = str(bay or evidence.get("member_id") or evidence.get("device") or "")
        title = f"{drive} has failed"
        affects = (
            f"Your files are still there, but if another drive in {storage} fails you could lose them."
            if evidence.get("remaining_redundancy") in (0, None)
            else f"Your files are still there, but {storage} has less protection until it's replaced."
        )
        first = "Don't pull any other drive. Open TruePanel for the replacement steps."
    elif code == "storage.pool_degraded":
        subject = pool
        state = str(evidence.get("pool_state") or "").upper()
        if state in _LOST_POOL:
            critical = True
            title = f"{pool or 'Storage'} is offline"
            affects = "Files and apps on it aren't available right now."
        else:
            title = f"{pool or 'Storage'} has lost some protection"
            affects = "Your files are still there, but one more drive failure could lose them."
        first = "Don't restart the NAS or pull a drive yet. Open TruePanel to see which drive it is."
    elif code == "cooling.fan_stall":
        subject = str(evidence.get("fan_channel") or evidence.get("fan_label") or "")
        title = f"{evidence.get('fan_label') or 'A fan'} has stopped"
        affects = "The NAS can overheat if it stays off."
        first = "Pause big jobs like Plex scans, then open TruePanel to check temperatures."
    elif code == "thermal.high_temperature":
        subject = str(evidence.get("device") or evidence.get("sensor") or "")
        title = "The NAS is running hot"
        affects = "Heat shortens the life of your drives."
        first = "Check that nothing is blocking the air around it."
    elif code == "network.link_down":
        subject = str(evidence.get("interface") or "")
        title = f"{evidence.get('label') or 'The network cable'} is disconnected"
        affects = "You may not be able to reach your files or apps from other devices."
        first = "Check the network cable at both ends."
    elif code == "front_panel.lcd_unavailable":
        title = "The front panel display isn't responding"
        affects = "Only the display is affected. Your files and apps are fine."
        first = "Nothing urgent. Open TruePanel when you're ready."
    elif code == "telemetry.stale":
        title = "TruePanel has stopped getting readings"
        affects = "It can't warn you about other problems until this is fixed."
        first = "Open TruePanel for the steps."
    else:
        title = str(card.get("title") or "Your NAS needs attention")
        affects = str(card.get("summary") or "")
        first = "Open TruePanel for the steps."

    body = "\n".join(part for part in (affects, f"First step: {first}") if part)
    return Message(f"{code}:{subject}", code, title, body, critical)


__all__ = ["Message", "describe"]
