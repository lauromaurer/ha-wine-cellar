"""Statistics for the Statistik tab (#9): the stock per Wine and a monthly timeline.

Everything is computed from existing data: bottles (added_at) and their events (finished).
"""

import sqlite3

from fastapi import APIRouter
from pydantic import BaseModel

from app.db import Database
from app.wines import WineType


class StockRow(BaseModel):
    """One wine with bottles in the cellar or opened."""

    wine_id: int
    producer: str
    name: str
    type: WineType
    country: str
    region: str
    vintage: int | None
    cellar: int
    opened: int
    price: float | None  # paid per bottle, as entered
    price_estimate: float | None  # middle of the AI's typical-price range (profile), CHF


class MonthRow(BaseModel):
    """Bottles added and finished in one month ("YYYY-MM") for one wine type and country."""

    month: str
    type: WineType
    country: str
    added: int
    finished: int


class Stats(BaseModel):
    stock: list[StockRow]
    timeline: list[MonthRow]


def compute_stats(conn: sqlite3.Connection) -> Stats:
    stock = [
        StockRow(**row)
        for row in conn.execute(
            """SELECT w.id AS wine_id, w.producer, w.name, w.type, w.country, w.region, w.vintage,
                      SUM(b.state = 'cellar') AS cellar, SUM(b.state = 'opened') AS opened,
                      w.price,
                      (json_extract(w.profile, '$.price_chf.low')
                       + json_extract(w.profile, '$.price_chf.high')) / 2.0 AS price_estimate
               FROM wine w JOIN bottle b ON b.wine_id = w.id
               WHERE b.state IN ('cellar', 'opened')
               GROUP BY w.id"""
        )
    ]
    timeline = [
        MonthRow(**row)
        for row in conn.execute(
            """SELECT month, type, country, SUM(added) AS added, SUM(finished) AS finished FROM (
                   SELECT substr(b.added_at, 1, 7) AS month, w.type, w.country, 1 AS added, 0 AS finished
                   FROM bottle b JOIN wine w ON w.id = b.wine_id
                   UNION ALL
                   SELECT substr(e.at, 1, 7), w.type, w.country, 0, 1
                   FROM event e JOIN bottle b ON b.id = e.bottle_id JOIN wine w ON w.id = b.wine_id
                   WHERE e.type = 'finished'
               ) GROUP BY month, type, country ORDER BY month, type, country"""
        )
    ]
    return Stats(stock=stock, timeline=timeline)


def build_router(db: Database) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get("/stats")
    def stats_route() -> Stats:
        with db.connect() as conn:
            return compute_stats(conn)

    return router
