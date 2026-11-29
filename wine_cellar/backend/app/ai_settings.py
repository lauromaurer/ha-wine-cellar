"""AI settings page API: which AI the app uses, its API key and model.

The API key goes in, but never comes back out: responses only show a hint
like "sk-ant-…1234".
"""

from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, StringConstraints

from app.ai import DEFAULT_ANTHROPIC_MODEL, AiConfig, AiService, Provider

ModelName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
ApiKey = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]


class AiSettingsOut(BaseModel):
    provider: Provider
    anthropic_model: str
    anthropic_key_hint: str | None  # e.g. "sk-ant-…1234"; None = no key stored
    calls_today: int
    daily_limit: int


class AiSettingsIn(BaseModel):
    provider: Provider
    anthropic_model: ModelName = DEFAULT_ANTHROPIC_MODEL
    # Only sent when the user types a new key; omitted or empty keeps the stored one.
    anthropic_api_key: ApiKey | None = None


def key_hint(key: str) -> str | None:
    if not key:
        return None
    return f"{key[:7]}…{key[-4:]}" if len(key) > 14 else "…"


def build_router(ai: AiService) -> APIRouter:
    router = APIRouter(prefix="/api/ai-settings")

    def current() -> AiSettingsOut:
        config = ai.settings.load()
        return AiSettingsOut(
            provider=config.provider,
            anthropic_model=config.anthropic_model,
            anthropic_key_hint=key_hint(config.anthropic_api_key),
            calls_today=ai.calls_today(),
            daily_limit=ai.daily_limit,
        )

    @router.get("")
    def get_route() -> AiSettingsOut:
        return current()

    @router.put("")
    def put_route(body: AiSettingsIn) -> AiSettingsOut:
        stored = ai.settings.load()
        ai.settings.save(
            AiConfig(
                provider=body.provider,
                anthropic_api_key=body.anthropic_api_key or stored.anthropic_api_key,
                anthropic_model=body.anthropic_model,
            )
        )
        return current()

    return router
