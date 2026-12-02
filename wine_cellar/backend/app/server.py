"""Entry point: build Settings from the environment and HA's options file.

Run inside the container with `uvicorn app.server:app`. Locally, without
Home Assistant, the same command works and the system check reports "skipped".
"""

import json
import logging
import os
from pathlib import Path

from app.ha import SUPERVISOR_CORE_API
from app.main import Settings, create_app

# App messages (e.g. failed AI calls) go to stdout, which HA shows in the app's Log tab.
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per request is too noisy

# Home Assistant's Supervisor, the only sender of Ingress requests (and their user headers).
SUPERVISOR_ADDRESS = "172.30.32.2"

OPTIONS_FILE = Path(os.environ.get("OPTIONS_FILE", "/data/options.json"))


def _options() -> dict[str, object]:
    try:
        loaded = json.loads(OPTIONS_FILE.read_text())
    except (OSError, ValueError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _int_option(options: dict[str, object], key: str, default: int) -> int:
    value = options.get(key, default)
    return value if isinstance(value, int) else default


def settings_from_env() -> Settings:
    options = _options()
    default_static = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    return Settings(
        version=os.environ.get("APP_VERSION", "dev"),
        static_dir=Path(os.environ.get("STATIC_DIR", default_static)),
        supervisor_token=os.environ.get("SUPERVISOR_TOKEN") or None,
        # Development only: point the app at a stand-in Home Assistant.
        ha_url=os.environ.get("HA_URL", SUPERVISOR_CORE_API),
        # Inside HA only the Supervisor (Ingress) may connect. With HA_URL (local development
        # against a stand-in HA) the restriction is off: never set HA_URL inside Home Assistant.
        trusted_proxy=(
            SUPERVISOR_ADDRESS
            if os.environ.get("SUPERVISOR_TOKEN") and not os.environ.get("HA_URL")
            else None
        ),
        ai_task_entity=str(options.get("ai_task_entity") or ""),
        ai_daily_limit=_int_option(options, "ai_daily_limit", 30),
        media_dir=Path(os.environ.get("MEDIA_DIR", "/media")),
        db_path=Path(os.environ.get("DB_PATH", "/data/wine_cellar.db")),
        changelog_path=Path(
            os.environ.get("CHANGELOG_FILE", Path(__file__).resolve().parents[2] / "CHANGELOG.md")
        ),
    )


app = create_app(settings_from_env())
