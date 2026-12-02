"""Seam: switching the AI off and on (#22) over HTTP, with Home Assistant faked at the boundary."""

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from tests.fake_ha import FakeHomeAssistant
from tests.test_pairing import PAIRING_TASK, add_wine, answer
from tests.test_rack_photo import AS_ADMIN, AS_KID, client_for


def switch(client: TestClient, enabled: bool, headers: Any = AS_ADMIN) -> Any:
    return client.put("/api/ai-settings", json={"provider": "ha", "enabled": enabled}, headers=headers)


def test_the_ai_is_on_by_default_and_everyone_can_ask_whether_it_is(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    assert client.get("/api/ai-status", headers=AS_KID).json() == {"enabled": True}
    assert client.get("/api/ai-settings", headers=AS_ADMIN).json()["enabled"] is True


def test_an_admin_switches_the_ai_off_and_every_user_sees_it(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    assert switch(client, False).json()["enabled"] is False

    assert client.get("/api/ai-status", headers=AS_KID).json() == {"enabled": False}


def test_only_admins_may_switch(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    assert switch(client, False, headers=AS_KID).status_code == 403
    assert client.get("/api/ai-status").json() == {"enabled": True}


def test_with_the_ai_off_no_ai_call_is_made_at_all(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(task_answers={PAIRING_TASK: answer()})
    client = client_for(tmp_path, ha)
    add_wine(client, "Any")
    switch(client, False)

    pairing = client.post("/api/pairing", json={"question": "Fisch", "lang": "de"}).json()
    test = client.post("/api/ai-settings/test", headers=AS_ADMIN).json()

    assert pairing["status"] == "unavailable" and "off" in pairing["detail"]
    assert test["status"] == "unavailable"
    assert ha.ai_calls() == []


def test_switching_it_on_again_works_and_keeps_the_other_settings(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(task_answers={PAIRING_TASK: answer()})
    client = client_for(tmp_path, ha)
    add_wine(client, "Any")
    switch(client, False)

    switch(client, True)

    assert client.post("/api/pairing", json={"question": "Fisch", "lang": "de"}).json()["status"] == "ok"
    assert client.get("/api/ai-settings", headers=AS_ADMIN).json()["provider"] == "ha"
