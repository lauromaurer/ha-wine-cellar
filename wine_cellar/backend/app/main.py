"""FastAPI application: JSON API under /api, the built frontend everywhere else."""

from dataclasses import dataclass
from pathlib import Path

import httpx
import httpx2
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.ai import AiService, AiServiceConfig, AiSettingsStore
from app.ai_settings import build_router as ai_settings_router
from app.capture import build_router as capture_router
from app.db import Database
from app.ha import SUPERVISOR_CORE_API, HomeAssistantClient
from app.labels import LabelStore
from app.system_check import Check, run_system_check
from app.wines import build_router as wines_router
from app.wines import reset_pending_profiles


@dataclass(frozen=True)
class Settings:
    version: str
    static_dir: Path
    db_path: Path
    supervisor_token: str | None = None
    ha_url: str = SUPERVISOR_CORE_API
    ai_task_entity: str = ""
    ai_daily_limit: int = 30
    media_dir: Path = Path("/media")


def create_app(
    settings: Settings,
    ha_transport: httpx.AsyncBaseTransport | None = None,
    anthropic_transport: httpx2.AsyncBaseTransport | None = None,
) -> FastAPI:
    """Build the app. Tests pass transports to stand in for Home Assistant and Anthropic."""
    app = FastAPI(title="Wine Cellar", version=settings.version)
    db = Database(settings.db_path)
    labels = LabelStore(settings.media_dir)

    def ha_factory() -> HomeAssistantClient | None:
        if not settings.supervisor_token:
            return None
        # AI answers with photos and a bilingual profile can take a while.
        return HomeAssistantClient(
            settings.supervisor_token, settings.ha_url, ha_transport, timeout=180.0
        )

    ai = AiService(
        db,
        # Next to the database in /data, so it is part of HA backups.
        AiSettingsStore(settings.db_path.parent / "ai_settings.json"),
        ha_factory,
        AiServiceConfig(settings.ai_task_entity, settings.ai_daily_limit, settings.media_dir),
        anthropic_transport,
    )
    with db.connect() as conn:
        reset_pending_profiles(conn)
    app.include_router(wines_router(db, labels, ai))
    app.include_router(capture_router(ai, labels, db))
    app.include_router(ai_settings_router(ai))

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": settings.version}

    @app.post("/api/system-check")
    async def system_check() -> dict[str, list[Check]]:
        return {"checks": await run_system_check(ai, settings.media_dir)}

    # Mounted last so every /api route above wins. Asset URLs in the built
    # frontend are relative, which keeps them working under the Ingress prefix.
    app.mount(
        "/",
        StaticFiles(directory=settings.static_dir, html=True, check_dir=False),
        name="frontend",
    )
    return app
