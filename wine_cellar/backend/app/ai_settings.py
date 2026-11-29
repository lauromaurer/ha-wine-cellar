"""AI settings page API: which AI the app uses, its API key and model.

The API key goes in, but never comes back out: responses only show a hint
like "sk-ant-…1234".
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, StringConstraints

from app.ai import DEFAULT_ANTHROPIC_MODEL, AiConfig, AiService, AiStatus, Provider
from app.users import AdminCheck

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


class ConnectionTestResult(BaseModel):
    status: AiStatus
    detail: str


class Me(BaseModel):
    is_admin: bool


# Set by Home Assistant's Ingress (trusted: the app only accepts the Supervisor).
UserIdHeader = Annotated[str | None, Header(alias="X-Remote-User-Id")]


def key_hint(key: str) -> str | None:
    if not key:
        return None
    return f"{key[:7]}…{key[-4:]}" if len(key) > 14 else "…"


def build_router(ai: AiService, is_admin: AdminCheck) -> APIRouter:
    async def require_admin(user_id: UserIdHeader = None) -> None:
        if not await is_admin(user_id):
            raise HTTPException(403, "only Home Assistant administrators may do this")

    router = APIRouter()
    admin = APIRouter(prefix="/api/ai-settings", dependencies=[Depends(require_admin)])

    @router.get("/api/me")
    async def me_route(user_id: UserIdHeader = None) -> Me:
        return Me(is_admin=await is_admin(user_id))

    def current() -> AiSettingsOut:
        config = ai.settings.load()
        return AiSettingsOut(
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
                provider=body.provider,
                anthropic_api_key=body.anthropic_api_key or stored.anthropic_api_key,
                anthropic_model=body.anthropic_model,
            )
        )
        return current()

    @admin.post("/test")
    async def test_route() -> ConnectionTestResult:
        """One small AI call with the saved settings (counts against the Daily AI limit)."""
        result = await ai.generate(
            task_name="wine cellar connection test",
            instructions="This is a connection test. Put the word OK into the field 'answer'.",
            fields={"answer": "The word OK"},
        )
        return ConnectionTestResult(status=result.status, detail=result.detail)

    router.include_router(admin)
    return router
