"""Restore a ZIP backup of this app (#24): check it, then replace everything.

Two steps so nothing is lost by mistake: POST /api/restore/check stores the upload and
answers what is in it; POST /api/restore/apply first saves the current state as a safety
ZIP (newest 3 kept), then replaces database, label photos and AI settings. The API key of
this installation stays (backups never contain it). Older backups are migrated.
"""

import json
import shutil
import sqlite3
import tempfile
import zipfile
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from app.ai import ANTHROPIC_MODELS, AiService
from app.backup import APP, DB_NAME, FORMAT, write_backup
from app.db import Database, migrate
from app.labels import LabelStore
from app.users import AdminCheck, require_admin

MAX_BYTES = 1024**3  # 1 GB: hundreds of label photos fit easily
KEEP_SAFETY_COPIES = 3


class RestoreSummary(BaseModel):
    created: str
    version: str
    wines: int
    bottles: int
    photos: int


class RestoreResult(BaseModel):
    wines: int
    bottles: int
    photos: int
    safety: str  # file name of the safety copy (in /data/restore-safety)


def _refuse(code: str) -> HTTPException:
    """Codes the app turns into sentences: not_a_zip, not_this_app, newer_version, damaged, too_big."""
    return HTTPException(422, code)


def _photo_name(entry: str) -> str | None:
    """'labels/x.jpg' → 'x.jpg'; anything that could leave the labels folder is refused."""
    name = entry.removeprefix("labels/")
    if not name or "/" in name or "\\" in name or name.startswith(".") or name != Path(name).name:
        raise _refuse("damaged")
    return name


def check_backup(path: Path, current_schema: int) -> RestoreSummary:
    try:
        archive = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as err:
        raise _refuse("not_a_zip") from err
    with archive, tempfile.TemporaryDirectory() as tmp:
        names = set(archive.namelist())
        try:
            manifest: dict[str, Any] = json.loads(archive.read("manifest.json"))
        except (KeyError, ValueError) as err:
            raise _refuse("not_this_app") from err
        if manifest.get("app") != APP or DB_NAME not in names:
            raise _refuse("not_this_app")
        if manifest.get("format") != FORMAT or int(manifest.get("schema", 0)) > current_schema:
            raise _refuse("newer_version")
        photos = [_photo_name(n) for n in names if n.startswith("labels/") and not n.endswith("/")]
        copy = Path(tmp) / DB_NAME
        copy.write_bytes(archive.read(DB_NAME))
        try:
            conn = sqlite3.connect(copy)
            try:
                if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise _refuse("damaged")
                wines = conn.execute("SELECT COUNT(*) FROM wine").fetchone()[0]
                bottles = conn.execute("SELECT COUNT(*) FROM bottle").fetchone()[0]
            finally:
                conn.close()
        except sqlite3.DatabaseError as err:
            raise _refuse("damaged") from err
    return RestoreSummary(
        created=str(manifest.get("created", "")),
        version=str(manifest.get("version", "")),
        wines=wines,
        bottles=bottles,
        photos=len(photos),
    )


def apply_backup(
    path: Path, db: Database, labels_dir: Path, ai: AiService, version: str, safety_dir: Path
) -> RestoreResult:
    # 1. The current state, so this restore can be undone with another restore.
    safety_dir.mkdir(parents=True, exist_ok=True)
    safety = safety_dir / f"weinkeller-vor-wiederherstellung-{datetime.now():%Y-%m-%d-%H%M%S}.zip"
    write_backup(db, labels_dir, ai, version, safety)
    for old in sorted(safety_dir.glob("*.zip"))[:-KEEP_SAFETY_COPIES]:
        old.unlink(missing_ok=True)

    with zipfile.ZipFile(path) as archive, tempfile.TemporaryDirectory() as tmp:
        # 2. Database: SQLite's backup writes the restored content into the live file.
        restored = Path(tmp) / DB_NAME
        restored.write_bytes(archive.read(DB_NAME))
        source = sqlite3.connect(restored)
        try:
            with db.connect() as live:
                source.backup(live)
                migrate(live)  # an older backup gets the newer tables and columns
                wines = live.execute("SELECT COUNT(*) FROM wine").fetchone()[0]
                bottles = live.execute("SELECT COUNT(*) FROM bottle").fetchone()[0]
        finally:
            source.close()

        # 3. Label photos: unpack beside the folder, then swap, so it is never half full.
        fresh = labels_dir.with_name(labels_dir.name + ".restoring")
        shutil.rmtree(fresh, ignore_errors=True)
        fresh.mkdir(parents=True)
        photos = 0
        for entry in archive.namelist():
            if entry.startswith("labels/") and not entry.endswith("/"):
                (fresh / str(_photo_name(entry))).write_bytes(archive.read(entry))
                photos += 1
        previous = labels_dir.with_name(labels_dir.name + ".previous")
        shutil.rmtree(previous, ignore_errors=True)
        if labels_dir.exists():
            labels_dir.rename(previous)
        fresh.rename(labels_dir)
        shutil.rmtree(previous, ignore_errors=True)

        # 4. AI settings from the backup, but this installation's API key stays.
        if "ai_settings.json" in archive.namelist():
            saved = json.loads(archive.read("ai_settings.json"))
            current = ai.settings.load()
            ai.settings.save(
                replace(
                    current,
                    enabled=bool(saved.get("enabled", current.enabled)),
                    provider=saved.get("provider") if saved.get("provider") in ("ha", "anthropic") else current.provider,
                    anthropic_model=(
                        saved["anthropic_model"] if saved.get("anthropic_model") in ANTHROPIC_MODELS
                        else current.anthropic_model
                    ),
                )
            )
    return RestoreResult(wines=wines, bottles=bottles, photos=photos, safety=safety.name)


def build_router(
    db: Database, ai: AiService, labels: LabelStore, version: str, data_dir: Path, is_admin: AdminCheck
) -> APIRouter:
    router = APIRouter(prefix="/api/restore", dependencies=[Depends(require_admin(is_admin))])
    pending = data_dir / "restore-pending.zip"

    def current_schema() -> int:
        with db.connect() as conn:
            return int(conn.execute("PRAGMA user_version").fetchone()[0])

    @router.post("/check")
    async def check_route(request: Request) -> RestoreSummary:
        """Store the uploaded ZIP and say what is in it. Changes nothing yet."""
        data_dir.mkdir(parents=True, exist_ok=True)
        size = 0
        with pending.open("wb") as out:
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_BYTES:
                    out.close()
                    pending.unlink(missing_ok=True)
                    raise _refuse("too_big")
                out.write(chunk)
        try:
            return check_backup(pending, current_schema())
        except HTTPException:
            pending.unlink(missing_ok=True)
            raise

    @router.post("/apply")
    def apply_route() -> RestoreResult:
        """Replace everything with the checked ZIP, after a safety copy of the current state."""
        if not pending.is_file():
            raise HTTPException(404, "no checked backup")
        try:
            check_backup(pending, current_schema())  # still the file that was checked
            return apply_backup(pending, db, labels.dir, ai, version, data_dir / "restore-safety")
        finally:
            pending.unlink(missing_ok=True)

    @router.delete("/pending", status_code=204)
    def cancel_route() -> Response:
        pending.unlink(missing_ok=True)
        return Response(status_code=204)

    return router
