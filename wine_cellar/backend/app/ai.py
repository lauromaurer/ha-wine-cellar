"""Everything about AI calls in one place: availability, the Daily AI limit,
choosing the AI Task entity, calling it, and tidying what it returns.

Callers get a result with a status, never an exception: the app must keep
working when the AI is off, over its limit, or wrong.
"""

import logging
import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

from app.db import Database
from app.ha import HomeAssistantClient, HomeAssistantError
from app.labels import LABELS_SUBDIR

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
        result = await self._generate(task_name, instructions, structure, attachments)
        if result.status != "ok":
            logger.warning("AI call %r: %s (%s)", task_name, result.status, result.detail)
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

    async def read_label(self, label_files: list[str], lang: str) -> AiResult:
        """Read label photos (front, optionally back; files in the labels folder) into Wine fields."""
        language = "German" if lang == "de" else "English"
        result = await self.generate(
            task_name="wine cellar label reading",
            instructions=(
                "The attached photos show the labels of one wine bottle (front, and maybe back). "
                "Read what is printed on them. "
                "If the grapes are not printed, give the typical grapes of this appellation or "
                "producer (e.g. Chianti Classico: Sangiovese). Likewise infer country and region "
                "from the appellation. Leave other fields empty if they are not on the label. "
                f"Write country and region names in {language}. "
                "type must be one of: red, white, rose, sparkling, sweet."
            ),
            structure=LABEL_STRUCTURE,
            attachments=[
                {
                    "media_content_id": f"media-source://media_source/local/{LABELS_SUBDIR}/{name}",
                    "media_content_type": "image/jpeg",
                }
                for name in label_files
            ],
        )
        if result.status == "ok":
            result.data = tidy_label_reading(result.data)
        return result


def _text(description: str) -> dict[str, Any]:
    return {"description": description, "required": False, "selector": {"text": {}}}


LABEL_STRUCTURE: dict[str, Any] = {
    "producer": _text("Producer, winery or château"),
    "name": _text("Name of the wine or appellation, without producer and vintage"),
    "vintage": _text("Vintage year with four digits, empty for non-vintage"),
    "type": _text("One of: red, white, rose, sparkling, sweet"),
    "country": _text("Country of origin"),
    "region": _text("Wine region"),
    "grapes": _text("Grape varieties, comma separated; typical ones for the appellation if not printed"),
}

# --- Tidying the AI's answer -----------------------------------------------

_TYPE_WORDS = {
    "red": ["red", "rot", "rosso", "rouge", "tinto"],
    "white": ["white", "weiss", "weiß", "bianco", "blanc", "blanco"],
    "rose": ["rose", "rosé", "rosato", "rosado"],
    "sparkling": [
        "sparkling", "schaumwein", "sekt", "champagne", "champagner",
        "cremant", "crémant", "prosecco", "cava", "spumante", "franciacorta",
    ],
    "sweet": ["sweet", "süss", "süß", "süsswein", "dessert", "sauternes", "tokaji", "auslese"],
}


def _wine_type(value: str) -> str | None:
    word = value.strip().casefold()
    for wine_type, words in _TYPE_WORDS.items():
        if word in words:
            return wine_type
    return None


def _clean(value: Any, max_length: int = 200) -> str:
    return str(value).strip()[:max_length] if value is not None else ""


def tidy_label_reading(data: dict[str, Any]) -> dict[str, Any]:
    """Turn the AI's loose answer into valid Wine fields; drop what doesn't fit."""
    fields: dict[str, Any] = {}
    for key in ("producer", "name", "country", "region"):
        if text := _clean(data.get(key)):
            fields[key] = text
    if match := re.search(r"\b(1[89]\d\d|20\d\d|2100)\b", _clean(data.get("vintage"))):
        fields["vintage"] = int(match.group(1))
    if (wine_type := _wine_type(_clean(data.get("type")))) is not None:
        fields["type"] = wine_type
    grapes = data.get("grapes")
    names = grapes if isinstance(grapes, list) else re.split(r"[,;/]", _clean(grapes, 500))
    if cleaned := [g for g in (_clean(n) for n in names) if g][:20]:
        fields["grapes"] = cleaned
    return fields
