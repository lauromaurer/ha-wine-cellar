"""Label analysis during capture: one AI call reads the label photos (front,
optionally back) and also writes the wine's profile, so the user sees everything
in one overview before saving.
"""

import re
from dataclasses import dataclass
from typing import Any

from app.ai import AiService, AiStatus
from app.labels import LABELS_SUBDIR
from app.profile import TASTE_STRUCTURE, ProfileDraft, as_draft, tidy_profile

TASK_NAME = "wine cellar label reading"


@dataclass
class LabelAnalysis:
    status: AiStatus
    fields: dict[str, Any]  # suggested Wine fields; may be empty
    profile: ProfileDraft | None
    detail: str


async def analyse_labels(ai: AiService, label_files: list[str], lang: str) -> LabelAnalysis:
    """Read label photos (files in the labels folder) into Wine fields and a profile."""
    language = "German" if lang == "de" else "English"
    result = await ai.generate(
        task_name=TASK_NAME,
        instructions=(
            "The attached photos show the labels of one wine bottle (front, and maybe back). "
            "Read what is printed on them. "
            "If the grapes are not printed, give the typical grapes of this appellation or "
            "producer (e.g. Chianti Classico: Sangiovese). Likewise infer country and region "
            "from the appellation. Leave other label fields empty if they are not on the label. "
            f"Write country and region names in {language}. "
            "type must be one of: red, white, rose, sparkling, sweet. "
            "Then write a short tasting profile of this wine: if you do not know this exact "
            "wine, describe the typical style of its producer, appellation and grapes. "
            "Estimate the drinking window from vintage, type and style, and a rough typical "
            "retail price range in Switzerland."
        ),
        structure=LABEL_STRUCTURE | TASTE_STRUCTURE,
        attachments=[
            {
                "media_content_id": f"media-source://media_source/local/{LABELS_SUBDIR}/{name}",
                "media_content_type": "image/jpeg",
            }
            for name in label_files
        ],
    )
    if result.status != "ok":
        return LabelAnalysis(result.status, {}, None, result.detail)
    profile = as_draft(tidy_profile(result.data))
    return LabelAnalysis("ok", tidy_label_reading(result.data), profile, "")
def _text(description: str) -> dict[str, Any]:
    return {"description": description, "required": False, "selector": {"text": {}}}


# What the label says (and what the appellation implies).
LABEL_STRUCTURE: dict[str, Any] = {
    "producer": _text("Producer, winery or château"),
    "name": _text("Name of the wine or appellation, without producer and vintage"),
    "vintage": _text("Vintage year with four digits, empty for non-vintage"),
    "type": _text("One of: red, white, rose, sparkling, sweet"),
    "country": _text("Country of origin"),
    "region": _text("Wine region"),
    "grapes": _text("Grape varieties, comma separated; typical ones for the appellation if not printed"),
}

# --- Tidying the AI's answer -----------------------------------------------

_TYPE_WORDS = {
    "red": ["red", "rot", "rosso", "rouge", "tinto"],
    "white": ["white", "weiss", "weiß", "bianco", "blanc", "blanco"],
    "rose": ["rose", "rosé", "rosato", "rosado"],
    "sparkling": [
        "sparkling", "schaumwein", "sekt", "champagne", "champagner",
        "cremant", "crémant", "prosecco", "cava", "spumante", "franciacorta",
    ],
    "sweet": ["sweet", "süss", "süß", "süsswein", "dessert", "sauternes", "tokaji", "auslese"],
}


def _wine_type(value: str) -> str | None:
    word = value.strip().casefold()
    for wine_type, words in _TYPE_WORDS.items():
        if word in words:
            return wine_type
    return None


def _clean(value: Any, max_length: int = 200) -> str:
    return str(value).strip()[:max_length] if value is not None else ""


def tidy_label_reading(data: dict[str, Any]) -> dict[str, Any]:
    """Turn the AI's loose answer into valid Wine fields; drop what doesn't fit."""
    fields: dict[str, Any] = {}
    for key in ("producer", "name", "country", "region"):
        if text := _clean(data.get(key)):
            fields[key] = text
    if match := re.search(r"\b(1[89]\d\d|20\d\d|2100)\b", _clean(data.get("vintage"))):
        fields["vintage"] = int(match.group(1))
    if (wine_type := _wine_type(_clean(data.get("type")))) is not None:
        fields["type"] = wine_type
    grapes = data.get("grapes")
    names = grapes if isinstance(grapes, list) else re.split(r"[,;/]", _clean(grapes, 500))
    if cleaned := [g for g in (_clean(n) for n in names) if g][:20]:
        fields["grapes"] = cleaned
    return fields
