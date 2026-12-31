"""Figures for papers: the project file, the files that come out, the checks and the record."""

import json
import re

import numpy as np
import pytest

from conftest import LATEX, make_project
from manim_studio import cli, engine, figures
from manim_studio.freshness import recipe
from manim_studio.project import CONFIG, ProjectError
from manim_studio.style import STYLES, StyleError, inches, resolve

GOOD = """
from pathlib import Path

import numpy as np
from manim import *

from manim_studio.figure import center_in, step, style, tint


class Diagram(Scene):
    def construct(self):
        boxes = VGroup(*[
            Rectangle(width=0.9, height=0.4, fill_color=tint(c), fill_opacity=1)
            for c in style.colors[:2]
        ]).arrange(RIGHT, buff=style.width - 1.8)  # to the very edge
        first, second = (center_in(Text(t), b) for t, b in zip(["Input", "Encoder"], boxes))
        self.next_section("input")
        self.play(FadeIn(boxes[0], first))
        self.next_section("encoder")
        arrow = Arrow(boxes[0].get_right(), boxes[1].get_left())
        self.play(GrowArrow(arrow), FadeIn(boxes[1], second))
        self.play(FadeIn(MathTex("x_1").next_to(arrow, UP, buff=0.05)))
        self.wait()


def plot(fig):
    values = np.loadtxt(Path(__file__).parent / "data.csv", delimiter=",")
    ax = fig.subplots()
    ax.set(xlabel="Epoch", ylabel="Error", ylim=(0, 10))
    step("axes")
    ax.plot(values[0], label="Method 0")
    ax.legend()
    step("method 0")
    ax.plot(values[1], label="Method 1")  # what follows the last step gets a click, too
    ax.legend()
"""
BAD = """
from pathlib import Path

import matplotlib.patheffects as effects
import numpy as np
from manim import *
from manim_studio.figure import center_in, tint

DATA = Path(__file__).parent

def box(width=1):
    return Rectangle(width=width, height=0.4, fill_color=WHITE, fill_opacity=1)

class Overlap(Scene):
    def construct(self):
        self.add(Text("one text"), Text("another text").shift(0.05 * UP))
class RotatedApart(Scene):
    def construct(self):  # the bounding boxes overlap, the texts do not
        texts = VGroup(Text("diagonal one"), Text("diagonal two").shift(0.25 * UP))
        self.add(texts.rotate(45 * DEGREES))
class Crossed(Scene):
    def construct(self):
        self.add(Line(1.5 * LEFT, 1.5 * RIGHT), Text("struck out"))
class Passing(Scene):
    def construct(self):  # the line ends behind the box, so it does not touch the text
        self.add(Line(1.6 * LEFT, 1.6 * RIGHT), box(), Text("fine"))
class Overflow(Scene):
    def construct(self):
        self.add(box(), Text("much too long for this box"))
class Tight(Scene):
    def construct(self):
        text = Text("snug")
        self.add(SurroundingRectangle(text, buff=0.01), text)
class Hidden(Scene):
    def construct(self):
        self.add(Text("covered text"), box(width=0.4).shift(0.3 * RIGHT))
class Pale(Scene):
    def construct(self):
        self.add(Text("can you see me", color="#EEEEEE"))
class Faint(Scene):
    def construct(self):
        self.add(Text("can you see me").set_opacity(0.1))
class Small(Scene):
    def construct(self):
        self.add(Text("tiny").scale(0.5).rotate(1), Tex("tiny too", font_size=5).shift(RIGHT))
class Unknown(Scene):
    def construct(self):
        self.play(Transform(text := Text("before"), Text("after, longer")))
class Outside(Scene):
    def construct(self):
        self.add(box().move_to(1.6 * RIGHT))
class Thin(Scene):
    def construct(self):
        self.add(Line(1.6 * LEFT, 1.6 * RIGHT, stroke_width=0.2))
class Coarse(Scene):
    def construct(self):
        picture = ImageMobject(np.uint8(np.random.rand(40, 40, 3) * 255))
        self.add(picture.scale_to_fit_height(0.9))
class Cells(Scene):
    def construct(self):  # the same picture, but its pixels are meant to be seen
        picture = ImageMobject(np.uint8(np.random.rand(40, 40, 3) * 255))
        picture.set_resampling_algorithm(RESAMPLING_ALGORITHMS["nearest"])
        self.add(picture.scale_to_fit_height(0.9))
class Low(Scene):
    def construct(self):
        self.add(box().to_edge(DOWN, buff=0))
class Headless(Scene):
    def construct(self):
        self.add(Arrow(1.5 * LEFT, 0.4 * LEFT), box())
class Headed(Scene):
    def construct(self):  # drawn before the box, too, but it ends at the edge
        self.add(Arrow(1.5 * LEFT, 0.5 * LEFT), box())
class Joined(Scene):
    def construct(self):
        self.add(text := Text("one"), Text("two").next_to(text, RIGHT, buff=0.005))
class Lines(Scene):
    def construct(self):
        for x, words in ((-1, "Cross-\\nattention"), (0.2, "Input")):
            text = center_in(Text(words), frame := box().shift(x * RIGHT))
            rows = [text[:6], text[6:]] if x < 0 else [text]
            for row in rows:  # every line is centred
                assert abs((row.get_center() - frame.get_center())[0]) < 0.002
            self.add(frame, text)
class Blank(Scene):
    def construct(self):  # made for a black background
        self.add(Square(0.6, color=WHITE), Arrow(LEFT, RIGHT, color=WHITE))
class Lost(Scene):
    def construct(self):
        self.add(Text("only this is left"), Circle(0.4, color=WHITE))
class Mask(Scene):
    def construct(self):
        text = Text("k").set_stroke(WHITE, 3, background=True).shift(0.2 * UP)
        other = Text("skip, too").add_background_rectangle(opacity=1).shift(0.2 * DOWN)
        lines = [Line(1.5 * LEFT, 1.5 * RIGHT).shift(y * UP) for y in (0.2, -0.2)]
        self.add(*lines, text, other)
class Stack(Scene):
    def construct(self):
        cards = [box(0.7).shift(0.06 * i * (RIGHT + DOWN)) for i in range(4)]
        self.add(*cards, Text("maps").move_to(cards[-1]), Rectangle(width=0.3, height=0.2)
            .shift(1.2 * LEFT))
class Marked(Scene):
    def construct(self):
        first = MathTex("a", "=", "b", "+", "c").shift(0.25 * UP)
        second = first.copy().shift(0.5 * DOWN)
        self.add(first, SurroundingRectangle(first[2], buff=0.02))
        mark = BackgroundRectangle(second[2], color=tint(BLUE), fill_opacity=1, buff=0.02)
        self.add(mark, second)
class Twice(Scene):
    def construct(self):
        group = VGroup(box(), Text("once"))
        self.add(group, group[1], ValueTracker(0))
class Labelled(Scene):
    def construct(self):
        self.add(LabeledDot("1").shift(LEFT), LabeledArrow("0.5", start=0.8 * LEFT, end=RIGHT))

def halo(fig):
    ax = fig.subplots()
    ax.plot([0, 9], [0, 9])
    ax.text(2, 2, "white", bbox={"facecolor": "white", "edgecolor": "none"}, va="center")
    ax.text(5, 5, "halo", path_effects=[effects.withStroke(linewidth=4, foreground="w")])
    ax.annotate("best", (8, 8), (6, 2), bbox={"boxstyle": "round", "fc": "w"})
def halos(fig):  # Matplotlib draws them as outlines, a fraction of a pixel away from other text
    for i in range(18):
        x, y = 0.05 + 0.3 * (i % 3) + 0.0013 * i, 0.05 + 0.15 * (i // 3) + 0.0017 * i
        fig.text(x, y, "halo", fontsize=7 + i % 4,
            path_effects=[effects.withStroke(linewidth=4, foreground="w")])
def covered(fig):
    ax = fig.subplots()
    ax.text(5, 5, "halo", path_effects=[effects.withStroke(linewidth=4, foreground="w")])
    ax.axis([4, 6, 4, 6])
    ax.axvspan(5.1, 5.5, color="#0072B2", zorder=9)
def pale(fig):
    ax = fig.subplots()
    ax.imshow(np.zeros((9, 9)), cmap="gray", aspect="auto")
    ax.text(4, 4, "cannot be read", color="#F4F4F4", bbox={"facecolor": "white"})
def dates(fig):
    ax = fig.subplots()
    ax.set_xticks(range(9), [f"2020-0{i + 1}" for i in range(9)])
    ax.set_xlim(-0.3, 8.3)
def lost(fig):
    ax = fig.subplots()
    ax.text(0.5, 1.6, "above the page")
def told(fig):
    fig.subplots().plot(np.log10([0, 1, 2]))
def nothing(fig):
    fig.subplots().axis("off")

def labels(fig):
    ax = fig.subplots()
    ax.set_xticks(range(14), [f"label {i}" for i in range(14)])
def rotated(fig):
    ax = fig.subplots()
    ax.set_xticks(range(14), [f"label {i}" for i in range(14)], rotation=60, ha="right")
def crossed(fig):
    ax = fig.subplots()
    ax.plot([0, 1], [0, 1])
    ax.text(0.5, 0.5, "in the way", ha="center", va="center")
def gridded(fig):
    ax = fig.subplots()
    ax.grid()
    ax.text(0.2, 0.4, "a light grid may pass behind a text", va="center")
def glyph(fig):
    fig.subplots().set_title("\\u65e5\\u672c and $\\\\hat{x}$")
def missing(fig):
    fig.subplots().set_title("\\U0001F9EA")
def colors(fig):
    ax = fig.subplots()
    ax.plot([0, 1], "-", color="#0072B2", label="a")
    ax.plot([1, 2], "-", color="#D55E00", label="b")
def photo(fig):
    fig.subplots().imshow(np.random.rand(30, 40, 3))
def cells(fig):
    fig.subplots().imshow(np.random.rand(30, 40), aspect="auto")
def outside(fig):
    fig.text(0.95, 0.5, "beyond the edge")
def bars(fig):
    fig.subplots().bar([0, 1], [0.8, 0.9])
    fig.axes[0].set_ylim(0.7, 1)
def hatched(fig):
    ax = fig.subplots()
    ax.bar([0, 1], [0.8, 0.9], width=0.3, label="a", color="#0072B2")
    ax.bar([0.3, 1.3], [0.8, 0.9], width=0.3, label="b", color="#B24A00", hatch="///")
def points(fig):
    ax = fig.subplots()
    ax.scatter([0, 1], [0, 1], label="a", color="#0072B2")
    ax.scatter([1, 2], [0, 1], label="b", color="#B24A00")
"""
EXPECTED = {
    "Overlap": {"text-overlap"},
    "RotatedApart": set(),
    "Crossed": {"text-crossed"},
    "Passing": set(),
    "Overflow": {"text-overflow"},
    "Tight": {"text-tight"},
    "Hidden": {"text-hidden"},
    "Pale": {"low-contrast"},
    "Faint": {"low-contrast"},
    "Small": {"text-small"},
    "Unknown": {"text-size-unknown"},
    "Outside": {"outside"},
    "Thin": {"thin-line"},
    "Coarse": {"low-resolution"},
    "Cells": set(),
    "Low": {"empty-margin"},
    "Headless": {"arrow-hidden"},
    "Headed": set(),
    "Joined": {"text-tight"},
    "Lines": set(),
    "Blank": {"invisible"},
    "Lost": {"invisible"},
    "Mask": set(),
    "Stack": set(),
    "Marked": set(),
    "Twice": set(),
    "Labelled": set(),
    "halo": set(),
    "halos": set(),
    "covered": {"text-hidden"},
    "pale": {"low-contrast"},
    "dates": {"text-tight"},
    "lost": {"outside"},
    "told": {"python-warning"},
    "nothing": {"invisible"},
    "labels": {"text-overlap"},
    "rotated": set(),
    "crossed": {"text-crossed"},
    "gridded": set(),
    "glyph": {"missing-glyph"},
    "missing": {"missing-glyph"},
    "colors": {"color-only"},
    "photo": {"low-resolution"},
    "cells": set(),
    "outside": {"outside"},
    "bars": {"bar-cut"},
    "hatched": set(),
    "points": {"color-only"},
}

FORMULAS = {"Small", "Marked", "Labelled"}  # these need LaTeX


def figure(figure_id: str, name: str = "", source: str = "good.py", **more) -> str:
    name = name or figure_id
    more = {"height": "0.9in" if name[0].isupper() else "1.8in", **more}
    kind = "scene" if name[0].isupper() else "plot"
    lines = [f"[figures.{figure_id}]", f'source = "{source}"', f'{kind} = "{name}"']
    return "\n".join(lines + [f"{k} = {json.dumps(v)}" for k, v in more.items()]) + "\n"


def paper(root, config: str):
    good = GOOD if LATEX else GOOD.replace('MathTex("x_1")', 'Text("x1")')
    project = make_project(root, config, good=good, bad=BAD)
    (root / "data.csv").write_text("9,5,3,2\n8,4,2,1\n")
    return project


BOTH = (
    figure("Diagram", height="0.55in")
    + figure("plot")
    + '[parts.talk]\nfigure = "Diagram"\nsize = "640x360"\n'
)
BOTH += '[parts.curves]\nfigure = "plot"\nsize = "640x360"\nfps = 15\n'


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    pytest.importorskip("manim")
    pytest.importorskip("matplotlib")
    project = paper(tmp_path_factory.mktemp("built"), BOTH)
    return project, engine.figure(project)


@pytest.fixture
def copy(built, tmp_path):
    """A built project that a test may change."""
    import shutil

    shutil.copytree(built[0].root, tmp_path / "copy")
    from manim_studio.project import Project

    return Project.find(tmp_path / "copy")


# --- the project file


def test_lengths_and_styles():
    assert inches("252pt") == pytest.approx(3.487, abs=1e-3)
    assert inches("8.8cm") == pytest.approx(3.465, abs=1e-3)
    for text in ("8.8", "8.8 parsec", 8.8, "0cm", "-1in", None):
        with pytest.raises(StyleError):
            inches(text)
    for name in STYLES:
        assert 3 < resolve(name)["single"] < 6.5
    assert resolve("aaai")["small_size"] == 9  # nothing in the figure may be smaller
    assert resolve("ieee", {"font_size": 8}, {"font_size": 7.5})["font_size"] == 7.5
    assert resolve("ieee", {"palette": ["#112233"]})["colors"] == ["#112233"]


@pytest.mark.parametrize(
    ("config", "message"),
    [
        ('[paper]\nstyle = "nature"', "unknown style 'nature'"),
        ('[paper]\nfont_size = "9"', "font_size must be a positive number"),
        ('[paper]\npalette = "rainbow"', "palette must be one of"),
        ('[paper]\nformats = ["gif"]', "formats must be a list of"),
        ("[paper]\ncolour = 1", "unknown key in [paper]: colour"),
        (figure("a", "plot", height="tall"), "is not a length"),
        ('[figures.a]\nsource = "a.py"\nplot = "p"', "height is missing"),
        (figure("a", "plot", scene="B"), "needs scene"),
        (figure("a", "plot", allow=["everything"]), "unknown findings: everything"),
        (figure("a", "plot", source=""), 'needs source = "..."'),
        (figure("a", "plot", source="/a.py"), "must be relative"),
        (figure("a", "plot", inputs=["/a.csv"]), "must be relative"),
        (figure("a", "plot", inputs=["C:/a.csv"]), "must be relative"),
        (figure("a", "plot", width="double") + '[paper]\nstyle = "iclr"', "single column"),
        ('[parts.p]\nfigure = "a"', "must be one of [figures.<id>] (none)"),
        (figure("a", "plot") + '[parts.p]\nfigure = "a"\nscene = "A"', "unknown key"),
    ],
)
def test_mistakes_in_the_project_file(tmp_path, config, message):
    with pytest.raises(ProjectError, match=re.escape(message)):
        make_project(tmp_path, config)


def test_slide_version_has_the_shape_of_the_figure(tmp_path):
    config = figure("a", "plot", width="4in", height="2in", margin=0)
    project = make_project(tmp_path, config + '[parts.p]\nfigure = "a"\nsize = "1000x1000"')
    part = project.parts["p"]
    assert (part.width, part.height, part.background) == (1000, 500, "#FFFFFF")


def test_plain_parts_keep_their_recipe(tmp_path):
    """Another key here would render every part of every existing deck again."""
    project = make_project(tmp_path, '[parts.p]\nsource = "scenes.py"\nscene = "Two"')
    keys = {"source", "scene", "code", "size", "fps", "background", "manim", "revision"}
    assert set(recipe(project, project.parts["p"])) == keys


# --- the files


def test_nothing_to_complain_about(built):
    project, result = built
    assert [row["findings"] for row in result["figures"]] == [[], []]
    assert {f.name for f in project.out.iterdir()} == {
        f"{name}.{kind}" for name in ("Diagram", "plot") for kind in ("pdf", "svg", "png")
    } | {figures.RECORD}


def test_pdf_is_vector_and_as_wide_as_the_column(built):
    from pypdf import PdfReader

    for name in ("Diagram", "plot"):
        page = PdfReader(built[0].out / f"{name}.pdf").pages[0]
        assert float(page.mediabox.width) == pytest.approx(252 * 72 / 72.27, abs=0.1)
        assert "/XObject" not in page["/Resources"] or not page["/Resources"]["/XObject"]
        fonts = page["/Resources"].get("/Font", {})
        assert bool(fonts) == (name == "plot")  # Manim's texts are outlines


def test_png_has_the_resolution_of_the_style(built):
    from PIL import Image

    for name in ("Diagram", "plot"):
        with Image.open(built[0].out / f"{name}.png") as picture:
            assert picture.width == pytest.approx(600 * 252 / 72.27, abs=1.5)
            assert picture.info["dpi"][0] == pytest.approx(600, abs=1)


def test_colors_are_not_swapped(built):
    """Manim paints with red and blue swapped, to suit the pixels of its videos."""
    from PIL import Image

    with Image.open(built[0].out / "Diagram.png") as picture:
        colors = {color for _, color in picture.convert("RGB").getcolors(1 << 20)}
    assert (217, 234, 243) in colors  # 15 % of #0072B2 on white


def test_same_code_gives_the_same_bytes(copy):
    before = {f.name: f.read_bytes() for f in copy.out.iterdir()}
    engine.figure(copy, force=True)
    assert {f.name: f.read_bytes() for f in copy.out.iterdir()} == before


def test_no_local_paths_in_the_files(built):
    project, _ = built
    for file in project.out.iterdir():
        assert str(project.root).encode() not in file.read_bytes(), file.name


def test_paper_and_slide_show_the_same(built):
    from PIL import Image

    project, _ = built
    result = engine.render(project)
    assert {row["part"]: row["steps"] for row in result["rendered"]} == {"talk": 2, "curves": 3}
    for part, name in (("talk", "Diagram"), ("curves", "plot")):
        slide = Image.open(project.folder(part) / "final.png").convert("L")
        page = Image.open(project.out / f"{name}.png").convert("L")
        page = page.resize(slide.size, Image.Resampling.LANCZOS)
        slide, page = np.asarray(slide, float), np.asarray(page, float)
        assert np.abs(slide - page).mean() < 4, part
        rims = [np.concatenate([p[:2], p[-2:], p[:, :2].T, p[:, -2:].T], 1) for p in (slide, page)]
        assert min(rim.min() for rim in rims) > 250, part  # nothing is cut off at the edge
    assert not engine.render(project)["rendered"]


# --- the record


def test_record_names_code_data_and_files(built):
    project, _ = built
    record = json.loads((project.out / figures.RECORD).read_text())["figures"]
    assert set(record) == {"Diagram", "plot"}
    assert "data.csv" in record["plot"]["inputs"]
    assert not any("Fonts" in p or p.endswith(".ttf") for p in record["plot"]["inputs"])
    assert record["plot"]["recipe"]["matplotlib"] == "plot"
    assert set(record["plot"]["outputs"]) == {"plot.pdf", "plot.svg", "plot.png"}
    assert not engine.figure(project)["made"]


def test_what_makes_a_figure_out_of_date(copy):
    def reasons():
        record = figures.load_record(copy)
        return {i: figures.why_stale(copy, s, record.get(i)) for i, s in copy.figures.items()}

    assert reasons() == {"Diagram": None, "plot": None}
    (copy.root / "data.csv").write_text("9,5,3,2\n8,4,2,0\n")
    assert reasons() == {"Diagram": None, "plot": "data.csv changed"}
    source = copy.root / "good.py"
    source.write_text(source.read_text().replace("width=0.9", "width=0.8"))
    assert reasons()["Diagram"] == "figure code changed"
    config = copy.root / CONFIG
    config.write_text(config.read_text() + "[paper]\nfont_size = 8\n")
    engine.figure(copy)
    from manim_studio.project import Project

    changed = Project.find(copy.root)
    record = figures.load_record(changed)
    assert figures.why_stale(changed, changed.figures["plot"], record["plot"]) == "style changed"


def test_edited_files_are_not_overwritten(copy):
    file = copy.out / "plot.svg"
    file.write_text("edited by hand")
    with pytest.raises(engine.ERRORS, match=r"plot\.svg: not made by manim-studio"):
        engine.figure(copy)
    assert file.read_text() == "edited by hand"
    assert engine.figure(copy, ["Diagram"])["unchanged"] == ["Diagram"]
    engine.figure(copy, ["plot"], force=True)
    assert file.read_text().startswith("<?xml")


def test_an_edit_during_the_run_is_not_overwritten(copy):
    source, file = copy.root / "good.py", copy.out / "plot.svg"
    save = "(Path(__file__).parent / 'figures/plot.svg').write_text('edited')\n    ax.legend()"
    source.write_text(source.read_text().replace("ax.legend()", save, 1))
    with pytest.raises(engine.ERRORS, match=r"plot\.svg: not made by manim-studio"):
        engine.figure(copy, ["plot"])
    assert file.read_text() == "edited"


def test_two_runs_at_the_same_time_keep_the_record_whole(copy):
    import subprocess
    import sys

    command = [sys.executable, "-m", "manim_studio.cli", "figure", "--force"]
    command += ["--project", str(copy.root)]
    runs = [subprocess.Popen([*command, name]) for name in ("Diagram", "plot", "plot")]
    assert [run.wait() for run in runs] == [0, 0, 0]
    assert not engine.figure(copy)["made"]


def test_a_new_file_in_a_folder_that_the_code_lists(tmp_path):
    pytest.importorskip("matplotlib")
    code = """
from pathlib import Path
import numpy as np
def plot(fig):
    ax = fig.subplots()
    for file in sorted((Path(__file__).parent / "runs").glob("*.csv")):
        ax.plot(np.loadtxt(file))
"""
    project = make_project(tmp_path, figure("plot"), good=code)
    (tmp_path / "runs").mkdir()
    (tmp_path / "runs/a.csv").write_text("1\n2\n")
    engine.figure(project)
    (tmp_path / "unrelated.txt").write_text("")
    assert engine.figure(project)["unchanged"] == ["plot"]
    (tmp_path / "runs/b.csv").write_text("2\n1\n")
    assert engine.status(project)["figures"][0]["making_needed"] == "runs changed"


def test_a_failure_keeps_the_old_files(copy):
    source, before = copy.root / "good.py", (copy.out / "plot.pdf").read_bytes()
    source.write_text(source.read_text().replace("ax.legend()", "raise RuntimeError('boom')"))
    with pytest.raises(engine.EngineError, match="boom"):
        engine.figure(copy)
    assert (copy.out / "plot.pdf").read_bytes() == before


@pytest.mark.parametrize(
    ("more", "message"),
    [
        ({"plot": "nothing"}, "good.py has no function called nothing"),
        ({"font": "No Such Font"}, "none of these fonts is installed: No Such Font"),
    ],
)
def test_helpful_messages(tmp_path, more, message):
    project = paper(tmp_path, figure("a", more.pop("plot", "plot"), **more))
    with pytest.raises(engine.EngineError, match=message):
        engine.figure(project)


def test_data_next_to_the_project_counts(tmp_path):
    """Also in a hidden folder or among temporary files, if the project is there, too."""
    pytest.importorskip("matplotlib")
    folder = tmp_path / ".worktrees" / "paper"
    folder.mkdir(parents=True)
    project = paper(folder, figure("plot"))
    (folder / "data.csv").rename(folder.parent / "data.csv")
    source = folder / "good.py"
    source.write_text(source.read_text().replace(".parent /", ".parent.parent /"))
    assert "../data.csv" in engine.figure(project)["figures"][0]["read"]
    assert engine.figure(project)["unchanged"] == ["plot"]
    (folder.parent / "data.csv").write_text("1,2,3,4\n4,3,2,1\n")
    assert engine.status(project)["figures"][0]["making_needed"] == "../data.csv changed"


@pytest.mark.parametrize("font", ["Times New Roman", "Linux Libertine O", "DejaVu Sans"])
def test_numbers_are_level_with_their_ticks(tmp_path, font):
    pytest.importorskip("matplotlib")
    from PIL import Image

    code = """
def plot(fig):
    ax = fig.add_axes([0.5, 0, 0.4, 1])
    ax.set(ylim=(0, 1), yticks=[0.5], yticklabels=["60"])
    ax.tick_params(length=0)
    ax.axis("on"); [s.set_visible(False) for s in ax.spines.values()]
    ax.set_xticks([])
"""
    config = figure("plot", font=[font, "DejaVu Serif"])
    project = make_project(tmp_path, config, good=code)
    engine.figure(project)
    rows = np.nonzero(np.asarray(Image.open(project.out / "plot.png").convert("L")).min(1) < 128)[0]
    middle = np.asarray(Image.open(project.out / "plot.png")).shape[0] / 2
    assert abs((rows[0] + rows[-1] + 1) / 2 - middle) * 72 / 600 < 0.5  # points


def test_other_fonts_of_the_list_help_out(tmp_path):
    """Even if they are newer than Matplotlib's list of fonts, which is a cache."""
    font_manager = pytest.importorskip("matplotlib.font_manager")
    if not any("ipaexm" in path for path in font_manager.findSystemFonts()):
        pytest.skip("needs the font IPAexMincho")
    code = 'def plot(fig):\n    fig.text(0.3, 0.5, "Radar レーダ")\n'
    config = figure("plot", font=["DejaVu Serif", "IPAexMincho"])
    project = make_project(tmp_path, config, good=code)
    found = engine.figure(project)["figures"][0]["findings"]
    assert {f["code"] for f in found} == {"empty-margin"}


def test_declared_inputs(tmp_path):
    project = paper(tmp_path, figure("plot", inputs=["raw.h5"]))
    with pytest.raises(engine.EngineError, match=r"no such input: raw\.h5"):
        engine.figure(project)


# --- the checks


@pytest.fixture(scope="module")
def findings(tmp_path_factory):
    pytest.importorskip("manim")
    pytest.importorskip("matplotlib")
    config = '[paper]\nformats = ["pdf"]\n'
    names = [name for name in EXPECTED if LATEX or name not in FORMULAS]
    # "Lost" and "lost" would be the same file on Windows.
    ids = {name: name if name[0].isupper() else f"plot-{name}" for name in names}
    config += "".join(figure(i, name, source="bad.py") for name, i in ids.items())
    result = engine.figure(paper(tmp_path_factory.mktemp("bad"), config), jobs=8)
    found = {row["figure"]: row["findings"] for row in result["figures"]}
    return {name: found[i] for name, i in ids.items()}


@pytest.mark.parametrize("name", EXPECTED)
def test_checks_find_what_is_wrong_and_nothing_else(findings, name):
    if name not in findings:
        pytest.skip("needs LaTeX and dvisvgm")
    found = {f["code"] for f in findings[name]}
    if name not in ("Low",):  # these small drawings do not fill their figure
        found -= {"empty-margin"}
    assert found == EXPECTED[name], findings[name]


def test_findings_point_to_the_code(findings):
    lines = BAD.splitlines()
    assert "Line(1.5" in lines[findings["Crossed"][0]["line"] - 1]
    assert "in the way" in lines[findings["crossed"][0]["line"] - 1]
    assert "“struck out”" in findings["Crossed"][0]["message"]
    assert "(and 10 more like this)" in findings["labels"][2]["message"]


def test_allowed_findings_are_kept_but_do_not_fail(tmp_path, capsys):
    config = figure("crossed", source="bad.py", allow=["text-crossed"])
    paper(tmp_path, config + figure("photo", source="bad.py"))
    assert cli.main(["figure", "crossed", "--project", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert re.search(r"^bad\.py:\d+: allowed: .*\[text-crossed\]$", out, re.M)
    assert out.splitlines()[-1] == "0 errors, 0 warnings, 1 allowed"
    assert cli.main(["figure", "--project", str(tmp_path)]) == 3
    assert re.search(r"^bad\.py:\d+: error: .*\[low-resolution\]$", capsys.readouterr().out, re.M)


# --- LaTeX and the command line


def test_latex(tmp_path, capsys):
    config = '[paper]\nstyle = "acm-sigconf"\nout = "paper/img"\nmain = "paper/main.tex"\n'
    config += figure("a", "plot", caption=r"5% or 5\% of $x_1$.", alt="5% & {falling}.")
    config += figure("b", "plot", width="double") + figure("c", "plot", width="4in")
    paper(tmp_path, config)
    assert cli.main(["latex", "a", "--project", str(tmp_path)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "% note: a needs making: not made yet",
        r"\begin{figure}[t]",
        r"  \centering",
        r"  \includegraphics[width=\columnwidth]{img/a.pdf}",
        r"  \caption{5\% or 5\% of $x_1$.}",
        r"  \Description{5\% \& \{falling\}.}",
        r"  \label{fig:a}",
        r"\end{figure}",
        "",
    ]
    cli.main(["latex", "b", "c", "--json", "--project", str(tmp_path)])
    code = json.loads(capsys.readouterr().out)["code"]
    assert code["b"].startswith(r"\begin{figure*}") and r"[width=\textwidth]" in code["b"]
    assert "% TODO: write the caption\n" in code["b"]
    assert code["c"].startswith(r"\begin{figure*}") and r"\includegraphics{" in code["c"]


def test_status_of_a_paper_without_slides(tmp_path, capsys):
    paper(tmp_path, figure("plot"))
    assert cli.main(["status", "--project", str(tmp_path)]) == 0  # does not look for PowerPoint
    assert capsys.readouterr().out == "figure plot  [good.py plot]  needs making: not made yet\n"
