"""Send one message through ntfy (https://ntfy.sh, free, or self-hosted)."""

from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .settings import AlertSettings


class SendError(RuntimeError):
    """The message did not go out. The text is safe to show."""


class _NoRedirect(HTTPRedirectHandler):
    # Following one could hand the access token to another server.
    def redirect_request(self, *args, **kwargs):
        return None


def send(
    settings: AlertSettings,
    title: str,
    body: str,
    *,
    priority: int = 4,
    tag: str = "warning",
    opener=None,
    timeout: float = 10.0,
) -> None:
    payload = {
        "topic": settings.topic,
        "title": title,
        "message": body,
        "priority": priority,
        "tags": [tag],
    }
    if settings.dashboard_url:
        payload["click"] = settings.dashboard_url
    headers = {"Content-Type": "application/json", "User-Agent": "TruePanel"}
    if settings.token:
        headers["Authorization"] = f"Bearer {settings.token}"
    request = Request(
        settings.server, json.dumps(payload).encode(), headers, method="POST"
    )
    opener = opener or build_opener(_NoRedirect).open
    try:
        with opener(request, timeout=timeout) as response:
            response.read(4096)
    except HTTPError as error:
        reasons = {
            401: "the access token was refused",
            403: "this topic isn't open to you",
            404: "the server address looks wrong",
            429: "too many messages were sent; try again later",
        }
        reason = reasons.get(error.code, f"the server answered {error.code}")
        raise SendError(f"ntfy didn't accept the message: {reason}.") from error
    except (URLError, OSError, ValueError) as error:
        raise SendError(
            "The NAS couldn't reach the ntfy server. Check its internet connection."
        ) from error


__all__ = ["SendError", "send"]
