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


def read_draft(client: TestClient, data: bytes = JPEG) -> dict[str, Any]:
    response = client.post(
        "/api/labels/read?lang=de", content=data, headers={"Content-Type": "image/jpeg"}
    )
    assert response.status_code == 200
    result: dict[str, Any] = response.json()
    return result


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


def test_back_label_is_read_together_with_the_front(tmp_path: Path) -> None:
    ha = label_reader()
    client = ha_client(in_ha(tmp_path), ha)
    front = read_draft(client)["draft"]

    back = client.post(
        f"/api/labels/read?lang=de&with={front}",
        content=OTHER_JPEG,
        headers={"Content-Type": "image/jpeg"},
    ).json()

    assert back["status"] == "ok"
    assert attachment_files(ha.ai_calls(LABEL_TASK)[-1]) == [front, back["draft"]]
    wine = client.post(
        "/api/wines", json=CHIANTI | {"draft_label": front, "draft_back_label": back["draft"]}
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
