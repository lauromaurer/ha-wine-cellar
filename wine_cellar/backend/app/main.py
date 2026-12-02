"""FastAPI application: JSON API under /api, the built frontend everywhere else."""

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import httpx2
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope

from app.ai import AiService, AiServiceConfig, AiSettingsStore
from app.ai_settings import build_router as ai_settings_router
from app.backup import build_router as backup_router
from app.bottles import build_router as bottles_router
from app.capture import build_router as capture_router
from app.cellar import LayoutRefused, refusal_response
from app.cellar import build_router as cellar_router
from app.captures import CaptureReader
from app.captures import build_router as captures_router
from app.db import Database
from app.ha import SUPERVISOR_CORE_API, HomeAssistantClient
from app.labels import LabelStore
from app.pairing import build_router as pairing_router
from app.rack_photo import build_router as rack_photo_router
from app.restore import build_router as restore_router
from app.stats import build_router as stats_router
from app.system_check import Check, run_system_check
from app.users import AdminCheck, everyone_is_admin, ha_admin_check
from app.wines import build_router as wines_router
from app.wines import reset_pending_profiles


class FrontendFiles(StaticFiles):
    """The built frontend, with cache rules that make app updates show up at once.

    Files in assets/ carry a content hash in their name (a new build, new names), so
    browsers may keep them for good. Everything else (index.html) must be revalidated
    on every load; otherwise a browser can show the old app after an update.
    """

    def file_response(
        self,
        full_path: str | os.PathLike[str],
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        response = super().file_response(full_path, stat_result, scope, status_code)
        fingerprinted = Path(full_path).parent.name == "assets"
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if fingerprinted else "no-cache"
        )
        return response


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
    # In Home Assistant: the Supervisor's address; requests from anywhere else are refused,
    # because only the Supervisor sets the trusted X-Remote-User-* headers.
    trusted_proxy: str | None = None
    # Shown on the Info page (CHANGELOG.md is copied into the image next to the app).
    changelog_path: Path | None = None


def create_app(
    settings: Settings,
    ha_transport: httpx.AsyncBaseTransport | None = None,
    anthropic_transport: httpx2.AsyncBaseTransport | None = None,
    admin_check: AdminCheck | None = None,
) -> FastAPI:
    """Build the app. Tests pass transports to stand in for Home Assistant and Anthropic."""
    background: set[asyncio.Task[None]] = set()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # Continue reading quick captures that were waiting when the app stopped.
        task = asyncio.create_task(reader.read_all_pending())
        background.add(task)
        task.add_done_callback(background.discard)
        yield

    app = FastAPI(title="Wine Cellar", version=settings.version, lifespan=lifespan)

    if settings.trusted_proxy:

        @app.middleware("http")
        async def only_the_supervisor(request: Request, call_next: Any) -> Response:
            if request.client is None or request.client.host != settings.trusted_proxy:
                return JSONResponse({"detail": "forbidden"}, status_code=403)
            response: Response = await call_next(request)
            return response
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
    app.include_router(bottles_router(db))
    app.include_router(capture_router(ai, labels, db))
    reader = CaptureReader(db, ai)
    app.include_router(captures_router(db, labels, reader))
    if admin_check is None:
        admin_check = (
            ha_admin_check(settings.supervisor_token)
            if settings.supervisor_token
            else everyone_is_admin
        )
    app.include_router(ai_settings_router(ai, admin_check))
    app.include_router(rack_photo_router(ai, labels, admin_check))
    app.include_router(cellar_router(db, admin_check))
    app.include_router(stats_router(db))
    app.include_router(pairing_router(db, ai))
    app.include_router(backup_router(db, ai, labels, settings.version, admin_check))
    app.include_router(
        restore_router(db, ai, labels, settings.version, settings.db_path.parent, admin_check)
    )
    app.add_exception_handler(LayoutRefused, refusal_response)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": settings.version}

    @app.get("/api/changelog")
    def changelog() -> dict[str, str]:
        """The app's CHANGELOG.md for the Info page; empty if the file is missing."""
        path = settings.changelog_path
        try:
            text = path.read_text(encoding="utf-8") if path else ""
        except OSError:
            text = ""
        return {"markdown": text}

    @app.post("/api/system-check")
    async def system_check() -> dict[str, list[Check]]:
        return {"checks": await run_system_check(ai, settings.media_dir)}

    # Mounted last so every /api route above wins. Asset URLs in the built
    # frontend are relative, which keeps them working under the Ingress prefix.
    app.mount(
        "/",
        FrontendFiles(directory=settings.static_dir, html=True, check_dir=False),
        name="frontend",
    )
    return app
