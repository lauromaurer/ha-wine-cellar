"""Seam: POST /api/system-check, with Home Assistant faked at the HTTP boundary."""

import json
from pathlib import Path
from typing import Any

import httpx
from fastapi.testclient import TestClient

from app.main import Settings, create_app


class FakeHomeAssistant:
    """Answers like HA's REST API behind the Supervisor proxy (/core/api)."""

    def __init__(
        self,
        entities: tuple[str, ...] = ("ai_task.claude_ai_task",),
        reachable: bool = True,
        ai_answer: Any = None,
    ) -> None:
        self.entities = entities
        self.reachable = reachable
        self.ai_answer = ai_answer  # None: answer every requested field
        self.requests: list[httpx.Request] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if not self.reachable:
            raise httpx.ConnectError("connection refused", request=request)
        path = request.url.path.removeprefix("/core/api")
        if path == "/config":
            return httpx.Response(200, json={"version": "2026.11.2"})
        if path == "/states":
            states = [{"entity_id": e, "state": "unknown"} for e in self.entities]
            states.append({"entity_id": "light.kitchen", "state": "on"})
            return httpx.Response(200, json=states)
        if path == "/services/ai_task/generate_data" and "return_response" in request.url.params:
            fields = json.loads(request.content).get("structure", {})
            data = self.ai_answer if self.ai_answer is not None else {n: "red" for n in fields}
            return httpx.Response(
                200,
                json={"changed_states": [], "service_response": {"data": data, "conversation_id": "c1"}},
            )
        return httpx.Response(404, json={"message": "Not found"})

    def ai_calls(self) -> list[dict[str, Any]]:
        return [
            json.loads(r.content)
            for r in self.requests
            if r.url.path.endswith("/services/ai_task/generate_data")
        ]


def in_ha(tmp_path: Path, **overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "version": "0",
        "static_dir": tmp_path / "static",
        "supervisor_token": "secret-token",
        "media_dir": tmp_path / "media",
        "db_path": tmp_path / "cellar.db",
    }
    return Settings(**(values | overrides))


def run_check(settings: Settings, ha: FakeHomeAssistant | None = None) -> dict[str, dict[str, str]]:
    transport = httpx.MockTransport(ha.handle) if ha else None
    response = TestClient(create_app(settings, ha_transport=transport)).post("/api/system-check")
    assert response.status_code == 200
    checks: list[dict[str, Any]] = response.json()["checks"]
    return {c["id"]: c for c in checks}


def test_outside_home_assistant_every_check_is_skipped(tmp_path: Path) -> None:
    settings = Settings(
        version="0", static_dir=tmp_path, db_path=tmp_path / "cellar.db", supervisor_token=None
    )

    checks = run_check(settings)

    assert list(checks) == ["home_assistant", "ai_entity", "structured_output", "attachment"]
    assert {c["status"] for c in checks.values()} == {"skipped"}
    assert "not running inside Home Assistant" in checks["home_assistant"]["detail"]


def test_all_checks_pass_against_a_working_home_assistant(tmp_path: Path) -> None:
    ha = FakeHomeAssistant()

    checks = run_check(in_ha(tmp_path, ai_task_entity="ai_task.claude_ai_task"), ha)

    assert {i: c["status"] for i, c in checks.items()} == {
        "home_assistant": "ok",
        "ai_entity": "ok",
        "structured_output": "ok",
        "attachment": "ok",
    }
    assert "2026.11.2" in checks["home_assistant"]["detail"]
    assert "ai_task.claude_ai_task" in checks["ai_entity"]["detail"]
    assert all(r.headers["Authorization"] == "Bearer secret-token" for r in ha.requests)


def test_attachment_is_saved_to_media_and_sent_as_media_source(tmp_path: Path) -> None:
    ha = FakeHomeAssistant()

    run_check(in_ha(tmp_path, ai_task_entity="ai_task.claude_ai_task"), ha)

    calls = ha.ai_calls()
    assert [c["entity_id"] for c in calls] == ["ai_task.claude_ai_task"] * 2
    assert all("structure" in c for c in calls)
    attachments = [a for c in calls for a in c.get("attachments", [])]
    assert attachments == [
        {
            "media_content_id": "media-source://media_source/local/wine_cellar/system-check.png",
            "media_content_type": "image/png",
        }
    ]
    image = tmp_path / "media" / "wine_cellar" / "system-check.png"
    assert image.read_bytes().startswith(b"\x89PNG")


def test_unreachable_home_assistant_fails_first_check_and_skips_the_rest(tmp_path: Path) -> None:
    checks = run_check(in_ha(tmp_path), FakeHomeAssistant(reachable=False))

    assert [c["status"] for c in checks.values()] == ["fail", "skipped", "skipped", "skipped"]
    assert "cannot reach Home Assistant" in checks["home_assistant"]["detail"]


def test_missing_configured_entity_fails_and_lists_what_exists(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(entities=("ai_task.openai_ai_task",))

    checks = run_check(in_ha(tmp_path, ai_task_entity="ai_task.claude_ai_task"), ha)

    assert checks["ai_entity"]["status"] == "fail"
    assert "ai_task.openai_ai_task" in checks["ai_entity"]["detail"]
    assert checks["structured_output"]["status"] == "skipped"
    assert ha.ai_calls() == []


def test_without_configured_entity_the_only_one_is_used(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(entities=("ai_task.claude_ai_task",))

    checks = run_check(in_ha(tmp_path, ai_task_entity=""), ha)

    assert checks["ai_entity"]["status"] == "ok"
    assert "ai_task.claude_ai_task" in checks["ai_entity"]["detail"]
    assert [c["entity_id"] for c in ha.ai_calls()] == ["ai_task.claude_ai_task"] * 2


def test_without_configured_entity_several_candidates_ask_to_choose(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(entities=("ai_task.claude_ai_task", "ai_task.openai_ai_task"))

    checks = run_check(in_ha(tmp_path, ai_task_entity=""), ha)

    assert checks["ai_entity"]["status"] == "fail"
    assert "ai_task.openai_ai_task" in checks["ai_entity"]["detail"]
    assert checks["structured_output"]["status"] == "skipped"
    assert ha.ai_calls() == []


def test_no_ai_task_entity_at_all_fails(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(entities=())

    checks = run_check(in_ha(tmp_path, ai_task_entity=""), ha)

    assert checks["ai_entity"]["status"] == "fail"
    assert ha.ai_calls() == []


def test_unusable_ai_answer_is_reported_not_raised(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(ai_answer={"something_else": 42})

    checks = run_check(in_ha(tmp_path), ha)

    assert checks["structured_output"]["status"] == "fail"
    assert "unusable" in checks["structured_output"]["detail"]
    assert checks["attachment"]["status"] == "fail"


def test_attachment_fails_when_the_ai_did_not_see_the_red_image(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(ai_answer={"answer": "OK", "colour": "blue"})

    checks = run_check(in_ha(tmp_path), ha)

    assert checks["structured_output"]["status"] == "ok"
    assert checks["attachment"]["status"] == "fail"
    assert "blue" in checks["attachment"]["detail"]
