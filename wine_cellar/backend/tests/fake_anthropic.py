"""A fake Anthropic Messages API at the HTTP boundary (httpx2, which the SDK uses)."""

import json
from typing import Any

import httpx2

VALID_KEY = "sk-ant-test-key-1234"


class FakeAnthropic:
    def __init__(self, answer: dict[str, Any] | None = None, status: int = 200) -> None:
        self.answer = answer  # None: answer every field of the requested schema with "red"
        self.status = status
        self.requests: list[dict[str, Any]] = []
        self.headers: list[httpx2.Headers] = []

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        self.requests.append(body)
        self.headers.append(request.headers)
        bearer = request.headers.get("authorization", "").removeprefix("Bearer ")
        if VALID_KEY not in (request.headers.get("x-api-key"), bearer):
            return _error(401, "authentication_error", "invalid x-api-key")
        if self.status != 200:
            return _error(self.status, "api_error", "something went wrong")
        schema = body["output_config"]["format"]["schema"]
        # The real API rejects optional fields beyond its limits; we require all fields.
        assert schema["required"] == list(schema["properties"]), "every field must be required"
        assert schema["additionalProperties"] is False
        data = self.answer if self.answer is not None else {n: "red" for n in schema["properties"]}
        return httpx2.Response(
            200,
            json={
                "id": "msg_fake",
                "type": "message",
                "role": "assistant",
                "model": body["model"],
                "content": [{"type": "text", "text": json.dumps(data)}],
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 1000, "output_tokens": 200},
            },
        )

    def transport(self) -> httpx2.MockTransport:
        return httpx2.MockTransport(self.handle)

    def images(self, request_index: int = -1) -> list[dict[str, Any]]:
        content = self.requests[request_index]["messages"][0]["content"]
        return [block for block in content if block["type"] == "image"]


def _error(status: int, kind: str, message: str) -> httpx2.Response:
    return httpx2.Response(
        status, json={"type": "error", "error": {"type": kind, "message": message}}
    )
