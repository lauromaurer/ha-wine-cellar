"""The cellar layout (Racks, Boxes) and where each Bottle lies. Terms: see GLOSSARY.md.

A Bottle's location is a Row of a Rack, a Box, or none ("not placed"); see ADR 0003.
Capacity and "a Box holds only its own Wine" are checked here, inside the request's
transaction; the guarded UPDATE makes the check and the move one atomic statement.
"""

import sqlite3
import string
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.db import Database
from app.users import AdminCheck, require_admin
from app.wines import WineType

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class RackIn(BaseModel):
    rows: int = Field(ge=1, le=50)
    per_row: int = Field(ge=1, le=50)


class RackCreate(RackIn):
    name: Name | None = None  # None = the next free letter (A, B, ...)


class RackUpdate(RackIn):
    name: Name


class BoxIn(BaseModel):
    name: Name
    wine_id: int
    capacity: int = Field(ge=1, le=500)


class OrderIn(BaseModel):
    ids: list[int] = Field(max_length=200)


class LocationIn(BaseModel):
    """Where to put a Bottle: a Rack and Row, a Box, or nothing (all empty = not placed)."""

    rack_id: int | None = None
    row: int | None = Field(default=None, ge=1)
    box_id: int | None = None

    @model_validator(mode="after")
    def one_place(self) -> "LocationIn":
        if (self.rack_id is None) != (self.row is None):
            raise ValueError("a rack needs a row, and a row needs a rack")
        if self.rack_id is not None and self.box_id is not None:
            raise ValueError("a bottle lies in a rack or in a box, not both")
        return self


class Rack(BaseModel):
    id: int
    name: str
    rows: int
    per_row: int
    sort: int


class Box(BaseModel):
    id: int
    name: str
    wine_id: int
    capacity: int
    sort: int


class CellarBottle(BaseModel):
    """A Bottle in the cellar with what the cellar view shows of its Wine."""

    id: int
    wine_id: int
    size_ml: int
    producer: str
    name: str
    vintage: int | None
    type: WineType
    label_url: str | None
    drink_from: int | None
    drink_until: int | None


class RackView(Rack):
    bottles: list[list[CellarBottle]]  # one list per Row, Row 1 (top) first


class BoxView(Box):
    producer: str
    wine_name: str
    vintage: int | None
    type: WineType
    bottles: list[CellarBottle]


class Cellar(BaseModel):
    racks: list[RackView]
    boxes: list[BoxView]
    unplaced: list[CellarBottle]  # in the cellar, but without a place yet


class LayoutRefused(Exception):
    """A change the layout or the location rules do not allow. `code` goes to the frontend."""

    def __init__(self, code: str, status: int = 409) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


def refusal_response(_: Request, err: Exception) -> JSONResponse:
    """The app's exception handler for LayoutRefused: the same shape as an HTTPException."""
    assert isinstance(err, LayoutRefused)
    return JSONResponse({"detail": err.code}, status_code=err.status)


# --- Layout -------------------------------------------------------------------------------


LayoutTable = Literal["rack", "box"]  # only these two names are put into SQL text


def _next_sort(conn: sqlite3.Connection, table: LayoutTable) -> int:
    row = conn.execute(f"SELECT COALESCE(MAX(sort), -1) + 1 FROM {table}").fetchone()
    return int(row[0])


def _next_rack_name(conn: sqlite3.Connection) -> str:
    used = {r["name"].casefold() for r in conn.execute("SELECT name FROM rack")}
    for letter in string.ascii_uppercase:
        if letter.casefold() not in used:
            return letter
    return f"R{len(used) + 1}"


def _name_taken(table: LayoutTable) -> str:
    """SQL: another Rack or Box (not :id, which may be NULL) already has :name, in any case."""
    return f"SELECT 1 FROM {table} other WHERE fold(other.name) = fold(:name) AND other.id IS NOT :id"


def get_rack(conn: sqlite3.Connection, rack_id: int) -> Rack | None:
    row = conn.execute("SELECT * FROM rack WHERE id = ?", (rack_id,)).fetchone()
    return Rack.model_validate(dict(row)) if row else None


def get_box(conn: sqlite3.Connection, box_id: int) -> Box | None:
    row = conn.execute("SELECT * FROM box WHERE id = ?", (box_id,)).fetchone()
    return Box.model_validate(dict(row)) if row else None


def create_rack(conn: sqlite3.Connection, rack: RackCreate) -> Rack:
    params = rack.model_dump() | {"id": None, "sort": _next_sort(conn, "rack")}
    params["name"] = rack.name or _next_rack_name(conn)
    cursor = conn.execute(
        f"""INSERT INTO rack (name, rows, per_row, sort)
            SELECT :name, :rows, :per_row, :sort WHERE NOT EXISTS ({_name_taken("rack")})""",
        params,
    )
    if cursor.rowcount == 0:
        raise LayoutRefused("rack_name_taken")
    assert cursor.lastrowid is not None
    created = get_rack(conn, cursor.lastrowid)
    assert created is not None
    return created


# Parts of update_rack's WHERE clause, with the named parameters of _rack_params.
_BOTTLE_BELOW_ROW = "SELECT 1 FROM bottle WHERE rack_id = :id AND rack_row > :rows"
_ROW_FULLER_THAN = (
    "SELECT 1 FROM bottle WHERE rack_id = :id GROUP BY rack_row HAVING COUNT(*) > :per_row"
)


def _rack_params(rack_id: int, change: RackUpdate) -> dict[str, object]:
    return {"id": rack_id, **change.model_dump()}


def _why_rack_unchanged(conn: sqlite3.Connection, rack_id: int, change: RackUpdate) -> None:
    """After update_rack's UPDATE changed nothing: raise the refusal that explains why."""
    params = _rack_params(rack_id, change)
    if get_rack(conn, rack_id) is None:
        raise LayoutRefused("rack_not_found", 404)
    if conn.execute(_name_taken("rack"), params).fetchone():
        raise LayoutRefused("rack_name_taken")
    if conn.execute(_BOTTLE_BELOW_ROW, params).fetchone():
        raise LayoutRefused("rack_rows_in_use")
    raise LayoutRefused("rack_rows_overfull")


def update_rack(conn: sqlite3.Connection, rack_id: int, change: RackUpdate) -> Rack:
    """Rename or resize; shrinking must not leave a Bottle outside the Rack or a Row overfull.

    The checks sit in the UPDATE's WHERE clause, so a Bottle placed meanwhile counts too.
    """
    cursor = conn.execute(
        f"""UPDATE rack SET name = :name, rows = :rows, per_row = :per_row
           WHERE id = :id
             AND NOT EXISTS ({_name_taken("rack")})
             AND NOT EXISTS ({_BOTTLE_BELOW_ROW})
             AND NOT EXISTS ({_ROW_FULLER_THAN})""",
        _rack_params(rack_id, change),
    )
    if cursor.rowcount == 0:
        _why_rack_unchanged(conn, rack_id, change)
    updated = get_rack(conn, rack_id)
    assert updated is not None
    return updated


def delete_rack(conn: sqlite3.Connection, rack_id: int) -> None:
    if get_rack(conn, rack_id) is None:
        raise LayoutRefused("rack_not_found", 404)
    if conn.execute("SELECT 1 FROM bottle WHERE rack_id = ? LIMIT 1", (rack_id,)).fetchone():
        raise LayoutRefused("rack_not_empty")
    conn.execute("DELETE FROM rack WHERE id = ?", (rack_id,))


def _check_box(conn: sqlite3.Connection, box: BoxIn, box_id: int | None = None) -> None:
    if conn.execute("SELECT 1 FROM wine WHERE id = ?", (box.wine_id,)).fetchone() is None:
        raise LayoutRefused("wine_not_found", 404)
    if conn.execute(_name_taken("box"), {"name": box.name, "id": box_id}).fetchone():
        raise LayoutRefused("box_name_taken")
    if box_id is None:
        return
    held = conn.execute(
        "SELECT COUNT(*) AS bottles, MIN(wine_id) AS wine_id FROM bottle WHERE box_id = ?",
        (box_id,),
    ).fetchone()
    if held["bottles"] and held["wine_id"] != box.wine_id:
        raise LayoutRefused("box_not_empty")  # its Bottles would belong to another Wine
    if held["bottles"] > box.capacity:
        raise LayoutRefused("box_too_small")


def create_box(conn: sqlite3.Connection, box: BoxIn) -> Box:
    _check_box(conn, box)
    cursor = conn.execute(
        "INSERT INTO box (name, wine_id, capacity, sort) VALUES (?, ?, ?, ?)",
        (box.name, box.wine_id, box.capacity, _next_sort(conn, "box")),
    )
    assert cursor.lastrowid is not None
    created = get_box(conn, cursor.lastrowid)
    assert created is not None
    return created


def update_box(conn: sqlite3.Connection, box_id: int, change: BoxIn) -> Box:
    if get_box(conn, box_id) is None:
        raise LayoutRefused("box_not_found", 404)
    _check_box(conn, change, box_id)
    conn.execute(
        "UPDATE box SET name = ?, wine_id = ?, capacity = ? WHERE id = ?",
        (change.name, change.wine_id, change.capacity, box_id),
    )
    updated = get_box(conn, box_id)
    assert updated is not None
    return updated


def delete_box(conn: sqlite3.Connection, box_id: int) -> None:
    if get_box(conn, box_id) is None:
        raise LayoutRefused("box_not_found", 404)
    if conn.execute("SELECT 1 FROM bottle WHERE box_id = ? LIMIT 1", (box_id,)).fetchone():
        raise LayoutRefused("box_not_empty")
    conn.execute("DELETE FROM box WHERE id = ?", (box_id,))


def reorder(conn: sqlite3.Connection, table: LayoutTable, ids: list[int]) -> None:
    """Give the listed Racks or Boxes the sort order of the list."""
    conn.executemany(
        f"UPDATE {table} SET sort = ? WHERE id = ?", [(i, id_) for i, id_ in enumerate(ids)]
    )


# --- Locations --------------------------------------------------------------------------


def _cellar_bottle_wine(conn: sqlite3.Connection, bottle_id: int) -> int:
    """The Wine of a Bottle that is in the cellar; only those have a place."""
    row = conn.execute("SELECT wine_id, state FROM bottle WHERE id = ?", (bottle_id,)).fetchone()
    if row is None:
        raise LayoutRefused("bottle_not_found", 404)
    if row["state"] != "cellar":
        raise LayoutRefused("bottle_not_in_cellar")
    return int(row["wine_id"])


def place_bottle(conn: sqlite3.Connection, bottle_id: int, where: LocationIn) -> None:
    """Put a Bottle in the cellar into a Row or Box, or take it out of its place.

    Each UPDATE reads the Rack or Box and checks it in its own WHERE clause, so the check
    and the move happen in one statement: two devices cannot both put the last Bottle into
    one Row, and a Rack shrunk meanwhile is seen.
    """
    wine_id = _cellar_bottle_wine(conn, bottle_id)
    if where.rack_id is not None and where.row is not None:
        try:
            cursor = conn.execute(
                """UPDATE bottle SET rack_id = ?1, rack_row = ?2, box_id = NULL
                   WHERE id = ?3 AND state = 'cellar'
                     AND ?2 <= (SELECT rows FROM rack WHERE id = ?1)
                     AND (SELECT COUNT(*) FROM bottle
                          WHERE rack_id = ?1 AND rack_row = ?2 AND id != ?3)
                         < (SELECT per_row FROM rack WHERE id = ?1)""",
                (where.rack_id, where.row, bottle_id),
            )
        except sqlite3.IntegrityError as err:  # the 008 trigger: the Row is not in the Rack
            raise LayoutRefused("row_outside_rack", 422) from err
        if cursor.rowcount == 0:
            rack = get_rack(conn, where.rack_id)
            if rack is None:
                raise LayoutRefused("rack_not_found", 404)
            if where.row > rack.rows:
                raise LayoutRefused("row_outside_rack", 422)
            raise LayoutRefused("row_full")
    elif where.box_id is not None:
        cursor = conn.execute(
            """UPDATE bottle SET rack_id = NULL, rack_row = NULL, box_id = ?1
               WHERE id = ?2 AND state = 'cellar'
                 AND wine_id = (SELECT wine_id FROM box WHERE id = ?1)
                 AND (SELECT COUNT(*) FROM bottle WHERE box_id = ?1 AND id != ?2)
                     < (SELECT capacity FROM box WHERE id = ?1)""",
            (where.box_id, bottle_id),
        )
        if cursor.rowcount == 0:
            box = get_box(conn, where.box_id)
            if box is None:
                raise LayoutRefused("box_not_found", 404)
            if wine_id != box.wine_id:
                raise LayoutRefused("box_other_wine")
            raise LayoutRefused("box_full")
    else:
        conn.execute(
            "UPDATE bottle SET rack_id = NULL, rack_row = NULL, box_id = NULL WHERE id = ?",
            (bottle_id,),
        )


# --- Cellar view --------------------------------------------------------------------------

_SELECT_CELLAR_BOTTLES = """
    SELECT b.id, b.wine_id, b.size_ml, b.rack_id, b.rack_row, b.box_id,
           w.producer, w.name, w.vintage, w.type, w.label_image, w.drink_from, w.drink_until
    FROM bottle b JOIN wine w ON w.id = b.wine_id
    WHERE b.state = 'cellar'
    ORDER BY w.type, w.producer COLLATE NOCASE, w.name COLLATE NOCASE, w.vintage, b.id
"""


def _cellar_bottle(row: sqlite3.Row) -> CellarBottle:
    data = dict(row)
    image = data.pop("label_image")
    data["label_url"] = f"api/wines/{data['wine_id']}/label?v={image}" if image else None
    return CellarBottle.model_validate(data)


def get_cellar(conn: sqlite3.Connection) -> Cellar:
    racks = [
        RackView(**dict(r), bottles=[[] for _ in range(r["rows"])])
        for r in conn.execute("SELECT * FROM rack ORDER BY sort, id")
    ]
    boxes = [
        BoxView(
            **{k: r[k] for k in ("id", "name", "wine_id", "capacity", "sort")},
            producer=r["producer"],
            wine_name=r["wine_name"],
            vintage=r["vintage"],
            type=r["type"],
            bottles=[],
        )
        for r in conn.execute(
            """SELECT x.*, w.producer, w.name AS wine_name, w.vintage, w.type
               FROM box x JOIN wine w ON w.id = x.wine_id ORDER BY x.sort, x.id"""
        )
    ]
    rack_by_id = {r.id: r for r in racks}
    box_by_id = {b.id: b for b in boxes}
    unplaced = []
    for row in conn.execute(_SELECT_CELLAR_BOTTLES):
        bottle = _cellar_bottle(row)
        if row["rack_id"] is not None:
            rack_by_id[row["rack_id"]].bottles[row["rack_row"] - 1].append(bottle)
        elif row["box_id"] is not None:
            box_by_id[row["box_id"]].bottles.append(bottle)
        else:
            unplaced.append(bottle)
    return Cellar(racks=racks, boxes=boxes, unplaced=unplaced)


# --- Routes -------------------------------------------------------------------------------


def build_router(db: Database, is_admin: AdminCheck) -> APIRouter:
    router = APIRouter(prefix="/api")
    admin = APIRouter(dependencies=[Depends(require_admin(is_admin))])

    # A LayoutRefused raised in a route rolls the transaction back (db.connect) and
    # becomes {"detail": code} through refusal_response, registered in main.py.

    @router.get("/cellar")
    def cellar_route() -> Cellar:
        with db.connect() as conn:
            return get_cellar(conn)

    @router.put("/bottles/{bottle_id}/location")
    def place_route(bottle_id: int, where: LocationIn) -> Cellar:
        """Place or move a Bottle (any household member, not only admins)."""
        with db.connect() as conn:
            place_bottle(conn, bottle_id, where)
            return get_cellar(conn)

    @admin.post("/racks", status_code=201)
    def create_rack_route(rack: RackCreate) -> Rack:
        with db.connect() as conn:
            return create_rack(conn, rack)

    # Declared before /racks/{rack_id} so "order" is not read as an id.
    @admin.put("/racks/order")
    def order_racks_route(order: OrderIn) -> Cellar:
        with db.connect() as conn:
            reorder(conn, "rack", order.ids)
            return get_cellar(conn)

    @admin.put("/racks/{rack_id}")
    def update_rack_route(rack_id: int, change: RackUpdate) -> Rack:
        with db.connect() as conn:
            return update_rack(conn, rack_id, change)

    @admin.delete("/racks/{rack_id}", status_code=204)
    def delete_rack_route(rack_id: int) -> Response:
        with db.connect() as conn:
            delete_rack(conn, rack_id)
        return Response(status_code=204)

    @admin.post("/boxes", status_code=201)
    def create_box_route(box: BoxIn) -> Box:
        with db.connect() as conn:
            return create_box(conn, box)

    @admin.put("/boxes/order")
    def order_boxes_route(order: OrderIn) -> Cellar:
        with db.connect() as conn:
            reorder(conn, "box", order.ids)
            return get_cellar(conn)

    @admin.put("/boxes/{box_id}")
    def update_box_route(box_id: int, change: BoxIn) -> Box:
        with db.connect() as conn:
            return update_box(conn, box_id, change)

    @admin.delete("/boxes/{box_id}", status_code=204)
    def delete_box_route(box_id: int) -> Response:
        with db.connect() as conn:
            delete_box(conn, box_id)
        return Response(status_code=204)

    router.include_router(admin)
    return router
