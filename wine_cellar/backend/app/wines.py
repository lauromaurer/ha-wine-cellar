"""Wines and their Bottles: API models, SQL and HTTP routes. Terms: see GLOSSARY.md."""

import json
import sqlite3
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StringConstraints

from app.db import Database
from app.labels import InvalidLabel, LabelStore

WineType = Literal["red", "white", "rose", "sparkling", "sweet"]
LabelSide = Literal["front", "back"]
_LABEL_COLUMN: dict[LabelSide, str] = {"front": "label_image", "back": "back_label_image"}
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class WineFields(BaseModel):
    producer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    name: Text = ""
    vintage: int | None = Field(default=None, ge=1800, le=2100)
    type: WineType
    country: Text = ""
    region: Text = ""
    grapes: list[Text] = Field(default_factory=list, max_length=20)
    price: float | None = Field(default=None, ge=0)
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""


class BottlesIn(BaseModel):
    count: int = Field(ge=1, le=100)
    size_ml: int = Field(default=750, ge=100, le=15000)


class WineCreate(WineFields):
    bottles: BottlesIn
    # Capture photos uploaded before saving (from /api/labels/read), if any.
    draft_label: str | None = Field(default=None, max_length=64)
    draft_back_label: str | None = Field(default=None, max_length=64)


class Wine(WineFields):
    id: int
    bottle_count: int
    created_at: str
    label_url: str | None  # relative URL of the label photo, None = no photo yet
    back_label_url: str | None


class Bottle(BaseModel):
    id: int
    size_ml: int
    added_at: str
    added_by: str


class WineDetail(Wine):
    bottles: list[Bottle]


_WINE_COLUMNS = "producer, name, vintage, type, country, region, grapes, price, notes"

_SELECT_WINES = """
    SELECT w.*, COUNT(b.id) AS bottle_count
    FROM wine w LEFT JOIN bottle b ON b.wine_id = w.id
"""


def _wine_values(fields: WineFields) -> tuple[Any, ...]:
    return (
        fields.producer,
        fields.name,
        fields.vintage,
        fields.type,
        fields.country,
        fields.region,
        json.dumps(fields.grapes, ensure_ascii=False),
        fields.price,
        fields.notes,
    )


def _to_wine(row: sqlite3.Row) -> Wine:
    data = dict(row)
    data["grapes"] = json.loads(data["grapes"])
    # The file name changes with every new photo, so ?v= makes browsers reload it.
    front, back = data.pop("label_image"), data.pop("back_label_image")
    data["label_url"] = f"api/wines/{data['id']}/label?v={front}" if front else None
    data["back_label_url"] = f"api/wines/{data['id']}/label?side=back&v={back}" if back else None
    return Wine.model_validate(data)


def list_wines(conn: sqlite3.Connection, q: str = "", wine_type: str | None = None) -> list[Wine]:
    where, params = [], []
    if q.strip():
        where.append(
            "(fold(w.producer) LIKE ?1 OR fold(w.name) LIKE ?1"
            " OR fold(w.region) LIKE ?1 OR fold(w.country) LIKE ?1)"
        )
        params.append(f"%{q.strip().casefold()}%")
    if wine_type:
        where.append(f"w.type = ?{len(params) + 1}")
        params.append(wine_type)
    sql = _SELECT_WINES
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " GROUP BY w.id ORDER BY w.producer COLLATE NOCASE, w.name COLLATE NOCASE, w.vintage"
    return [_to_wine(r) for r in conn.execute(sql, params)]


def get_wine(conn: sqlite3.Connection, wine_id: int) -> WineDetail | None:
    row = conn.execute(_SELECT_WINES + " WHERE w.id = ? GROUP BY w.id", (wine_id,)).fetchone()
    if row is None:
        return None
    bottles = [
        Bottle.model_validate(dict(b))
        for b in conn.execute(
            "SELECT id, size_ml, added_at, added_by FROM bottle WHERE wine_id = ? ORDER BY id",
            (wine_id,),
        )
    ]
    return WineDetail(**_to_wine(row).model_dump(), bottles=bottles)


def create_wine(conn: sqlite3.Connection, wine: WineCreate, user: str) -> int:
    cursor = conn.execute(
        f"INSERT INTO wine ({_WINE_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        _wine_values(wine),
    )
    wine_id = cursor.lastrowid
    assert wine_id is not None
    conn.executemany(
        "INSERT INTO bottle (wine_id, size_ml, added_by) VALUES (?, ?, ?)",
        [(wine_id, wine.bottles.size_ml, user)] * wine.bottles.count,
    )
    return wine_id


def update_wine(conn: sqlite3.Connection, wine_id: int, fields: WineFields) -> bool:
    assignments = ", ".join(f"{c.strip()} = ?" for c in _WINE_COLUMNS.split(","))
    cursor = conn.execute(
        f"UPDATE wine SET {assignments} WHERE id = ?", (*_wine_values(fields), wine_id)
    )
    return cursor.rowcount > 0


# Fields the AI may fill in on an existing wine. Producer and type are always set by the user.
FILLABLE_FIELDS = ("name", "vintage", "country", "region", "grapes")


def fill_empty_fields(conn: sqlite3.Connection, wine_id: int, suggested: dict[str, Any]) -> list[str]:
    """Copy suggested values into fields that are still empty; never overwrite. Returns filled names."""
    wine = get_wine(conn, wine_id)
    assert wine is not None
    current = WineFields.model_validate(wine.model_dump())
    updates = {
        name: suggested[name]
        for name in FILLABLE_FIELDS
        if name in suggested and getattr(current, name) in ("", None, [])
    }
    if updates:
        update_wine(conn, wine_id, WineFields.model_validate(current.model_dump() | updates))
    return sorted(updates)


def delete_wine(conn: sqlite3.Connection, wine_id: int) -> bool:
    return conn.execute("DELETE FROM wine WHERE id = ?", (wine_id,)).rowcount > 0


def label_files(conn: sqlite3.Connection, wine_id: int) -> dict[LabelSide, str | None] | None:
    """File names of a wine's label photos per side; None if the wine does not exist."""
    row = conn.execute(
        "SELECT label_image, back_label_image FROM wine WHERE id = ?", (wine_id,)
    ).fetchone()
    if row is None:
        return None
    return {side: row[column] for side, column in _LABEL_COLUMN.items()}


def set_label_file(
    conn: sqlite3.Connection, wine_id: int, side: LabelSide, name: str | None
) -> None:
    column = _LABEL_COLUMN[side]  # from a fixed map, never from user input
    conn.execute(f"UPDATE wine SET {column} = ? WHERE id = ?", (name, wine_id))


# Home Assistant's Ingress adds this header with the logged-in user's name.
UserHeader = Annotated[str, Header(alias="X-Remote-User-Display-Name")]


def build_router(db: Database, labels: LabelStore) -> APIRouter:
    router = APIRouter(prefix="/api/wines")

    @router.get("")
    def list_route(q: str = "", type: WineType | None = None) -> list[Wine]:
        with db.connect() as conn:
            return list_wines(conn, q, type)

    @router.post("", status_code=201)
    def create_route(wine: WineCreate, user: UserHeader = "") -> WineDetail:
        with db.connect() as conn:
            wine_id = create_wine(conn, wine, user)
            drafts: dict[LabelSide, str | None] = {
                "front": wine.draft_label,
                "back": wine.draft_back_label,
            }
            for side, draft in drafts.items():
                if draft and (label := labels.adopt(draft, wine_id)):
                    set_label_file(conn, wine_id, side, label)
            detail = get_wine(conn, wine_id)
        assert detail is not None
        return detail

    @router.get("/{wine_id}")
    def get_route(wine_id: int) -> WineDetail:
        with db.connect() as conn:
            detail = get_wine(conn, wine_id)
        if detail is None:
            raise HTTPException(404, "wine not found")
        return detail

    @router.put("/{wine_id}")
    def update_route(wine_id: int, fields: WineFields) -> WineDetail:
        with db.connect() as conn:
            if not update_wine(conn, wine_id, fields):
                raise HTTPException(404, "wine not found")
            detail = get_wine(conn, wine_id)
        assert detail is not None
        return detail

    @router.delete("/{wine_id}", status_code=204)
    def delete_route(wine_id: int) -> Response:
        with db.connect() as conn:
            files = label_files(conn, wine_id)
            if files is None or not delete_wine(conn, wine_id):
                raise HTTPException(404, "wine not found")
        for name in files.values():
            labels.delete(name)
        return Response(status_code=204)

    @router.put("/{wine_id}/label")
    async def put_label_route(
        wine_id: int, request: Request, side: LabelSide = "front"
    ) -> WineDetail:
        """Body: the JPEG itself (the browser already shrank it)."""
        if request.headers.get("content-type") != "image/jpeg":
            raise HTTPException(415, "label must be sent as image/jpeg")
        with db.connect() as conn:
            files = label_files(conn, wine_id)
        if files is None:
            raise HTTPException(404, "wine not found")
        try:
            new = labels.save(wine_id, await request.body())
        except InvalidLabel as err:
            raise HTTPException(422, str(err)) from err
        with db.connect() as conn:
            set_label_file(conn, wine_id, side, new)
            detail = get_wine(conn, wine_id)
        labels.delete(files[side])
        assert detail is not None
        return detail

    @router.get("/{wine_id}/label")
    def get_label_route(wine_id: int, side: LabelSide = "front") -> FileResponse:
        with db.connect() as conn:
            files = label_files(conn, wine_id)
        name = files[side] if files else None
        if name is None or not labels.path(name).is_file():
            raise HTTPException(404, "no label")
        return FileResponse(
            labels.path(name),
            media_type="image/jpeg",
            headers={"Cache-Control": "private, max-age=31536000, immutable"},
        )

    return router
