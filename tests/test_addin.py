"""The add-in, without PowerPoint. What needs PowerPoint is in test_powerpoint.py."""

import ast
import subprocess
import sys
from string import Formatter
from types import SimpleNamespace
from xml.etree import ElementTree

import pytest

from conftest import ROOT
from manim_studio import addin, addin_texts
from manim_studio.bridge import local_path


def test_installed_files_do_not_need_the_rest_of_the_package():
    """PowerPoint starts copies of them, with nothing but Python and pywin32 around."""
    allowed = set(sys.stdlib_module_names) | {"pythoncom", "manim_studio"}
    allowed |= {"addin_texts", "panel"}
    allowed |= {"win32api", "win32com", "win32con", "win32gui"}
    for name in addin.FILES:
        tree = ast.parse((ROOT / "src" / "manim_studio" / name).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert node.module.split(".")[0] in allowed, f"{name}: {node.module}"
            elif isinstance(node, ast.Import):
                assert {a.name.split(".")[0] for a in node.names} <= allowed, name


@pytest.mark.skipif(sys.platform == "win32", reason="translates between Windows and WSL")
def test_windows_paths_are_understood_in_wsl(windows_python, tmp_path):
    folder = tmp_path / "発表 1's"
    folder.mkdir()
    shown = subprocess.run(["wslpath", "-w", folder], capture_output=True, text=True).stdout.strip()
    assert shown.startswith("\\\\") and local_path(shown) == folder
    assert str(local_path("C:\\Users")) == "/mnt/c/Users"
    assert str(local_path("some/folder")) == "some/folder"


def test_both_languages_say_the_same():
    """Every text exists twice, with the same values in it, and the ribbon is valid XML."""
    fields = [
        {k: {f[1] for f in Formatter().parse(text) if f[1]} for k, text in language.items()}
        for language in (addin_texts.EN, addin_texts.JA)
    ]
    assert fields[0] == fields[1]
    for language in (addin_texts.EN, addin_texts.JA):
        ElementTree.fromstring(addin.RIBBON.format_map(language))
    assert addin_texts.texts({"language": "ja"}) is addin_texts.JA
    assert all(text.isascii() or "…" in text for text in addin_texts.EN.values())


@pytest.mark.parametrize("front", [0, 7], ids=["no window in front", "it closes meanwhile"])
def test_the_window_in_front_may_disappear(monkeypatch, front):
    """It belongs to any program. Following it must neither stop nor spoil an update."""
    pytest.importorskip("tkinter")
    from manim_studio.panel import Panel

    class Gone(Exception):
        pass

    def closed(window):
        raise Gone(1400, "GetClassName")

    gui = SimpleNamespace(
        error=Gone,
        GetForegroundWindow=lambda: front,
        GetClassName=closed,
        GetWindowLong=lambda *_: 0,
    )
    names = "SWP_NOMOVE SWP_NOSIZE SWP_NOACTIVATE GWL_EXSTYLE WS_EX_TOPMOST"
    monkeypatch.setitem(sys.modules, "win32gui", gui)
    monkeypatch.setitem(sys.modules, "win32con", SimpleNamespace(**dict.fromkeys(names.split(), 0)))
    done = []
    window = SimpleNamespace(
        state=lambda: "withdrawn",
        deiconify=lambda: done.append("shown"),
        wm_frame=lambda: "0x1",
        after=lambda ms, action: done.append("looks again"),
    )
    panel = SimpleNamespace(window=window, _stay_with_powerpoint=lambda: None)
    Panel.show(panel, then=lambda: done.append("then"))
    window.state = lambda: "normal"
    Panel._stay_with_powerpoint(panel)
    assert done == ["shown", "then", "looks again"]
