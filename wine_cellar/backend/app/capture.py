"""Capture with AI: read a label photo before the wine is saved."""

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from app.ai import AiService, AiStatus
from app.db import Database
from app.labels import InvalidLabel, LabelStore
from app.wines import WineDetail, fill_empty_fields, get_wine, label_files


class LabelReadResult(BaseModel):
    status: AiStatus
    draft: str  # pass back as `draft_label` when saving the wine
    fields: dict[str, Any]  # suggested Wine fields; may be empty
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

    @router.post("/api/labels/read")
    async def read_route(
        request: Request,
        lang: Literal["de", "en"] = "de",
        with_draft: str | None = Query(default=None, alias="with", max_length=64),
    ) -> LabelReadResult:
        """Store the photo as a draft and let the AI read it. Never fails because of the AI.

        `with`: an earlier draft of the same bottle (the front label), read together with this one.
        """
        try:
            draft = labels.save_draft(await jpeg_body(request))
        except InvalidLabel as err:
            raise HTTPException(422, str(err)) from err
        photos = [with_draft, draft] if with_draft and labels.is_draft(with_draft) else [draft]
        result = await ai.read_label(photos, lang)
        return LabelReadResult(
            status=result.status, draft=draft, fields=result.data, detail=result.detail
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
        result = await ai.read_label(photos, lang)
        with db.connect() as conn:
            filled = fill_empty_fields(conn, wine_id, result.data) if result.status == "ok" else []
            wine = get_wine(conn, wine_id)
        assert wine is not None
        return FillResult(status=result.status, filled=filled, wine=wine, detail=result.detail)

    return router
