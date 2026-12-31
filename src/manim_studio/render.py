"""Render a Manim scene into a bundle, in a child process.

The scene file is arbitrary Python. The child process gives us a timeout and keeps user code out
of the caller; it is NOT a sandbox. Only render files you trust.
"""

from __future__ import annotations

import contextlib
import json
import os
import signal
import subprocess
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

from .bundle import Bundle
from .freshness import recipe
from .project import STORE, PartSpec, Project

_running: set[subprocess.Popen] = set()


class RenderError(RuntimeError):
    pass


def cancel_all() -> None:
    for process in list(_running):
        _kill_tree(process)


def store(project: Project) -> Path:
    """The folder for everything that can be made again, kept out of the user's repository."""
    folder = project.root / STORE
    folder.mkdir(exist_ok=True)
    if not (folder / ".gitignore").exists():
        (folder / ".gitignore").write_text("*\n")
    return folder


def render(project: Project, spec: PartSpec) -> Bundle:
    if not (project.root / spec.source).is_file():
        raise RenderError(f"no such scene file: {project.root / spec.source}")
    base = store(project)
    out = project.folder(spec.id)
    out.parent.mkdir(exist_ok=True)

    # Build next to the destination and swap at the end: a failed render keeps the old part.
    with tempfile.TemporaryDirectory(prefix="rendering-", dir=base) as tmp:
        new = Path(tmp) / "part"
        new.mkdir()
        job = {**asdict(spec), "root": str(project.root), "out": str(new)}
        job["recipe"] = recipe(project, spec)
        command = [sys.executable, "-m", "manim_studio.worker", json.dumps(job)]
        fixed = {"PYTHONHASHSEED": "0"} if spec.figure else {}  # see figures.make
        run_worker(command, cwd=project.root, timeout=spec.timeout, env=fixed)
        Bundle.load(new)  # validates before the old part is replaced
        if out.exists():
            out.rename(Path(tmp) / "old")
        new.rename(out)
    return Bundle.load(out)


def run_worker(command: list[str], *, cwd: Path, timeout: float, env: dict | None = None) -> None:
    # Own process group, so that a timeout also stops LaTeX and other grandchildren.
    group = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        if sys.platform == "win32"
        else {"start_new_session": True}
    )
    process = subprocess.Popen(
        command,
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={
            **os.environ,
            "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            **(env or {}),
        },
        **group,
    )
    _running.add(process)
    try:
        output, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_tree(process)
        output = process.communicate()[0].strip()
        said = f"; its last output:\n{output[-2000:]}" if output else ""
        raise RenderError(f"rendering stopped after {timeout:g} s (see timeout){said}") from None
    except BaseException:
        _kill_tree(process)
        raise
    finally:
        _running.discard(process)
    if process.returncode:
        raise RenderError(f"rendering failed:\n{output[-4000:]}")


def _kill_tree(process: subprocess.Popen) -> None:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:
        with contextlib.suppress(ProcessLookupError):  # it has just finished
            os.killpg(process.pid, signal.SIGKILL)
