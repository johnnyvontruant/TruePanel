"""Watch Mission Control's own status in the background and alert on faults."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from .engine import STATE_PATH, AlertEngine
from .settings import AlertSettings, AlertSettingsError, parse_settings

LOGGER = logging.getLogger("truepanel.alerts")


class PhoneAlertService:
    def __init__(
        self,
        section: Any,
        status: Callable[[], Mapping[str, Any]],
        *,
        interval: float = 60.0,
        state_path: Path | None = STATE_PATH,
        **engine_options: Any,
    ) -> None:
        self.status = status
        self.interval = interval
        self.settings_error: str | None = None
        try:
            settings = parse_settings(section)
        except AlertSettingsError as error:
            LOGGER.warning("Phone alerts are off: %s", error)
            self.settings_error = str(error)
            settings = AlertSettings()
        self.engine = AlertEngine(settings, state_path=state_path, **engine_options)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def settings(self) -> AlertSettings:
        return self.engine.settings

    def configure(self, settings: AlertSettings) -> None:
        """Use new settings at once; no restart needed."""
        self.engine.settings = settings
        self.engine.retry_at = 0.0
        self.settings_error = None

    def check(self) -> None:
        if not self.settings.enabled:
            return
        try:
            self.engine.observe(self.status())
        except Exception:  # noqa: BLE001 - keep watching whatever happens
            LOGGER.exception("Phone alert check failed")

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            self.check()

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(
                target=self._run, name="phone-alerts", daemon=True
            )
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def public(self) -> dict[str, Any]:
        return {
            "settings": self.settings.public(),
            "settings_error": self.settings_error,
            "last_sent": self.engine.last_sent,
            "last_error": self.engine.last_error,
        }


__all__ = ["PhoneAlertService"]
