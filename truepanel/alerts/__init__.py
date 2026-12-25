"""Phone alerts: tell the operator about a fault when they aren't looking."""

from .engine import AlertEngine
from .messages import Message, describe
from .ntfy import SendError, send
from .service import PhoneAlertService
from .settings import AlertSettings, AlertSettingsError, parse_settings

__all__ = [
    "AlertEngine",
    "AlertSettings",
    "AlertSettingsError",
    "Message",
    "PhoneAlertService",
    "SendError",
    "describe",
    "parse_settings",
    "send",
]
