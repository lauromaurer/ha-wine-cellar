"""Pairing (module 3, #12): "what goes with my dish?" answered from the own cellar.

One AI call gets the dish and a compact list of the Wines with Bottles in the cellar
(open Bottles are not offered: Lauro, 2026-12-02) and picks up to three, each with
taste, why it fits and a rule of thumb. The AI may only pick from that list; any
other answer is dropped. Every AI problem comes back as a status, never an error.
"""

import re
import sqlite3
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, StringConstraints

from app.ai import AiService, AiStatus
from app.db import Database
from app.wines import Wine, WineType, list_wines

TASK_NAME = "wine cellar pairing"
MAX_PICKS = 3

# Every field required, all text: see ai.py. Empty wine = no further pick.
PAIRING_FIELDS: dict[str, str] = {}
for _i in range(1, MAX_PICKS + 1):
    PAIRING_FIELDS |= {
        f"pick{_i}_wine": f"Number of suggestion {_i}'s wine from the list (digits only), or empty",
        f"pick{_i}_taste": f"How suggestion {_i} will taste, one short sentence, or empty",
        f"pick{_i}_why": f"Why suggestion {_i} fits the dish, one or two short sentences, or empty",
        f"pick{_i}_rule": f"A general pairing rule of thumb behind suggestion {_i}, short, or empty",
    }

PairingStatus = AiStatus | Literal["empty"]
Lang = Literal["de", "en"]
LANGUAGE = {
    "de": "German (Swiss spelling: ss instead of ß)",
    "en": "English",
}


class PairingIn(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    lang: Lang = "de"


class Place(BaseModel):
    """Where Bottles of the picked Wine lie: a Row of a Rack, or a Box."""

    rack_id: int | None
    rack: str | None
    row: int | None
    box_id: int | None
    box: str | None
    count: int


class Pick(BaseModel):
    wine_id: int
    producer: str
    name: str
    vintage: int | None
    type: WineType
    label_url: str | None
    taste: str
    why: str
    rule: str
    cellar: int  # Bottles in the cellar
    places: list[Place]
    not_placed: int


class PairingAnswer(BaseModel):
    status: PairingStatus  # "empty" = no Bottle in the cellar, so no AI call
    picks: list[Pick]
    detail: str


def _window(wine: Wine) -> str:
    start, end = wine.drink_from, wine.drink_until
    if start and end:
        return f"{start}–{end}"
    if start:
        return f"from {start}"
    if end:
        return f"until {end}"
    return "unknown"


def wine_line(wine: Wine, lang: Lang) -> str:
    """One Wine for the AI: the number it answers with, then what matters for pairing."""
    label = " ".join(str(x) for x in (wine.producer, wine.name, wine.vintage) if x)
    parts = [f"#{wine.id}", wine.type, label]
    if place := ", ".join(x for x in (wine.country, wine.region) if x):
        parts.append(place)
    if wine.grapes:
        parts.append("grapes: " + ", ".join(wine.grapes))
    parts.append("drinking window: " + _window(wine))
    if (p := wine.profile) is not None:
        scales = [f"{name} {value}/5" for name, value in
                  (("body", p.body), ("acidity", p.acidity), ("tannin", p.tannin), ("sweetness", p.sweetness))
                  if value]
        if scales:
            parts.append(", ".join(scales))
        aromas = getattr(p.aromas, lang) or p.aromas.en or p.aromas.de
        if aromas:
            parts.append("aromas: " + ", ".join(aromas))
        summary = getattr(p.summary, lang) or p.summary.en or p.summary.de
        if summary:
            parts.append(summary)
    return " | ".join(parts)


def instructions(question: str, wines: list[Wine], lang: Lang, year: int) -> str:
    lines = "\n".join(wine_line(w, lang) for w in wines)
    return (
        "You are a sommelier helping a family choose a wine from their own cellar.\n"
        f"The dish: «{question}»\n"
        f"This year is {year}.\n\n"
        "The cellar holds these wines, one per line, starting with the wine's number:\n"
        f"{lines}\n\n"
        f"Choose up to {MAX_PICKS} wines that go best with the dish, best first. Use only wines "
        "from this list and give a wine's number (digits only, e.g. 12) in pickN_wine. "
        "Prefer wines whose drinking window includes this year and avoid wines past their "
        "window; if a pick is not ready yet, say in 'why' that it should rather wait. "
        "If fewer wines fit well, leave the remaining picks completely empty; if nothing fits, "
        "leave all picks empty. "
        f"Write taste, why and rule in {LANGUAGE[lang]}; 'rule' is a short, general pairing "
        "rule of thumb to learn from."
    )


def _wine_number(value: Any) -> int | None:
    match = re.fullmatch(r"\s*#?\s*(\d+)\s*", str(value or ""))
    return int(match.group(1)) if match else None


def _places(conn: sqlite3.Connection, wine_id: int) -> tuple[list[Place], int]:
    rows = conn.execute(
        """SELECT b.rack_id, r.name AS rack, b.rack_row AS row, b.box_id, x.name AS box,
                  COUNT(*) AS count
           FROM bottle b LEFT JOIN rack r ON r.id = b.rack_id LEFT JOIN box x ON x.id = b.box_id
           WHERE b.wine_id = ? AND b.state = 'cellar'
           GROUP BY b.rack_id, b.rack_row, b.box_id
           ORDER BY b.rack_id IS NULL, r.sort, r.id, b.rack_row, x.sort, x.id""",
        (wine_id,),
    ).fetchall()
    places = [Place(**dict(r)) for r in rows if r["rack_id"] is not None or r["box_id"] is not None]
    not_placed = sum(r["count"] for r in rows if r["rack_id"] is None and r["box_id"] is None)
    return places, not_placed


def picks_from_answer(
    conn: sqlite3.Connection, data: dict[str, Any], wines: dict[int, Wine]
) -> tuple[list[Pick], bool]:
    """The AI's picks that name a Wine from the list, each once; and whether it named any."""
    picks: list[Pick] = []
    named_any = False
    for i in range(1, MAX_PICKS + 1):
        raw = str(data.get(f"pick{i}_wine") or "").strip()
        if not raw:
            continue
        named_any = True
        number = _wine_number(raw)
        if number not in wines or any(p.wine_id == number for p in picks):
            continue
        wine = wines[number]
        places, not_placed = _places(conn, wine.id)
        picks.append(
            Pick(
                wine_id=wine.id,
                producer=wine.producer,
                name=wine.name,
                vintage=wine.vintage,
                type=wine.type,
                label_url=wine.label_url,
                taste=str(data.get(f"pick{i}_taste") or "").strip(),
                why=str(data.get(f"pick{i}_why") or "").strip(),
                rule=str(data.get(f"pick{i}_rule") or "").strip(),
                cellar=wine.bottle_count,
                places=places,
                not_placed=not_placed,
            )
        )
    return picks, named_any


async def pair(db: Database, ai: AiService, question: str, lang: Lang) -> PairingAnswer:
    with db.connect() as conn:
        wines = [w for w in list_wines(conn) if w.bottle_count > 0]
    if not wines:
        return PairingAnswer(status="empty", picks=[], detail="")
    result = await ai.generate(
        task_name=TASK_NAME,
        instructions=instructions(question, wines, lang, date.today().year),
        fields=PAIRING_FIELDS,
    )
    if result.status != "ok":
        return PairingAnswer(status=result.status, picks=[], detail=result.detail)
    with db.connect() as conn:
        picks, named_any = picks_from_answer(conn, result.data, {w.id: w for w in wines})
    if named_any and not picks:
        return PairingAnswer(status="failed", picks=[], detail=f"AI answer unusable: {result.data!r}"[:300])
    return PairingAnswer(status="ok", picks=picks, detail="")


def build_router(db: Database, ai: AiService) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.post("/pairing")
    async def pairing_route(body: PairingIn) -> PairingAnswer:
        """Suggest up to three Wines from the cellar for a dish (one AI call)."""
        return await pair(db, ai, body.question, body.lang)

    return router
