"""``manim-studio.toml``: which Manim scene becomes which part, and which code draws which figure.

    deck = "talk.pptx"              # optional; default: the presentation open in PowerPoint

    [defaults]                      # optional; each key can also be set per part
    background = "#FFFFFF"
    size = "1920x1080"

    [parts.derivative]              # "derivative" is the part's id, also inside the deck
    source = "scenes/calculus.py"
    scene = "Derivative"

    [paper]                         # optional; figures for a LaTeX paper, see docs/figures.md
    style = "ieee"

    [figures.overview]
    source = "figures/src/overview.py"
    scene = "Overview"              # or: plot = "a_matplotlib_function"
    width = "single"
    height = "4.5cm"

    [parts.overview]                # the same figure, as an animation on a slide
    figure = "overview"

The file is the only place that links source code to objects in PowerPoint. The deck itself knows
nothing but part ids, so it can be shared without revealing the repository.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path, PureWindowsPath

from .bundle import BundleError, check_id
from .style import KEYS as STYLE_KEYS
from .style import StyleError, inches, resolve

CONFIG = "manim-studio.toml"
STORE = ".manim-studio"  # rendered parts; can be deleted at any time
DEFAULTS = {"size": "1920x1080", "fps": 30, "background": "#000000", "timeout": 600}
_TYPES = {"size": str, "fps": int, "background": str, "timeout": (int, float)}
FORMATS = ("pdf", "svg", "png")
# What the checks of a figure can find (quality.py); docs/figures.md explains each one.
FINDINGS = {
    "text-overlap", "text-crossed", "text-hidden", "text-overflow", "text-tight", "text-small",
    "text-size-unknown", "low-contrast", "outside", "thin-line", "low-resolution", "empty-margin",
    "font-type3", "font-not-embedded", "font-damaged", "page-size", "missing-glyph", "layout",
    "color-only", "arrow-hidden", "bar-cut", "invisible", "python-warning",
}  # fmt: skip
PAPER = {"style": "ieee", "out": "figures", "formats": list(FORMATS), "main": ""}


class ProjectError(ValueError):
    pass


@dataclass(frozen=True)
class FigureSpec:
    """A figure of a paper. ``name`` is a Manim scene or a Matplotlib function in ``source``."""

    id: str
    source: str
    engine: str  # "manim" or "matplotlib"
    name: str
    width: float  # inches, like height
    height: float
    span: str  # "single" or "double" column, or "custom"
    look: dict  # see style.resolve
    formats: tuple[str, ...]
    inputs: tuple[str, ...]  # data files that cannot be noticed while the code runs
    allow: tuple[str, ...]  # findings that the author has decided to accept
    caption: str
    label: str
    alt: str
    timeout: float


@dataclass(frozen=True)
class PartSpec:
    id: str
    source: str  # relative to the project root, with forward slashes
    scene: str
    width: int
    height: int
    fps: int
    background: str
    timeout: float
    figure: FigureSpec | None = None  # the part is the slide version of this figure


@dataclass(frozen=True)
class Project:
    root: Path
    deck: Path | None
    parts: dict[str, PartSpec]
    figures: dict[str, FigureSpec]
    out: Path  # folder of the finished figures
    main: Path  # the LaTeX file they are included from

    @classmethod
    def find(cls, start: Path) -> Project:
        """Load the project that ``start`` belongs to, looking upwards like git does."""
        for folder in (start.resolve(), *start.resolve().parents):
            if (folder / CONFIG).is_file():
                return cls.load(folder / CONFIG)
        raise ProjectError(f"no {CONFIG} in {start} or above it")

    @classmethod
    def load(cls, file: Path) -> Project:
        try:
            data = tomllib.loads(file.read_text(encoding="utf-8"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
            raise ProjectError(f"{file}: {e}") from None
        _only(file, "the top level", data, {"deck", "defaults", "parts", "paper", "figures"})
        defaults, tables = data.get("defaults", {}), data.get("parts", {})
        if not isinstance(defaults, dict) or not isinstance(tables, dict):
            raise ProjectError(f"{file}: 'defaults' and 'parts' must be tables")
        _only(file, "[defaults]", defaults, set(DEFAULTS))
        paper, figures = _figures(file, data, defaults.get("timeout", DEFAULTS["timeout"]))
        _distinct(file, "parts", tables)
        _distinct(file, "figures", figures)
        parts = {}
        for part_id, table in tables.items():
            if not isinstance(table, dict):
                raise ProjectError(f"{file}: write parts as [parts.{part_id}] tables")
            if "figure" in table:
                parts[part_id] = _slide_version(file, part_id, defaults, table, figures)
            else:
                parts[part_id] = _part(file, part_id, {**DEFAULTS, **defaults}, table)
        deck = data.get("deck")
        if deck is not None and not isinstance(deck, str):
            raise ProjectError(f"{file}: deck must be a string")
        root = file.resolve().parent
        out, main = root / paper["out"], root / (paper["main"] or "main.tex")
        return cls(root, root / deck if deck else None, parts, figures, out, main)

    def folder(self, part_id: str) -> Path:
        return self.root / STORE / "parts" / part_id

    def select(self, ids: list[str]) -> list[PartSpec]:
        """The named parts, or all of them."""
        unknown = [i for i in ids if i not in self.parts]
        if unknown:
            known = ", ".join(self.parts) or "none"
            raise ProjectError(f"not in {CONFIG}: {', '.join(unknown)} (known parts: {known})")
        if not self.parts:
            raise ProjectError(f"{self.root / CONFIG} defines no [parts.<id>]")
        return [self.parts[i] for i in dict.fromkeys(ids or self.parts)]

    def select_figures(self, ids: list[str]) -> list[FigureSpec]:
        """The named figures, or all of them."""
        if unknown := [i for i in ids if i not in self.figures]:
            known = ", ".join(self.figures) or "none"
            raise ProjectError(f"not in {CONFIG}: {', '.join(unknown)} (known figures: {known})")
        if not self.figures:
            raise ProjectError(f"{self.root / CONFIG} defines no [figures.<id>]")
        return [self.figures[i] for i in dict.fromkeys(ids or self.figures)]


def _distinct(file: Path, name: str, ids: Iterable[str]) -> None:
    """Ids become file names, and Windows would write "A" over "a"."""
    seen: dict[str, str] = {}
    for i in ids:
        if other := seen.get(i.lower()):
            raise ProjectError(f"{file}: [{name}.{other}] and [{name}.{i}] differ only in case")
        seen[i.lower()] = i


def _only(file: Path, where: str, table: dict, allowed: set[str]) -> None:
    if extra := sorted(set(table) - allowed):
        raise ProjectError(
            f"{file}: unknown key in {where}: {', '.join(extra)} "
            f"(allowed: {', '.join(sorted(allowed))})"
        )


def _part(file: Path, part_id: str, defaults: dict, table: dict) -> PartSpec:
    where = f"[parts.{part_id}]"
    try:
        check_id(part_id)
    except BundleError as e:
        raise ProjectError(f"{file}: {e}") from None
    _only(file, where, table, {"source", "scene", *DEFAULTS})
    for key in ("source", "scene"):
        if not isinstance(table.get(key), str) or not table[key]:
            raise ProjectError(f'{file}: {where} needs {key} = "..."')
    if not table["scene"].isidentifier():
        raise ProjectError(f"{file}: {where} scene must be a class name")
    values = {**defaults, **table}
    for key, kind in _TYPES.items():
        if not isinstance(values[key], kind) or isinstance(values[key], bool):
            raise ProjectError(f"{file}: {where} has a wrong type for {key}: {values[key]!r}")
    size = re.fullmatch(r"([1-9]\d{1,4})x([1-9]\d{1,4})", values["size"])
    if not size or int(size[1]) % 2 or int(size[2]) % 2:
        raise ProjectError(f'{file}: {where} size must be even numbers like "1920x1080"')
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", values["background"]):
        raise ProjectError(f'{file}: {where} background must look like "#FFFFFF"')
    if values["fps"] <= 0 or values["timeout"] <= 0:
        raise ProjectError(f"{file}: {where} fps and timeout must be positive")
    return PartSpec(
        id=part_id,
        source=Path(table["source"]).as_posix(),
        scene=table["scene"],
        width=int(size[1]),
        height=int(size[2]),
        fps=values["fps"],
        background=values["background"].upper(),
        timeout=values["timeout"],
    )


def _slide_version(file: Path, part_id: str, defaults: dict, table: dict, figures: dict):
    """A part made from a figure: the same drawing, as large as fits into ``size``."""
    where = f"[parts.{part_id}]"
    _only(file, where, table, {"figure", *DEFAULTS})
    if not (figure := figures.get(table["figure"]) if isinstance(table["figure"], str) else None):
        known = ", ".join(figures) or "none"
        raise ProjectError(f"{file}: {where} figure must be one of [figures.<id>] ({known})")
    # Checked like any other part. Slides are usually white, and so is the figure.
    settings = {**DEFAULTS, "background": "#FFFFFF", **defaults}
    settings |= {k: v for k, v in table.items() if k != "figure"}
    part = _part(file, part_id, settings, {"source": figure.source, "scene": figure.name})
    scale = min(part.width / figure.width, part.height / figure.height)
    size = [2 * round(side * scale / 2) for side in (figure.width, figure.height)]
    return replace(part, figure=figure, width=size[0], height=size[1])


def _figures(file: Path, data: dict, timeout: float) -> tuple[dict, dict[str, FigureSpec]]:
    paper, tables = data.get("paper", {}), data.get("figures", {})
    if not isinstance(paper, dict) or not isinstance(tables, dict):
        raise ProjectError(f"{file}: 'paper' and 'figures' must be tables")
    _only(file, "[paper]", paper, {*PAPER, *STYLE_KEYS})
    settings = {k: paper.get(k, default) for k, default in PAPER.items()}
    look = {k: v for k, v in paper.items() if k in STYLE_KEYS}
    for key in ("out", "main"):
        if not isinstance(settings[key], str):
            raise ProjectError(f"{file}: [paper] {key} must be a string")
    formats = settings["formats"]
    if not isinstance(formats, list) or not formats or any(f not in FORMATS for f in formats):
        raise ProjectError(f"{file}: [paper] formats must be a list of {', '.join(FORMATS)}")
    try:
        resolve(settings["style"], look)
    except StyleError as e:
        raise ProjectError(f"{file}: [paper] {e}") from None
    figures = {}
    for figure_id, table in tables.items():
        if not isinstance(table, dict):
            raise ProjectError(f"{file}: write figures as [figures.{figure_id}] tables")
        figures[figure_id] = _figure(file, figure_id, table, settings, look, timeout)
    return settings, figures


def _figure(file, figure_id: str, table: dict, paper: dict, look: dict, timeout) -> FigureSpec:
    where = f"[figures.{figure_id}]"
    try:
        check_id(figure_id)
    except BundleError as e:
        raise ProjectError(f"{file}: {str(e).replace('part id', 'figure id')}") from None
    texts, lists = {"caption", "label", "alt"}, {"inputs", "allow"}
    own = {"source", "scene", "plot", "width", "height", "timeout", *texts, *lists}
    _only(file, where, table, own | STYLE_KEYS)
    if ("scene" in table) == ("plot" in table):
        raise ProjectError(f'{file}: {where} needs scene = "..." (Manim) or plot = "..."')
    engine, name = ("manim", table["scene"]) if "scene" in table else ("matplotlib", table["plot"])
    if not isinstance(name, str) or not name.isidentifier():
        raise ProjectError(f"{file}: {where} {'scene' if engine == 'manim' else 'plot'} must be "
                           "the name of a class or function")  # fmt: skip
    if not isinstance(table.get("source"), str) or not table["source"]:
        raise ProjectError(f'{file}: {where} needs source = "..."')
    if any(not isinstance(table.get(key, ""), str) for key in texts):
        raise ProjectError(f"{file}: {where} caption, label and alt must be strings")
    for key in lists:
        value = table.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise ProjectError(f"{file}: {where} {key} must be a list of strings")
    # Windows rules know both "C:/a" and "/a", so the answer is the same on every system.
    if any(PureWindowsPath(p).anchor for p in [table["source"], *table.get("inputs", [])]):
        # They are written into a record that is shared with others.
        raise ProjectError(f"{file}: {where} source and inputs must be relative to this folder")
    if unknown := set(table.get("allow", [])) - FINDINGS:
        raise ProjectError(
            f"{file}: {where} allow has unknown findings: {', '.join(sorted(unknown))} "
            f"(known: {', '.join(sorted(FINDINGS))})"
        )
    timeout = table.get("timeout", timeout)
    if type(timeout) not in (int, float) or timeout <= 0:
        raise ProjectError(f"{file}: {where} timeout must be a positive number")
    try:
        style = resolve(paper["style"], look, {k: v for k, v in table.items() if k in STYLE_KEYS})
        span = table.get("width", "single")
        if span == "double" and not style["double"]:
            raise StyleError(f'{style["style"]} has a single column; use width = "single"')
        width = style[span] if span in ("single", "double") else inches(span)
        if "height" not in table:
            raise StyleError('height is missing; e.g. height = "5cm"')
        height = inches(table["height"])
    except StyleError as e:
        raise ProjectError(f"{file}: {where} {e}") from None
    return FigureSpec(
        id=figure_id,
        source=Path(table["source"]).as_posix(),
        engine=engine,
        name=name,
        width=width,
        height=height,
        span=span if span in ("single", "double") else "custom",
        look=style,
        formats=tuple(f for f in FORMATS if f in paper["formats"]),
        inputs=tuple(Path(p).as_posix() for p in table.get("inputs", [])),
        allow=tuple(table.get("allow", [])),
        caption=table.get("caption", ""),
        label=table.get("label", f"fig:{figure_id}"),
        alt=table.get("alt", ""),
        timeout=timeout,
    )
