"""Shared fixtures. Parts are rendered once per session with real Manim runs."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from manim_studio.project import CONFIG, Project

ROOT = Path(__file__).parent.parent
SCENES = """
from manim import *

class Three(Scene):
    def construct(self):
        self.next_section("circle")
        shape = Circle(color=BLUE, fill_opacity=1)
        self.play(Create(shape), run_time=0.5)
        self.next_section("square")
        square = Square(color=RED, fill_opacity=1).shift(RIGHT * 3)
        self.play(Transform(shape, square), run_time=0.5)
        self.next_section("move")
        self.play(shape.animate.shift(LEFT * 6), run_time=0.5)

class Two(Scene):
    def construct(self):
        self.next_section("one")
        self.play(FadeIn(Square(color=GREEN, fill_opacity=1)), run_time=1.3)
        self.next_section("two")
        self.play(FadeIn(Circle(color=YELLOW, fill_opacity=1)), run_time=0.3)

class SeeThrough(Scene):
    def construct(self):
        self.add(Square(color=BLUE, fill_opacity=0.4))
        self.play(FadeIn(Circle(color=RED, fill_opacity=0.4).shift(RIGHT)), run_time=0.2)
        self.wait(0.2)
        self.next_section("again")
        self.wait(0.2)

class Still(Scene):
    def construct(self):
        self.add(Circle())

class Broken(Scene):
    def construct(self):
        raise RuntimeError("boom from user code")

class Slide(Scene):
    __module__ = "manim_slides.slide"

class Slides(Slide):
    def construct(self):
        self.play(FadeIn(Circle()))

class Formula(Scene):
    def construct(self):
        self.play(FadeIn(MathTex("x")))

class Endless(Scene):
    def construct(self):
        print("got this far", flush=True)
        while True:
            pass
"""


def make_project(root: Path, config: str, **files: str) -> Project:
    """A project with scenes.py (see above) and further files; "__" in a name stands for "/"."""
    root.mkdir(parents=True, exist_ok=True)
    (root / CONFIG).write_text(config, encoding="utf-8")
    (root / "scenes.py").write_text(SCENES, encoding="utf-8")
    for name, text in files.items():
        folder, _, stem = name.rpartition("__")
        (root / folder).mkdir(exist_ok=True)
        (root / folder / f"{stem}.py").write_text(text, encoding="utf-8")
    return Project.find(root)


def part(part_id: str, scene: str, source: str = "scenes.py", **more) -> str:
    lines = [f"[parts.{part_id}]", f'source = "{source}"', f'scene = "{scene}"']
    return "\n".join(lines + [f"{k} = {v!r}" for k, v in more.items()]) + "\n"


SMALL = '[defaults]\nsize = "320x180"\nfps = 15\n'


LATEX = bool(shutil.which("latex") and shutil.which("dvisvgm"))


@pytest.fixture(scope="session")
def rendered(tmp_path_factory):
    """{name: bundle}. All but "Other" have the same id, as versions of one part would."""
    pytest.importorskip("manim")
    from manim_studio.render import render

    white = '[defaults]\nbackground = "#FFFFFF"\nsize = "640x360"\n'
    found = {}
    for name, text in {
        "Three": part("probe", "Three"),
        "Two": part("probe", "Two"),
        "Square": part("probe", "Two", size="360x360"),
        "Other": part("other", "Two"),
    }.items():
        project = make_project(tmp_path_factory.mktemp(name), white + text)
        found[name] = render(project, *project.parts.values())
    return found


@pytest.fixture(scope="session")
def windows_python():
    """Windows Python with pywin32: this interpreter, or from WSL $MANIM_STUDIO_WINDOWS_PYTHON."""
    python = (
        sys.executable if sys.platform == "win32" else os.environ.get("MANIM_STUDIO_WINDOWS_PYTHON")
    )
    if not python or not shutil.which(python):
        pytest.skip("no Windows Python; set MANIM_STUDIO_WINDOWS_PYTHON")
    return python


def windows_path(path: Path) -> str:
    if sys.platform == "win32":
        return str(path)
    return subprocess.run(
        ["wslpath", "-w", path], capture_output=True, text=True, check=True
    ).stdout.strip()
