"""A fake Home Assistant at the HTTP boundary, shared by the test files."""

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
        task_answers: dict[str, Any] | None = None,
    ) -> None:
        self.entities = entities
        self.reachable = reachable
        self.ai_answer = ai_answer  # None: answer every requested field
        self.task_answers = task_answers or {}  # answers per task_name, override ai_answer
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
            body = json.loads(request.content)
            fields = body.get("structure", {})
            # Only text fields are proven to work on the real Pi (number selectors with
            # min/max made the profile call fail there), so the fake rejects anything else.
            unproven = [n for n, f in fields.items() if set(f.get("selector", {})) != {"text"}]
            if unproven:
                return httpx.Response(400, json={"message": f"unsupported selector in {unproven}"})
            # Optional fields made Anthropic answer "Schema is too complex" behind HA.
            optional = [n for n, f in fields.items() if not f.get("required")]
            if optional:
                return httpx.Response(500, json={"message": f"Schema is too complex ({optional})"})
            data = self.task_answers.get(body["task_name"], self.ai_answer)
            if data is None:
                data = {n: "red" for n in fields}
            return httpx.Response(
                200,
                json={"changed_states": [], "service_response": {"data": data, "conversation_id": "c1"}},
            )
        return httpx.Response(404, json={"message": "Not found"})

    def ai_calls(self, task_name: str | None = None) -> list[dict[str, Any]]:
        calls = [
            json.loads(r.content)
            for r in self.requests
            if r.url.path.endswith("/services/ai_task/generate_data")
        ]
        return [c for c in calls if task_name is None or c["task_name"] == task_name]


def in_ha(tmp_path: Path, **overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "version": "0",
        "static_dir": tmp_path / "static",
        "supervisor_token": "secret-token",
        "media_dir": tmp_path / "media",
        "db_path": tmp_path / "cellar.db",
    }
    return Settings(**(values | overrides))


def ha_client(settings: Settings, ha: "FakeHomeAssistant | None" = None) -> TestClient:
    transport = httpx.MockTransport(ha.handle) if ha else None
    return TestClient(create_app(settings, ha_transport=transport))
