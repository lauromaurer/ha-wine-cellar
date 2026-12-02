"""AI settings page API: which AI the app uses, its API key and model.

The API key goes in, but never comes back out: responses only show a hint
like "sk-ant-…1234".
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, StringConstraints

from app.ai import DEFAULT_ANTHROPIC_MODEL, AiConfig, AiService, AiStatus, AnthropicModel, Provider
from app.users import AdminCheck, UserIdHeader, require_admin

ApiKey = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]


class AiSettingsOut(BaseModel):
    enabled: bool
    provider: Provider
    anthropic_model: str
    anthropic_key_hint: str | None  # e.g. "sk-ant-…1234"; None = no key stored
    calls_today: int
    daily_limit: int


class AiSettingsIn(BaseModel):
    enabled: bool = True
    provider: Provider
    anthropic_model: AnthropicModel = DEFAULT_ANTHROPIC_MODEL
    # Only sent when the user types a new key; omitted or empty keeps the stored one.
    anthropic_api_key: ApiKey | None = None


class ConnectionTestResult(BaseModel):
    status: AiStatus
    detail: str


class Me(BaseModel):
    is_admin: bool


class AiStatusOut(BaseModel):
    """For every user: whether the app may use AI at all (#22)."""

    enabled: bool


def key_hint(key: str) -> str | None:
    if not key:
        return None
    return f"{key[:7]}…{key[-4:]}" if len(key) > 14 else "…"


def build_router(ai: AiService, is_admin: AdminCheck) -> APIRouter:
    router = APIRouter()
    admin = APIRouter(prefix="/api/ai-settings", dependencies=[Depends(require_admin(is_admin))])

    @router.get("/api/me")
    async def me_route(user_id: UserIdHeader = None) -> Me:
        return Me(is_admin=await is_admin(user_id))

    @router.get("/api/ai-status")
    def status_route() -> AiStatusOut:
        return AiStatusOut(enabled=ai.settings.load().enabled)

    def current() -> AiSettingsOut:
        config = ai.settings.load()
        return AiSettingsOut(
            enabled=config.enabled,
            provider=config.provider,
            anthropic_model=config.anthropic_model,
            anthropic_key_hint=key_hint(config.anthropic_api_key),
            calls_today=ai.calls_today(),
            daily_limit=ai.daily_limit,
        )

    @admin.get("")
    def get_route() -> AiSettingsOut:
        return current()

    @admin.put("")
    def put_route(body: AiSettingsIn) -> AiSettingsOut:
        stored = ai.settings.load()
        ai.settings.save(
            AiConfig(
                enabled=body.enabled,
                provider=body.provider,
                anthropic_api_key=body.anthropic_api_key or stored.anthropic_api_key,
                anthropic_model=body.anthropic_model,
            )
        )
        return current()

    @admin.post("/test")
    async def test_route() -> ConnectionTestResult:
        """One small AI call with the saved settings (counts against the Daily AI limit)."""
        result = await ai.connection_test()
        return ConnectionTestResult(status=result.status, detail=result.detail)

    router.include_router(admin)
    return router
