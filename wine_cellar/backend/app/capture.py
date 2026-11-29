"""Capture with AI: photos are stored first, then read together in one AI call.

Step 1 (no cost): POST /api/labels/drafts per photo (front, optionally back).
Step 2 (one AI call): POST /api/labels/read with all drafts of the bottle.
"""

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.ai import AiService, AiStatus
from app.analysis import analyse_labels
from app.db import Database
from app.labels import InvalidLabel, LabelStore
from app.profile import ProfileDraft
from app.wines import Duplicate, WineDetail, fill_empty_fields, find_duplicate, get_wine, label_files


class DraftOut(BaseModel):
    draft: str  # pass back as `draft_label` / `draft_back_label` when saving the wine


class ReadRequest(BaseModel):
    drafts: list[str] = Field(min_length=1, max_length=2)  # front first, then back


class LabelReadResult(BaseModel):
    status: AiStatus
    fields: dict[str, Any]  # suggested Wine fields; may be empty
    profile: ProfileDraft | None  # pass back as `profile` when saving the wine
    duplicate: Duplicate | None  # the existing Wine with the same producer/name/vintage
    detail: str


class FillResult(BaseModel):
    status: AiStatus
    filled: list[str]  # names of the fields that were empty and are now filled
    wine: WineDetail
    detail: str


async def jpeg_body(request: Request) -> bytes:
    if request.headers.get("content-type") != "image/jpeg":
        raise HTTPException(415, "label must be sent as image/jpeg")
    return await request.body()


def build_router(ai: AiService, labels: LabelStore, db: Database) -> APIRouter:
    router = APIRouter()

    @router.post("/api/labels/drafts", status_code=201)
    async def draft_route(request: Request) -> DraftOut:
        """Store a capture photo before its wine exists. No AI call."""
        try:
            return DraftOut(draft=labels.save_draft(await jpeg_body(request)))
        except InvalidLabel as err:
            raise HTTPException(422, str(err)) from err

    @router.post("/api/labels/read")
    async def read_route(body: ReadRequest, lang: Literal["de", "en"] = "de") -> LabelReadResult:
        """Read all photos of one bottle in a single AI call. Never fails because of the AI."""
        if not all(labels.is_draft(name) for name in body.drafts):
            raise HTTPException(422, "unknown draft")
        analysis = await analyse_labels(ai, body.drafts, lang)
        with db.connect() as conn:
            duplicate = find_duplicate(conn, analysis.fields)
        return LabelReadResult(
            duplicate=duplicate,
            status=analysis.status,
            fields=analysis.fields,
            profile=analysis.profile,
            detail=analysis.detail,
        )

    @router.post("/api/wines/{wine_id}/label/read")
    async def fill_route(wine_id: int, lang: Literal["de", "en"] = "de") -> FillResult:
        """Read a saved wine's label and fill only its empty fields."""
        with db.connect() as conn:
            files = label_files(conn, wine_id)
        if files is None:
            raise HTTPException(404, "wine not found")
        photos = [name for name in files.values() if name]
        if not photos:
            raise HTTPException(409, "wine has no label photo")
        analysis = await analyse_labels(ai, photos, lang)
        with db.connect() as conn:
            filled = fill_empty_fields(conn, wine_id, analysis.fields)
            wine = get_wine(conn, wine_id)
        assert wine is not None
        return FillResult(status=analysis.status, filled=filled, wine=wine, detail=analysis.detail)

    return router
