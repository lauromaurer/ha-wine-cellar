"""Label photos on disk, in Home Assistant's media folder so AI tasks can attach them."""

import re
import secrets
import time
from pathlib import Path

# Relative to the media folder; HA addresses it as media-source://media_source/local/<this>/...
LABELS_SUBDIR = "wine_cellar/labels"
MAX_LABEL_BYTES = 5 * 1024 * 1024
# A draft is a capture photo whose wine is not saved yet.
DRAFT_PATTERN = re.compile(r"draft-[0-9a-f]{16}\.jpg")
DRAFT_MAX_AGE_SECONDS = 24 * 3600
# A quick-capture photo waiting to be checked; kept until then, however long that takes.
CAPTURE_PATTERN = re.compile(r"capture-[0-9a-f]{16}\.jpg")


class InvalidLabel(ValueError):
    """The upload is not a JPEG image of acceptable size."""


def _validate(data: bytes) -> None:
    if len(data) > MAX_LABEL_BYTES:
        raise InvalidLabel(f"label larger than {MAX_LABEL_BYTES // 1024 // 1024} MB")
    if not (data.startswith(b"\xff\xd8\xff") and data.rstrip(b"\x00").endswith(b"\xff\xd9")):
        raise InvalidLabel("label is not a JPEG image")


class LabelStore:
    def __init__(self, media_dir: Path) -> None:
        self.dir = media_dir / LABELS_SUBDIR

    def save(self, wine_id: int, data: bytes) -> str:
        """Store a wine's JPEG; a new file name each time defeats browser caches."""
        _validate(data)
        return self._write(f"{wine_id}-{secrets.token_hex(4)}.jpg", data)

    def save_draft(self, data: bytes) -> str:
        """Store a capture photo before its wine exists. Old abandoned drafts are removed."""
        _validate(data)
        self._remove_old_drafts()
        return self._write(f"draft-{secrets.token_hex(8)}.jpg", data)

    def is_draft(self, name: str) -> bool:
        """True for an existing draft; the name pattern also rules out paths like ../x."""
        return bool(DRAFT_PATTERN.fullmatch(name)) and (self.dir / name).is_file()

    def keep_for_capture(self, draft: str) -> str | None:
        """Move a draft out of the 24-hour cleanup into a pending capture; None if unknown."""
        if not self.is_draft(draft):
            return None
        name = f"capture-{secrets.token_hex(8)}.jpg"
        (self.dir / draft).rename(self.dir / name)
        return name

    def is_capture_photo(self, name: str) -> bool:
        return bool(CAPTURE_PATTERN.fullmatch(name)) and (self.dir / name).is_file()

    def adopt(self, draft: str, wine_id: int) -> str | None:
        """Turn a draft or capture photo into the label of a saved wine; None if unknown."""
        if not (self.is_draft(draft) or self.is_capture_photo(draft)):
            return None
        name = f"{wine_id}-{secrets.token_hex(4)}.jpg"
        (self.dir / draft).rename(self.dir / name)
        return name

    def path(self, name: str) -> Path:
        return self.dir / name

    def delete(self, name: str | None) -> None:
        if name:
            (self.dir / name).unlink(missing_ok=True)

    def _write(self, name: str, data: bytes) -> str:
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / name).write_bytes(data)
        return name

    def _remove_old_drafts(self) -> None:
        cutoff = time.time() - DRAFT_MAX_AGE_SECONDS
        for draft in self.dir.glob("draft-*.jpg"):
            if draft.stat().st_mtime < cutoff:
                draft.unlink(missing_ok=True)
