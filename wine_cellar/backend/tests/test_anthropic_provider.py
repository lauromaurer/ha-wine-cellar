"""Seam: the app talking to Anthropic directly (own API key), faked at the HTTP boundary."""

import base64
import logging
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.fake_anthropic import VALID_KEY, FakeAnthropic
from tests.fake_ha import FakeHomeAssistant, in_ha
from tests.test_label_reading import AI_READING, read, upload_draft
from tests.test_labels_api import JPEG

ANTHROPIC = {"provider": "anthropic", "anthropic_api_key": VALID_KEY}


def client_with(
    tmp_path: Path, anthropic: FakeAnthropic, ha: FakeHomeAssistant | None = None, **settings: Any
) -> TestClient:
    import httpx

    ha_transport = httpx.MockTransport((ha or FakeHomeAssistant()).handle)
    async def everyone_is_admin(user_id: str | None) -> bool:
        return True

    app = create_app(
        in_ha(tmp_path, **settings),
        ha_transport=ha_transport,
        anthropic_transport=anthropic.transport(),
        admin_check=everyone_is_admin,
    )
    return TestClient(app)


def use_anthropic(client: TestClient, **extra: str) -> dict[str, Any]:
    response = client.put("/api/ai-settings", json=ANTHROPIC | extra)
    assert response.status_code == 200
    result: dict[str, Any] = response.json()
    return result


def test_labels_are_read_by_anthropic_with_the_own_api_key(tmp_path: Path) -> None:
    anthropic, ha = FakeAnthropic(answer=AI_READING), FakeHomeAssistant()
    client = client_with(tmp_path, anthropic, ha)
    use_anthropic(client)

    result = read(client, upload_draft(client, JPEG))

    assert result["status"] == "ok"
    assert result["fields"]["producer"] == "Weingut Bründlmayer"
    (request,) = anthropic.requests
    assert request["model"] == "claude-haiku-5-5"
    (image,) = anthropic.images()
    assert base64.b64decode(image["source"]["data"]) == JPEG
    assert image["source"]["media_type"] == "image/jpeg"
    assert ha.ai_calls() == []


def test_profile_with_all_its_fields_works_via_anthropic(tmp_path: Path) -> None:
    from tests.test_profiles import AI_PROFILE, save_and_request_profile
    from tests.test_wines_api import CHIANTI

    anthropic = FakeAnthropic(answer=AI_PROFILE)
    client = client_with(tmp_path, anthropic)
    use_anthropic(client)

    wine_id = save_and_request_profile(client, CHIANTI)

    wine = client.get(f"/api/wines/{wine_id}").json()
    assert wine["profile_status"] == "ok"
    assert wine["profile"]["summary"]["de"] == "Kräftiger Sangiovese mit frischer Säure."


def test_rejected_api_key_is_reported_and_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    client = client_with(tmp_path, FakeAnthropic(answer=AI_READING))
    use_anthropic(client, anthropic_api_key="sk-ant-wrong-key-0000")

    with caplog.at_level(logging.WARNING, logger="app.ai"):
        result = read(client, upload_draft(client))

    assert result["status"] == "failed"
    assert "API key" in result["detail"]
    assert "API key" in caplog.text


def test_anthropic_without_a_key_is_unavailable(tmp_path: Path) -> None:
    anthropic = FakeAnthropic(answer=AI_READING)
    client = client_with(tmp_path, anthropic)
    client.put("/api/ai-settings", json={"provider": "anthropic"})

    result = read(client, upload_draft(client))

    assert result["status"] == "unavailable"
    assert anthropic.requests == []


def test_daily_limit_also_applies_to_anthropic(tmp_path: Path) -> None:
    anthropic = FakeAnthropic(answer=AI_READING)
    client = client_with(tmp_path, anthropic, ai_daily_limit=1)
    use_anthropic(client)

    statuses = [read(client, upload_draft(client))["status"] for _ in range(2)]

    assert statuses == ["ok", "limit"]
    assert len(anthropic.requests) == 1


def test_settings_never_send_the_api_key_back(tmp_path: Path) -> None:
    client = client_with(tmp_path, FakeAnthropic())

    saved = use_anthropic(client)
    switched = client.put("/api/ai-settings", json={"provider": "ha"}).json()
    back = use_anthropic(client, anthropic_api_key="")

    assert VALID_KEY not in str(saved) + str(switched) + str(back)
    assert saved["anthropic_key_hint"] == "sk-ant-…1234"
    assert back["anthropic_key_hint"] == "sk-ant-…1234"  # empty key field keeps the stored key
    assert (saved["provider"], switched["provider"]) == ("anthropic", "ha")
    assert saved["anthropic_model"] == "claude-haiku-5-5"
