"""A *bundle* is the folder that carries one rendered animation part.

It is the only contract between the renderer (which runs user code and needs Manim) and the
PowerPoint side (which needs neither).
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

SCHEMA = 2
MANIFEST = "manifest.json"
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")


class BundleError(ValueError):
    pass


@dataclass(frozen=True)
class Step:
    """One click: a clip and the image shown in the instant before it starts."""

    name: str
    clip: str
    poster: str
    duration: float


@dataclass(frozen=True)
class Bundle:
    folder: Path
    id: str
    scene: str
    width: int
    height: int
    steps: tuple[Step, ...]
    still: str
    content: str  # digest of what is shown; decides whether a deck is up to date
    recipe: dict  # what it was made from, see freshness.py
    inputs: dict[str, str | None]  # project files the scene read: path -> digest

    def path(self, name: str) -> Path:
        return self.folder / name

    def save(self) -> None:
        data = asdict(self)
        del data["folder"]
        text = json.dumps({"schema": SCHEMA, **data}, ensure_ascii=False, indent=2)
        (self.folder / MANIFEST).write_text(text + "\n", encoding="utf-8")

    @classmethod
    def load(cls, folder: Path) -> Bundle:
        try:
            data = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
        except (FileNotFoundError, NotADirectoryError):
            raise BundleError(f"{folder} is not a part: {MANIFEST} is missing") from None
        except ValueError as e:
            raise BundleError(f"{folder / MANIFEST} is not valid JSON: {e}") from None
        if not isinstance(data, dict) or data.pop("schema", None) != SCHEMA:
            raise BundleError(f"{folder / MANIFEST}: unsupported schema (expected {SCHEMA})")
        try:
            steps = tuple(Step(**s) for s in data.pop("steps"))
            bundle = cls(folder=folder, steps=steps, **data)
        except (KeyError, TypeError) as e:
            raise BundleError(f"{folder / MANIFEST}: malformed manifest: {e}") from None
        bundle._check()
        return bundle

    def _check(self) -> None:
        check_id(self.id)
        if not self.steps:
            raise BundleError(f"{self.folder}: a part needs at least one step")
        # Bundles are meant to be shared, so a manifest must not reach outside its own folder.
        for name in (self.still, *(n for s in self.steps for n in (s.clip, s.poster))):
            if name != Path(name).name or "\\" in name or name in ("", ".", ".."):
                raise BundleError(f"{self.folder}: illegal file name in manifest: {name!r}")
            if not self.path(name).is_file():
                raise BundleError(f"{self.folder}: missing file {name}")
            # PowerPoint inserts a damaged picture without any error, so look before it does.
            with self.path(name).open("rb") as f:
                head = f.read(8)
            if not (head == b"\x89PNG\r\n\x1a\n" or head[4:] == b"ftyp"):
                raise BundleError(f"{self.folder}: {name} is not a PNG or MP4 file")


def check_id(part_id: str) -> str:
    if not _ID.fullmatch(part_id):
        raise BundleError(f"invalid part id {part_id!r}: use letters, digits, '.', '_' and '-'")
    return part_id
