"""Makes the figures of a paper and remembers what each one was made from.

The files go to the project's figure folder, next to a record that belongs into version control:
for every figure the source code, the data it read, the style, the versions and the findings of
the checks. The record says whether a figure is up to date, and whether somebody edited it.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

from .freshness import FIGURE_REVISION, file_digest, library_version, scene_digest
from .project import CONFIG, FigureSpec, Project
from .render import RenderError, run_worker, store

RECORD = "manim-studio.json"
SCHEMA = 1
TODO = "% TODO: {}\n  "  # a comment, so that LaTeX still runs


@contextlib.contextmanager
def _locked(project: Project):
    """One writer at a time in the figure folder, also among several runs of manim-studio."""
    with (store(project) / "figures.lock").open("a+b") as file:
        if os.name == "nt":
            import msvcrt

            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(file, fcntl.LOCK_EX)
            yield


def recipe(project: Project, spec: FigureSpec) -> dict:
    """Everything but the data that decides what the files look like."""
    return {
        "source": spec.source,
        spec.engine: spec.name,
        "code": scene_digest((project.root / spec.source).read_bytes(), spec.name),
        "width": round(spec.width, 4),
        "height": round(spec.height, 4),
        "style": spec.look,
        "library": f"{spec.engine} {library_version(spec.engine)}",
        "revision": FIGURE_REVISION,
    }


def outputs(project: Project, spec: FigureSpec) -> dict[str, Path]:
    """Name in the record -> file."""
    files = [project.out / f"{spec.id}.{kind}" for kind in spec.formats]
    return {f.name: f for f in files}


def load_record(project: Project) -> dict:
    file = project.out / RECORD
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
        if data["schema"] == SCHEMA and isinstance(data["figures"], dict):
            return data["figures"]
    except FileNotFoundError:
        return {}
    except (ValueError, KeyError, TypeError):
        pass
    raise RenderError(
        f"{file} is damaged or was written by another version; delete it and make all figures "
        "again with --force"
    )


def why_stale(project: Project, spec: FigureSpec, entry: dict | None) -> str | None:
    """A short reason, or None if the files are still what the code would give."""
    if not (project.root / spec.source).is_file():
        return f"{spec.source} is missing"
    if not entry:
        return "not made yet"
    old = entry["recipe"]
    for key, value in recipe(project, spec).items():
        if old.get(key) != value:
            return {
                "code": "figure code changed",
                "revision": "manim-studio was updated",
                "library": f"{old.get(key)} was used, {value} is installed",
            }.get(key, f"{key} changed")
    inputs = entry["inputs"]
    for path, digest in inputs.items():
        if file_digest(project.root / path) != digest:
            return f"{path} changed"
    if missing := [path for path in spec.inputs if path not in inputs]:
        return f"{missing[0]} was added to the inputs"
    for name, file in outputs(project, spec).items():
        if not file.is_file():
            return f"{name} is missing"
        if entry["outputs"].get(name) != file_digest(file):
            return f"{name} was edited or replaced"
    return None


def foreign_files(project: Project, spec: FigureSpec, entry: dict | None) -> list[str]:
    """Files in the way that this tool did not write, or that were edited since."""
    known = entry["outputs"] if entry else {}
    return [
        name
        for name, file in outputs(project, spec).items()
        if file.exists() and known.get(name) != file_digest(file)
    ]


def refuse_foreign_files(project: Project, spec: FigureSpec, entry: dict | None) -> None:
    if foreign := foreign_files(project, spec, entry):
        raise RenderError(
            f"{', '.join(str(project.out / name) for name in foreign)}: not made by "
            "manim-studio, or edited since. Move it away, or replace it with --force"
        )


def make(project: Project, spec: FigureSpec, force: bool = False) -> dict:
    """Run the figure's code in a child process and put its files in place."""
    if not (project.root / spec.source).is_file():
        raise RenderError(f"no such file: {project.root / spec.source}")
    if missing := [p for p in spec.inputs if not (project.root / p).is_file()]:
        raise RenderError(f"no such input: {', '.join(missing)}")
    made_from = recipe(project, spec)  # before the code runs; it may be edited meanwhile
    declared = {path: file_digest(project.root / path) for path in spec.inputs}
    with tempfile.TemporaryDirectory(prefix="figure-", dir=store(project)) as tmp:
        job = {**asdict(spec), "root": str(project.root), "out": tmp}
        command = [sys.executable, "-m", "manim_studio.figure_worker", json.dumps(job)]
        # Sets of strings have another order in every process, unless this is fixed.
        fixed = {"PYTHONHASHSEED": "0"}
        run_worker(command, cwd=project.root, timeout=spec.timeout, env=fixed)
        result = json.loads((Path(tmp) / "result.json").read_text(encoding="utf-8"))
        files = outputs(project, spec)
        entry = {
            "recipe": made_from,
            "font": result["font"],
            "versions": result["versions"],
            "inputs": dict(sorted({**result["inputs"], **declared}.items())),
            "outputs": {name: file_digest(Path(tmp) / name) for name in files},
            "issues": result["issues"],
        }
        with _locked(project):
            record = load_record(project)
            if not force:  # somebody may have edited them while this was running
                refuse_foreign_files(project, spec, record.get(spec.id))
            project.out.mkdir(parents=True, exist_ok=True)
            for name, file in files.items():
                _replace(file, (Path(tmp) / name).read_bytes())
            record[spec.id] = entry
            data = {"schema": SCHEMA, "figures": dict(sorted(record.items()))}
            text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
            _replace(project.out / RECORD, text.encode())
    return entry


def _replace(file: Path, content: bytes) -> None:
    """Never leave half a file behind: LaTeX may be watching the folder."""
    part = file.with_name(f".{file.name}.part")
    part.write_bytes(content)
    os.replace(part, file)


def findings(spec: FigureSpec, entry: dict) -> list[dict]:
    """The findings of the checks, with those that the author accepts marked as such."""
    return [
        {**issue, "level": "allowed" if issue["code"] in spec.allow else issue["level"]}
        for issue in entry["issues"]
    ]


def _plain(text: str) -> str:
    """Any text, so that LaTeX prints it as it is."""
    words = {"\\": r"\textbackslash{}", "^": r"\textasciicircum{}", "~": r"\textasciitilde{}"}
    return re.sub(r"[\\{}$&#_%^~]", lambda m: words.get(m[0], "\\" + m[0]), text)


def latex(project: Project, spec: FigureSpec) -> str:
    """The code that includes the figure, in the size that it was made for."""
    kinds = [k for k in ("pdf", "png") if k in spec.formats]
    if not kinds:
        raise RenderError(f"{spec.id}: LaTeX needs a PDF or PNG file; see formats in {CONFIG}")
    file = os.path.relpath(project.out / f"{spec.id}.{kinds[0]}", project.main.parent)
    wide = spec.span == "double" or (
        spec.span == "custom" and spec.look["double"] and spec.width > 1.01 * spec.look["single"]
    )
    environment = "figure*" if wide else "figure"
    # The widths are those of the class, so this does not scale the figure.
    option = {"single": r"[width=\columnwidth]", "double": r"[width=\textwidth]"}.get(spec.span, "")
    # A caption is LaTeX, but nobody wants a % in it to hide the rest of the line.
    caption = re.sub(r"(?<!\\)((?:\\\\)*)%", r"\1\%", spec.caption)
    lines = [
        rf"\begin{{{environment}}}[t]",
        r"  \centering",
        rf"  \includegraphics{option}{{{Path(file).as_posix()}}}",
        rf"  \caption{{{caption or TODO.format('write the caption')}}}",
    ]
    if spec.look["style"].startswith("acm"):
        text = _plain(spec.alt) or TODO.format("describe the figure for readers who cannot see it")
        lines.append(rf"  \Description{{{text}}}")
    lines += [rf"  \label{{{spec.label}}}", rf"\end{{{environment}}}"]
    return "\n".join(lines) + "\n"
