"""Quick capture (see GLOSSARY.md): in the cellar the user only takes photos and
sets the quantity; the AI reads each bottle in the background, one at a time;
the user checks and saves each pending capture later.
"""

import asyncio
import json
import sqlite3
from typing import Annotated, Any, Literal

from fastapi import APIRouter, BackgroundTasks, Body, Header, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.ai import AiService
from app.analysis import analyse_labels
from app.db import Database
from app.labels import LabelStore
from app.profile import ProfileDraft
from app.wines import (
    LabelSide,
    BottlesIn,
    Duplicate,
    WineCreate,
    WineDetail,
    WineFields,
    add_bottles,
    find_duplicate,
    get_wine,
    label_files,
    save_new_wine,
    set_label_file,
)

CaptureStatus = Literal["pending", "reading", "ready", "failed", "limit", "unavailable"]
Lang = Literal["de", "en"]
UserHeader = Annotated[str, Header(alias="X-Remote-User-Display-Name")]


class CaptureIn(BaseModel):
    front: str = Field(max_length=64)  # draft names from POST /api/labels/drafts
    back: str | None = Field(default=None, max_length=64)
    count: int = Field(ge=1, le=100)
    size_ml: int = Field(default=750, ge=100, le=15000)


class CaptureOut(BaseModel):
    id: int
    status: CaptureStatus
    count: int
    size_ml: int
    created_at: str
    label_url: str
    back_label_url: str | None
    fields: dict[str, Any]  # suggested Wine fields (empty until read)
    profile: ProfileDraft | None
    detail: str
    duplicate: Duplicate | None  # the existing Wine this is the same as, if any


class CaptureSave(WineFields):
    bottles: BottlesIn | None = None  # None: the quantity set in the cellar


def _to_out(conn: sqlite3.Connection, row: sqlite3.Row) -> CaptureOut:
    fields = json.loads(row["fields"])
    return CaptureOut(
        id=row["id"],
        status=row["status"],
        count=row["count"],
        size_ml=row["size_ml"],
        created_at=row["created_at"],
        label_url=f"api/captures/{row['id']}/label",
        back_label_url=f"api/captures/{row['id']}/label?side=back" if row["back"] else None,
        fields=fields,
        profile=ProfileDraft.model_validate_json(row["profile"]) if row["profile"] else None,
        detail=row["detail"],
        duplicate=find_duplicate(conn, fields) if row["status"] == "ready" else None,
    )


def _get_row(conn: sqlite3.Connection, capture_id: int) -> sqlite3.Row:
    row: sqlite3.Row | None = conn.execute(
        "SELECT * FROM capture WHERE id = ?", (capture_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, "capture not found")
    return row


class CaptureReader:
    """Reads pending captures with the AI, strictly one after another."""

    def __init__(self, db: Database, ai: AiService) -> None:
        self._db = db
        self._ai = ai
        self._lock = asyncio.Lock()

    async def read(self, capture_id: int) -> None:
        async with self._lock:
            with self._db.connect() as conn:
                row = conn.execute(
                    "SELECT front, back, lang FROM capture WHERE id = ? AND status = 'pending'",
                    (capture_id,),
                ).fetchone()
                if row is None:
                    return  # saved, discarded or already read in the meantime
                conn.execute("UPDATE capture SET status = 'reading' WHERE id = ?", (capture_id,))
            photos = [row["front"]] + ([row["back"]] if row["back"] else [])
            analysis = await analyse_labels(self._ai, photos, row["lang"])
            status: CaptureStatus = "ready" if analysis.status == "ok" else analysis.status
            with self._db.connect() as conn:
                conn.execute(
                    "UPDATE capture SET status = ?, fields = ?, profile = ?, detail = ? WHERE id = ?",
                    (
                        status,
                        json.dumps(analysis.fields, ensure_ascii=False),
                        analysis.profile.model_dump_json() if analysis.profile else None,
                        analysis.detail,
                        capture_id,
                    ),
                )

    async def read_all_pending(self) -> None:
        """After a restart: continue where the app stopped (also captures left 'reading')."""
        with self._db.connect() as conn:
            conn.execute("UPDATE capture SET status = 'pending' WHERE status = 'reading'")
            ids = [r["id"] for r in conn.execute("SELECT id FROM capture WHERE status = 'pending' ORDER BY id")]
        for capture_id in ids:
            await self.read(capture_id)


def build_router(db: Database, labels: LabelStore, reader: CaptureReader) -> APIRouter:
    router = APIRouter(prefix="/api/captures")

    @router.post("", status_code=201)
    def create_route(
        body: CaptureIn,
        tasks: BackgroundTasks,
        user: UserHeader = "",
        lang: Lang = "de",
        read: bool = True,  # False: only store it (read later, e.g. after a restart)
    ) -> CaptureOut:
        front = labels.keep_for_capture(body.front)
        if front is None:
            raise HTTPException(422, "unknown front photo")
        back = labels.keep_for_capture(body.back) if body.back else None
        with db.connect() as conn:
            cursor = conn.execute(
                """INSERT INTO capture (created_by, front, back, count, size_ml, lang)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (user, front, back, body.count, body.size_ml, lang),
            )
            capture_id = cursor.lastrowid
            assert capture_id is not None
            out = _to_out(conn, _get_row(conn, capture_id))
        if read:
            tasks.add_task(reader.read, capture_id)
        return out

    @router.get("")
    def list_route() -> list[CaptureOut]:
        with db.connect() as conn:
            rows = conn.execute("SELECT * FROM capture ORDER BY id").fetchall()
            return [_to_out(conn, r) for r in rows]

    @router.get("/{capture_id}")
    def get_route(capture_id: int) -> CaptureOut:
        with db.connect() as conn:
            return _to_out(conn, _get_row(conn, capture_id))

    @router.get("/{capture_id}/label")
    def label_route(capture_id: int, side: Literal["front", "back"] = "front") -> FileResponse:
        with db.connect() as conn:
            row = _get_row(conn, capture_id)
        name = row["front"] if side == "front" else row["back"]
        if not name or not labels.path(name).is_file():
            raise HTTPException(404, "no photo")
        return FileResponse(labels.path(name), media_type="image/jpeg")

    @router.post("/retry-all", status_code=202)
    def retry_all_route(tasks: BackgroundTasks) -> list[CaptureOut]:
        """Read again every capture the AI could not read (e.g. the next day after the limit)."""
        with db.connect() as conn:
            conn.execute(
                "UPDATE capture SET status = 'pending', detail = '' "
                "WHERE status IN ('failed', 'limit', 'unavailable')"
            )
            ids = [r["id"] for r in conn.execute("SELECT id FROM capture WHERE status = 'pending' ORDER BY id")]
            rows = conn.execute("SELECT * FROM capture ORDER BY id").fetchall()
            out = [_to_out(conn, r) for r in rows]
        for capture_id in ids:
            tasks.add_task(reader.read, capture_id)
        return out

    @router.post("/{capture_id}/retry", status_code=202)
    def retry_route(capture_id: int, tasks: BackgroundTasks) -> CaptureOut:
        with db.connect() as conn:
            _get_row(conn, capture_id)
            conn.execute(
                "UPDATE capture SET status = 'pending', detail = '' WHERE id = ? AND status != 'reading'",
                (capture_id,),
            )
            out = _to_out(conn, _get_row(conn, capture_id))
        tasks.add_task(reader.read, capture_id)
        return out

    @router.post("/{capture_id}/save", status_code=201)
    def save_route(capture_id: int, body: CaptureSave, user: UserHeader = "") -> WineDetail:
        """The checked capture becomes a new Wine with its Bottles, photos and profile."""
        with db.connect() as conn:
            row = _get_row(conn, capture_id)
            wine = WineCreate(
                **body.model_dump(exclude={"bottles"}),
                bottles=body.bottles or BottlesIn(count=row["count"], size_ml=row["size_ml"]),
                draft_label=row["front"],
                draft_back_label=row["back"],
                profile=ProfileDraft.model_validate_json(row["profile"]) if row["profile"] else None,
            )
            detail = save_new_wine(conn, labels, wine, row["created_by"] or user)
            conn.execute("DELETE FROM capture WHERE id = ?", (capture_id,))
        return detail

    @router.post("/{capture_id}/add-to/{wine_id}")
    def add_to_route(
        capture_id: int,
        wine_id: int,
        bottles: Annotated[BottlesIn | None, Body()] = None,  # None: the quantity from the cellar
        user: UserHeader = "",
    ) -> WineDetail:
        """A Duplicate: its bottles join the existing Wine (photos only if it has none)."""
        with db.connect() as conn:
            row = _get_row(conn, capture_id)
            files = label_files(conn, wine_id)
            if files is None:
                raise HTTPException(404, "wine not found")
            add_bottles(
                conn,
                wine_id,
                bottles or BottlesIn(count=row["count"], size_ml=row["size_ml"]),
                row["created_by"] or user,
            )
            # Photos the existing wine lacks are taken over; the rest are deleted.
            leftovers: list[str | None] = []
            sides: tuple[tuple[LabelSide, str | None], ...] = (("front", row["front"]), ("back", row["back"]))
            for side, photo in sides:
                if photo and files[side] is None and (label := labels.adopt(photo, wine_id)):
                    set_label_file(conn, wine_id, side, label)
                else:
                    leftovers.append(photo)
            conn.execute("DELETE FROM capture WHERE id = ?", (capture_id,))
            detail = get_wine(conn, wine_id)
        for name in leftovers:
            labels.delete(name)
        assert detail is not None
        return detail

    @router.delete("/{capture_id}", status_code=204)
    def delete_route(capture_id: int) -> Response:
        with db.connect() as conn:
            row = _get_row(conn, capture_id)
            conn.execute("DELETE FROM capture WHERE id = ?", (capture_id,))
        labels.delete(row["front"])
        labels.delete(row["back"])
        return Response(status_code=204)

    return router
