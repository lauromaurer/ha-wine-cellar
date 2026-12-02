"""Backup and export (#23): a ZIP of everything, and an Excel file to read or keep.

The ZIP is this app's own format (restored by #24): a consistent copy of the database,
the label photos, the AI settings without the API key, and a manifest. Admins only.
"""

import io
import json
import os
import sqlite3
import tempfile
import zipfile
from datetime import date
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, Response
from fastapi.responses import FileResponse
from openpyxl import Workbook
from openpyxl.styles import Font
from starlette.background import BackgroundTask

from app.ai import AiService
from app.db import Database
from app.labels import LabelStore
from app.users import AdminCheck, require_admin

APP = "wine_cellar"
FORMAT = 1  # the ZIP layout; bump when it changes so a restore can tell
DB_NAME = "wine_cellar.db"
Lang = Literal["de", "en"]


def write_backup(db: Database, labels_dir: Path, ai: AiService, version: str, target: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / DB_NAME
        # SQLite's backup copies a consistent state even while the app writes.
        with db.connect() as source:
            destination = sqlite3.connect(copy)
            try:
                source.backup(destination)
                schema = destination.execute("PRAGMA user_version").fetchone()[0]
            finally:
                destination.close()
        config = ai.settings.load()
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(copy, DB_NAME)
            # Never the API key: a backup file may end up anywhere.
            archive.writestr(
                "ai_settings.json",
                json.dumps({"enabled": config.enabled, "provider": config.provider,
                            "anthropic_model": config.anthropic_model}),
            )
            if labels_dir.is_dir():
                for photo in sorted(labels_dir.iterdir()):
                    if photo.is_file():  # JPEGs are compressed already
                        archive.write(photo, f"labels/{photo.name}", compress_type=zipfile.ZIP_STORED)
            archive.writestr(
                "manifest.json",
                json.dumps({"app": APP, "format": FORMAT, "version": version, "schema": schema,
                            "created": date.today().isoformat()}),
            )


# --- Excel --------------------------------------------------------------------

TEXTS: dict[Lang, dict[str, Any]] = {
    "de": {
        "wines": "Weine", "bottles": "Flaschen",
        "wine_cols": ["Produzent", "Wein", "Jahrgang", "Typ", "Land", "Region", "Trauben", "Preis (CHF)",
                      "Trinkreif ab", "Trinkreif bis", "Im Keller", "Geöffnet", "Ausgetrunken",
                      "Ø Bewertung", "Bewertungen", "Notizen"],
        "bottle_cols": ["Produzent", "Wein", "Jahrgang", "Grösse (ml)", "Status", "Ort", "Erfasst am",
                        "Geöffnet am", "Ausgetrunken am", "Bewertung", "Notiz", "Bewertet von"],
        "type": {"red": "Rot", "white": "Weiss", "rose": "Rosé", "sparkling": "Schaumwein", "sweet": "Süsswein"},
        "state": {"cellar": "Im Keller", "opened": "Geöffnet", "drunk": "Ausgetrunken"},
        "rack": "Regal {rack}, Reihe {row}", "box": "Kiste {box}",
    },
    "en": {
        "wines": "Wines", "bottles": "Bottles",
        "wine_cols": ["Producer", "Wine", "Vintage", "Type", "Country", "Region", "Grapes", "Price (CHF)",
                      "Ready from", "Ready until", "In cellar", "Opened", "Drunk",
                      "Avg. rating", "Ratings", "Notes"],
        "bottle_cols": ["Producer", "Wine", "Vintage", "Size (ml)", "Status", "Place", "Added",
                        "Opened", "Finished", "Rating", "Note", "Rated by"],
        "type": {"red": "Red", "white": "White", "rose": "Rosé", "sparkling": "Sparkling", "sweet": "Sweet"},
        "state": {"cellar": "In cellar", "opened": "Opened", "drunk": "Drunk"},
        "rack": "Rack {rack}, row {row}", "box": "Box {box}",
    },
}


def _sheet(book: Workbook, title: str, header: list[str], rows: list[list[Any]], first: bool) -> None:
    sheet = book.active if first else book.create_sheet()
    assert sheet is not None
    sheet.title = title
    sheet.append(header)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        sheet.append(row)
    sheet.freeze_panes = "A2"
    for column, name in zip(sheet.columns, header, strict=False):
        longest = max([len(name), *(len(str(c.value)) for c in column if c.value is not None)])
        sheet.column_dimensions[column[0].column_letter].width = min(40, longest + 2)


def export_excel(conn: sqlite3.Connection, lang: Lang) -> bytes:
    text = TEXTS[lang]
    wines = [
        [r["producer"], r["name"], r["vintage"], text["type"][r["type"]], r["country"], r["region"],
         ", ".join(json.loads(r["grapes"])), r["price"], r["drink_from"], r["drink_until"],
         r["cellar"], r["opened"], r["drunk"],
         round(r["avg"], 1) if r["avg"] is not None else None, r["ratings"], r["notes"]]
        for r in conn.execute(
            """SELECT w.*, COUNT(b.id) FILTER (WHERE b.state = 'cellar') AS cellar,
                      COUNT(b.id) FILTER (WHERE b.state = 'opened') AS opened,
                      COUNT(b.id) FILTER (WHERE b.state = 'drunk') AS drunk,
                      AVG(b.rating) AS avg, COUNT(b.rating) AS ratings
               FROM wine w LEFT JOIN bottle b ON b.wine_id = w.id
               GROUP BY w.id ORDER BY w.producer COLLATE NOCASE, w.name COLLATE NOCASE, w.vintage"""
        )
    ]
    bottles = []
    for r in conn.execute(
        """SELECT w.producer, w.name, w.vintage, b.size_ml, b.state, r.name AS rack, b.rack_row,
                  x.name AS box, b.added_at, b.opened_at, b.rating, b.rating_note, b.rated_by,
                  (SELECT MAX(at) FROM event WHERE bottle_id = b.id AND type = 'finished') AS finished_at
           FROM bottle b JOIN wine w ON w.id = b.wine_id
           LEFT JOIN rack r ON r.id = b.rack_id LEFT JOIN box x ON x.id = b.box_id
           ORDER BY w.producer COLLATE NOCASE, w.name COLLATE NOCASE, w.vintage, b.id"""
    ):
        place = (
            text["rack"].format(rack=r["rack"], row=r["rack_row"]) if r["rack"]
            else text["box"].format(box=r["box"]) if r["box"] else ""
        )
        finished = r["finished_at"] if r["state"] == "drunk" else None
        bottles.append([r["producer"], r["name"], r["vintage"], r["size_ml"], text["state"][r["state"]], place,
                        r["added_at"], r["opened_at"], finished, r["rating"], r["rating_note"], r["rated_by"]])
    book = Workbook()
    _sheet(book, text["wines"], text["wine_cols"], wines, first=True)
    _sheet(book, text["bottles"], text["bottle_cols"], bottles, first=False)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def build_router(db: Database, ai: AiService, labels: LabelStore, version: str, is_admin: AdminCheck) -> APIRouter:
    router = APIRouter(prefix="/api", dependencies=[Depends(require_admin(is_admin))])

    @router.get("/backup")
    def backup_route() -> FileResponse:
        """Everything as one ZIP: data, label photos, AI settings (no API key)."""
        handle, name = tempfile.mkstemp(suffix=".zip")
        os.close(handle)
        target = Path(name)
        write_backup(db, labels.dir, ai, version, target)
        return FileResponse(
            target,
            media_type="application/zip",
            filename=f"weinkeller-backup-{date.today().isoformat()}.zip",
            background=BackgroundTask(target.unlink, missing_ok=True),
        )

    @router.get("/export.xlsx")
    def excel_route(lang: Lang = "de") -> Response:
        """Wines and bottles as an Excel file, column headers in the app's language."""
        with db.connect() as conn:
            data = export_excel(conn, lang)
        filename = f"{'weinkeller' if lang == 'de' else 'wine-cellar'}-{date.today().isoformat()}.xlsx"
        return Response(
            data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return router
