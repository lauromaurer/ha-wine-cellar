"""A Rack from a photo: one AI call counts the Rows and Bottles per Row of a Rack.

The photo is stored like a capture photo first (POST /api/labels/drafts, no cost).
POST /api/racks/from-photo then returns a proposal only; the user checks it in the
normal Rack form and saves it there. Nothing is saved here, and every AI problem
comes back as a status, so creating the Rack by hand always works.
"""

import re
from dataclasses import dataclass
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.ai import AiImage, AiService, AiStatus
from app.labels import LABELS_SUBDIR, LabelStore
from app.users import AdminCheck, require_admin

TASK_NAME = "wine cellar rack counting"
MAX_COUNT = 50  # the same limits as RackIn

Confidence = Literal["high", "medium", "low"]

# Every field required, all text: see ai.py.
RACK_FIELDS: dict[str, str] = {
    "rows": "Number of horizontal rows of bottle holes in the rack, as digits",
    "per_row": "Number of bottle holes in one row, as digits",
    "confidence": "How sure you are about both counts: high, medium or low",
}


class RackPhotoIn(BaseModel):
    draft: str  # from POST /api/labels/drafts


class RackProposal(BaseModel):
    status: AiStatus
    rows: int | None  # None unless status is "ok"
    per_row: int | None
    confidence: Confidence | None
    detail: str


@dataclass
class RackCount:
    """What the AI counted, checked and tidied."""

    rows: int
    per_row: int
    confidence: Confidence


def _count(value: Any) -> int | None:
    match = re.search(r"\d+", str(value)) if value is not None else None
    if match is None:
        return None
    number = int(match.group())
    return number if 1 <= number <= MAX_COUNT else None


def _confidence(value: Any) -> Confidence:
    word = str(value).strip().casefold()
    if word in ("high", "hoch"):
        return "high"
    if word in ("medium", "mittel"):
        return "medium"
    return "low"  # anything unclear: let the user look twice


def rack_count_from_answer(data: dict[str, Any]) -> RackCount | None:
    """The AI's text answer as numbers; None if a count is missing or out of range."""
    rows, per_row = _count(data.get("rows")), _count(data.get("per_row"))
    if rows is None or per_row is None:
        return None
    return RackCount(rows, per_row, _confidence(data.get("confidence")))


def _no_proposal(status: AiStatus, detail: str) -> RackProposal:
    return RackProposal(status=status, rows=None, per_row=None, confidence=None, detail=detail)


async def count_rack(ai: AiService, draft: str) -> RackProposal:
    result = await ai.generate(
        task_name=TASK_NAME,
        instructions=(
            "The attached photo shows one wine rack, straight on. Each bottle lies in its own "
            "hole; the holes form horizontal rows of equal length. Count the rows from top to "
            "bottom and the holes in one row, including empty holes. If the rack is cut off or "
            "hard to see, give your best count and a low confidence."
        ),
        fields=RACK_FIELDS,
        images=[AiImage(f"{LABELS_SUBDIR}/{draft}", "image/jpeg")],
    )
    if result.status != "ok":
        return _no_proposal(result.status, result.detail)
    count = rack_count_from_answer(result.data)
    if count is None:
        return _no_proposal("failed", f"AI answer unusable: {result.data!r}"[:300])
    return RackProposal(
        status="ok",
        rows=count.rows,
        per_row=count.per_row,
        confidence=count.confidence,
        detail="",
    )


def build_router(ai: AiService, labels: LabelStore, is_admin: AdminCheck) -> APIRouter:
    router = APIRouter(prefix="/api", dependencies=[Depends(require_admin(is_admin))])

    @router.post("/racks/from-photo")
    async def from_photo_route(body: RackPhotoIn) -> RackProposal:
        """Propose a Rack from a photo (one AI call). Saves nothing."""
        if not labels.is_draft(body.draft):
            raise HTTPException(422, "unknown draft")
        return await count_rack(ai, body.draft)

    return router
