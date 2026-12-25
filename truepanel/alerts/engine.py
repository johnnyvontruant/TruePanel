"""Decide which messages to send, and send each one once.

* A fault must be seen twice in a row before it is reported, so a blip
  stays quiet.
* It is reported once, and again only if it becomes critical.
* It is called fixed only after it has been absent three times in a row
  *while the readings it depends on are present*. Losing the readings is not
  the same as the fault going away.
* Ordinary faults found during quiet hours wait until they end. Critical
  ones don't.
* A message that can't be sent is tried again, less and less often.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from truepanel.loadmaster.state import write_json_atomic

from .messages import Message, describe
from .ntfy import SendError, send
from .settings import AlertSettings

LOGGER = logging.getLogger("truepanel.alerts")
STATE_PATH = Path("/var/lib/truepanel/alerts/state.json")
SEEN_BEFORE_ALERT = 2
ABSENT_BEFORE_FIXED = 3
RETRY_SECONDS = (60, 300, 900)


def _dict(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def readings_present(code: str, payload: Mapping[str, Any]) -> bool:
    """Whether the snapshot could have shown this fault if it were there."""
    storage = _dict(payload.get("storage"))
    if code == "storage.smart_warning":
        return bool(storage.get("smart"))
    if code.startswith("storage."):
        return bool(storage.get("pools"))
    if code.startswith("cooling."):
        return bool(_dict(payload.get("fans")).get("available"))
    if code.startswith("network."):
        return bool(payload.get("network"))
    return True


class AlertEngine:
    def __init__(
        self,
        settings: AlertSettings,
        *,
        state_path: Path | None = STATE_PATH,
        sender: Callable[..., None] = send,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.settings = settings
        self.state_path = state_path
        self.sender = sender
        self.clock = clock
        self.last_sent: float | None = None
        self.last_error: str | None = None
        self.failures = 0
        self.retry_at = 0.0
        self.faults: dict[str, dict[str, Any]] = self._load()

    def _load(self) -> dict[str, dict[str, Any]]:
        if self.state_path is None:
            return {}
        try:
            faults = json.loads(self.state_path.read_text(encoding="utf-8"))["faults"]
            return {
                str(key): value
                for key, value in faults.items()
                if isinstance(value, dict) and {"code", "title"} <= set(value)
            }
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return {}

    def _save(self) -> None:
        if self.state_path is None:
            return
        try:
            write_json_atomic(self.state_path, {"schema": 1, "faults": self.faults})
        except OSError as error:
            LOGGER.warning("Could not save phone alert state: %s", error)

    def _messages(self, cards: Any) -> dict[str, Message]:
        active = [
            card
            for card in cards or []
            if isinstance(card, Mapping)
            and _dict(card.get("runtime")).get("active") is not False
        ]
        # A failed drive always degrades its pool. One problem, one message.
        covered = {
            _dict(_dict(c.get("runtime")).get("evidence")).get("pool")
            for c in active
            if c.get("code") == "storage.disk_faulted"
        }
        result = {}
        for card in active:
            message = describe(card)
            evidence = _dict(_dict(card.get("runtime")).get("evidence"))
            if (
                message.code == "storage.pool_degraded"
                and not message.critical
                and evidence.get("pool") in covered
            ):
                continue
            result[message.key] = message
        return result

    def _send(self, title: str, body: str, *, critical: bool, tag: str) -> bool:
        if self.clock() < self.retry_at:
            return False
        try:
            self.sender(
                self.settings, title, body, priority=5 if critical else 3, tag=tag
            )
        except SendError as error:
            self.last_error = str(error)
            wait = RETRY_SECONDS[min(self.failures, len(RETRY_SECONDS) - 1)]
            self.failures += 1
            self.retry_at = self.clock() + wait
            LOGGER.warning("Phone alert not sent: %s", error)
            return False
        self.last_error, self.failures, self.retry_at = None, 0, 0.0
        self.last_sent = self.clock()
        return True

    def observe(self, payload: Mapping[str, Any]) -> None:
        """Look at one status snapshot and send whatever is due."""
        before = json.dumps(self.faults, sort_keys=True)
        messages = self._messages(payload.get("operator_guidance"))
        quiet = self.settings.is_quiet(datetime.fromtimestamp(self.clock()))

        for key, message in messages.items():
            fault = self.faults.setdefault(
                key, {"code": message.code, "seen": 0, "sent": None}
            )
            fault.update(title=message.title, absent=0)
            fault["seen"] = min(int(fault.get("seen") or 0) + 1, SEEN_BEFORE_ALERT)
            if fault["seen"] < SEEN_BEFORE_ALERT:
                continue
            level = "critical" if message.critical else "normal"
            if fault.get("sent") in (level, "critical"):
                continue
            if not message.critical and (self.settings.send == "critical" or quiet):
                continue
            tag = "rotating_light" if message.critical else "warning"
            if self._send(message.title, message.body, critical=message.critical, tag=tag):
                fault["sent"] = level

        for key in [k for k in self.faults if k not in messages]:
            fault = self.faults[key]
            if not readings_present(str(fault["code"]), payload):
                continue
            fault["absent"] = int(fault.get("absent") or 0) + 1
            if fault["absent"] < ABSENT_BEFORE_FIXED:
                continue
            if fault.get("sent") and self.settings.resolved:
                if quiet:
                    continue
                if not self._send(
                    "Fixed: " + str(fault["title"]),
                    "TruePanel no longer sees this problem.",
                    critical=False,
                    tag="white_check_mark",
                ):
                    continue
            del self.faults[key]

        if json.dumps(self.faults, sort_keys=True) != before:
            self._save()

    def test(self) -> None:
        """Send the test message. Raises SendError with a readable reason."""
        self.sender(
            self.settings,
            "TruePanel can reach your phone",
            "This is what an alert looks like. Nothing is wrong with your NAS.",
            priority=3,
            tag="white_check_mark",
        )
        self.last_sent, self.last_error = self.clock(), None
        self.failures, self.retry_at = 0, 0.0


__all__ = ["AlertEngine", "STATE_PATH", "readings_present"]
