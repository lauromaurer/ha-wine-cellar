"""Bottle state: open a Bottle, put it back or finish it, and record an Event each time.

States (see GLOSSARY.md): 'cellar' -> 'opened' -> 'drunk'; 'opened' -> 'cellar' (put back).
"""

import sqlite3
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import Database
from app.wines import UserHeader, WineDetail, WineType, get_wine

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
    label_url: str | None


def move_bottle(conn: sqlite3.Connection, bottle_id: int, event: EventType, user: str) -> None:
    """Move one Bottle to its next state; raise InvalidTransition if it is not allowed."""
    start, end = _TRANSITIONS[event]
    opened = event == "opened"
    cursor = conn.execute(
        """UPDATE bottle SET state = ?,
               opened_at = CASE WHEN ? THEN CURRENT_TIMESTAMP ELSE opened_at END,
               opened_by = CASE WHEN ? THEN ? ELSE opened_by END
           WHERE id = ? AND state = ?""",
        (end, opened, opened, user, bottle_id, start),
    )
    if cursor.rowcount == 0:
        raise InvalidTransition(f"bottle {bottle_id} is not '{start}'")
    conn.execute(
        "INSERT INTO event (bottle_id, type, by_user) VALUES (?, ?, ?)", (bottle_id, event, user)
    )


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
                  w.producer, w.name, w.vintage, w.type, w.label_image
           FROM bottle b JOIN wine w ON w.id = b.wine_id
           WHERE b.state = 'opened' ORDER BY b.opened_at DESC, b.id DESC"""
    )
    result = []
    for row in rows:
        data = dict(row)
        image = data.pop("label_image")
        data["label_url"] = f"api/wines/{data['wine_id']}/label?v={image}" if image else None
        result.append(OpenedBottle.model_validate(data))
    return result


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

    return router
