"""Seam: quick capture over HTTP (photos + quantity now, AI reading in the background,
checking later), with Home Assistant faked at the HTTP boundary."""

import os
import time
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from tests.fake_ha import FakeHomeAssistant, ha_client, in_ha
from tests.test_label_reading import AI_READING, LABEL_TASK, upload_draft
from tests.test_labels_api import JPEG, OTHER_JPEG
from tests.test_profiles import AI_PROFILE

READ_AS_BRUENDLMAYER = {LABEL_TASK: AI_READING | AI_PROFILE}


def capture(client: TestClient, count: int = 3, back: bool = False) -> dict[str, Any]:
    body = {
        "front": upload_draft(client, JPEG),
        "back": upload_draft(client, OTHER_JPEG) if back else None,
        "count": count,
        "size_ml": 750,
    }
    response = client.post("/api/captures?lang=de", json=body)
    assert response.status_code == 201
    result: dict[str, Any] = response.json()
    return result


def pending(client: TestClient) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = client.get("/api/captures").json()
    return result


def wine_fields(reading: dict[str, Any]) -> dict[str, Any]:
    return {"type": "sparkling"} | {
        k: reading[k] for k in ("producer", "name", "vintage", "country", "region", "grapes")
    }


def test_photos_and_quantity_are_read_in_the_background(tmp_path: Path) -> None:
    client = ha_client(in_ha(tmp_path), FakeHomeAssistant(task_answers=READ_AS_BRUENDLMAYER))

    created = capture(client, count=3, back=True)

    assert created["status"] == "pending"
    (entry,) = pending(client)
    assert entry["status"] == "ready"
    assert (entry["count"], entry["size_ml"]) == (3, 750)
    assert entry["fields"]["producer"] == "Weingut Bründlmayer"
    assert entry["profile"]["profile"]["summary"]["de"] == "Kräftiger Sangiovese mit frischer Säure."
    assert entry["label_url"] and entry["back_label_url"]
    assert entry["duplicate"] is None


def test_saving_a_checked_capture_creates_the_wine_with_photos_and_profile(tmp_path: Path) -> None:
    client = ha_client(in_ha(tmp_path), FakeHomeAssistant(task_answers=READ_AS_BRUENDLMAYER))
    entry = capture(client, count=2, back=True)
    reading = pending(client)[0]["fields"]

    response = client.post(f"/api/captures/{entry['id']}/save", json=wine_fields(reading))

    assert response.status_code == 201
    wine = response.json()
    assert wine["bottle_count"] == 2
    assert wine["profile_status"] == "ok"
    assert client.get(f"/{wine['label_url']}").content == JPEG
    assert client.get(f"/{wine['back_label_url']}").content == OTHER_JPEG
    assert pending(client) == []


def test_a_duplicate_adds_its_bottles_to_the_existing_wine(tmp_path: Path) -> None:
    client = ha_client(in_ha(tmp_path), FakeHomeAssistant(task_answers=READ_AS_BRUENDLMAYER))
    first = capture(client, count=2)
    existing = client.post(
        f"/api/captures/{first['id']}/save", json=wine_fields(pending(client)[0]["fields"])
    ).json()

    second = capture(client, count=3)
    entry = pending(client)[0]
    assert entry["duplicate"]["id"] == existing["id"]

    response = client.post(f"/api/captures/{second['id']}/add-to/{existing['id']}")

    assert response.status_code == 200
    assert response.json()["bottle_count"] == 5
    assert pending(client) == []
    assert len(client.get("/api/wines").json()) == 1


def test_failed_reading_can_be_retried(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(reachable=False)
    client = ha_client(in_ha(tmp_path), ha)
    entry = capture(client)
    assert pending(client)[0]["status"] == "failed"

    ha.reachable = True
    ha.task_answers = READ_AS_BRUENDLMAYER
    client.post(f"/api/captures/{entry['id']}/retry")

    assert pending(client)[0]["status"] == "ready"


def test_a_capture_can_be_discarded(tmp_path: Path) -> None:
    client = ha_client(in_ha(tmp_path), FakeHomeAssistant(task_answers=READ_AS_BRUENDLMAYER))
    entry = capture(client, back=True)

    assert client.delete(f"/api/captures/{entry['id']}").status_code == 204

    assert pending(client) == []
    assert list((tmp_path / "media").rglob("*.jpg")) == []


def test_capture_photos_outlive_the_cleanup_of_old_drafts(tmp_path: Path) -> None:
    client = ha_client(in_ha(tmp_path), FakeHomeAssistant(task_answers=READ_AS_BRUENDLMAYER))
    entry = capture(client)
    two_days_ago = time.time() - 2 * 24 * 3600
    for photo in (tmp_path / "media").rglob("*.jpg"):
        os.utime(photo, (two_days_ago, two_days_ago))

    upload_draft(client)  # a new draft triggers the cleanup of old drafts
    wine = client.post(
        f"/api/captures/{entry['id']}/save", json=wine_fields(pending(client)[0]["fields"])
    ).json()

    assert client.get(f"/{wine['label_url']}").content == JPEG


def test_unread_captures_are_read_after_a_restart(tmp_path: Path) -> None:
    settings = in_ha(tmp_path)
    offline = ha_client(settings, FakeHomeAssistant(task_answers=READ_AS_BRUENDLMAYER))
    # Simulate a crash mid-way: the capture is stored but never read.
    capture_without_reading = {
        "front": upload_draft(offline),
        "back": None,
        "count": 1,
        "size_ml": 750,
    }
    offline.post("/api/captures?lang=de&read=false", json=capture_without_reading)
    assert pending(offline)[0]["status"] == "pending"

    ha = FakeHomeAssistant(task_answers=READ_AS_BRUENDLMAYER)
    with ha_client(settings, ha) as restarted:  # `with` runs the app's startup
        deadline = time.monotonic() + 5  # reading runs in the background after startup
        while pending(restarted)[0]["status"] != "ready" and time.monotonic() < deadline:
            time.sleep(0.05)
        assert pending(restarted)[0]["status"] == "ready"


def test_normal_capture_reading_also_reports_a_duplicate(tmp_path: Path) -> None:
    from tests.test_label_reading import read

    client = ha_client(in_ha(tmp_path), FakeHomeAssistant(task_answers=READ_AS_BRUENDLMAYER))
    entry = capture(client)
    existing = client.post(
        f"/api/captures/{entry['id']}/save", json=wine_fields(pending(client)[0]["fields"])
    ).json()

    result = read(client, upload_draft(client))

    assert result["duplicate"]["id"] == existing["id"]


def test_more_bottles_can_be_added_to_a_wine(tmp_path: Path) -> None:
    from tests.test_wines_api import CHIANTI

    client = ha_client(in_ha(tmp_path), FakeHomeAssistant())
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]

    response = client.post(
        f"/api/wines/{wine_id}/bottles",
        json={"count": 2, "size_ml": 1500},
        headers={"X-Remote-User-Display-Name": "Lauro"},
    )

    assert response.status_code == 200
    sizes = sorted(b["size_ml"] for b in response.json()["bottles"])
    assert sizes == [750, 750, 750, 1500, 1500]


def test_quantity_can_be_corrected_when_adding_to_a_duplicate(tmp_path: Path) -> None:
    client = ha_client(in_ha(tmp_path), FakeHomeAssistant(task_answers=READ_AS_BRUENDLMAYER))
    first = capture(client, count=1)
    existing = client.post(
        f"/api/captures/{first['id']}/save", json=wine_fields(pending(client)[0]["fields"])
    ).json()
    second = capture(client, count=3)

    wine = client.post(
        f"/api/captures/{second['id']}/add-to/{existing['id']}", json={"count": 4, "size_ml": 1500}
    ).json()

    assert sorted(b["size_ml"] for b in wine["bottles"]) == [750, 1500, 1500, 1500, 1500]


def test_duplicates_are_also_found_for_corrected_or_typed_wines(tmp_path: Path) -> None:
    from tests.test_wines_api import CHIANTI

    client = ha_client(in_ha(tmp_path), FakeHomeAssistant())
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]

    same = client.get(
        "/api/wines/duplicate",
        params={"producer": " castello di ama ", "name": "CHIANTI CLASSICO", "vintage": 2019},
    ).json()
    other_vintage = client.get(
        "/api/wines/duplicate",
        params={"producer": "Castello di Ama", "name": "Chianti Classico", "vintage": 2020},
    ).json()

    assert same["id"] == wine_id
    assert other_vintage is None


def test_all_captures_stopped_by_the_limit_can_be_read_again_at_once(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(task_answers=READ_AS_BRUENDLMAYER)
    limited = ha_client(in_ha(tmp_path, ai_daily_limit=0), ha)
    capture(limited)
    capture(limited)
    assert [c["status"] for c in pending(limited)] == ["limit", "limit"]

    next_day = ha_client(in_ha(tmp_path), ha)
    response = next_day.post("/api/captures/retry-all")

    assert response.status_code == 202
    assert [c["status"] for c in pending(next_day)] == ["ready", "ready"]


def test_a_duplicate_without_photos_takes_over_both_capture_photos(tmp_path: Path) -> None:
    from tests.test_wines_api import CHIANTI

    reading = READ_AS_BRUENDLMAYER[LABEL_TASK]
    client = ha_client(in_ha(tmp_path), FakeHomeAssistant(task_answers=READ_AS_BRUENDLMAYER))
    typed = CHIANTI | {k: reading[k] for k in ("producer", "name")} | {"vintage": 2019}
    wine_id = client.post("/api/wines", json=typed).json()["id"]
    entry = capture(client, back=True)

    wine = client.post(f"/api/captures/{entry['id']}/add-to/{wine_id}").json()

    assert client.get(f"/{wine['label_url']}").content == JPEG
    assert client.get(f"/{wine['back_label_url']}").content == OTHER_JPEG
