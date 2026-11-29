"""Seam: who may see and change the AI settings, and the connection test (HTTP API)."""

from collections.abc import Awaitable, Callable
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.main import Settings, create_app
from tests.fake_anthropic import VALID_KEY, FakeAnthropic
from tests.fake_ha import FakeHomeAssistant, in_ha

ADMIN, KID = "user-admin-1", "user-kid-2"


async def only_admin_is_admin(user_id: str | None) -> bool:
    return user_id == ADMIN


def client_for(
    settings: Settings,
    anthropic: FakeAnthropic | None = None,
    admin_check: Callable[[str | None], Awaitable[bool]] = only_admin_is_admin,
) -> TestClient:
    app = create_app(
        settings,
        ha_transport=httpx.MockTransport(FakeHomeAssistant().handle),
        anthropic_transport=(anthropic or FakeAnthropic()).transport(),
        admin_check=admin_check,
    )
    return TestClient(app)


def as_user(user_id: str) -> dict[str, str]:
    return {"X-Remote-User-Id": user_id}


def test_only_admins_may_see_or_change_ai_settings(tmp_path: Path) -> None:
    client = client_for(in_ha(tmp_path))
    change = {"provider": "anthropic", "anthropic_api_key": VALID_KEY}

    assert client.get("/api/ai-settings", headers=as_user(KID)).status_code == 403
    assert client.put("/api/ai-settings", json=change, headers=as_user(KID)).status_code == 403
    assert client.post("/api/ai-settings/test", headers=as_user(KID)).status_code == 403
    assert client.put("/api/ai-settings", json=change, headers=as_user(ADMIN)).status_code == 200
    assert client.get("/api/ai-settings", headers=as_user(ADMIN)).json()["provider"] == "anthropic"


def test_the_app_tells_the_frontend_whether_the_user_is_an_admin(tmp_path: Path) -> None:
    client = client_for(in_ha(tmp_path))

    assert client.get("/api/me", headers=as_user(ADMIN)).json() == {"is_admin": True}
    assert client.get("/api/me", headers=as_user(KID)).json() == {"is_admin": False}
    assert client.get("/api/me").json() == {"is_admin": False}  # unknown user


def test_connection_test_makes_one_small_ai_call_with_the_saved_settings(tmp_path: Path) -> None:
    anthropic = FakeAnthropic(answer={"answer": "OK"})
    client = client_for(in_ha(tmp_path), anthropic)
    client.put(
        "/api/ai-settings",
        json={"provider": "anthropic", "anthropic_api_key": VALID_KEY},
        headers=as_user(ADMIN),
    )

    result = client.post("/api/ai-settings/test", headers=as_user(ADMIN)).json()

    assert result["status"] == "ok"
    assert len(anthropic.requests) == 1
    assert client.get("/api/ai-settings", headers=as_user(ADMIN)).json()["calls_today"] == 1


def test_connection_test_reports_a_wrong_key(tmp_path: Path) -> None:
    client = client_for(in_ha(tmp_path))
    client.put(
        "/api/ai-settings",
        json={"provider": "anthropic", "anthropic_api_key": "sk-ant-wrong-0000000000"},
        headers=as_user(ADMIN),
    )

    result = client.post("/api/ai-settings/test", headers=as_user(ADMIN)).json()

    assert result["status"] == "failed"
    assert "API key" in result["detail"]


def test_when_running_in_ha_only_the_supervisor_may_connect(tmp_path: Path) -> None:
    client = client_for(in_ha(tmp_path, trusted_proxy="172.30.32.2"))

    response = client.get("/api/health")  # the test client is not 172.30.32.2

    assert response.status_code == 403


def test_only_the_offered_models_can_be_chosen(tmp_path: Path) -> None:
    client = client_for(in_ha(tmp_path))
    change = {"provider": "anthropic", "anthropic_api_key": VALID_KEY}

    ok = client.put("/api/ai-settings", json=change | {"anthropic_model": "claude-sonnet-5-5"}, headers=as_user(ADMIN))
    typo = client.put("/api/ai-settings", json=change | {"anthropic_model": "claude-sonet"}, headers=as_user(ADMIN))

    assert ok.status_code == 200
    assert typo.status_code == 422


def test_odd_answers_from_home_assistant_mean_not_admin() -> None:
    from tests.test_admin_check import check_with_users

    assert check_with_users("not a list of users") == [False]
