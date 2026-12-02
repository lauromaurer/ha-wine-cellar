"""Seam: restoring a ZIP backup over HTTP (#24): check first, then replace everything."""

import io
import json
import sqlite3
import zipfile
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.db import MIGRATIONS_DIR
from tests.fake_anthropic import VALID_KEY
from tests.test_rack_photo import AS_ADMIN, AS_KID, client_for


def wine(client: TestClient, producer: str) -> int:
    body = {"producer": producer, "type": "red", "bottles": {"count": 2}}
    return int(client.post("/api/wines", json=body).json()["id"])


def producers(client: TestClient) -> list[str]:
    return sorted(w["producer"] for w in client.get("/api/wines").json())


def labels_dir(tmp_path: Path) -> Path:
    path = tmp_path / "media" / "wine_cellar" / "labels"
    path.mkdir(parents=True, exist_ok=True)
    return path


def check(client: TestClient, data: bytes, headers: Any = AS_ADMIN) -> Any:
    return client.post("/api/restore/check", content=data, headers={**headers, "content-type": "application/zip"})


def zip_of(files: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return out.getvalue()


def test_a_backup_is_checked_first_then_replaces_everything_after_a_safety_copy(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine(client, "Im Backup")
    (labels_dir(tmp_path) / "old.jpg").write_bytes(b"in backup")
    backup = client.get("/api/backup", headers=AS_ADMIN).content
    wine(client, "Später dazu")
    (labels_dir(tmp_path) / "later.jpg").write_bytes(b"added later")

    summary = check(client, backup).json()

    assert (summary["wines"], summary["bottles"], summary["photos"]) == (1, 2, 1)
    assert summary["version"] and summary["created"]
    assert producers(client) == ["Im Backup", "Später dazu"]  # nothing changed yet

    result = client.post("/api/restore/apply", headers=AS_ADMIN).json()

    assert producers(client) == ["Im Backup"]
    assert sorted(p.name for p in labels_dir(tmp_path).iterdir()) == ["old.jpg"]
    safety = tmp_path / "restore-safety" / result["safety"]
    assert safety.is_file()
    with zipfile.ZipFile(safety) as archive:
        assert "labels/later.jpg" in archive.namelist()  # the state before can be restored again
    assert client.post("/api/restore/apply", headers=AS_ADMIN).status_code == 404  # used up


def test_the_api_key_stays_and_the_other_ai_settings_come_from_the_backup(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    client.put("/api/ai-settings", json={"provider": "ha", "enabled": False}, headers=AS_ADMIN)
    backup = client.get("/api/backup", headers=AS_ADMIN).content
    client.put(
        "/api/ai-settings",
        json={"provider": "anthropic", "anthropic_api_key": VALID_KEY, "enabled": True},
        headers=AS_ADMIN,
    )

    check(client, backup)
    client.post("/api/restore/apply", headers=AS_ADMIN)

    settings = client.get("/api/ai-settings", headers=AS_ADMIN).json()
    assert (settings["provider"], settings["enabled"]) == ("ha", False)
    assert settings["anthropic_key_hint"] is not None  # the key typed in this app stays


def test_an_older_backup_is_brought_up_to_date(tmp_path: Path) -> None:
    old = tmp_path / "old.db"
    with sqlite3.connect(old) as conn:
        for script in sorted(MIGRATIONS_DIR.glob("*.sql"))[:9]:  # before ratings (010)
            conn.executescript(script.read_text())
        conn.execute("PRAGMA user_version = 9")
        conn.execute("INSERT INTO wine (producer, type) VALUES ('Alt', 'red')")
        conn.execute("INSERT INTO bottle (wine_id) VALUES (1)")
    manifest = {"app": "wine_cellar", "format": 1, "version": "0.4.0b2", "schema": 9, "created": "2026-12-01"}
    backup = zip_of({"manifest.json": json.dumps(manifest).encode(), "wine_cellar.db": old.read_bytes()})
    client = client_for(tmp_path)

    assert check(client, backup).status_code == 200
    assert client.post("/api/restore/apply", headers=AS_ADMIN).status_code == 200

    [alt] = client.get("/api/wines").json()
    assert alt["producer"] == "Alt"
    assert client.get(f"/api/wines/{alt['id']}").json()["ratings"] == []  # rating columns exist now


def test_files_that_are_not_a_backup_of_this_app_are_refused(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    manifest = {"app": "wine_cellar", "format": 1, "version": "9.9.9", "schema": 999, "created": "2030-01-01"}

    assert check(client, b"not a zip").json()["detail"] == "not_a_zip"
    assert check(client, zip_of({"hello.txt": b"hi"})).json()["detail"] == "not_this_app"
    newer = zip_of({"manifest.json": json.dumps(manifest).encode(), "wine_cellar.db": b""})
    assert check(client, newer).json()["detail"] == "newer_version"
    broken = zip_of({"manifest.json": json.dumps(manifest | {"schema": 1}).encode(), "wine_cellar.db": b"junk"})
    assert check(client, broken).json()["detail"] == "damaged"
    assert client.post("/api/restore/apply", headers=AS_ADMIN).status_code == 404


def test_photo_names_cannot_escape_the_labels_folder(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    good = client.get("/api/backup", headers=AS_ADMIN).content
    with zipfile.ZipFile(io.BytesIO(good)) as archive:
        files = {n: archive.read(n) for n in archive.namelist()}

    evil = zip_of(files | {"labels/../../escape.jpg": b"x"})

    assert check(client, evil).json()["detail"] == "damaged"


def test_only_admins_may_restore(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    backup = client.get("/api/backup", headers=AS_ADMIN).content

    assert check(client, backup, headers=AS_KID).status_code == 403
    assert client.post("/api/restore/apply", headers=AS_KID).status_code == 403
