"""Seam: POST /api/system-check, with Home Assistant faked at the HTTP boundary."""

from pathlib import Path
from typing import Any

from app.main import Settings
from tests.fake_ha import FakeHomeAssistant, ha_client, in_ha


def run_check(settings: Settings, ha: FakeHomeAssistant | None = None) -> dict[str, dict[str, str]]:
    response = ha_client(settings, ha).post("/api/system-check")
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


def test_ai_checks_respect_the_daily_limit(tmp_path: Path) -> None:
    ha = FakeHomeAssistant()

    checks = run_check(in_ha(tmp_path, ai_daily_limit=0), ha)

    assert checks["ai_entity"]["status"] == "ok"
    assert checks["structured_output"]["status"] == "fail"
    assert "limit" in checks["structured_output"]["detail"]
    assert ha.ai_calls() == []
