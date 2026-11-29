"""Seam: AI label reading over HTTP, with Home Assistant faked at the HTTP boundary."""

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from tests.fake_ha import FakeHomeAssistant, ha_client, in_ha
from tests.test_labels_api import JPEG, OTHER_JPEG
from tests.test_wines_api import CHIANTI

# What a model typically returns: right content, untidy shapes.
LABEL_TASK = "wine cellar label reading"


def label_reader(**kwargs: Any) -> FakeHomeAssistant:
    """Reads labels as AI_READING; profiles get an empty answer so they fill nothing."""
    return FakeHomeAssistant(
        task_answers={LABEL_TASK: AI_READING, "wine cellar profile": {}}, **kwargs
    )


AI_READING = {
    "producer": "Weingut Bründlmayer",
    "name": "Brut Rosé",
    "vintage": "2019",
    "type": "Schaumwein",
    "country": "Österreich",
    "region": "Kamptal",
    "grapes": "Zweigelt, Pinot Noir",
}


def upload_draft(client: TestClient, data: bytes = JPEG) -> str:
    """Capture step 1: store a photo, no AI yet."""
    response = client.post(
        "/api/labels/drafts", content=data, headers={"Content-Type": "image/jpeg"}
    )
    assert response.status_code == 201
    draft: str = response.json()["draft"]
    return draft


def read(client: TestClient, *drafts: str) -> dict[str, Any]:
    """Capture step 2: one AI call for all photos of the bottle."""
    response = client.post("/api/labels/read?lang=de", json={"drafts": list(drafts)})
    assert response.status_code == 200
    result: dict[str, Any] = response.json()
    return result


def read_draft(client: TestClient, data: bytes = JPEG) -> dict[str, Any]:
    """Upload one photo and read it; the result includes the draft name."""
    draft = upload_draft(client, data)
    return read(client, draft) | {"draft": draft}


def test_capture_photo_is_read_into_tidy_wine_fields(tmp_path: Path) -> None:
    ha = label_reader()

    result = read_draft(ha_client(in_ha(tmp_path), ha))

    assert result["status"] == "ok"
    assert result["fields"] == {
        "producer": "Weingut Bründlmayer",
        "name": "Brut Rosé",
        "vintage": 2019,
        "type": "sparkling",
        "country": "Österreich",
        "region": "Kamptal",
        "grapes": ["Zweigelt", "Pinot Noir"],
    }
    (call,) = ha.ai_calls()
    assert call["entity_id"] == "ai_task.claude_ai_task"
    (attachment,) = call["attachments"]
    media_path = attachment["media_content_id"].removeprefix("media-source://media_source/local/")
    assert (tmp_path / "media" / media_path).read_bytes() == JPEG


def test_saving_the_capture_makes_the_draft_photo_the_wine_label(tmp_path: Path) -> None:
    client = ha_client(in_ha(tmp_path), label_reader())
    draft = read_draft(client)["draft"]

    wine = client.post("/api/wines", json=CHIANTI | {"draft_label": draft}).json()

    assert client.get(f"/{wine['label_url']}").content == JPEG
    assert list((tmp_path / "media").rglob("draft-*")) == []


def test_unknown_draft_is_ignored_and_the_wine_still_saved(tmp_path: Path) -> None:
    client = ha_client(in_ha(tmp_path))

    response = client.post("/api/wines", json=CHIANTI | {"draft_label": "../../etc/passwd"})

    assert response.status_code == 201
    assert response.json()["label_url"] is None


def test_daily_limit_stops_ai_calls_but_not_capture(tmp_path: Path) -> None:
    ha = label_reader()
    client = ha_client(in_ha(tmp_path, ai_daily_limit=1), ha)  # no wine saved: no profile call

    first, second = read_draft(client), read_draft(client)

    assert (first["status"], second["status"]) == ("ok", "limit")
    assert second["fields"] == {}
    assert second["draft"]
    assert len(ha.ai_calls()) == 1


def test_unreachable_home_assistant_is_reported_as_failed(tmp_path: Path) -> None:
    result = read_draft(ha_client(in_ha(tmp_path), FakeHomeAssistant(reachable=False)))

    assert result["status"] == "failed"
    assert result["draft"]


def test_outside_home_assistant_reading_is_unavailable(tmp_path: Path) -> None:
    result = read_draft(ha_client(in_ha(tmp_path, supervisor_token=None)))

    assert result["status"] == "unavailable"


def test_nonsense_from_the_ai_is_dropped(tmp_path: Path) -> None:
    nonsense = {"producer": "   ", "vintage": "NV", "type": "orange", "grapes": " , ;"}

    result = read_draft(ha_client(in_ha(tmp_path), FakeHomeAssistant(ai_answer=nonsense)))

    assert result["status"] == "ok"
    assert result["fields"] == {}


def test_reading_a_saved_label_fills_only_empty_fields(tmp_path: Path) -> None:
    client = ha_client(in_ha(tmp_path), label_reader())
    typed_by_hand = {"producer": "Bründlmayer", "type": "rose", "bottles": {"count": 1}}
    wine_id = client.post("/api/wines", json=typed_by_hand).json()["id"]
    client.put(f"/api/wines/{wine_id}/label", content=JPEG, headers={"Content-Type": "image/jpeg"})

    result = client.post(f"/api/wines/{wine_id}/label/read?lang=de").json()

    assert result["status"] == "ok"
    assert sorted(result["filled"]) == ["country", "grapes", "name", "region", "vintage"]
    wine = client.get(f"/api/wines/{wine_id}").json()
    assert (wine["producer"], wine["type"]) == ("Bründlmayer", "rose")
    assert (wine["name"], wine["vintage"], wine["region"]) == ("Brut Rosé", 2019, "Kamptal")
    assert result["wine"] == wine


def test_reading_needs_a_label_photo(tmp_path: Path) -> None:
    client = ha_client(in_ha(tmp_path), label_reader())
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]

    assert client.post(f"/api/wines/{wine_id}/label/read").status_code == 409
    assert client.post("/api/wines/999/label/read").status_code == 404


def attachment_files(call: dict[str, Any]) -> list[str]:
    return [a["media_content_id"].rsplit("/", 1)[1] for a in call["attachments"]]


def test_front_and_back_are_read_in_one_ai_call(tmp_path: Path) -> None:
    ha = label_reader()
    client = ha_client(in_ha(tmp_path), ha)
    front, back = upload_draft(client, JPEG), upload_draft(client, OTHER_JPEG)
    assert ha.ai_calls() == []  # taking photos costs nothing

    result = read(client, front, back)

    assert result["status"] == "ok"
    (call,) = ha.ai_calls(LABEL_TASK)
    assert attachment_files(call) == [front, back]
    wine = client.post(
        "/api/wines", json=CHIANTI | {"draft_label": front, "draft_back_label": back}
    ).json()
    assert client.get(f"/{wine['label_url']}").content == JPEG
    assert client.get(f"/{wine['back_label_url']}").content == OTHER_JPEG


def test_reading_a_saved_wine_sends_front_and_back(tmp_path: Path) -> None:
    ha = label_reader()
    client = ha_client(in_ha(tmp_path), ha)
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]
    for side, data in (("front", JPEG), ("back", OTHER_JPEG)):
        client.put(
            f"/api/wines/{wine_id}/label?side={side}",
            content=data,
            headers={"Content-Type": "image/jpeg"},
        )

    client.post(f"/api/wines/{wine_id}/label/read")

    (call,) = ha.ai_calls(LABEL_TASK)
    assert len(attachment_files(call)) == 2


def test_reading_unknown_drafts_is_rejected(tmp_path: Path) -> None:
    client = ha_client(in_ha(tmp_path), label_reader())

    response = client.post("/api/labels/read", json={"drafts": ["../../etc/passwd"]})

    assert response.status_code == 422

def test_one_ai_call_reads_the_labels_and_writes_the_profile(tmp_path: Path) -> None:
    from tests.test_profiles import AI_PROFILE

    ha = FakeHomeAssistant(task_answers={LABEL_TASK: AI_READING | AI_PROFILE})
    client = ha_client(in_ha(tmp_path), ha)
    front, back = upload_draft(client, JPEG), upload_draft(client, OTHER_JPEG)

    result = read(client, front, back)

    assert result["fields"]["producer"] == "Weingut Bründlmayer"
    assert result["profile"]["profile"]["summary"]["en"] == "Firm Sangiovese with fresh acidity."
    assert (result["profile"]["drink_from"], result["profile"]["drink_until"]) == (2023, 2032)
    (call,) = ha.ai_calls()
    assert all(field["required"] for field in call["structure"].values())


def test_saving_with_the_read_profile_needs_no_second_ai_call(tmp_path: Path) -> None:
    from tests.test_profiles import AI_PROFILE

    ha = FakeHomeAssistant(task_answers={LABEL_TASK: AI_READING | AI_PROFILE})
    client = ha_client(in_ha(tmp_path), ha)
    reading = read(client, upload_draft(client))

    wine = client.post("/api/wines", json=CHIANTI | {"profile": reading["profile"]}).json()

    assert wine["profile_status"] == "ok"
    assert wine["profile"]["acidity"] == 4
    assert wine["drink_until"] == 2032
    assert len(ha.ai_calls()) == 1
