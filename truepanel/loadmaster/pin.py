"""A PIN for controlling Loadmaster from Mission Control.

Mission Control has no login, so without a PIN anyone who can open it on the
network can control Loadmaster. The PIN is set from a shell on the NAS, never
from the page. Only a salted scrypt hash is stored, and it is checked in the
Loadmaster service rather than the web server.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import threading
import time
from collections.abc import Callable
from pathlib import Path

from .state import write_json_atomic

FILE_NAME = "web-pin.json"
TRIES = 5
LOCK_SECONDS = 300.0
MAX_LOCK_SECONDS = 3600.0
PATTERN = re.compile(r"[0-9]{4,12}")


class PinError(ValueError):
    pass


def _hash(pin: str, salt: bytes) -> bytes:
    return hashlib.scrypt(pin.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)


class PinGate:
    def __init__(
        self, state_dir: Path, *, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.path = Path(state_dir) / FILE_NAME
        self._clock = clock
        self._lock = threading.Lock()
        self._wrong = 0
        self._lockouts = 0
        self._locked_until = 0.0

    @property
    def enabled(self) -> bool:
        return self.path.exists()

    def set(self, pin: str) -> None:
        if not PATTERN.fullmatch(pin):
            raise PinError("Use 4 to 12 digits.")
        if len(set(pin)) == 1 or pin in "01234567890" or pin in "09876543210":
            raise PinError("That PIN is too easy to guess.")
        salt = os.urandom(16)
        write_json_atomic(
            self.path,
            {
                "salt": base64.b64encode(salt).decode(),
                "hash": base64.b64encode(_hash(pin, salt)).decode(),
            },
        )
        os.chmod(self.path, 0o600)

    def clear(self) -> bool:
        existed = self.enabled
        self.path.unlink(missing_ok=True)
        return existed

    def check(self, pin: str | None) -> tuple[str, str] | None:
        """``None`` when allowed, otherwise (status, message)."""

        # One guess at a time, so parallel requests can't beat the limit.
        with self._lock:
            if not self.enabled:
                return None
            if not pin:
                return "pin_required", "Enter the Loadmaster PIN."
            wait = self._locked_until - self._clock()
            if wait > 0:
                return self._locked(wait)
            try:
                stored = json.loads(self.path.read_text(encoding="utf-8"))
                salt = base64.b64decode(stored["salt"])
                wanted = base64.b64decode(stored["hash"])
            except (OSError, ValueError, KeyError, TypeError):
                # Never fall open because the file is damaged.
                return "pin_unreadable", "The saved PIN can't be read. Set it again."
            if hmac.compare_digest(_hash(pin, salt), wanted):
                self._wrong = self._lockouts = 0
                return None
            self._wrong += 1
            if self._wrong >= TRIES:
                wait = min(LOCK_SECONDS * 2**self._lockouts, MAX_LOCK_SECONDS)
                self._lockouts += 1
                self._wrong = 0
                self._locked_until = self._clock() + wait
                return self._locked(wait)
            left = TRIES - self._wrong
            return (
                "pin_wrong",
                f"Wrong PIN. {left} {'try' if left == 1 else 'tries'} left.",
            )

    @staticmethod
    def _locked(wait: float) -> tuple[str, str]:
        minutes = max(1, round(wait / 60))
        return (
            "pin_locked",
            f"Too many wrong PINs. Try again in about {minutes} min, "
            "or use the Copy button on the NAS.",
        )


__all__ = ["PinError", "PinGate"]
