"""Everything about AI calls in one place: availability, the Daily AI limit,
choosing the AI Task entity, calling it, and logging how it went.
What to ask for and how to read the answers lives with each use (analysis.py, profile.py).

Callers get a result with a status, never an exception: the app must keep
working when the AI is off, over its limit, or wrong.
"""

import logging
import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

from app.db import Database
from app.ha import HomeAssistantClient, HomeAssistantError

AiStatus = Literal["ok", "limit", "failed", "unavailable"]

# Warnings appear in the app's Log tab in Home Assistant.
logger = logging.getLogger(__name__)


@dataclass
class AiResult:
    status: AiStatus
    data: dict[str, Any] = field(default_factory=dict)
    detail: str = ""


# --- Daily AI limit --------------------------------------------------------


def reserve_ai_call(conn: sqlite3.Connection, limit: int, today: date | None = None) -> bool:
    """Count one AI call for today if the Daily AI limit allows it."""
    if limit <= 0:
        return False
    day = (today or date.today()).isoformat()
    cursor = conn.execute(
        """
        INSERT INTO ai_call (day, count) VALUES (?, 1)
        ON CONFLICT (day) DO UPDATE SET count = count + 1 WHERE count < ?
        """,
        (day, limit),
    )
    return cursor.rowcount > 0


# --- AI Task entity --------------------------------------------------------


async def find_ai_entity(ha: HomeAssistantClient, configured: str) -> tuple[str | None, str]:
    """The AI Task entity to use, or None with a reason.

    Always resolves to an explicit entity: Home Assistant's "preferred"
    entity is often not set.
    """
    found = await ha.entity_ids("ai_task")
    listing = ", ".join(found) or "none"
    if configured:
        if configured in found:
            return configured, configured
        return None, f"{configured} not found (available: {listing})"
    if len(found) == 1:
        return found[0], f"{found[0]} (the only AI Task entity)"
    if found:
        return None, f"several AI Task entities, choose one in the app configuration: {listing}"
    return None, "no ai_task entity in Home Assistant"


# --- The service -----------------------------------------------------------


class AiService:
    def __init__(
        self,
        db: Database,
        ha_factory: Callable[[], HomeAssistantClient | None],
        configured_entity: str,
        daily_limit: int,
    ) -> None:
        self._db = db
        self._ha_factory = ha_factory
        self._configured_entity = configured_entity
        self._daily_limit = daily_limit

    def open_ha(self) -> HomeAssistantClient | None:
        """A client for Home Assistant, None outside it. The caller closes it."""
        return self._ha_factory()

    async def find_entity(self, ha: HomeAssistantClient) -> tuple[str | None, str]:
        return await find_ai_entity(ha, self._configured_entity)

    def reserve(self) -> bool:
        with self._db.connect() as conn:
            return reserve_ai_call(conn, self._daily_limit)

    async def generate(
        self,
        task_name: str,
        instructions: str,
        structure: dict[str, Any],
        attachments: list[dict[str, str]] | None = None,
    ) -> AiResult:
        logger.info("AI call %r started", task_name)
        started = time.monotonic()
        result = await self._generate(task_name, instructions, structure, attachments)
        seconds = time.monotonic() - started
        if result.status == "ok":
            logger.info("AI call %r: ok in %.1f s", task_name, seconds)
        else:
            logger.warning("AI call %r: %s after %.1f s (%s)", task_name, result.status, seconds, result.detail)
        return result

    async def _generate(
        self,
        task_name: str,
        instructions: str,
        structure: dict[str, Any],
        attachments: list[dict[str, str]] | None,
    ) -> AiResult:
        ha = self._ha_factory()
        if ha is None:
            return AiResult("unavailable", detail="not running inside Home Assistant")
        try:
            entity, reason = await find_ai_entity(ha, self._configured_entity)
            if entity is None:
                return AiResult("unavailable", detail=reason)
            if not self.reserve():
                return AiResult("limit", detail=f"daily AI limit of {self._daily_limit} reached")
            data = await ha.generate_data(
                task_name=task_name,
                instructions=instructions,
                structure=structure,
                entity_id=entity,
                attachments=attachments,
            )
            return AiResult("ok", data=data)
        except HomeAssistantError as err:
            return AiResult("failed", detail=str(err))
        finally:
            await ha.aclose()
