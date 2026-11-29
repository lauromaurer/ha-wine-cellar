"""System check: can this app talk to Home Assistant and use its AI Task entity?

Module 0 uses it to prove on the real Pi that `ai_task.generate_data`
supports structured output and image attachments.
Every problem becomes a "fail" with a readable detail; nothing raises.
"""

import struct
import zlib
from pathlib import Path
from typing import Any, Literal, TypedDict

from app.ai import AiResult, AiService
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


async def run_system_check(ai: AiService, media_dir: Path) -> list[Check]:
    ha = ai.open_ha()
    if ha is None:
        return _skip_rest([], "not running inside Home Assistant (no SUPERVISOR_TOKEN)")
    try:
        return await _run(ai, ha, media_dir)
    finally:
        await ha.aclose()


async def _run(ai: AiService, ha: HomeAssistantClient, media_dir: Path) -> list[Check]:
    checks: list[Check] = []
    try:
        version = await ha.version()
        checks.append(Check(id="home_assistant", status="ok", detail=f"Home Assistant {version}"))
        entity, reason = await ai.find_entity(ha)
    except HomeAssistantError as err:
        failed_id = "ai_entity" if checks else "home_assistant"
        checks.append(Check(id=failed_id, status="fail", detail=str(err)))
        return _skip_rest(checks, "Home Assistant not reachable")

    checks.append(Check(id="ai_entity", status="ok" if entity else "fail", detail=reason))
    if entity is None:
        return _skip_rest(checks, "no usable AI Task entity")

    checks.append(await _check_structured_output(ai))
    checks.append(await _check_attachment(ai, media_dir))
    return checks


async def _check_structured_output(ai: AiService) -> Check:
    result = await ai.generate(
        task_name="wine cellar system check",
        instructions="This is a connection test. Put the word OK into the field 'answer'.",
        structure={"answer": _text_field("The word OK")},
    )
    return _expect_text(result, "answer", "structured_output")


async def _check_attachment(ai: AiService, media_dir: Path) -> Check:
    try:
        folder = media_dir / MEDIA_SUBDIR
        folder.mkdir(parents=True, exist_ok=True)
        (folder / TEST_IMAGE).write_bytes(_solid_red_png())
    except OSError as err:
        return Check(id="attachment", status="fail", detail=f"cannot write to {media_dir}: {err}")
    result = await ai.generate(
        task_name="wine cellar system check image",
        instructions="Which colour fills the attached image? Answer with one English word.",
        structure={"colour": _text_field("The colour of the image")},
        attachments=[
            {
                "media_content_id": f"media-source://media_source/local/{MEDIA_SUBDIR}/{TEST_IMAGE}",
                "media_content_type": "image/png",
            }
        ],
    )
    # Only "red" proves the model really looked at the image.
    return _expect_text(result, "colour", "attachment", must_contain="red")


def _text_field(description: str) -> dict[str, Any]:
    return {"description": description, "required": True, "selector": {"text": {}}}


def _expect_text(result: AiResult, field: str, check_id: str, must_contain: str = "") -> Check:
    if result.status != "ok":
        return Check(id=check_id, status="fail", detail=result.detail)
    data = result.data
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
