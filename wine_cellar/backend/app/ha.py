"""Thin client for Home Assistant's REST API, reached through the Supervisor proxy."""

from typing import Any

import httpx

SUPERVISOR_CORE_API = "http://supervisor/core/api"


class HomeAssistantError(Exception):
    """Any failure talking to Home Assistant: network, HTTP status or bad JSON."""


class HomeAssistantClient:
    def __init__(
        self,
        token: str,
        base_url: str = SUPERVISOR_CORE_API,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 60.0,
    ) -> None:
        self._http = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"Bearer {token}"},
            transport=transport,
            timeout=timeout,
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def version(self) -> str:
        config = await self._request("GET", "/config")
        return str(config.get("version", "unknown"))

    async def entity_ids(self, domain: str) -> list[str]:
        states = await self._request("GET", "/states")
        return sorted(
            s["entity_id"] for s in states if str(s.get("entity_id", "")).startswith(f"{domain}.")
        )

    async def generate_data(
        self,
        task_name: str,
        instructions: str,
        structure: dict[str, Any],
        entity_id: str | None = None,
        attachments: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """Call ai_task.generate_data and return the structured `data` it produced."""
        body: dict[str, Any] = {
            "task_name": task_name,
            "instructions": instructions,
            "structure": structure,
        }
        if entity_id:
            body["entity_id"] = entity_id
        if attachments:
            body["attachments"] = attachments
        result = await self._request(
            "POST", "/services/ai_task/generate_data", json=body, params={"return_response": ""}
        )
        data = result.get("service_response", {}).get("data") if isinstance(result, dict) else None
        if not isinstance(data, dict):
            raise HomeAssistantError(f"AI answer has no structured data: {str(result)[:200]}")
        return data

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = await self._http.request(method, path, **kwargs)
        except httpx.HTTPError as err:
            raise HomeAssistantError(f"cannot reach Home Assistant: {err!r}") from err
        if response.is_error:
            raise HomeAssistantError(f"HTTP {response.status_code}: {response.text[:200]}")
        try:
            return response.json()
        except ValueError as err:
            raise HomeAssistantError(f"invalid JSON from Home Assistant: {response.text[:200]}") from err
