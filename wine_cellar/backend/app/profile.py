"""Wine profiles: what a wine tastes like, what it goes with, when to drink it.

Written once by the AI after saving (one call, no image), in German and English,
so switching the language never needs a new AI call. The same call fills empty
wine fields (grapes, region, country) from the AI's wine knowledge.
"""

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from app.ai import AiService, AiStatus

logger = logging.getLogger(__name__)


class Bilingual(BaseModel):
    de: str = ""
    en: str = ""


class BilingualList(BaseModel):
    de: list[str] = []
    en: list[str] = []


class PriceRange(BaseModel):
    """The AI's rough estimate of a typical retail price, in CHF. Not what the user paid."""

    low: int
    high: int


class Profile(BaseModel):
    body: int | None = None  # 1 light … 5 full
    acidity: int | None = None
    tannin: int | None = None
    sweetness: int | None = None  # 1 dry … 5 very sweet
    aromas: BilingualList = BilingualList()
    food: BilingualList = BilingualList()
    summary: Bilingual = Bilingual()
    price_chf: PriceRange | None = None


class ProfileDraft(BaseModel):
    """A profile with its Drinking window, e.g. read during capture and saved with the wine."""

    profile: Profile
    drink_from: int | None = None
    drink_until: int | None = None


@dataclass
class ProfileOutcome:
    status: AiStatus
    profile: Profile | None = None
    drink_from: int | None = None
    drink_until: int | None = None
    # Suggested values for wine fields; only applied where the wine's field is empty.
    wine_fields: dict[str, Any] = field(default_factory=dict)


# All fields are text: number selectors with min/max made the call fail on the real
# Home Assistant. Ranges are stated in the description and checked in tidy_profile().
def _text(description: str) -> dict[str, Any]:
    return {"description": description, "required": False, "selector": {"text": {}}}


def _scale(description: str) -> dict[str, Any]:
    return _text(f"{description}. A whole number from 1 to 5")


def _year(description: str) -> dict[str, Any]:
    return _text(f"{description}. A four-digit year")


# What a profile consists of; also asked for during capture (see analysis.py).
TASTE_STRUCTURE: dict[str, Any] = {
    "body": _scale("Body, 1 = very light, 5 = very full"),
    "acidity": _scale("Acidity, 1 = low, 5 = very high"),
    "tannin": _scale("Tannin, 1 = none, 5 = very firm (white wines usually 1)"),
    "sweetness": _scale("Sweetness, 1 = dry, 5 = very sweet"),
    "aromas_de": _text("3 to 6 typical aromas, German, comma separated"),
    "aromas_en": _text("The same aromas in English, comma separated"),
    "food_de": _text("3 to 5 dishes it goes well with, German (Swiss spelling, ss not ß), comma separated"),
    "food_en": _text("The same dishes in English, comma separated"),
    "summary_de": _text("One sentence in German (Swiss spelling) on how it tastes"),
    "summary_en": _text("The same sentence in English"),
    "drink_from": _year("First year in which the wine is ready to drink"),
    "drink_until": _year("Last year in which the wine is still at its best"),
    "price_low_chf": _text("Rough typical retail price per bottle in Switzerland, lower end, whole CHF"),
    "price_high_chf": _text("Upper end of that price range, whole CHF"),
}

# Without photos, the profile call also fills these wine fields when they are empty.
PROFILE_STRUCTURE: dict[str, Any] = TASTE_STRUCTURE | {
    "grapes": _text("Grape varieties, comma separated"),
    "region": _text("Wine region"),
    "country": _text("Country"),
}


def _instructions(wine: dict[str, Any], lang: str) -> str:
    facts = "\n".join(
        f"- {label}: {value}"
        for label, value in (
            ("Producer", wine.get("producer")),
            ("Wine", wine.get("name")),
            ("Vintage", wine.get("vintage") or "non-vintage"),
            ("Type", wine.get("type")),
            ("Country", wine.get("country")),
            ("Region", wine.get("region")),
            ("Grapes", ", ".join(wine.get("grapes") or [])),
        )
        if value
    )
    language = "German" if lang == "de" else "English"
    return (
        "Write a short tasting profile for this wine from a home cellar:\n"
        f"{facts}\n\n"
        "If you do not know this exact wine, describe the typical style of its producer, "
        "appellation and grapes. Estimate the drinking window from vintage, type and style, "
        "and a rough typical retail price range in Switzerland. "
        f"Fill grapes, region and country from your wine knowledge; write region and country in {language}. "
        "Leave a field empty rather than guessing wildly."
    )


async def write_profile(ai: AiService, wine: dict[str, Any], lang: str) -> ProfileOutcome:
    result = await ai.generate(
        task_name="wine cellar profile",
        instructions=_instructions(wine, lang),
        structure=PROFILE_STRUCTURE,
    )
    if result.status != "ok":
        return ProfileOutcome(status=result.status)
    outcome = tidy_profile(result.data)
    if outcome.status != "ok":
        logger.warning("AI profile answer unusable: %.300r", result.data)
    return outcome


# --- Tidying the AI's answer -----------------------------------------------


def _int(value: Any) -> int | None:
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return None


def _scale_value(value: Any) -> int | None:
    number = _int(value)
    return number if number is not None and 1 <= number <= 5 else None


def _year_value(value: Any) -> int | None:
    number = _int(value)
    return number if number is not None and 1900 <= number <= 2150 else None


def _price(low: Any, high: Any) -> PriceRange | None:
    values = [v for v in (_int(low), _int(high)) if v is not None and 1 <= v <= 100_000]
    if not values:
        return None
    lo, hi = min(values), max(values)
    return PriceRange(low=lo, high=hi)


def _words(value: Any, limit: int = 8) -> list[str]:
    items = value if isinstance(value, list) else re.split(r"[,;]", str(value or ""))
    return [w for w in (str(i).strip()[:60] for i in items) if w][:limit]


def _sentence(value: Any) -> str:
    return str(value or "").strip()[:300]


def tidy_profile(data: dict[str, Any]) -> ProfileOutcome:
    profile = Profile(
        body=_scale_value(data.get("body")),
        acidity=_scale_value(data.get("acidity")),
        tannin=_scale_value(data.get("tannin")),
        sweetness=_scale_value(data.get("sweetness")),
        aromas=BilingualList(de=_words(data.get("aromas_de")), en=_words(data.get("aromas_en"))),
        food=BilingualList(de=_words(data.get("food_de")), en=_words(data.get("food_en"))),
        summary=Bilingual(de=_sentence(data.get("summary_de")), en=_sentence(data.get("summary_en"))),
        price_chf=_price(data.get("price_low_chf"), data.get("price_high_chf")),
    )
    drink_from, drink_until = _year_value(data.get("drink_from")), _year_value(data.get("drink_until"))
    if drink_from and drink_until and drink_from > drink_until:
        drink_from = drink_until = None  # contradictory window: keep neither
    wine_fields: dict[str, Any] = {}
    if grapes := _words(data.get("grapes"), limit=20):
        wine_fields["grapes"] = grapes
    for key in ("region", "country"):
        if text := str(data.get(key) or "").strip()[:200]:
            wine_fields[key] = text
    if profile == Profile() and drink_from is None and drink_until is None:
        return ProfileOutcome(status="failed", wine_fields=wine_fields)
    return ProfileOutcome("ok", profile, drink_from, drink_until, wine_fields)


def as_draft(outcome: ProfileOutcome) -> ProfileDraft | None:
    if outcome.profile is None:
        return None
    return ProfileDraft(
        profile=outcome.profile, drink_from=outcome.drink_from, drink_until=outcome.drink_until
    )
