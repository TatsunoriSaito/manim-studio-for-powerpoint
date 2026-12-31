import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytest.importorskip("manim")
import av
import numpy as np
from PIL import Image

from conftest import SMALL, make_project, part
from manim_studio.freshness import why_stale
from manim_studio.render import RenderError, render

pytestmark = pytest.mark.manim


def frames(path):
    with av.open(str(path)) as f:
        return [
            x.reformat(format="rgb24", src_colorspace="ITU709").to_ndarray().astype(int)
            for x in f.decode(video=0)
        ]


def differing(a, b, threshold=48):
    return int((np.abs(a - b).max(axis=2) > threshold).sum())


def test_sections_become_steps(rendered):
    assert [s.name for s in rendered["Three"].steps] == ["circle", "square", "move"]


def test_clips_join_without_a_jump_and_end_in_the_final_state(rendered):
    bundle = rendered["Three"]
    clips = [frames(bundle.path(s.clip)) for s in bundle.steps]
    for before, after in zip(clips, clips[1:], strict=False):
        assert differing(before[-1], after[0]) < 100
    still = np.asarray(Image.open(bundle.path(bundle.still)).convert("RGB")).astype(int)
    assert differing(clips[-1][-1], still) < 400


def test_end_is_held_longer_than_powerpoint_cuts_off(rendered):
    for step in rendered["Three"].steps:
        last = frames(rendered["Three"].path(step.clip))[-7:]
        assert all(differing(frame, last[-1]) < 50 for frame in last)


def test_see_through_shapes_keep_their_shade_after_a_wait(tmp_path):
    project = make_project(tmp_path, SMALL + part("p", "SeeThrough"))
    bundle = render(project, project.parts["p"])
    for step in bundle.steps:
        clip = frames(bundle.path(step.clip))
        # Where both shapes overlap: in Manim's last picture, and in what we add.
        assert np.abs(clip[-6][90, 171] - clip[-1][90, 171]).max() <= 8


def test_colours_survive_as_tagged_bt709(rendered):
    bundle = rendered["Three"]
    with av.open(str(bundle.path(bundle.steps[-1].clip))) as f:
        codec = f.streams.video[0].codec_context
        assert (codec.name, codec.pix_fmt, codec.colorspace) == ("h264", "yuv420p", 1)
    centre_of_square = frames(bundle.path(bundle.steps[-1].clip))[-1][180, 187]
    assert np.abs(centre_of_square - (0xFC, 0x62, 0x55)).max() <= 4  # Manim RED


@pytest.mark.parametrize(
    "scene, message",
    [
        ("Broken", "boom from user code"),
        ("Still", "no animation"),
        ("Nope", "no scene called"),
        ("Slides", "is a Manim Slides scene"),
    ],
)
def test_failures_are_explained(tmp_path, scene, message):
    project = make_project(tmp_path, SMALL + part("p", scene))
    with pytest.raises(RenderError, match=message):
        render(project, project.parts["p"])
    assert not project.folder("p").exists()


def test_missing_latex_is_explained(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    project = make_project(tmp_path, SMALL + part("p", "Formula"))
    with pytest.raises(RenderError, match="need LaTeX and dvisvgm"):
        render(project, project.parts["p"])


def test_timeout_and_failed_render_keep_the_old_part(tmp_path):
    project = make_project(tmp_path, SMALL + part("p", "Two"))
    out = project.folder("p")
    render(project, project.parts["p"])
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    project = make_project(tmp_path, SMALL + part("p", "Endless", timeout=6))
    start = time.monotonic()
    with pytest.raises(RenderError, match=r"stopped after 6 s(.|\n)*got this far"):
        render(project, project.parts["p"])
    assert time.monotonic() - start < 15
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before
    assert sorted(p.name for p in (tmp_path / ".manim-studio").iterdir()) == [".gitignore", "parts"]


@pytest.mark.skipif(sys.platform == "win32", reason="sends a POSIX signal")
@pytest.mark.parametrize("name", ["SIGINT", "SIGTERM", "SIGHUP"])
def test_ctrl_c_stops_all_scenes_at_once(tmp_path, name):
    """So does closing the terminal, or pressing "stop" in the add-in."""
    make_project(tmp_path, SMALL + part("a", "Endless") + part("b", "Endless"))
    # Both at once, also on a computer with few processors, where one after the other is usual.
    command = [sys.executable, "-m", "manim_studio.cli", "render", "--jobs", "2"]
    process = subprocess.Popen(
        command,
        cwd=tmp_path,
        stderr=subprocess.PIPE,
        text=True,
        # A shell that runs the tests in the background tells them to ignore Ctrl+C.
        preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL),
    )
    children = Path(f"/proc/{process.pid}/task/{process.pid}/children")
    for _ in range(2):
        assert "rendering" in process.stderr.readline()
    time.sleep(1.5)
    process.send_signal(getattr(signal, name))
    assert "cancelled" in process.communicate(timeout=5)[1]
    assert process.returncode == 130 and not children.exists()
    running = subprocess.run(["pgrep", "-f", str(tmp_path)], capture_output=True, text=True)
    assert running.stdout == ""


SCENE = """
import random
from pathlib import Path
import numpy as np
from manim import *
from colours import MAIN

class A(Scene):
    def construct(self):
        radius = np.loadtxt(Path(__file__).parent.parent / "data.csv")
        Path("log.txt").write_text("written, so not an input")
        self.play(FadeIn(Circle(radius, color=MAIN).shift(RIGHT * random.random())), run_time=0.2)
"""


def test_everything_the_scene_reads_is_remembered(tmp_path):
    """And the same input gives the same output, so that an unchanged deck stays unchanged."""
    files = {"src__scene": SCENE, "src__colours": 'MAIN = "#3366CC"'}
    project = make_project(tmp_path, SMALL + part("a", "A", "src/scene.py"), **files)
    data, spec = tmp_path / "data.csv", project.parts["a"]
    data.write_text("1.5")
    assert why_stale(project, spec) == "not rendered yet"
    first = render(project, spec)
    assert why_stale(project, spec) is None
    assert set(first.inputs) == {"manim.cfg", "data.csv", "src/colours.py"}
    assert str(tmp_path) not in (first.folder / "manifest.json").read_text()
    assert not list(tmp_path.rglob("__pycache__"))

    for path, text in {
        data: "1",
        tmp_path / "src" / "colours.py": 'MAIN = "#CC3366"',
        tmp_path / "manim.cfg": "[CLI]\nframe_rate = 5",
    }.items():
        old = path.read_text() if path.exists() else None
        path.write_text(text)
        assert why_stale(project, spec) == f"{path.relative_to(tmp_path).as_posix()} changed"
        path.write_text(old) if old else path.unlink()
    assert why_stale(project, spec) is None
    assert render(project, spec).content == first.content

    louder = make_project(tmp_path, SMALL.replace("15", "20") + part("a", "A", "src/scene.py"))
    assert why_stale(louder, louder.parts["a"]) == "fps changed"
