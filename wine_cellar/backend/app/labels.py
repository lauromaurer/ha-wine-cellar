"""Label photos on disk, in Home Assistant's media folder so AI tasks can attach them."""

import secrets
from pathlib import Path

# Relative to the media folder; HA addresses it as media-source://media_source/local/<this>/...
LABELS_SUBDIR = "wine_cellar/labels"
MAX_LABEL_BYTES = 5 * 1024 * 1024


class InvalidLabel(ValueError):
    """The upload is not a JPEG image of acceptable size."""


class LabelStore:
    def __init__(self, media_dir: Path) -> None:
        self.dir = media_dir / LABELS_SUBDIR

    def save(self, wine_id: int, data: bytes) -> str:
        """Store a JPEG and return its file name. A new name each time defeats browser caches."""
        if len(data) > MAX_LABEL_BYTES:
            raise InvalidLabel(f"label larger than {MAX_LABEL_BYTES // 1024 // 1024} MB")
        if not (data.startswith(b"\xff\xd8\xff") and data.rstrip(b"\x00").endswith(b"\xff\xd9")):
            raise InvalidLabel("label is not a JPEG image")
        self.dir.mkdir(parents=True, exist_ok=True)
        name = f"{wine_id}-{secrets.token_hex(4)}.jpg"
        (self.dir / name).write_bytes(data)
        return name

    def path(self, name: str) -> Path:
        return self.dir / name

    def delete(self, name: str | None) -> None:
        if name:
            (self.dir / name).unlink(missing_ok=True)
