"""SQLite access: open a connection and bring the schema up to date (ADR 0002)."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            _migrate(conn)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """One connection per unit of work; commits on success, rolls back on error."""
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        # SQLite's own LIKE/lower() only fold ASCII; fold() also handles Ö, ü, é ...
        conn.create_function("fold", 1, _fold, deterministic=True)
        try:
            with conn:
                yield conn
        finally:
            conn.close()


def _fold(value: str | None) -> str | None:
    return value.casefold() if value is not None else None


def _migrate(conn: sqlite3.Connection) -> None:
    """Apply migrations/NNN_*.sql newer than the stored PRAGMA user_version."""
    current: int = conn.execute("PRAGMA user_version").fetchone()[0]
    for script in sorted(MIGRATIONS_DIR.glob("*.sql")):
        number = int(script.name.split("_", 1)[0])
        if number > current:
            conn.executescript(script.read_text())
            conn.execute(f"PRAGMA user_version = {number}")
