"""Phone alert settings, read from the top-level ``phone_alerts:`` section."""

from __future__ import annotations

import re
import secrets
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

DEFAULT_SERVER = "https://ntfy.sh"
_TOPIC = re.compile(r"^[A-Za-z0-9_-]{6,64}$")
_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
SEND_LEVELS = ("all", "critical")


class AlertSettingsError(ValueError):
    """A phone alert setting isn't usable."""


@dataclass(frozen=True)
class AlertSettings:
    enabled: bool = False
    server: str = DEFAULT_SERVER
    topic: str = ""
    token: str = ""
    send: str = "all"
    resolved: bool = True
    quiet: bool = False
    quiet_start: str = "22:00"
    quiet_end: str = "07:00"
    dashboard_url: str = ""

    def to_config(self) -> dict[str, Any]:
        return {**self.__dict__}

    def public(self) -> dict[str, Any]:
        """Everything the settings page needs. The token is never sent back."""
        shown = self.to_config()
        shown["has_token"] = bool(shown.pop("token"))
        return shown

    def is_quiet(self, moment: datetime) -> bool:
        if not self.quiet or self.quiet_start == self.quiet_end:
            return False
        now = moment.strftime("%H:%M")
        if self.quiet_start < self.quiet_end:
            return self.quiet_start <= now < self.quiet_end
        return now >= self.quiet_start or now < self.quiet_end


def _url(value: Any, label: str) -> str:
    text = str(value or "").strip().rstrip("/")
    if not text:
        return ""
    parts = urlparse(text)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise AlertSettingsError(f"{label} must start with http:// or https://.")
    if parts.username or parts.password:
        raise AlertSettingsError(f"{label} can't contain a user name or password.")
    return text


def _flag(section: Mapping[str, Any], name: str, default: bool) -> bool:
    value = section.get(name, default)
    if not isinstance(value, bool):
        raise AlertSettingsError(f"{name} must be on or off.")
    return value


def parse_settings(section: Any) -> AlertSettings:
    """Validate the section. Missing means off; wrong raises."""
    if section is None:
        return AlertSettings()
    if not isinstance(section, Mapping):
        raise AlertSettingsError("phone_alerts must be a group of settings.")
    topic = str(section.get("topic") or "").strip()
    if topic and not _TOPIC.match(topic):
        raise AlertSettingsError(
            "The topic can use letters, numbers, - and _, and needs 6 to 64 of them."
        )
    enabled = _flag(section, "enabled", False)
    if enabled and not topic:
        raise AlertSettingsError("Choose a topic before turning alerts on.")
    send = str(section.get("send") or "all")
    if send not in SEND_LEVELS:
        raise AlertSettingsError("send must be all or critical.")
    times = {}
    for name, default in (("quiet_start", "22:00"), ("quiet_end", "07:00")):
        value = section.get(name) or default
        # YAML reads an unquoted 22:00 as the number 1320 (minutes).
        if isinstance(value, int) and not isinstance(value, bool):
            value = f"{value // 60:02d}:{value % 60:02d}"
        times[name] = str(value)
        if not _TIME.match(times[name]):
            raise AlertSettingsError("Quiet hours must look like 22:00.")
    token = str(section.get("token") or "").strip()
    if not token.isprintable() or " " in token:
        raise AlertSettingsError("The access token can't contain spaces.")
    return AlertSettings(
        enabled=enabled,
        server=_url(section.get("server"), "The server address") or DEFAULT_SERVER,
        topic=topic,
        token=token,
        send=send,
        resolved=_flag(section, "resolved", True),
        quiet=_flag(section, "quiet", False),
        dashboard_url=_url(section.get("dashboard_url"), "The dashboard address"),
        **times,
    )


def new_topic() -> str:
    """Anyone who knows a topic can read it, so make it unguessable."""
    return f"truepanel-{secrets.token_hex(8)}"


__all__ = [
    "AlertSettings",
    "AlertSettingsError",
    "DEFAULT_SERVER",
    "new_topic",
    "parse_settings",
]
