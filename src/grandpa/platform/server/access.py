"""Who may call Grandpa's local API.

Two kinds of caller exist:

* the owner, with the server key (``Authorization: Bearer gp_sk_...``), who may
  call every ``/v1/`` route;
* a paired phone or home-server node, with its device token
  (``gp_dev_...``), which opens only :data:`DEVICE_PATHS`.

``/health`` and the pairing route are open, so a phone can pair before it has
a token. Anything else under ``/v1/`` without a valid credential gets 401.
"""

from __future__ import annotations

import hmac
import ipaddress
import logging
import os
import secrets
from typing import Any, Callable

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

logger = logging.getLogger(__name__)

API_KEY_ENV = "GRANDPA_API_KEY"
PAIRING_PATH = "/v1/devices/pair"

#: Routes a device token opens. Approving anything stays at the PC.
DEVICE_PATHS = frozenset(
    {
        "/v1/devices/me",
        "/v1/devices/command",
        "/v1/devices/voice",
        "/v1/devices/notifications",
        "/v1/devices/pending",
        "/v1/devices/llm",
    }
)


def new_api_key() -> str:
    """A fresh random server key."""
    return "gp_sk_" + secrets.token_urlsafe(32)


def api_key_from_env() -> str:
    return os.environ.get(API_KEY_ENV, "").strip()


def is_loopback(host: str) -> bool:
    if host in ("", "localhost"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def refuse_open_lan_bind(host: str, api_key: str) -> None:
    """Stop before listening beyond this PC without a key."""
    if api_key or is_loopback(host):
        return
    raise SystemExit(
        f"Refusing to listen on {host} without an API key. "
        f"Set {API_KEY_ENV}, or start without --no-auth."
    )


def _bearer(scope: Scope) -> str:
    for name, value in scope.get("headers", []):
        if name.lower() == b"authorization":
            scheme, _, token = value.decode("latin-1").partition(" ")
            return token.strip() if scheme.lower() == "bearer" else ""
    return ""


class ApiAccess:
    """ASGI middleware that checks the caller on every ``/v1/`` request."""

    def __init__(
        self,
        app: ASGIApp,
        api_key: str = "",
        device_lookup: Callable[[str], Any] | None = None,
    ) -> None:
        self.app = app
        self.api_key = api_key or api_key_from_env()
        self._device_lookup = device_lookup

    def _device_for(self, token: str) -> Any:
        from grandpa.interface.devices import DEVICE_TOKEN_PREFIX, DeviceStore

        if not token.startswith(DEVICE_TOKEN_PREFIX):
            return None
        lookup = self._device_lookup or DeviceStore().authenticate
        try:
            return lookup(token)
        except Exception as exc:  # a broken device store refuses, never opens
            logger.warning("Device token check failed: %s", exc)
            return None

    def _allowed(self, scope: Scope) -> bool:
        path = scope.get("path", "")
        if not self.api_key or not path.startswith("/v1/"):
            return True
        if path == PAIRING_PATH and scope.get("method") == "POST":
            return True
        token = _bearer(scope)
        if not token:
            return False
        if hmac.compare_digest(token, self.api_key):
            return True
        return path in DEVICE_PATHS and self._device_for(token) is not None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") not in ("http", "websocket") or self._allowed(scope):
            await self.app(scope, receive, send)
            return
        if scope.get("type") == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        detail = "Invalid API key" if _bearer(scope) else "Missing API key"
        await JSONResponse({"detail": detail}, status_code=401)(scope, receive, send)


__all__ = [
    "API_KEY_ENV",
    "ApiAccess",
    "DEVICE_PATHS",
    "PAIRING_PATH",
    "api_key_from_env",
    "is_loopback",
    "new_api_key",
    "refuse_open_lan_bind",
]
