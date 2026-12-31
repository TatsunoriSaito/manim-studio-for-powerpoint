"""Command line: a thin layer over engine.py. Results go to stdout, progress to stderr."""

from __future__ import annotations

import argparse
import json
import signal
import sys
from pathlib import Path

from . import __version__, engine
from .bridge import local_path
from .powerpoint import OpenDeck, PowerPointError
from .project import CONFIG, Project, ProjectError

ABOUT = "manim-studio-for-powerpoint "
EXAMPLE = f"""\
{CONFIG}, in this folder or above it:

  deck = "talk.pptx"            # default: the presentation open in PowerPoint
  [defaults]                    # optional: background, size, fps, timeout
  background = "#FFFFFF"        # like the slide; the default is black
  [parts.derivative]            # the id of the part; can also have the keys above
  source = "scenes/calculus.py"
  scene = "Derivative"
  size = "1320x1080"            # the scene is always 8 units high; the width follows

  [paper]                       # optional: figures for a LaTeX paper
  style = "ieee"                # sets column widths, fonts and sizes
  [figures.overview]
  source = "figures/src/overview.py"
  scene = "Overview"            # or plot = "a_matplotlib_function"
  width = "single"              # or "double", or a length
  height = "4.5cm"
  [parts.overview]              # the same figure as an animation on a slide
  figure = "overview"

Every self.next_section() in the scene starts a new click. A part is invisible until its first
click, and shows its final state in PDFs and previews.
"""


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="manim-studio",
        description=f"Manim scenes as replaceable parts of a PowerPoint deck, and figures for "
        f"papers. Both are listed in {CONFIG}. This runs their Python code: only use files you "
        "trust.",
        epilog=EXAMPLE,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--version", action="version", version=f"manim-studio-for-powerpoint {__version__}"
    )
    commands = p.add_subparsers(dest="command", required=True)
    sync = commands.add_parser("sync", help="render what changed and replace it in the deck")
    render = commands.add_parser("render", help="render what changed; does not need PowerPoint")
    insert = commands.add_parser("insert", help="put a part on a slide")
    status = commands.add_parser("status", help="show what is out of date; changes nothing")
    preview = commands.add_parser("preview", help="save slides as pictures, to check the layout")
    addin = commands.add_parser("addin", help="a ribbon tab in PowerPoint for all of this")
    figure = commands.add_parser(
        "figure",
        help="make the figures of a paper that changed, and check all of them",
        description="Exit code 3: the figures were made, but the checks found errors.",
    )
    latex = commands.add_parser("latex", help="print the LaTeX code that includes the figures")
    doctor = commands.add_parser("doctor", help="check what is installed; changes nothing")

    for c in (sync, render):
        c.add_argument("parts", nargs="*", metavar="PART", help="default: all")
        c.add_argument("--force", action="store_true", help="even if nothing has changed")
        c.add_argument("--jobs", type=_positive, help="scenes to render at the same time")
    for c in (figure, latex):
        c.add_argument("figures", nargs="*", metavar="FIGURE", help="default: all")
    figure.add_argument("--force", action="store_true", help="even if unchanged or edited by hand")
    figure.add_argument("--jobs", type=_positive, help="figures to make at the same time")
    insert.add_argument("part", help="part id, or the folder of a rendered part")
    insert.add_argument("--slide", type=int, help="1-based (default: the slide being edited)")
    for name in ("left", "top", "width"):
        insert.add_argument(
            f"--{name}",
            type=float,
            help="points; a 16:9 slide has 960x540 (default: centred, 60 %% of the slide wide)",
        )
    addin.add_argument("action", choices=["install", "remove"], help="for this Windows user")
    for c in (addin, doctor):
        c.add_argument("--json", action="store_true", help="machine-readable result")
    preview.add_argument("slides", nargs="*", type=_positive, metavar="SLIDE", help="default: all")
    for c in (sync, insert, status, preview):
        deck = c.add_mutually_exclusive_group()
        deck.add_argument("--deck", type=_path, help=f"PPTX file (default: see {CONFIG})")
        deck.add_argument(
            "--open",
            type=OpenDeck,
            dest="deck",
            metavar="NAME",
            help="a presentation open in PowerPoint, by its full name; used by the add-in",
        )
    for c in (sync, render, insert, status, preview, figure, latex):
        c.add_argument("--project", type=_path, default=Path(), help="folder (default: this one)")
        c.add_argument("--json", action="store_true", help="machine-readable result")
    return p


def _positive(text: str) -> int:
    if (number := int(text)) < 1:
        raise ValueError
    return number


def _path(text: str) -> Path:
    try:
        return local_path(text)
    except PowerPointError as e:
        raise argparse.ArgumentTypeError(str(e)) from None


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    # Like Ctrl+C, so that no scene keeps running when the terminal or the add-in goes away.
    for name in ("SIGTERM", "SIGHUP"):
        number = getattr(signal, name, None)
        if number and signal.getsignal(number) == signal.SIG_DFL:
            signal.signal(number, signal.default_int_handler)
    try:
        result = _run(args)
    except engine.ERRORS as e:
        if args.json:
            print(json.dumps({"error": str(e), "kind": type(e).__name__}, ensure_ascii=False))
        else:
            print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("cancelled; the presentation was not changed", file=sys.stderr)
        return 130
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("\n".join(_readable(args.command, result)))
    if args.command == "doctor":
        return int(any(row["state"] == "missing" for row in result["checks"]))
    return 3 if args.command == "figure" and result["errors"] else 0


def _run(args) -> dict:
    def progress(message: str) -> None:
        print(message, file=sys.stderr, flush=True)

    if args.command == "addin":
        return engine.addin(args.action)
    if args.command == "doctor":
        return engine.doctor()
    try:
        project = Project.find(args.project)
    except ProjectError:
        # A rendered part can also be inserted without a project.
        if args.command != "insert" or not Path(args.part).is_dir():
            raise
        project = None
    if args.command == "status":
        return engine.status(project, deck=args.deck)
    if args.command == "preview":
        return engine.preview(project, args.slides, deck=args.deck)
    if args.command == "insert":
        place = {name: getattr(args, name) for name in ("slide", "left", "top", "width")}
        return engine.insert(project, args.part, deck=args.deck, progress=progress, **place)
    if args.command == "latex":
        return engine.latex(project, args.figures)
    options = {"force": args.force, "jobs": args.jobs, "progress": progress}
    if args.command == "figure":
        return engine.figure(project, args.figures, **options)
    if args.command == "render":
        return engine.render(project, args.parts, **options)
    return engine.sync(project, args.parts, deck=args.deck, **options)


def _readable(command: str, result: dict) -> list[str]:
    if command == "figure":
        return _readable_figures(result)
    if command == "latex":
        return [f"% note: {note}" for note in result["notes"]] + list(result["code"].values())
    if command == "doctor":
        lines = [f"{ABOUT}{result['version']}, Python {result['python']}, {result['system']}"]
        for row in result["checks"]:
            lines.append(f"{row['state']:<8}  {row['name']}: {row['found']}  (for {row['for']})")
        return lines
    lines = list(result.get("files", []))
    if command == "addin":
        lines.append(f"{result['done']}; takes effect when PowerPoint starts next time")
    if command == "status":
        for row in result["parts"]:
            state = f"needs rendering: {row['render_needed']}" if row["render_needed"] else "ok"
            if result["deck"]:
                slides = ", ".join(map(str, row["slides"]))
                state += f"; on slide {slides}" if slides else "; not in the deck"
                if row["update_needed"]:
                    state += " (out of date)"
            lines.append(f"{row['part']}  [{row['source']} {row['scene']}]  {state}")
        for row in result["figures"]:
            state = "ok" if not row["making_needed"] else f"needs making: {row['making_needed']}"
            if row["errors"] or row["warnings"]:
                state += f"; {_count(row)}"
            lines.append(f"figure {row['figure']}  [{row['source']} {row['name']}]  {state}")
    for row in result.get("rendered", []):
        lines.append(f"rendered {row['part']} ({row['reason']}, {row['seconds']} s)")
    if unchanged := result.get("unchanged"):
        lines.append(f"no need to render: {', '.join(unchanged)}")
    if command == "insert":
        lines.append(f"inserted {result['part']} on slide {result['slide']} of {result['deck']}")
    for row in result.get("updated", []):
        lines.append(f"replaced {row['part']} on slide {row['slide']} of {result['deck']}")
    if command == "sync" and not result["updated"]:
        lines.append(f"{result['deck']} is up to date")
    for part in result.get("not_placed", []):
        lines.append(f"note: {part} is not in the deck; use: manim-studio insert {part}")
    for row in result.get("not_in_project", []):
        lines.append(f"note: slide {row['slide']} has {row['part']}, which is not in this project")
    lines += [f"warning: {warning}" for warning in result.get("warnings", [])]
    if result.get("unsaved"):
        lines.append("The presentation is open in PowerPoint and has not been saved.")
    return lines


def _readable_figures(result: dict) -> list[str]:
    """Findings look like those of a compiler, so that editors can jump to them."""
    reasons = {row["figure"]: f"{row['reason']}, {row['seconds']} s" for row in result["made"]}
    lines = []
    for row in result["figures"]:
        state = f"made ({reasons[row['figure']]})" if row["figure"] in reasons else "unchanged"
        lines.append(f"{row['figure']}: {state}")
        lines += [f"  {file}" for file in row["files"]]
        lines += [f"  made from {path}" for path in row["read"]]
        for f in row["findings"]:
            where = f"{row['source']}:{f['line']}"
            lines.append(f"{where}: {f['level']}: {f['message']} [{f['code']}]")
    return [*lines, _count(result)]


def _count(row: dict) -> str:
    text = ", ".join(
        f"{row[key]} {key if row[key] != 1 else key[:-1]}" for key in ("errors", "warnings")
    )
    return text + (f", {row['allowed']} allowed" if row.get("allowed") else "")


if __name__ == "__main__":
    sys.exit(main())
