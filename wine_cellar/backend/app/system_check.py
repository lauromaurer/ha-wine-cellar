"""System check: can this app talk to Home Assistant and use its AI Task entity?

Module 0 uses it to prove on the real Pi that `ai_task.generate_data`
supports structured output and image attachments.
Every problem becomes a "fail" with a readable detail; nothing raises.
"""

import struct
import zlib
from pathlib import Path
from typing import Any, Literal, TypedDict

from app.ha import HomeAssistantClient, HomeAssistantError

Status = Literal["ok", "fail", "skipped"]

CHECK_IDS = ("home_assistant", "ai_entity", "structured_output", "attachment")

# Files the app puts into HA's /media folder live in this subfolder.
MEDIA_SUBDIR = "wine_cellar"
TEST_IMAGE = "system-check.png"


class Check(TypedDict):
    id: str
    status: Status
    detail: str


def _skip_rest(checks: list[Check], reason: str) -> list[Check]:
    done = {c["id"] for c in checks}
    return checks + [Check(id=i, status="skipped", detail=reason) for i in CHECK_IDS if i not in done]


async def run_system_check(
    ha: HomeAssistantClient | None, ai_task_entity: str, media_dir: Path
) -> list[Check]:
    if ha is None:
        return _skip_rest([], "not running inside Home Assistant (no SUPERVISOR_TOKEN)")

    checks: list[Check] = []

    try:
        version = await ha.version()
        checks.append(Check(id="home_assistant", status="ok", detail=f"Home Assistant {version}"))
    except HomeAssistantError as err:
        checks.append(Check(id="home_assistant", status="fail", detail=str(err)))
        return _skip_rest(checks, "Home Assistant not reachable")

    entity_check, entity_id = await _resolve_entity(ha, ai_task_entity)
    checks.append(entity_check)
    if entity_id is None:
        return _skip_rest(checks, "no usable AI Task entity")

    checks.append(await _check_structured_output(ha, entity_id))
    checks.append(await _check_attachment(ha, entity_id, media_dir))
    return checks


async def _resolve_entity(
    ha: HomeAssistantClient, ai_task_entity: str
) -> tuple[Check, str | None]:
    """Pick the AI Task entity to use, or explain why there is none.

    Always resolves to an explicit entity: relying on Home Assistant's
    "preferred" entity fails when the user never chose one.
    """
    try:
        found = await ha.entity_ids("ai_task")
    except HomeAssistantError as err:
        return Check(id="ai_entity", status="fail", detail=str(err)), None
    listing = ", ".join(found) or "none"
    if ai_task_entity:
        if ai_task_entity in found:
            return Check(id="ai_entity", status="ok", detail=ai_task_entity), ai_task_entity
        detail = f"{ai_task_entity} not found (available: {listing})"
        return Check(id="ai_entity", status="fail", detail=detail), None
    if len(found) == 1:
        detail = f"{found[0]} (the only AI Task entity)"
        return Check(id="ai_entity", status="ok", detail=detail), found[0]
    if found:
        detail = f"several AI Task entities, choose one in the app configuration: {listing}"
        return Check(id="ai_entity", status="fail", detail=detail), None
    return Check(id="ai_entity", status="fail", detail="no ai_task entity in Home Assistant"), None


async def _check_structured_output(ha: HomeAssistantClient, entity_id: str) -> Check:
    try:
        data = await ha.generate_data(
            task_name="wine cellar system check",
            instructions="This is a connection test. Put the word OK into the field 'answer'.",
            structure={"answer": _text_field("The word OK")},
            entity_id=entity_id,
        )
    except HomeAssistantError as err:
        return Check(id="structured_output", status="fail", detail=str(err))
    return _expect_text(data, "answer", "structured_output")


async def _check_attachment(
    ha: HomeAssistantClient, entity_id: str, media_dir: Path
) -> Check:
    try:
        folder = media_dir / MEDIA_SUBDIR
        folder.mkdir(parents=True, exist_ok=True)
        (folder / TEST_IMAGE).write_bytes(_solid_red_png())
    except OSError as err:
        return Check(id="attachment", status="fail", detail=f"cannot write to {media_dir}: {err}")
    try:
        data = await ha.generate_data(
            task_name="wine cellar system check image",
            instructions="Which colour fills the attached image? Answer with one English word.",
            structure={"colour": _text_field("The colour of the image")},
            entity_id=entity_id,
            attachments=[
                {
                    "media_content_id": f"media-source://media_source/local/{MEDIA_SUBDIR}/{TEST_IMAGE}",
                    "media_content_type": "image/png",
                }
            ],
        )
    except HomeAssistantError as err:
        return Check(id="attachment", status="fail", detail=str(err))
    # Only "red" proves the model really looked at the image.
    return _expect_text(data, "colour", "attachment", must_contain="red")


def _text_field(description: str) -> dict[str, Any]:
    return {"description": description, "required": True, "selector": {"text": {}}}


def _expect_text(
    data: dict[str, Any], field: str, check_id: str, must_contain: str = ""
) -> Check:
    value = data.get(field)
    if isinstance(value, str) and value.strip():
        if must_contain.lower() not in value.lower():
            return Check(
                id=check_id,
                status="fail",
                detail=f"AI answered {value.strip()!r}, expected {must_contain!r}",
            )
        return Check(id=check_id, status="ok", detail=f"AI answered: {value.strip()}")
    return Check(id=check_id, status="fail", detail=f"AI answer unusable: {data!r}"[:300])


def _solid_red_png(size: int = 16) -> bytes:
    """A tiny red PNG, built in code so the image needs no extra library or asset file."""

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + kind
            + payload
            + struct.pack(">I", zlib.crc32(kind + payload))
        )

    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)  # 8-bit RGB
    rows = b"".join(b"\x00" + b"\xff\x00\x00" * size for _ in range(size))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )
