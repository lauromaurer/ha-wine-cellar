"""Seam: exporting a ZIP backup and an Excel file over HTTP (#23)."""

import io
import json
import sqlite3
import zipfile
from pathlib import Path

from openpyxl import load_workbook

from tests.fake_anthropic import VALID_KEY
from tests.test_open_bottles import LAURO
from tests.test_rack_photo import AS_ADMIN, AS_KID, client_for

FENDANT = {
    "producer": "Chappaz", "name": "Fendant", "vintage": 2022, "type": "white",
    "country": "Schweiz", "region": "Wallis", "price": 24.5, "bottles": {"count": 2},
}


def test_only_admins_may_export(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    assert client.get("/api/backup", headers=AS_KID).status_code == 403
    assert client.get("/api/export.xlsx", headers=AS_KID).status_code == 403


def test_the_backup_holds_the_data_the_label_photos_and_never_the_api_key(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=FENDANT).json()["id"]
    labels = tmp_path / "media" / "wine_cellar" / "labels"
    labels.mkdir(parents=True, exist_ok=True)
    (labels / "photo-1.jpg").write_bytes(b"\xff\xd8 jpeg bytes")
    client.put("/api/ai-settings", json={"provider": "anthropic", "anthropic_api_key": VALID_KEY}, headers=AS_ADMIN)

    response = client.get("/api/backup", headers=AS_ADMIN)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert "weinkeller-backup-" in response.headers["content-disposition"]
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    names = set(archive.namelist())
    assert {"manifest.json", "wine_cellar.db", "ai_settings.json", "labels/photo-1.jpg"} <= names
    manifest = json.loads(archive.read("manifest.json"))
    assert (manifest["app"], manifest["format"]) == ("wine_cellar", 1)
    assert manifest["schema"] >= 10 and manifest["version"]
    assert archive.read("labels/photo-1.jpg") == b"\xff\xd8 jpeg bytes"
    ai_settings = json.loads(archive.read("ai_settings.json"))
    assert ai_settings["provider"] == "anthropic"
    assert VALID_KEY not in archive.read("ai_settings.json").decode()
    assert all(VALID_KEY.encode() not in archive.read(n) for n in names)
    db_copy = tmp_path / "copy.db"
    db_copy.write_bytes(archive.read("wine_cellar.db"))
    with sqlite3.connect(db_copy) as conn:
        assert conn.execute("SELECT producer FROM wine WHERE id = ?", (wine_id,)).fetchone() == ("Chappaz",)


def test_the_excel_file_lists_wines_and_bottles(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=FENDANT).json()["id"]
    client.post(f"/api/wines/{wine_id}/open", headers=LAURO)
    bottle_id = client.get("/api/bottles/opened").json()[0]["id"]
    client.put(f"/api/bottles/{bottle_id}/rating", json={"rating": 4, "note": "frisch"}, headers=LAURO)

    response = client.get("/api/export.xlsx?lang=de", headers=AS_ADMIN)

    assert response.status_code == 200
    assert "spreadsheetml" in response.headers["content-type"]
    book = load_workbook(io.BytesIO(response.content))
    assert book.sheetnames == ["Weine", "Flaschen"]
    wines = list(book["Weine"].values)
    assert wines[0][:4] == ("Produzent", "Wein", "Jahrgang", "Typ")
    [fendant] = wines[1:]
    assert fendant[:4] == ("Chappaz", "Fendant", 2022, "Weiss")
    header = wines[0]
    assert fendant[header.index("Im Keller")] == 1 and fendant[header.index("Geöffnet")] == 1
    assert fendant[header.index("Preis (CHF)")] == 24.5
    bottles = list(book["Flaschen"].values)
    states = sorted(str(row[bottles[0].index("Status")]) for row in bottles[1:])
    assert states == ["Geöffnet", "Im Keller"]
    opened = next(r for r in bottles[1:] if r[bottles[0].index("Status")] == "Geöffnet")
    assert (opened[bottles[0].index("Bewertung")], opened[bottles[0].index("Notiz")]) == (4, "frisch")


def test_the_excel_headers_follow_the_language(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    client.post("/api/wines", json=FENDANT)

    book = load_workbook(io.BytesIO(client.get("/api/export.xlsx?lang=en", headers=AS_ADMIN).content))

    assert book.sheetnames == ["Wines", "Bottles"]
    assert next(book["Wines"].values)[:2] == ("Producer", "Wine")
