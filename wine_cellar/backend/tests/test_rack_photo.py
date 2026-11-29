"""Seam: proposing a Rack from a photo over HTTP, with HA and Anthropic faked at the boundary."""

from pathlib import Path
from typing import Any

import httpx
from fastapi.testclient import TestClient

from app.main import create_app
from tests.fake_ha import FakeHomeAssistant, in_ha
from tests.test_label_reading import upload_draft

RACK_TASK = "wine cellar rack counting"
ADMIN, KID = "user-admin-1", "user-kid-2"
AS_ADMIN = {"X-Remote-User-Id": ADMIN}
AS_KID = {"X-Remote-User-Id": KID}


async def only_admin_is_admin(user_id: str | None) -> bool:
    return user_id == ADMIN


def client_for(
    tmp_path: Path, ha: FakeHomeAssistant | None = None, **settings: Any
) -> TestClient:
    transport = httpx.MockTransport((ha or FakeHomeAssistant()).handle)
    app = create_app(
        in_ha(tmp_path, **settings), ha_transport=transport, admin_check=only_admin_is_admin
    )
    return TestClient(app)


def propose(client: TestClient, draft: str) -> dict[str, Any]:
    response = client.post("/api/racks/from-photo", json={"draft": draft}, headers=AS_ADMIN)
    assert response.status_code == 200
    result: dict[str, Any] = response.json()
    return result


def test_rack_photo_proposes_rows_and_bottles_per_row_that_can_be_saved(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(
        task_answers={RACK_TASK: {"rows": "13", "per_row": "8", "confidence": "high"}}
    )
    client = client_for(tmp_path, ha)
    draft = upload_draft(client)

    proposal = propose(client, draft)

    assert proposal["status"] == "ok"
    assert (proposal["rows"], proposal["per_row"], proposal["confidence"]) == (13, 8, "high")
    (call,) = ha.ai_calls(RACK_TASK)
    assert all(field["required"] for field in call["structure"].values())
    assert call["attachments"][0]["media_content_id"].endswith(draft)
    rack = {"rows": proposal["rows"], "per_row": proposal["per_row"]}
    assert client.post("/api/racks", json=rack, headers=AS_ADMIN).status_code == 201
    [saved] = client.get("/api/cellar").json()["racks"]
    assert (saved["name"], saved["rows"], saved["per_row"]) == ("A", 13, 8)


def test_anthropic_counts_the_rack_with_the_own_api_key(tmp_path: Path) -> None:
    from tests.fake_anthropic import VALID_KEY, FakeAnthropic

    anthropic = FakeAnthropic(answer={"rows": "6", "per_row": "4", "confidence": "mittel"})
    ha = FakeHomeAssistant()
    app = create_app(
        in_ha(tmp_path),
        ha_transport=httpx.MockTransport(ha.handle),
        anthropic_transport=anthropic.transport(),
        admin_check=only_admin_is_admin,
    )
    client = TestClient(app)
    settings = {"provider": "anthropic", "anthropic_api_key": VALID_KEY}
    assert client.put("/api/ai-settings", json=settings, headers=AS_ADMIN).status_code == 200

    proposal = propose(client, upload_draft(client))

    assert (proposal["status"], proposal["rows"], proposal["per_row"]) == ("ok", 6, 4)
    assert proposal["confidence"] == "medium"
    assert len(anthropic.images()) == 1
    assert ha.ai_calls() == []


def test_counting_a_rack_is_one_ai_call_against_the_daily_limit(tmp_path: Path) -> None:
    answer = {"rows": "13", "per_row": "8", "confidence": "high"}
    ha = FakeHomeAssistant(task_answers={RACK_TASK: answer})
    client = client_for(tmp_path, ha, ai_daily_limit=1)

    first = propose(client, upload_draft(client))
    second = propose(client, upload_draft(client))

    assert (first["status"], second["status"]) == ("ok", "limit")
    assert (second["rows"], second["per_row"], second["confidence"]) == (None, None, None)
    assert len(ha.ai_calls()) == 1


def test_without_an_ai_provider_the_proposal_is_unavailable(tmp_path: Path) -> None:
    client = client_for(tmp_path, supervisor_token=None)

    assert propose(client, upload_draft(client))["status"] == "unavailable"


def test_unreachable_ai_is_reported_as_failed(tmp_path: Path) -> None:
    client = client_for(tmp_path, FakeHomeAssistant(reachable=False))

    assert propose(client, upload_draft(client))["status"] == "failed"


def test_counts_the_rack_form_would_refuse_are_a_failed_proposal(tmp_path: Path) -> None:
    for answer in (
        {"rows": "", "per_row": "8", "confidence": "high"},
        {"rows": "0", "per_row": "8", "confidence": "high"},
        {"rows": "13", "per_row": "120", "confidence": "high"},
    ):
        client = client_for(tmp_path, FakeHomeAssistant(task_answers={RACK_TASK: answer}))

        proposal = propose(client, upload_draft(client))

        assert (proposal["status"], proposal["rows"]) == ("failed", None), answer


def test_untidy_counts_and_unknown_confidence_are_tidied(tmp_path: Path) -> None:
    answer = {"rows": "about 13 rows", "per_row": " 8 ", "confidence": "not sure"}
    client = client_for(tmp_path, FakeHomeAssistant(task_answers={RACK_TASK: answer}))

    proposal = propose(client, upload_draft(client))

    assert (proposal["rows"], proposal["per_row"], proposal["confidence"]) == (13, 8, "low")


def test_only_admins_may_count_a_rack_and_only_from_a_known_draft(tmp_path: Path) -> None:
    ha = FakeHomeAssistant()
    client = client_for(tmp_path, ha)
    draft = upload_draft(client)

    as_kid = client.post("/api/racks/from-photo", json={"draft": draft}, headers=AS_KID)
    unknown = client.post(
        "/api/racks/from-photo", json={"draft": "../../etc/passwd"}, headers=AS_ADMIN
    )

    assert (as_kid.status_code, unknown.status_code) == (403, 422)
    assert ha.ai_calls() == []
