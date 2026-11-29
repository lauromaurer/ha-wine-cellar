"""Who is using the app: Home Assistant users, and whether they are administrators.

Ingress tells the app the user's ID (X-Remote-User-Id) but not whether they are an
admin. We ask Home Assistant itself over its websocket API (`config/auth/list`,
the command HA's own user page uses), through the access the app already has
(homeassistant_api). Any problem means "not an admin": the check fails closed.
"""

import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Header, HTTPException
from websockets.asyncio.client import connect

AdminCheck = Callable[[str | None], Awaitable[bool]]

SUPERVISOR_CORE_WEBSOCKET = "ws://supervisor/core/websocket"
CACHE_SECONDS = 60.0
ADMIN_GROUP = "system-admin"

logger = logging.getLogger(__name__)


async def everyone_is_admin(user_id: str | None) -> bool:
    """Outside Home Assistant (local development) there are no users to tell apart."""
    return True


# Set by Home Assistant's Ingress (trusted: the app only accepts the Supervisor).
UserIdHeader = Annotated[str | None, Header(alias="X-Remote-User-Id")]


def require_admin(is_admin: AdminCheck) -> Callable[..., Awaitable[None]]:
    """A FastAPI dependency that refuses (403) anyone who is not an HA administrator."""

    async def dependency(user_id: UserIdHeader = None) -> None:
        if not await is_admin(user_id):
            raise HTTPException(403, "only Home Assistant administrators may do this")

    return dependency


def ha_admin_check(token: str, url: str = SUPERVISOR_CORE_WEBSOCKET) -> AdminCheck:
    cache: dict[str, tuple[float, bool]] = {}

    async def is_admin(user_id: str | None) -> bool:
        if not user_id:
            return False
        cached = cache.get(user_id)
        if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
            return cached[1]
        try:
            users = await _list_users(token, url)
        except Exception as err:  # any problem at all: not an admin (fail closed)
            logger.warning("cannot check admin status: %r", err)
            return False  # fail closed, and don't cache the failure
        user = next((u for u in users if u.get("id") == user_id), None)
        groups = user.get("group_ids") if user else None
        result = isinstance(groups, list) and ADMIN_GROUP in groups
        cache[user_id] = (time.monotonic(), result)
        return result

    return is_admin


async def _list_users(token: str, url: str) -> list[dict[str, object]]:
    async with connect(url, open_timeout=10, close_timeout=5) as ws:
        await ws.recv()  # {"type": "auth_required"}
        await ws.send(json.dumps({"type": "auth", "access_token": token}))
        auth = json.loads(await ws.recv())
        if auth.get("type") != "auth_ok":
            raise ValueError(f"websocket auth failed: {auth.get('type')}")
        await ws.send(json.dumps({"id": 1, "type": "config/auth/list"}))
        reply = json.loads(await ws.recv())
        if not reply.get("success"):
            raise ValueError(f"config/auth/list failed: {reply.get('error')}")
        users = reply["result"]
        if not isinstance(users, list):
            raise ValueError("config/auth/list: unexpected result")
        return [u for u in users if isinstance(u, dict)]
