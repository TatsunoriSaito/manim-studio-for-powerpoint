"""Child process of figures.py: runs the code of one figure, writes its files and checks them."""

from __future__ import annotations

import ast
import json
import sys
import tempfile
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

from . import figure
from .worker import InputRecorder, explain_missing_latex, load


def set_style(spec: dict, background: str = "#FFFFFF"):
    """Fill in ``figure.style`` before the user's code sees it; return the module that draws."""
    if spec["engine"] == "manim":
        from . import manim_figure as backend
    else:
        from . import plot_figure as backend
    from .color import lightness

    look, margin = spec["look"], 2 * spec["look"]["margin"] / 72
    shade = lightness([int(background[i : i + 2], 16) for i in (1, 3, 5)])
    values = {
        "width": spec["width"] - margin,
        "height": spec["height"] - margin,
        "font": backend.pick_font(look),
        "font_size": look["font_size"],
        "small_size": look["small_size"],
        "line_width": look["line_width"],
        "ink": "#000000" if shade > 50 else "#FFFFFF",
        "background": background,
        "colors": look["colors"],
    }
    for key, value in values.items():
        setattr(figure.style, key, value)
    return backend


def main() -> None:
    job = json.loads(sys.argv[1])
    root, out = Path(job["root"]), Path(job["out"])
    source = (root / job["source"]).resolve()
    recorder = InputRecorder(root, source)

    from .drawing import FigureError
    from .quality import check

    try:
        backend = set_style(job)
        if job["engine"] == "matplotlib":
            recorder.ignored |= backend.own_folders()
            drawing = backend.draw(root, source, job["name"], job, load)
        else:
            with tempfile.TemporaryDirectory() as media, explain_missing_latex():
                recorder.ignored.add(Path(media).resolve())
                drawing = backend.draw(root, source, job["name"], Path(media), job, load)
        inputs = recorder.result()  # before our own files are written and read
        for kind in {"pdf", *job["formats"]}:  # the checks need the PDF
            drawing.save(out / f"{job['id']}.{kind}", job["look"]["dpi"])
        issues = check(drawing, job["look"], out / f"{job['id']}.pdf")
        for issue in issues:
            issue.line = issue.line or _definition(source, job["name"])
    except FigureError as e:
        sys.exit(str(e))
    except ModuleNotFoundError as e:
        if e.name not in ("matplotlib", "pypdf"):
            raise
        sys.exit(f"figures need the package {e.name}; see docs/installation.md")
    result = {
        "font": figure.style.font,
        "versions": {name: version(name) for name in _LIBRARIES[job["engine"]]},
        "inputs": inputs,
        "issues": [asdict(issue) for issue in issues],
    }
    (out / "result.json").write_text(json.dumps(result), encoding="utf-8")


def _definition(source: Path, name: str) -> int:
    nodes = ast.parse(source.read_bytes()).body
    return next((n.lineno for n in nodes if getattr(n, "name", None) == name), 1)


_LIBRARIES = {"manim": ("manim", "pycairo"), "matplotlib": ("matplotlib", "numpy")}


if __name__ == "__main__":
    main()
