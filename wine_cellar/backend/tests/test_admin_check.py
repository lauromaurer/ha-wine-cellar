"""Seam: the admin check against Home Assistant's websocket API, with a fake HA server."""

import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Any

from websockets.asyncio.server import ServerConnection, serve

from app.users import ha_admin_check

USERS = [
    {"id": "u-admin", "name": "Lauro", "group_ids": ["system-admin"]},
    {"id": "u-kid", "name": "Kid", "group_ids": ["system-users"]},
]


def fake_ha(token: str = "secret", users: Any = USERS) -> Callable[[ServerConnection], Awaitable[None]]:
    async def handler(ws: ServerConnection) -> None:
        await ws.send(json.dumps({"type": "auth_required"}))
        auth = json.loads(await ws.recv())
        if auth.get("access_token") != token:
            await ws.send(json.dumps({"type": "auth_invalid"}))
            return
        await ws.send(json.dumps({"type": "auth_ok"}))
        request = json.loads(await ws.recv())
        await ws.send(
            json.dumps({"id": request["id"], "type": "result", "success": True, "result": users})
        )

    return handler


def check(user_ids: list[str | None], token: str = "secret", users: Any = USERS) -> list[bool]:
    async def run() -> list[bool]:
        async with serve(fake_ha(users=users), "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            is_admin = ha_admin_check(token, f"ws://127.0.0.1:{port}")
            return [await is_admin(u) for u in user_ids]

    return asyncio.run(run())


def test_admins_are_recognised_by_their_group() -> None:
    assert check(["u-admin", "u-kid", "u-unknown", None]) == [True, False, False, False]


def test_a_rejected_token_means_nobody_is_admin() -> None:
    assert check(["u-admin"], token="wrong") == [False]


def test_an_unreachable_home_assistant_means_nobody_is_admin() -> None:
    is_admin = ha_admin_check("secret", "ws://127.0.0.1:9")  # nothing listens on port 9

    async def run() -> bool:
        return await is_admin("u-admin")

    assert asyncio.run(run()) is False


def check_with_users(users: Any) -> list[bool]:
    return check(["u-admin"], users=users)


def test_users_without_a_proper_group_list_are_not_admin() -> None:
    assert check_with_users([{"id": "u-admin", "group_ids": "system-admin"}]) == [False]
    assert check_with_users([{"id": "u-admin"}, 42]) == [False]
