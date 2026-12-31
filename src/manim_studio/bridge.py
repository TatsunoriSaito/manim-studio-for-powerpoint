"""One request to PowerPoint, one answer; both are JSON.

PowerPoint can only be driven by a Windows process. On Windows that is this one. From WSL the
request goes to Windows Python, which needs pywin32 but neither Manim nor an installation of this
package. The Windows side never runs scene code.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from . import addin
from .bundle import Bundle
from .powerpoint import (
    OpenDeck,
    PowerPointError,
    insert,
    installed,
    listing,
    open_deck,
    preview,
    update,
)

WINDOWS_PYTHON = "MANIM_STUDIO_WINDOWS_PYTHON"
DEFAULT_VENV = "manim-studio-venv"  # in %LOCALAPPDATA%
TIMEOUT = 600  # seconds; only reached if PowerPoint hangs
_BOOT = (
    "import sys; sys.path.insert(0, sys.argv[1]); sys.dont_write_bytecode = True; "
    "from manim_studio.bridge import serve; serve()"
)


def call(operation: str, deck: Path | OpenDeck | None, folders: dict[str, Path], **options) -> dict:
    """``operation``: insert, update, listing, preview, check, install addin or remove addin.

    ``folders``: the bundles it needs, by part id; for preview, where to put the pictures ("out").
    """
    local = sys.platform == "win32"
    convert = str if local else _windows_path
    request = {
        "operation": operation,
        "deck": convert(deck) if isinstance(deck, Path) else deck,
        "is_open": isinstance(deck, OpenDeck),
        "folders": {part_id: convert(folder) for part_id, folder in folders.items()},
        "options": options,
        "command": _own_command(),
    }
    if local:
        return perform(request)
    try:
        done = subprocess.run(
            [
                _windows_python(),
                "-X",
                "utf8",
                "-c",
                _BOOT,
                _windows_path(Path(__file__).parents[1]),
            ],
            input=json.dumps(request),
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        raise PowerPointError(f"PowerPoint did not answer within {TIMEOUT} s") from None
    try:
        answer = json.loads(done.stdout)
    except ValueError:
        details = (done.stderr or done.stdout)[-2000:]
        raise PowerPointError(f"Windows Python failed:\n{details}") from None
    if "error" in answer:
        raise PowerPointError(answer["error"])
    return answer


def perform(request: dict) -> dict:
    if request["operation"] == "install addin":
        return addin.install(request["command"])
    if request["operation"] == "remove addin":
        return addin.remove()
    if request["operation"] == "check":
        return installed()
    folders = {name: Path(folder) for name, folder in request["folders"].items()}
    if request["operation"] != "preview":
        bundles = {part_id: Bundle.load(folder) for part_id, folder in folders.items()}
    file = request["deck"] and (OpenDeck if request["is_open"] else Path)(request["deck"])
    with open_deck(file) as deck:
        name = deck.presentation.Name if not deck.saved else file.name
        if request["operation"] == "insert":
            (bundle,) = bundles.values()
            result = insert(deck, bundle, **request["options"])
        elif request["operation"] == "update":
            result = update(deck, bundles, **request["options"])
        elif request["operation"] == "preview":
            result = preview(deck, folders["out"], **request["options"])
        else:
            result = listing(deck)
    # An open presentation is left unsaved, so that the user can look at it and undo.
    is_open = not deck.saved
    return {"deck": name, "open": is_open, "unsaved": deck.changed and is_open, **result}


def serve() -> None:
    try:
        answer = perform(json.load(sys.stdin))
    except (PowerPointError, ValueError) as e:
        answer = {"error": str(e)}
    print(json.dumps(answer))


def _windows_python() -> str:
    if chosen := os.environ.get(WINDOWS_PYTHON):
        return chosen
    try:
        shown = subprocess.run(
            ["cmd.exe", "/c", "echo %LOCALAPPDATA%"], cwd="/mnt/c", capture_output=True, text=True
        ).stdout.strip()
        python = Path(_wslpath("-u", shown)) / DEFAULT_VENV / "Scripts" / "python.exe"
        if python.is_file():
            return str(python)
    except OSError:
        raise PowerPointError("PowerPoint needs Windows, or WSL on Windows") from None
    raise PowerPointError(f"no Windows Python; create {python} or set {WINDOWS_PYTHON}")


def _own_command() -> list[str]:
    """How a Windows program starts the command line."""
    command = [sys.executable, "-P", "-m", "manim_studio.cli"]
    if sys.platform == "win32":
        return command
    if chosen := os.environ.get(WINDOWS_PYTHON):
        command = ["/usr/bin/env", f"{WINDOWS_PYTHON}={chosen}", *command]
    return ["wsl.exe", "-d", os.environ.get("WSL_DISTRO_NAME", ""), "--exec", *command]


def local_path(text: str) -> Path:
    """Accepts a Windows path in WSL as well, which is what the add-in knows."""
    if sys.platform != "win32" and re.match(r"[A-Za-z]:[\\/]|\\\\", text):
        return Path(_wslpath("-u", text))
    return Path(text)


def _windows_path(path: Path) -> str:
    return _wslpath("-w", str(path.resolve()))


def _wslpath(direction: str, path: str) -> str:
    try:
        done = subprocess.run(["wslpath", direction, path], capture_output=True, text=True)
    except FileNotFoundError:
        raise PowerPointError("PowerPoint needs Windows, or WSL on Windows") from None
    if done.returncode:
        raise PowerPointError(f"cannot translate the path {path}: {done.stderr.strip()}")
    return done.stdout.strip()
