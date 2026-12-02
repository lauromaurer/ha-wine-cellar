"""Wines and their Bottles: API models, SQL and HTTP routes. Terms: see GLOSSARY.md."""

import json
import sqlite3
from typing import Annotated, Any, Literal

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StringConstraints

from app.ai import AiService
from app.db import Database
from app.labels import InvalidLabel, LabelStore
from app.profile import Profile, ProfileDraft, ProfileOutcome, write_profile

WineType = Literal["red", "white", "rose", "sparkling", "sweet"]
LabelSide = Literal["front", "back"]
Lang = Literal["de", "en"]
ProfileStatus = Literal["pending", "ok", "failed", "limit", "unavailable"]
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
    # The profile written during capture; saved as is, no further AI call.
    profile: ProfileDraft | None = None


class Wine(WineFields):
    id: int
    bottle_count: int  # Bottles in the cellar only (not opened, not drunk)
    opened_count: int
    created_at: str
    label_url: str | None  # relative URL of the label photo, None = no photo yet
    back_label_url: str | None
    profile: Profile | None
    profile_status: ProfileStatus | None  # None = never requested
    drink_from: int | None
    drink_until: int | None


class Bottle(BaseModel):
    id: int
    size_ml: int
    added_at: str
    added_by: str
    # Where it lies (ADR 0003): a Rack and Row, a Box, or all None = not placed.
    rack_id: int | None
    rack_name: str | None
    rack_row: int | None
    box_id: int | None
    box_name: str | None


class WineRating(BaseModel):
    """One rated Bottle of this Wine (#18): stars, note, who and when."""

    bottle_id: int
    rating: int
    note: str
    rated_by: str
    rated_at: str


class WineDetail(Wine):
    bottles: list[Bottle]  # in the cellar only
    ratings: list[WineRating] = []  # rated Bottles (opened or drunk), newest first
    rating_avg: float | None = None  # average stars, None = no rating yet


_WINE_COLUMNS = "producer, name, vintage, type, country, region, grapes, price, notes"

_SELECT_WINES = """
    SELECT w.*,
           COUNT(b.id) FILTER (WHERE b.state = 'cellar') AS bottle_count,
           COUNT(b.id) FILTER (WHERE b.state = 'opened') AS opened_count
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


def label_url(wine_id: int, file: str | None, side: LabelSide = "front") -> str | None:
    """Relative URL of a label photo, None without one.

    The file name changes with every new photo, so ?v= makes browsers reload it.
    """
    if not file:
        return None
    side_param = "side=back&" if side == "back" else ""
    return f"api/wines/{wine_id}/label?{side_param}v={file}"


def _to_wine(row: sqlite3.Row) -> Wine:
    data = dict(row)
    data["grapes"] = json.loads(data["grapes"])
    data["label_url"] = label_url(data["id"], data.pop("label_image"))
    data["back_label_url"] = label_url(data["id"], data.pop("back_label_image"), "back")
    data["profile"] = json.loads(data["profile"]) if data["profile"] else None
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
    # Wines whose bottles are all drunk stay in the database (ratings later), not in the list.
    sql += " GROUP BY w.id HAVING bottle_count + opened_count > 0"
    sql += " ORDER BY w.producer COLLATE NOCASE, w.name COLLATE NOCASE, w.vintage"
    return [_to_wine(r) for r in conn.execute(sql, params)]


def get_wine(conn: sqlite3.Connection, wine_id: int) -> WineDetail | None:
    row = conn.execute(_SELECT_WINES + " WHERE w.id = ? GROUP BY w.id", (wine_id,)).fetchone()
    if row is None:
        return None
    bottles = [
        Bottle.model_validate(dict(b))
        for b in conn.execute(
            """SELECT bottle.id, bottle.size_ml, bottle.added_at, bottle.added_by,
                      bottle.rack_id, rack.name AS rack_name, bottle.rack_row,
                      bottle.box_id, box.name AS box_name
               FROM bottle
               LEFT JOIN rack ON rack.id = bottle.rack_id
               LEFT JOIN box ON box.id = bottle.box_id
               WHERE bottle.wine_id = ? AND bottle.state = 'cellar' ORDER BY bottle.id""",
            (wine_id,),
        )
    ]
    ratings = [
        WineRating(**dict(r))
        for r in conn.execute(
            """SELECT id AS bottle_id, rating, rating_note AS note, rated_by, rated_at FROM bottle
               WHERE wine_id = ? AND rating IS NOT NULL ORDER BY rated_at DESC, id DESC""",
            (wine_id,),
        )
    ]
    average = round(sum(r.rating for r in ratings) / len(ratings), 1) if ratings else None
    return WineDetail(**_to_wine(row).model_dump(), bottles=bottles, ratings=ratings, rating_avg=average)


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


def save_new_wine(
    conn: sqlite3.Connection, labels: LabelStore, wine: WineCreate, user: str
) -> WineDetail:
    """Insert a wine with its bottles; adopt its photos and the profile read during capture."""
    wine_id = create_wine(conn, wine, user)
    photos: dict[LabelSide, str | None] = {"front": wine.draft_label, "back": wine.draft_back_label}
    for side, photo in photos.items():
        if photo and (label := labels.adopt(photo, wine_id)):
            set_label_file(conn, wine_id, side, label)
    if (p := wine.profile) is not None:
        save_profile(conn, wine_id, ProfileOutcome("ok", p.profile, p.drink_from, p.drink_until))
    detail = get_wine(conn, wine_id)
    assert detail is not None
    return detail


def add_bottles(conn: sqlite3.Connection, wine_id: int, bottles: BottlesIn, user: str) -> None:
    conn.executemany(
        "INSERT INTO bottle (wine_id, size_ml, added_by) VALUES (?, ?, ?)",
        [(wine_id, bottles.size_ml, user)] * bottles.count,
    )


class Duplicate(BaseModel):
    """An existing Wine that a capture is the same as (see GLOSSARY.md)."""

    id: int
    producer: str
    name: str
    vintage: int | None
    bottle_count: int


def find_duplicate(conn: sqlite3.Connection, fields: dict[str, Any]) -> Duplicate | None:
    """Same producer, name and vintage, ignoring case (umlauts included) and spacing."""
    producer = str(fields.get("producer") or "").strip()
    if not producer:
        return None
    row = conn.execute(
        _SELECT_WINES
        + """ WHERE fold(trim(w.producer)) = ? AND fold(trim(w.name)) = ? AND w.vintage IS ?
              GROUP BY w.id ORDER BY w.id LIMIT 1""",
        (
            producer.casefold(),
            str(fields.get("name") or "").strip().casefold(),
            fields.get("vintage"),
        ),
    ).fetchone()
    if row is None:
        return None
    return Duplicate.model_validate(dict(row))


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


def set_profile_status(conn: sqlite3.Connection, wine_id: int, status: ProfileStatus) -> None:
    conn.execute("UPDATE wine SET profile_status = ? WHERE id = ?", (status, wine_id))


def save_profile(conn: sqlite3.Connection, wine_id: int, outcome: ProfileOutcome) -> None:
    """Store a profile outcome; a failed attempt keeps any earlier profile."""
    if outcome.profile is None:
        set_profile_status(conn, wine_id, outcome.status)
        return
    conn.execute(
        """UPDATE wine SET profile = ?, profile_status = 'ok', drink_from = ?, drink_until = ?
           WHERE id = ?""",
        (outcome.profile.model_dump_json(), outcome.drink_from, outcome.drink_until, wine_id),
    )


def reset_pending_profiles(conn: sqlite3.Connection) -> None:
    """After a restart no background job is running any more."""
    conn.execute("UPDATE wine SET profile_status = 'failed' WHERE profile_status = 'pending'")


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


def build_router(db: Database, labels: LabelStore, ai: AiService) -> APIRouter:
    router = APIRouter(prefix="/api/wines")

    async def profile_job(wine_id: int, lang: Lang) -> None:
        """Runs after the response: write the profile, fill empty wine fields."""
        with db.connect() as conn:
            wine = get_wine(conn, wine_id)
        if wine is None:
            return  # deleted in the meantime
        outcome = await write_profile(ai, wine.model_dump(), lang)
        with db.connect() as conn:
            if get_wine(conn, wine_id) is None:
                return
            save_profile(conn, wine_id, outcome)
            fill_empty_fields(conn, wine_id, outcome.wine_fields)

    def request_profile(conn: sqlite3.Connection, tasks: BackgroundTasks, wine_id: int, lang: Lang) -> None:
        set_profile_status(conn, wine_id, "pending")
        tasks.add_task(profile_job, wine_id, lang)

    @router.get("")
    def list_route(q: str = "", type: WineType | None = None) -> list[Wine]:
        with db.connect() as conn:
            return list_wines(conn, q, type)

    @router.post("", status_code=201)
    def create_route(wine: WineCreate, user: UserHeader = "") -> WineDetail:
        """Save a wine; no AI call (the profile is written on request, see below)."""
        with db.connect() as conn:
            return save_new_wine(conn, labels, wine, user)

    @router.post("/{wine_id}/bottles")
    def add_bottles_route(wine_id: int, bottles: BottlesIn, user: UserHeader = "") -> WineDetail:
        """More bottles of a wine already in the cellar."""
        with db.connect() as conn:
            if get_wine(conn, wine_id) is None:
                raise HTTPException(404, "wine not found")
            add_bottles(conn, wine_id, bottles, user)
            detail = get_wine(conn, wine_id)
        assert detail is not None
        return detail

    @router.post("/{wine_id}/profile", status_code=202)
    def profile_route(wine_id: int, tasks: BackgroundTasks, lang: Lang = "de") -> WineDetail:
        """(Re)write the profile in the background, e.g. after a failure or a correction."""
        with db.connect() as conn:
            if get_wine(conn, wine_id) is None:
                raise HTTPException(404, "wine not found")
            request_profile(conn, tasks, wine_id, lang)
            detail = get_wine(conn, wine_id)
        assert detail is not None
        return detail

    @router.get("/duplicate")
    def duplicate_route(producer: str = "", name: str = "", vintage: int | None = None) -> Duplicate | None:
        """The existing Wine with this producer, name and vintage, if any (for corrected input)."""
        with db.connect() as conn:
            return find_duplicate(conn, {"producer": producer, "name": name, "vintage": vintage})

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
