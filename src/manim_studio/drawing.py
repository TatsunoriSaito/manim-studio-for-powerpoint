"""What the checks need to know about a figure, whichever library drew it.

Coordinates are in points on the paper, with the origin in the lower left corner.
"""

from __future__ import annotations

import functools
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np


class FigureError(RuntimeError):
    """The figure cannot be made as it is written."""


@dataclass
class Text:
    name: str
    line: int | None  # where the figure code makes it
    hull: np.ndarray  # convex, counter-clockwise, around the ink
    size: float | None  # points; None: cannot be told
    order: int = 0  # position among the boxes, in drawing order
    parts: list[np.ndarray] = field(default_factory=list)  # hulls of the letters of a formula
    turned: bool = False


@dataclass
class Box:
    outline: np.ndarray
    order: int  # in drawing order, like that of the texts
    opaque: bool


@dataclass
class Issue:
    level: str  # "error" or "warning"
    code: str
    message: str
    line: int | None = None


@dataclass
class Drawing:
    width: float
    height: float
    save: Callable  # (path, dpi)
    shapes: Callable  # (dpi) -> RGB picture without the texts
    everything: Callable  # (dpi) -> RGB picture
    letters: Callable  # (dpi) -> RGBA picture of the texts alone, on nothing
    texts: list[Text] = field(default_factory=list)
    boxes: list[Box] = field(default_factory=list)  # closed shapes
    strokes: list[tuple[float, str, int | None]] = field(default_factory=list)  # width, what, line
    pictures: list[tuple[float, str, int | None]] = field(default_factory=list)  # dpi, what, line
    tips: list[tuple] = field(default_factory=list)  # hull of an arrow head, its RGB, line
    outside: list[tuple[float, str, int | None]] = field(default_factory=list)  # by how much
    invisible: list[tuple[str, int | None]] = field(default_factory=list)  # what, line
    issues: list[Issue] = field(default_factory=list)  # found while drawing


def note_lines(cls: type, source: str) -> None:
    """Make every object of ``cls`` remember which line of the figure code created it."""
    original = cls.__init__

    @functools.wraps(original)  # Manim looks at the signature
    def init(self, *args, **kwargs):
        if not hasattr(self, "_studio_line"):
            frame, line = sys._getframe(1), None
            while frame and line is None:
                line = frame.f_lineno if frame.f_code.co_filename == source else None
                frame = frame.f_back
            self._studio_line = line
        original(self, *args, **kwargs)

    cls.__init__ = init


def python_warnings(caught: list, source: Path) -> list[Issue]:
    """What Python and the libraries had to say about the figure code itself."""
    return [
        Issue("warning", "python-warning", " ".join(str(w.message).split()), w.lineno)
        for w in caught
        if Path(w.filename) == source
        and not issubclass(w.category, DeprecationWarning | PendingDeprecationWarning)
    ]


def quote(text: str) -> str:
    """A text of the figure as it appears in messages."""
    text = " ".join(text.split())
    return f"“{text if len(text) <= 40 else text[:39] + '…'}”"


def convex_hull(points: np.ndarray) -> np.ndarray:
    """Counter-clockwise corners (Andrew's monotone chain)."""
    points = np.unique(np.asarray(points, float)[:, :2], axis=0)
    if len(points) < 3:
        return points

    def half(ordered):
        chain: list = []
        for p in ordered:
            while len(chain) > 1 and _cross(chain[-2], chain[-1], p) <= 0:
                chain.pop()
            chain.append(p)
        return chain[:-1]

    return np.array(half(points) + half(points[::-1]))


def _cross(o, a, b) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
