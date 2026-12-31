"""What the tool can do, independent of any user interface.

The command line is a thin layer over these functions; the Claude Code skill and the PowerPoint
add-in in turn use the command line. They return plain dicts and raise ``EngineError`` (or a more
specific error from the modules below, see ``ERRORS``).
"""

from __future__ import annotations

import os
import shutil
import sys
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import __version__, bridge, figures
from .bundle import MANIFEST, Bundle, BundleError
from .freshness import library_version, why_stale
from .powerpoint import OpenDeck, PowerPointError
from .project import FigureSpec, PartSpec, Project, ProjectError
from .render import RenderError, cancel_all, store
from .render import render as render_part


class EngineError(RuntimeError):
    pass


ERRORS = (EngineError, BundleError, PowerPointError, ProjectError, RenderError)
Progress = Callable[[str], None]
Deck = Path | OpenDeck | None  # None: the one named in the project, else the one in front


def render(
    project: Project,
    ids: Iterable[str] = (),
    *,
    force: bool = False,
    jobs: int | None = None,
    progress: Progress = lambda message: None,
) -> dict:
    """Render the parts that are out of date. Runs the code of their scenes."""
    specs = project.select(list(ids))
    reasons = {spec.id: why_stale(project, spec) or ("forced" if force else None) for spec in specs}
    stale = [spec for spec in specs if reasons[spec.id]]
    rendered, failed = [], []

    def work(spec: PartSpec) -> None:
        progress(f"rendering {spec.id} ({reasons[spec.id]})")
        start = time.monotonic()
        try:
            bundle = render_part(project, spec)
        except (RenderError, BundleError) as e:
            failed.append(f"{spec.id}: {e}")
        else:
            seconds = round(time.monotonic() - start, 1)
            row = {"part": spec.id, "reason": reasons[spec.id], "steps": len(bundle.steps)}
            rendered.append({**row, "seconds": seconds})

    _in_parallel(work, stale, jobs)
    if failed:
        done = f"\n(rendered without problems: {len(rendered)})" if rendered else ""
        raise EngineError("\n\n".join(sorted(failed)) + done)
    order = [spec.id for spec in specs]
    return {
        "rendered": sorted(rendered, key=lambda row: order.index(row["part"])),
        "unchanged": [i for i in order if not reasons[i]],
    }


def _in_parallel(work: Callable, specs: list, jobs: int | None) -> None:
    # Manim uses about one core per scene; leave the rest of the computer to the user.
    with ThreadPoolExecutor(jobs or min(4, max(1, (os.cpu_count() or 2) // 2))) as pool:
        try:
            list(pool.map(work, specs))
        except BaseException:  # Ctrl+C: do not wait for the scenes that are being rendered
            pool.shutdown(wait=False, cancel_futures=True)
            cancel_all()
            raise


def figure(
    project: Project,
    ids: Iterable[str] = (),
    *,
    force: bool = False,
    jobs: int | None = None,
    progress: Progress = lambda message: None,
) -> dict:
    """Make the figures that are out of date, and report what the checks found in all of them."""
    specs = project.select_figures(list(ids))
    record = figures.load_record(project)
    reasons = {}
    for spec in specs:
        entry = record.get(spec.id)
        reasons[spec.id] = figures.why_stale(project, spec, entry) or ("forced" if force else None)
        if not force:
            figures.refuse_foreign_files(project, spec, entry)
    made, failed = [], []

    def work(spec: FigureSpec) -> None:
        progress(f"making {spec.id} ({reasons[spec.id]})")
        start = time.monotonic()
        try:
            figures.make(project, spec, force)
        except (RenderError, OSError) as e:
            failed.append(f"{spec.id}: {e}")
        else:
            seconds = round(time.monotonic() - start, 1)
            made.append({"figure": spec.id, "reason": reasons[spec.id], "seconds": seconds})

    _in_parallel(work, [spec for spec in specs if reasons[spec.id]], jobs)
    if failed:
        done = f"\n(the others were made: {len(made)})" if made else ""
        raise EngineError("\n\n".join(sorted(failed)) + done)
    record = figures.load_record(project)
    order = [spec.id for spec in specs]
    rows = [
        {
            "figure": spec.id,
            "source": spec.source,
            "files": [str(file) for file in figures.outputs(project, spec).values()],
            "read": [path for path, digest in record[spec.id]["inputs"].items() if digest],
            "findings": figures.findings(spec, record[spec.id]),
        }
        for spec in specs
    ]
    levels = [finding["level"] for row in rows for finding in row["findings"]]
    return {
        "made": sorted(made, key=lambda row: order.index(row["figure"])),
        "unchanged": [i for i in order if not reasons[i]],
        "figures": rows,
        "errors": levels.count("error"),
        "warnings": levels.count("warning"),
        "allowed": levels.count("allowed"),
    }


def latex(project: Project, ids: Iterable[str] = ()) -> dict:
    """The LaTeX code that includes the figures. Runs none of their code."""
    specs = project.select_figures(list(ids))
    record = figures.load_record(project)
    stale = {spec.id: figures.why_stale(project, spec, record.get(spec.id)) for spec in specs}
    return {
        "code": {spec.id: figures.latex(project, spec) for spec in specs},
        "notes": [f"{i} needs making: {reason}" for i, reason in stale.items() if reason],
    }


def sync(
    project: Project,
    ids: Iterable[str] = (),
    *,
    deck: Deck = None,
    force: bool = False,
    jobs: int | None = None,
    progress: Progress = lambda message: None,
) -> dict:
    """Bring a deck up to date with the source code: render what changed, then replace it.

    The deck is touched only if everything could be rendered.
    """
    deck = _deck(project, deck)
    specs = project.select(list(ids))
    result = render(project, ids, force=force, jobs=jobs, progress=progress)
    progress("updating PowerPoint")
    folders = {spec.id: project.folder(spec.id) for spec in specs}
    answer = bridge.call("update", deck, folders, force=force)
    placed = {row["part"] for row in answer["updated"] + answer["current"]}
    other = [row for row in answer.pop("other") if row["part"] not in project.parts]
    return {
        **result,
        **answer,
        "not_placed": [spec.id for spec in specs if spec.id not in placed],
        "not_in_project": other,
    }


def insert(
    project: Project | None,
    part: str,
    *,
    deck: Deck = None,
    slide: int | None = None,
    left: float | None = None,
    top: float | None = None,
    width: float | None = None,
    progress: Progress = lambda message: None,
) -> dict:
    """Insert a part of the project, or any rendered part folder. Renders the former if needed."""
    deck = _deck(project, deck)
    if project and part in project.parts:
        result = render(project, [part], progress=progress)
        folder = project.folder(part)
    elif (Path(part) / MANIFEST).is_file():
        result, folder = {}, Path(part)
    else:
        known = ", ".join(project.parts) if project else "no project here"
        raise EngineError(f"{part} is neither a part of the project ({known}) nor a part folder")
    place = {"slide_index": slide, "left": left, "top": top, "width": width}
    progress("updating PowerPoint")
    return {**result, **bridge.call("insert", deck, {Bundle.load(folder).id: folder}, **place)}


def status(project: Project, *, deck: Deck = None) -> dict:
    """Which parts are out of date, and where they are used. Changes nothing, runs no scene."""
    parts = []
    for spec in project.parts.values():
        row = {"part": spec.id, "source": spec.source, "scene": spec.scene}
        parts.append({**row, "render_needed": why_stale(project, spec)})
    result = {"project": str(project.root), "parts": parts, "deck": None, "open": None}
    result |= {"not_in_project": [], "warnings": [], "figures": _figure_status(project)}
    if not parts and project.figures:
        return result  # a paper without slides
    try:
        answer = bridge.call("listing", _deck(project, deck), {})
    except (EngineError, PowerPointError) as e:
        result["warnings"].append(f"could not look into the presentation: {e}")
        return result
    for row in parts:
        found = [p for p in answer["parts"] if p["part"] == row["part"]]
        row["slides"] = [p["slide"] for p in found]
        row["update_needed"] = bool(found) and (
            bool(row["render_needed"]) or any(p["content"] != _content(project, row) for p in found)
        )
    result["deck"], result["open"] = answer["deck"], answer["open"]
    result["not_in_project"] = [p for p in answer["parts"] if p["part"] not in project.parts]
    result["warnings"] += answer["warnings"]
    return result


def _figure_status(project: Project) -> list[dict]:
    rows, record = [], figures.load_record(project) if project.figures else {}
    for spec in project.figures.values():
        entry = record.get(spec.id)
        levels = [f["level"] for f in figures.findings(spec, entry)] if entry else []
        rows.append(
            {
                "figure": spec.id,
                "source": spec.source,
                "name": spec.name,
                "making_needed": figures.why_stale(project, spec, entry),
                "errors": levels.count("error"),
                "warnings": levels.count("warning"),
            }
        )
    return rows


def preview(project: Project, slides: Iterable[int] = (), *, deck: Deck = None) -> dict:
    """Pictures of the slides, to check the layout without looking at PowerPoint."""
    deck = _deck(project, deck)
    out = store(project) / "preview"
    out.mkdir(exist_ok=True)
    for old in out.glob("slide_*.png"):
        old.unlink()
    answer = bridge.call("preview", deck, {"out": out}, slides=list(slides))
    return {"deck": answer["deck"], "files": [str(out / name) for name in answer["files"].values()]}


def addin(action: str) -> dict:
    """Install or remove the PowerPoint add-in, for the current Windows user."""
    return bridge.call(f"{action} addin", None, {})


def doctor() -> dict:
    """Is everything there that rendering, figures and PowerPoint need? Changes nothing."""
    rows = []

    def row(name: str, found: str | None, needed_for: str, hint: str, optional=False) -> None:
        state = "ok" if found else "optional" if optional else "missing"
        rows.append({"name": name, "state": state, "found": found or hint, "for": needed_for})

    def package(name: str, needed_for: str, optional=False) -> None:
        found = library_version(name)
        hint = 'not installed; see docs/installation.md ("render" extra)'
        row(name, None if found == "missing" else found, needed_for, hint, optional)

    package("manim", "rendering")
    latex = [tool for tool in ("latex", "dvisvgm") if not shutil.which(tool)]
    row("LaTeX", None if latex else shutil.which("latex"), "Tex and MathTex",
        f"not found: {', '.join(latex)}", optional=True)  # fmt: skip
    for name in ("matplotlib", "pypdf"):
        package(name, "figures for papers", optional=True)
    try:
        windows = bridge.call("check", None, {})
    except PowerPointError as e:
        row("PowerPoint", None, "insert, sync, preview, addin", str(e))
    else:
        python = windows["pywin32"] and f"{windows['pywin32']}, Python {windows['python']}"
        hint = f"not installed in the Windows Python {windows['python']}; pip install pywin32"
        row("pywin32", python, "insert, sync, preview, addin", hint)
        program = " ".join(filter(None, (windows["powerpoint"], windows["platform"])))
        row("PowerPoint", program, "insert, sync, preview, addin", "no desktop PowerPoint found")
    if library_version("manim-studio") != "missing":
        # An unrelated package with the same module and command; whichever came last has won.
        row("name clash", None, "this command", "the PyPI package manim-studio (another project) "
            "is installed here, too. Use an environment of its own")  # fmt: skip
    return {
        "version": __version__,
        "python": sys.version.split()[0],
        "system": "WSL" if os.environ.get("WSL_DISTRO_NAME") else sys.platform,
        "checks": rows,
    }


def _content(project: Project, row: dict) -> str:
    return Bundle.load(project.folder(row["part"])).content


def _deck(project: Project | None, deck: Deck) -> Deck:
    """The deck to use; None stands for the presentation in front. Fails before any rendering."""
    deck = deck or (project.deck if project else None)
    if isinstance(deck, Path) and not deck.is_file():
        raise EngineError(f"no such presentation: {deck}")
    return deck
