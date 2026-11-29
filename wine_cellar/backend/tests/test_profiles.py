"""Seam: wine profiles written by the AI after saving, over HTTP with a fake HA."""

import logging
from pathlib import Path
from typing import Any

import pytest

from tests.fake_ha import FakeHomeAssistant, ha_client, in_ha
from tests.test_wines_api import CHIANTI

# A realistic profile answer: numbers sometimes as text, lists as comma text.
AI_PROFILE = {
    "body": 4,
    "acidity": "4",
    "tannin": 3,
    "sweetness": 1,
    "aromas_de": "Kirsche, Veilchen, Leder",
    "aromas_en": "cherry, violet, leather",
    "food_de": "Bistecca, Pasta mit Ragù",
    "food_en": "steak, pasta with ragù",
    "summary_de": "Kräftiger Sangiovese mit frischer Säure.",
    "summary_en": "Firm Sangiovese with fresh acidity.",
    "drink_from": 2023,
    "drink_until": "2032",
    "grapes": "Sangiovese, Merlot",
    "region": "Toskana",
    "country": "Italien",
    "price_low_chf": "30",
    "price_high_chf": 45,
}


def test_saving_a_wine_creates_its_profile_in_the_background(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(ai_answer=AI_PROFILE)
    client = ha_client(in_ha(tmp_path), ha)

    created = client.post("/api/wines?lang=de", json=CHIANTI).json()

    assert created["profile_status"] == "pending"
    wine = client.get(f"/api/wines/{created['id']}").json()
    assert wine["profile_status"] == "ok"
    assert wine["profile"] == {
        "body": 4,
        "acidity": 4,
        "tannin": 3,
        "sweetness": 1,
        "aromas": {"de": ["Kirsche", "Veilchen", "Leder"], "en": ["cherry", "violet", "leather"]},
        "food": {"de": ["Bistecca", "Pasta mit Ragù"], "en": ["steak", "pasta with ragù"]},
        "summary": {
            "de": "Kräftiger Sangiovese mit frischer Säure.",
            "en": "Firm Sangiovese with fresh acidity.",
        },
        "price_chf": {"low": 30, "high": 45},
    }
    assert (wine["drink_from"], wine["drink_until"]) == (2023, 2032)
    (call,) = ha.ai_calls()
    assert "Castello di Ama" in call["instructions"]
    assert "attachments" not in call


def test_profile_fills_only_empty_wine_fields(tmp_path: Path) -> None:
    client = ha_client(in_ha(tmp_path), FakeHomeAssistant(ai_answer=AI_PROFILE))
    typed = {"producer": "Castello di Ama", "type": "red", "region": "Chianti Classico",
             "bottles": {"count": 1}}

    wine_id = client.post("/api/wines", json=typed).json()["id"]

    wine = client.get(f"/api/wines/{wine_id}").json()
    assert wine["region"] == "Chianti Classico"  # typed by hand, kept
    assert (wine["country"], wine["grapes"]) == ("Italien", ["Sangiovese", "Merlot"])


def test_without_ai_the_wine_is_saved_and_the_status_says_why(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(ai_answer=AI_PROFILE)
    limited = ha_client(in_ha(tmp_path, ai_daily_limit=1), ha)
    limited.post("/api/wines", json=CHIANTI)  # uses today's only AI call

    second = limited.post("/api/wines", json=CHIANTI).json()
    outside_ha = ha_client(in_ha(tmp_path / "other", supervisor_token=None))
    third = outside_ha.post("/api/wines", json=CHIANTI).json()

    assert limited.get(f"/api/wines/{second['id']}").json()["profile_status"] == "limit"
    assert outside_ha.get(f"/api/wines/{third['id']}").json()["profile_status"] == "unavailable"


def test_implausible_profile_values_are_dropped(tmp_path: Path) -> None:
    odd = AI_PROFILE | {"body": 7, "tannin": "viel", "drink_from": 2035, "drink_until": 2025}
    client = ha_client(in_ha(tmp_path), FakeHomeAssistant(ai_answer=odd))

    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]

    wine = client.get(f"/api/wines/{wine_id}").json()
    assert (wine["profile"]["body"], wine["profile"]["tannin"]) == (None, None)
    assert wine["profile"]["acidity"] == 4
    assert (wine["drink_from"], wine["drink_until"]) == (None, None)


def test_profile_can_be_requested_again_later(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(task_answers={"wine cellar profile": {}})  # empty answer: failed
    client = ha_client(in_ha(tmp_path), ha)
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]
    assert client.get(f"/api/wines/{wine_id}").json()["profile_status"] == "failed"

    ha.task_answers["wine cellar profile"] = AI_PROFILE
    response = client.post(f"/api/wines/{wine_id}/profile?lang=en")

    assert response.status_code == 202
    wine = client.get(f"/api/wines/{wine_id}").json()
    assert wine["profile_status"] == "ok"
    assert wine["profile"]["summary"]["en"] == "Firm Sangiovese with fresh acidity."


def test_failed_ai_calls_are_logged_with_the_reason(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    client = ha_client(in_ha(tmp_path), FakeHomeAssistant(reachable=False))

    with caplog.at_level(logging.WARNING, logger="app.ai"):
        client.post("/api/wines", json=CHIANTI)

    assert "wine cellar profile" in caplog.text
    assert "cannot reach Home Assistant" in caplog.text
