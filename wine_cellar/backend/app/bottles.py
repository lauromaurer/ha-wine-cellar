"""Bottle state: open a Bottle, put it back or finish it, and record an Event each time.

States (see GLOSSARY.md): 'cellar' -> 'opened' -> 'drunk'; 'opened' -> 'cellar' (put back).
An opened or drunk Bottle can be rated: 1-5 stars and a note, one rating per Bottle (#17).
"""

import sqlite3
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints

from app.cellar import LayoutRefused, LocationIn, place_bottle
from app.db import Database
from app.wines import UserHeader, WineDetail, WineType, get_wine, label_url

BottleState = Literal["cellar", "opened", "drunk"]
EventType = Literal["opened", "put_back", "finished"]

# Allowed moves: event -> (from state, to state).
_TRANSITIONS: dict[EventType, tuple[BottleState, BottleState]] = {
    "opened": ("cellar", "opened"),
    "put_back": ("opened", "cellar"),
    "finished": ("opened", "drunk"),
}


class InvalidTransition(Exception):
    """The Bottle is not in the state this action starts from."""


class OpenedBottle(BaseModel):
    """An opened Bottle with what the Opened tab shows of its Wine."""

    id: int
    wine_id: int
    size_ml: int
    opened_at: str
    opened_by: str
    producer: str
    name: str
    vintage: int | None
    type: WineType
    country: str
    region: str
    label_url: str | None
    rating: int | None  # 1-5 stars, None = not rated
    rating_note: str
    rated_by: str


class DrunkBottle(BaseModel):
    """A finished Bottle with what the Drunk tab shows of its Wine."""

    id: int
    wine_id: int
    size_ml: int
    finished_at: str
    finished_by: str
    producer: str
    name: str
    vintage: int | None
    type: WineType
    country: str
    region: str
    label_url: str | None
    rating: int | None  # 1-5 stars, None = not rated
    rating_note: str
    rated_by: str


# What each event does to the location (ADR 0003). In an UPDATE the right-hand sides
# read the row as it was, so "opened" copies the place to prev_* and clears it in one go.
_LOCATION_CHANGE: dict[EventType, str] = {
    "opened": """prev_rack_id = rack_id, prev_rack_row = rack_row, prev_box_id = box_id,
                 rack_id = NULL, rack_row = NULL, box_id = NULL""",
    "put_back": "",  # placed afterwards, if the remembered place still has room
    "finished": "prev_rack_id = NULL, prev_rack_row = NULL, prev_box_id = NULL",
}


def move_bottle(conn: sqlite3.Connection, bottle_id: int, event: EventType, user: str) -> None:
    """Move one Bottle to its next state; raise InvalidTransition if it is not allowed.

    Opening frees the Bottle's place but remembers it; putting back returns it there if
    that place still has room (otherwise it is not placed); finishing forgets it.
    """
    start, end = _TRANSITIONS[event]
    opened = event == "opened"
    location = f"{_LOCATION_CHANGE[event]}," if _LOCATION_CHANGE[event] else ""
    cursor = conn.execute(
        f"""UPDATE bottle SET state = ?, {location}
               opened_at = CASE WHEN ? THEN CURRENT_TIMESTAMP ELSE opened_at END,
               opened_by = CASE WHEN ? THEN ? ELSE opened_by END
           WHERE id = ? AND state = ?""",
        (end, opened, opened, user, bottle_id, start),
    )
    if cursor.rowcount == 0:
        raise InvalidTransition(f"bottle {bottle_id} is not '{start}'")
    if event == "put_back":
        _return_to_remembered_place(conn, bottle_id)
    conn.execute(
        "INSERT INTO event (bottle_id, type, by_user) VALUES (?, ?, ?)", (bottle_id, event, user)
    )


def _return_to_remembered_place(conn: sqlite3.Connection, bottle_id: int) -> None:
    row = conn.execute(
        "SELECT prev_rack_id, prev_rack_row, prev_box_id FROM bottle WHERE id = ?", (bottle_id,)
    ).fetchone()
    conn.execute(
        """UPDATE bottle SET prev_rack_id = NULL, prev_rack_row = NULL, prev_box_id = NULL
           WHERE id = ?""",
        (bottle_id,),
    )
    if row["prev_rack_id"] is None and row["prev_box_id"] is None:
        return
    where = LocationIn(
        rack_id=row["prev_rack_id"], row=row["prev_rack_row"], box_id=row["prev_box_id"]
    )
    try:
        place_bottle(conn, bottle_id, where)
    except LayoutRefused:
        pass  # full, or the Rack got smaller: the Bottle stays not placed


def first_cellar_bottle(conn: sqlite3.Connection, wine_id: int) -> int | None:
    row = conn.execute(
        "SELECT id FROM bottle WHERE wine_id = ? AND state = 'cellar' ORDER BY id LIMIT 1",
        (wine_id,),
    ).fetchone()
    return int(row["id"]) if row else None


def bottle_exists(conn: sqlite3.Connection, bottle_id: int) -> bool:
    return conn.execute("SELECT 1 FROM bottle WHERE id = ?", (bottle_id,)).fetchone() is not None


def list_opened(conn: sqlite3.Connection) -> list[OpenedBottle]:
    rows = conn.execute(
        """SELECT b.id, b.wine_id, b.size_ml, b.opened_at, b.opened_by,
                  w.producer, w.name, w.vintage, w.type, w.country, w.region, w.label_image,
                  b.rating, b.rating_note, b.rated_by
           FROM bottle b JOIN wine w ON w.id = b.wine_id
           WHERE b.state = 'opened' ORDER BY b.opened_at DESC, b.id DESC"""
    )
    result = []
    for row in rows:
        data = dict(row)
        data["label_url"] = label_url(data["wine_id"], data.pop("label_image"))
        result.append(OpenedBottle.model_validate(data))
    return result


def list_drunk(conn: sqlite3.Connection) -> list[DrunkBottle]:
    """Finished Bottles, newest first; when and by whom comes from the 'finished' Event."""
    rows = conn.execute(
        """SELECT b.id, b.wine_id, b.size_ml, e.at AS finished_at, e.by_user AS finished_by,
                  w.producer, w.name, w.vintage, w.type, w.country, w.region, w.label_image,
                  b.rating, b.rating_note, b.rated_by
           FROM bottle b
           JOIN wine w ON w.id = b.wine_id
           JOIN event e ON e.id = (SELECT MAX(id) FROM event
                                   WHERE bottle_id = b.id AND type = 'finished')
           WHERE b.state = 'drunk' ORDER BY e.id DESC"""
    )
    result = []
    for row in rows:
        data = dict(row)
        data["label_url"] = label_url(data["wine_id"], data.pop("label_image"))
        result.append(DrunkBottle.model_validate(data))
    return result


class RatingIn(BaseModel):
    rating: int | None = Field(ge=1, le=5)  # None removes the rating (and its note)
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""


class BottleRating(BaseModel):
    bottle_id: int
    rating: int | None
    note: str
    rated_by: str
    rated_at: str | None


def rate_bottle(conn: sqlite3.Connection, bottle_id: int, rating: RatingIn, user: str) -> BottleRating:
    """Set or remove a Bottle's rating; only opened or drunk Bottles (someone tasted it)."""
    row = conn.execute("SELECT state FROM bottle WHERE id = ?", (bottle_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "bottle not found")
    if row["state"] == "cellar":
        raise HTTPException(409, "only an opened or drunk bottle can be rated")
    if rating.rating is None:
        conn.execute(
            "UPDATE bottle SET rating = NULL, rating_note = '', rated_by = '', rated_at = NULL WHERE id = ?",
            (bottle_id,),
        )
    else:
        conn.execute(
            """UPDATE bottle SET rating = ?, rating_note = ?, rated_by = ?, rated_at = CURRENT_TIMESTAMP
               WHERE id = ?""",
            (rating.rating, rating.note, user, bottle_id),
        )
    saved = conn.execute(
        "SELECT id AS bottle_id, rating, rating_note AS note, rated_by, rated_at FROM bottle WHERE id = ?",
        (bottle_id,),
    ).fetchone()
    return BottleRating(**dict(saved))


def build_router(db: Database) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.post("/wines/{wine_id}/open")
    def open_route(wine_id: int, user: UserHeader = "") -> WineDetail:
        """Open one Bottle of this Wine (the first one in the cellar)."""
        with db.connect() as conn:
            if get_wine(conn, wine_id) is None:
                raise HTTPException(404, "wine not found")
            bottle_id = first_cellar_bottle(conn, wine_id)
            if bottle_id is None:
                raise HTTPException(409, "no bottle of this wine in the cellar")
            move_bottle(conn, bottle_id, "opened", user)
            detail = get_wine(conn, wine_id)
        assert detail is not None
        return detail

    @router.get("/bottles/opened")
    def opened_route() -> list[OpenedBottle]:
        with db.connect() as conn:
            return list_opened(conn)

    @router.get("/bottles/drunk")
    def drunk_route() -> list[DrunkBottle]:
        with db.connect() as conn:
            return list_drunk(conn)

    def bottle_action(bottle_id: int, event: EventType, user: str) -> list[OpenedBottle]:
        with db.connect() as conn:
            if not bottle_exists(conn, bottle_id):
                raise HTTPException(404, "bottle not found")
            try:
                move_bottle(conn, bottle_id, event, user)
            except InvalidTransition as err:
                raise HTTPException(409, str(err)) from err
            return list_opened(conn)

    @router.post("/bottles/{bottle_id}/open")
    def open_bottle_route(bottle_id: int, user: UserHeader = "") -> list[OpenedBottle]:
        return bottle_action(bottle_id, "opened", user)

    @router.post("/bottles/{bottle_id}/put-back")
    def put_back_route(bottle_id: int, user: UserHeader = "") -> list[OpenedBottle]:
        """Back to the cellar, e.g. the wine was chosen but not drunk after all."""
        return bottle_action(bottle_id, "put_back", user)

    @router.post("/bottles/{bottle_id}/finish")
    def finish_route(bottle_id: int, user: UserHeader = "") -> list[OpenedBottle]:
        return bottle_action(bottle_id, "finished", user)

    @router.put("/bottles/{bottle_id}/rating")
    def rating_route(bottle_id: int, body: RatingIn, user: UserHeader = "") -> BottleRating:
        """Rate an opened or drunk Bottle; the last rating counts. rating null removes it."""
        with db.connect() as conn:
            return rate_bottle(conn, bottle_id, body, user)

    return router
