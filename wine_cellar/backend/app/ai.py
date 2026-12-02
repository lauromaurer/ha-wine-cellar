"""Everything about AI calls in one place: which AI to use (provider), the Daily AI
limit, calling it, and logging how it went. What to ask for and how to read the
answers lives with each use (analysis.py, profile.py, system_check.py).

Callers describe a request provider-neutrally: field names with descriptions,
plus images in the media folder. Each provider turns that into its own format.
Every field is required (empty text means "unknown"): optional fields make
Anthropic's structured-output grammar explode ("Schema is too complex").

Callers get a result with a status, never an exception: the app must keep
working when the AI is off, over its limit, or wrong.
"""

import base64
import json
import logging
import sqlite3
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Literal, Protocol

import anthropic
import httpx2
from anthropic.types import ImageBlockParam, MessageParam, OutputConfigParam, TextBlockParam

from app.db import Database
from app.ha import HomeAssistantClient, HomeAssistantError

AiStatus = Literal["ok", "limit", "failed", "unavailable"]
Provider = Literal["ha", "anthropic"]
# The models offered on the settings page (cheapest first).
AnthropicModel = Literal["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]
ANTHROPIC_MODELS: tuple[AnthropicModel, ...] = ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5")
DEFAULT_ANTHROPIC_MODEL: AnthropicModel = "claude-haiku-5-5"
AI_TIMEOUT_SECONDS = 180.0

# Warnings appear in the app's Log tab in Home Assistant.
logger = logging.getLogger(__name__)


@dataclass
class AiResult:
    status: AiStatus
    data: dict[str, Any] = field(default_factory=dict)
    detail: str = ""


@dataclass(frozen=True)
class AiImage:
    media_path: str  # relative to the media folder, e.g. "wine_cellar/labels/x.jpg"
    media_type: Literal["image/jpeg", "image/png"]


@dataclass(frozen=True)
class AiCallSpec:
    task_name: str
    instructions: str
    fields: dict[str, str]  # field name -> description; the answer has exactly these
    images: tuple[AiImage, ...] = ()


# --- AI settings (chosen on the app's settings page) ------------------------


@dataclass(frozen=True)
class AiConfig:
    enabled: bool = True  # off (#22): no AI call at all; the app works by hand
    provider: Provider = "ha"
    anthropic_api_key: str = ""
    anthropic_model: AnthropicModel = DEFAULT_ANTHROPIC_MODEL


class AiSettingsStore:
    """The AI settings in /data (part of HA backups; never sent to the browser in full)."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> AiConfig:
        try:
            raw = json.loads(self.path.read_text())
        except (OSError, ValueError):
            return AiConfig()
        if not isinstance(raw, dict):
            return AiConfig()
        known = {k: v for k, v in raw.items() if k in AiConfig.__dataclass_fields__}
        if known.get("anthropic_model") not in ANTHROPIC_MODELS:
            known.pop("anthropic_model", None)  # e.g. a model no longer offered
        try:
            return AiConfig(**known)
        except TypeError:
            return AiConfig()

    def save(self, config: AiConfig) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(config)))
        tmp.chmod(0o600)  # the API key is a secret
        tmp.replace(self.path)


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


def ai_calls_today(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT count FROM ai_call WHERE day = ?", (date.today().isoformat(),)).fetchone()
    return int(row["count"]) if row else 0


# --- Providers ---------------------------------------------------------------


class AiProvider(Protocol):
    def unavailable_reason(self) -> str | None:
        """Why this provider cannot be used right now, or None."""

    async def generate(self, request: AiCallSpec) -> AiResult: ...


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


class HaAiTaskProvider:
    """Home Assistant's `ai_task.generate_data` (the AI configured in HA)."""

    def __init__(self, ha: HomeAssistantClient | None, configured_entity: str) -> None:
        self._ha = ha
        self._configured_entity = configured_entity

    def unavailable_reason(self) -> str | None:
        return None if self._ha else "not running inside Home Assistant"

    async def generate(self, request: AiCallSpec) -> AiResult:
        assert self._ha is not None
        try:
            entity, reason = await find_ai_entity(self._ha, self._configured_entity)
            if entity is None:
                return AiResult("unavailable", detail=reason)
            data = await self._ha.generate_data(
                task_name=request.task_name,
                instructions=request.instructions,
                structure={
                    name: {"description": description, "required": True, "selector": {"text": {}}}
                    for name, description in request.fields.items()
                },
                entity_id=entity,
                attachments=[
                    {
                        "media_content_id": f"media-source://media_source/local/{image.media_path}",
                        "media_content_type": image.media_type,
                    }
                    for image in request.images
                ],
            )
            return AiResult("ok", data=data)
        except HomeAssistantError as err:
            return AiResult("failed", detail=str(err))


class AnthropicProvider:
    """Claude through Anthropic's API with the app's own API key."""

    def __init__(
        self,
        api_key: str,
        model: AnthropicModel,
        media_dir: Path,
        transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._media_dir = media_dir
        self._transport = transport

    def unavailable_reason(self) -> str | None:
        return None if self._api_key else "no Anthropic API key set (AI settings)"

    async def generate(self, request: AiCallSpec) -> AiResult:
        try:
            content: list[ImageBlockParam | TextBlockParam] = [
                self._image_block(i) for i in request.images
            ]
        except OSError as err:
            return AiResult("failed", detail=f"cannot read image: {err}")
        content.append({"type": "text", "text": request.instructions})
        message: MessageParam = {"role": "user", "content": content}
        schema: dict[str, Any] = {
            "type": "object",
            "properties": {
                name: {"type": "string", "description": description}
                for name, description in request.fields.items()
            },
            "required": list(request.fields),
            "additionalProperties": False,
        }
        output_config: OutputConfigParam = {"format": {"type": "json_schema", "schema": schema}}
        http_client = (
            anthropic.DefaultAsyncHttpxClient(transport=self._transport) if self._transport else None
        )
        try:
            async with anthropic.AsyncAnthropic(
                api_key=self._api_key,
                timeout=AI_TIMEOUT_SECONDS,
                max_retries=2,
                http_client=http_client,
            ) as client:
                response = await client.messages.create(
                    model=self._model,
                    max_tokens=8000,
                    messages=[message],
                    output_config=output_config,
                )
        except anthropic.AuthenticationError:
            return AiResult("failed", detail="Anthropic rejected the API key")
        except anthropic.PermissionDeniedError as err:
            return AiResult("failed", detail=f"Anthropic: permission denied ({err.message})")
        except anthropic.NotFoundError:
            return AiResult("failed", detail=f"Anthropic: unknown model {self._model!r}")
        except anthropic.RateLimitError:
            return AiResult("failed", detail="Anthropic: rate limit, try again later")
        except anthropic.APIStatusError as err:
            return AiResult("failed", detail=f"Anthropic HTTP {err.status_code}: {err.message}")
        except anthropic.APIConnectionError as err:
            return AiResult("failed", detail=f"cannot reach Anthropic: {err!r}")
        if response.stop_reason in ("refusal", "max_tokens"):
            return AiResult("failed", detail=f"Anthropic stopped: {response.stop_reason}")
        text = next((b.text for b in response.content if b.type == "text"), "")
        try:
            data = json.loads(text)
        except ValueError:
            return AiResult("failed", detail=f"Anthropic answer is not JSON: {text[:200]!r}")
        if not isinstance(data, dict):
            return AiResult("failed", detail=f"Anthropic answer is not an object: {text[:200]!r}")
        return AiResult("ok", data=data)

    def _image_block(self, image: AiImage) -> ImageBlockParam:
        data = (self._media_dir / image.media_path).read_bytes()
        return {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": image.media_type,
                "data": base64.standard_b64encode(data).decode("ascii"),
            },
        }


# --- The service -----------------------------------------------------------


@dataclass(frozen=True)
class AiServiceConfig:
    """Fixed at startup (HA app options and environment)."""

    configured_entity: str
    daily_limit: int
    media_dir: Path


class AiService:
    def __init__(
        self,
        db: Database,
        settings: AiSettingsStore,
        ha_factory: Callable[[], HomeAssistantClient | None],
        config: AiServiceConfig,
        anthropic_transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self._db = db
        self.settings = settings
        self._ha_factory = ha_factory
        self._config = config
        self._anthropic_transport = anthropic_transport

    @property
    def daily_limit(self) -> int:
        return self._config.daily_limit

    def open_ha(self) -> HomeAssistantClient | None:
        """A client for Home Assistant, None outside it. The caller closes it."""
        return self._ha_factory()

    async def find_entity(self, ha: HomeAssistantClient) -> tuple[str | None, str]:
        return await find_ai_entity(ha, self._config.configured_entity)

    def reserve(self) -> bool:
        with self._db.connect() as conn:
            return reserve_ai_call(conn, self._config.daily_limit)

    def calls_today(self) -> int:
        with self._db.connect() as conn:
            return ai_calls_today(conn)

    async def connection_test(self, task_name: str = "wine cellar connection test") -> AiResult:
        """The smallest structured AI call: proves the provider answers in the agreed format."""
        result = await self.generate(
            task_name=task_name,
            instructions="This is a connection test. Put the word OK into the field 'answer'.",
            fields={"answer": "The word OK"},
        )
        if result.status == "ok" and not str(result.data.get("answer", "")).strip():
            return AiResult("failed", result.data, f"AI answer unusable: {result.data!r}"[:300])
        return result

    async def generate(
        self,
        task_name: str,
        instructions: str,
        fields: dict[str, str],
        images: list[AiImage] | None = None,
    ) -> AiResult:
        request = AiCallSpec(task_name, instructions, fields, tuple(images or ()))
        config = self.settings.load()
        logger.info("AI call %r started (%s)", task_name, config.provider)
        started = time.monotonic()
        result = await self._generate(request, config)
        seconds = time.monotonic() - started
        if result.status == "ok":
            logger.info("AI call %r: ok in %.1f s", task_name, seconds)
        else:
            logger.warning(
                "AI call %r: %s after %.1f s (%s)", task_name, result.status, seconds, result.detail
            )
        return result

    async def _generate(self, request: AiCallSpec, config: AiConfig) -> AiResult:
        if not config.enabled:
            return AiResult("unavailable", detail="AI is switched off in the settings")
        ha = self._ha_factory() if config.provider == "ha" else None
        try:
            provider: AiProvider = (
                HaAiTaskProvider(ha, self._config.configured_entity)
                if config.provider == "ha"
                else AnthropicProvider(
                    config.anthropic_api_key,
                    config.anthropic_model,
                    self._config.media_dir,
                    self._anthropic_transport,
                )
            )
            if (reason := provider.unavailable_reason()) is not None:
                return AiResult("unavailable", detail=reason)
            if not self.reserve():
                return AiResult(
                    "limit", detail=f"daily AI limit of {self._config.daily_limit} reached"
                )
            return await provider.generate(request)
        finally:
            if ha is not None:
                await ha.aclose()
