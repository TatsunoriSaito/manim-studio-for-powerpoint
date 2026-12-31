"""End-to-end tests against a real PowerPoint. All facts come from one session (see scenario)."""

import json
import re
import shutil
import subprocess
import zipfile

import pytest

from conftest import ROOT, SMALL, make_project, part, windows_path
from manim_studio import addin, addin_texts
from manim_studio.bridge import local_path

pytest.importorskip("pptx")
pytestmark = pytest.mark.powerpoint
A, P, FADE, SPIN = 1, 83, 10, 61  # Appear, Play, ...
CLICK, WITH, AFTER = 1, 2, 3
STILL = "probe final state"
STEPS = ["probe step 1: circle", "probe step 2: square", "probe step 3: move"]
ONE, TWO = "probe step 1: one", "probe step 2: two"
FIRST = " (first frame)"


def step(name, start=CLICK):
    """The effects of one step: show and play the clip, show and hide its first frame."""
    clip = [[name, A, start], [name, P, WITH]]
    return clip + [[name + FIRST, A, WITH]] * 2


def new_deck(path, slides=1):
    from pptx import Presentation

    new = Presentation()
    new.slide_width, new.slide_height = 12192000, 6858000
    for _ in range(slides):
        new.slides.add_slide(new.slide_layouts[6]).shapes.add_textbox(0, 0, 9, 9).name = "mine"
    new.save(path)
    return path


@pytest.fixture(scope="module")
def session(rendered, windows_python, tmp_path_factory):
    folder = tmp_path_factory.mktemp("deck")
    deck, pdf = new_deck(folder / "deck.pptx"), folder / "out" / "deck.pdf"
    pdf.parent.mkdir()
    parts = [rendered[name].folder for name in ("Three", "Two", "Square", "Other")]
    done = subprocess.run(
        [windows_python, "-X", "utf8", windows_path(ROOT / "tests" / "powerpoint_scenario.py")]
        + [windows_path(p) for p in (ROOT / "src", *parts, deck)]
        + [windows_path(pdf.parent) + "\\deck.pdf"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180,
    )
    assert done.returncode == 0, done.stderr
    facts = json.loads(done.stdout.splitlines()[-1])
    if "skip" in facts:
        pytest.skip(facts["skip"])
    return facts, deck, pdf


@pytest.fixture
def facts(session):
    return session[0]


# --- inserting -----------------------------------------------------------------------------------


def test_each_step_is_one_click_and_the_still_comes_last(facts):
    expected = [effect for name in STEPS for effect in step(name)]
    assert facts["inserted"]["timeline"] == [*expected, [STILL, A, AFTER]]


def test_the_first_frame_covers_each_clip_while_it_is_rewound(facts):
    """Otherwise the old last frame flashes when a clip is played again after going back."""
    layers = [layer for name in STEPS for layer in (name, name + FIRST)]
    assert facts["layers"] == [*layers, STILL]
    assert facts["covers"] == {name + FIRST: [True, [[False, 0], [True, 0.15]]] for name in STEPS}


def test_a_part_is_a_single_object(facts):
    assert facts["inserted"]["z"] == ["mine", "probe"]
    assert facts["inserted"]["parts"] == [[100, 120, 640, 360, 0]]


def test_clicking_on_the_video_is_not_intercepted(facts):
    assert facts["inserted"]["buttons"] == []
    assert facts["click_actions"] == [0] * 7


# --- replacing -----------------------------------------------------------------------------------


def test_nothing_is_done_if_the_content_is_the_same(facts):
    assert facts["unchanged"]["updated"] == []
    assert [r["slide"] for r in facts["unchanged"]["current"]] == [1]


def test_order_triggers_and_effects_of_the_user_are_kept(facts):
    after = facts["after_fewer"]
    assert after["timeline"] == [
        *step(ONE),
        ["note", A, CLICK],
        *step(TWO, AFTER),  # the user's trigger, not our default
        [STILL, FADE, AFTER],
        ["probe", SPIN, CLICK],
    ]
    assert facts["still"] == [0.75, 0.25]  # duration and delay


def test_buttons_are_kept(facts):
    assert facts["edited"]["buttons"][0] == ["button", [[STEPS[0], P], ["note", FADE]]]
    assert facts["after_fewer"]["buttons"] == [
        ["button", [[ONE, P], ["note", FADE]]],
        # The part itself, twice: the second button was the step that no longer exists.
        ["probe", [["note", SPIN], ["note", SPIN]]],
    ]
    assert facts["edited_starts"] == facts["fewer_starts"] == ["click", "after", "click", "click"]


def test_place_size_and_description_are_kept(facts):
    assert facts["after_fewer"]["z"] == ["mine", "probe", "note", "button"]
    assert facts["after_fewer"]["parts"] == [[200, 120, 320, 180, 10]]
    assert facts["copy_after_fewer"]["parts"] == [[100, 120, 640, 360, 0]]
    assert facts["alt"] == "my description"


def test_new_clips_play_to_their_end(facts):
    """PowerPoint keeps the length of the old clip in the effect."""
    assert len(facts["fewer_times"]) == 3 and len(facts["more_times"]) == 4
    for effect, clip in facts["fewer_times"] + facts["more_times"]:
        assert effect == pytest.approx(clip, abs=0.02)
    assert facts["fewer_times"][0][1] > facts["more_times"][0][1] + 0.5


def test_steps_can_be_added_and_removed(facts):
    assert facts["after_more"]["timeline"] == [
        *step(STEPS[0]),
        ["note", A, CLICK],
        *step(STEPS[1], AFTER),
        *step(STEPS[2]),
        [STILL, FADE, AFTER],
        ["probe", SPIN, CLICK],
    ]
    warnings = facts["fewer"]["warnings"]
    assert [w.split(";")[0] for w in warnings] == [
        "slide 1, probe: 2 steps instead of 3",
        "slide 2, probe: 2 steps instead of 3",
    ]
    assert all("(note)" in w for w in warnings)


def test_parts_from_before_there_were_covers_get_them(facts):
    assert facts["old_layers"] == [*STEPS, STILL]
    assert facts["old"]["warnings"] == []
    first, second, third = STEPS
    assert facts["old_covers"] == {
        first + FIRST: [True, [[False, 0.5], [True, 0.65]]],  # together with the clip
        second + FIRST: [False, []],  # played by a button: the cover would hide it
        third + FIRST: [True, [[False, 0], [True, 0.15]]],
    }
    assert facts["old_state"]["timeline"] == [
        *step(first),
        [second, A, CLICK],
        *step(third),
        [STILL, A, AFTER],
    ]
    assert facts["old_again"]


def test_another_aspect_ratio_changes_only_the_height(facts):
    assert facts["after_square"]["parts"] == [[200, 120, 320, 320, 10]]
    assert "aspect ratio" in facts["square"]["warnings"][0]


def test_copies_and_other_parts_on_a_slide_are_kept_apart(facts):
    assert [u["slide"] for u in facts["pasted"]["updated"]] == [1, 2, 2]
    assert [o["part"] for o in facts["pasted"]["other"]] == ["other"]
    after = facts["after_pasted"]
    assert sorted(p[0] for p in after["parts"]) == [0, 100, 300]
    names = [e[0] for e in after["timeline"] if e[0] != "note"]
    once = [effect[0] for name in (ONE, TWO) for effect in step(name)] + [STILL]
    assert [n for n in names if n.startswith("probe")] == once * 2
    assert sum(n.startswith("other") for n in names) == 9
    assert [u["part"] for u in facts["only_other"]["updated"]] == ["other"]


def test_too_many_videos_give_a_warning(facts):
    assert len(facts["six_videos"]) == 1 and "has 6 videos" in facts["six_videos"][0]


def test_parts_that_were_taken_apart_are_reported(facts):
    for case in ("ungrouped", "nested"):
        assert "slide 3 has a part that was ungrouped" in facts[case]["warnings"][0]
    assert facts["listing"]["warnings"] == []
    assert [p["slide"] for p in facts["listing"]["parts"]] == [1, 2]


# --- safety --------------------------------------------------------------------------------------


def test_a_failed_replacement_leaves_the_slide_alone(facts):
    assert facts["update_broken"]
    assert facts["after_broken"] == facts["before_broken"]


@pytest.mark.parametrize(
    "case, message",
    [
        ("crash", "crash"),
        ("lost_file", "was not changed"),
        ("damaged", "damaged file"),
        ("locked", "open somewhere else"),
        ("read_only", "write-protected"),
        ("in_use", "in use"),
    ],
)
def test_the_file_survives(facts, case, message):
    reported, unchanged = facts[case]
    assert message in reported and unchanged


def test_changes_by_others_are_not_overwritten(facts):
    assert "changed by someone else" in facts["other_writer"][0] and facts["theirs_kept"]


def test_an_open_presentation_is_edited_in_place_and_not_saved(facts):
    assert facts["open"] == [False, False, True]
    assert facts["still_open"] == 2


def test_one_undo_takes_back_the_whole_update(facts):
    """Two slides, and a step less: effects of deleted shapes need special care."""
    assert facts["replaced"] and facts["undone"]


def test_never_mixes_up_files_of_the_same_name(facts):
    assert "another trial 日本語.pptx is open" in facts["same_name"]


def test_no_temporary_files_stay_behind(facts):
    assert facts["leftovers"] == ["deck.pptx", "elsewhere", "out", "trial 日本語.pptx"]


# --- the result ----------------------------------------------------------------------------------


def test_file_is_self_contained(session):
    facts, deck, _ = session
    assert facts["embedded"] == [True, True, True]
    with zipfile.ZipFile(deck) as z:
        names = z.namelist()
        rels = "".join(z.read(n).decode() for n in names if n.endswith(".rels"))
        slides = "".join(z.read(n).decode() for n in names if re.match(r"ppt/slides/s.*xml$", n))
        tags = "".join(z.read(n).decode() for n in names if n.startswith("ppt/tags/"))
        text = "".join(z.read(n).decode() for n in names if n.endswith((".xml", ".rels")))
    assert sum(n.endswith(".mp4") for n in names) == 3  # old clips are gone, copies are shared
    assert 'TargetMode="External"' not in rels
    assert not any("vba" in n.lower() or "activeX" in n for n in names)
    assert "playFrom" in slides
    assert "MANIM_STUDIO_PART" in tags
    for private in ("scenes.py", "step_0", "final.png", "pytest-of", ".manim-studio"):
        assert private not in text


@pytest.mark.skipif(not shutil.which("pdftoppm"), reason="needs poppler")
def test_pdf_has_one_page_per_slide_showing_the_final_state(session, rendered, tmp_path):
    import numpy as np
    from PIL import Image

    _, _, pdf = session
    subprocess.run(["pdftoppm", "-r", "72", "-png", pdf, tmp_path / "page"], check=True)
    pages = sorted(tmp_path.glob("page*.png"))
    assert len(pages) == 2  # the slide and its duplicate; not one page per step
    page = np.asarray(Image.open(pages[1]).convert("RGB")).astype(int)
    bundle = rendered["Three"]
    still = Image.open(bundle.path(bundle.still)).convert("RGB").resize((640, 360))
    difference = np.abs(page[120:480, 100:740] - np.asarray(still).astype(int)).max(axis=2)
    assert (difference > 48).mean() < 0.01


# --- one command ---------------------------------------------------------------------------------


@pytest.mark.parametrize("language", ["en", "ja"])
def test_the_add_in_does_all_this_from_the_ribbon(windows_python, tmp_path, language):
    """Insert, answer the question about trust, change the code, update, undo."""
    where = "import os; print(os.environ['LOCALAPPDATA'])"
    shown = subprocess.run([windows_python, "-c", where], capture_output=True, text=True).stdout
    installed = local_path(shown.strip()) / "manim-studio-addin" / "manim_studio"
    if not installed.exists():
        pytest.skip("not installed; run: manim-studio addin install")
    for name in addin.FILES:
        source = ROOT / "src" / "manim_studio" / name
        message = "the installed add-in is not this one; run: manim-studio addin install"
        assert (installed / name).read_bytes() == source.read_bytes(), message

    make_project(tmp_path, SMALL + part("a", "Three") + part("b", "Two"))
    deck = new_deck(tmp_path / "講演 1.pptx", slides=3)
    before = deck.read_bytes()
    script = windows_path(ROOT / "tests" / "addin_scenario.py")
    done = subprocess.run(
        [windows_python, "-X", "utf8", script, windows_path(deck), language],
        capture_output=True,
        encoding="utf-8",
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    facts = json.loads(done.stdout.splitlines()[-1])
    if "skip" in facts:
        pytest.skip(facts["skip"])
    assert facts["connected"]
    say = {"en": addin_texts.EN, "ja": addin_texts.JA}[language]
    assert facts["listed"]["parts"] == [[i, say["not placed"], ""] for i in "ab"]
    assert facts["listed"]["enabled"] == ["sync", "reload"]
    assert facts["refused"] == ["mine"]  # the answer was "no"
    assert say["inserted"].format(part="a", slide=2) in facts["inserted"]["message"]
    assert say["unsaved"] in facts["inserted"]["message"]
    assert facts["inserted"]["parts"][0] == ["a", say["up to date"], "2"]
    place = say["place"].format(part="a", slide=2)
    assert say["replaced"].format(places=place) in facts["updated"]["message"]
    assert facts["contents"][0] != facts["contents"][1]
    assert facts["contents"][2] == facts["contents"][0]  # one Ctrl+Z
    assert "nonsense" in facts["failed"]["message"]
    assert facts["failed"]["parts"][0][1] == say["out of date"]
    assert facts["contents"][3] == facts["contents"][0]
    assert facts["ended"]
    assert deck.read_bytes() == before


HOLD = """
import sys
from win32com.client import DispatchEx
app = DispatchEx("PowerPoint.Application")
print(app.Presentations.Count, flush=True)
sys.stdin.read()
if app.Presentations.Count + app.ProtectedViewWindows.Count == 0:
    app.Quit()
"""


@pytest.fixture
def running_powerpoint(windows_python):
    """Starting PowerPoint takes seconds; the session above has already tested that."""
    pipes = {"stdin": subprocess.PIPE, "stdout": subprocess.PIPE}
    with subprocess.Popen([windows_python, "-c", HOLD], **pipes) as process:
        process.stdout.readline()
        yield
        process.stdin.close()


@pytest.mark.usefixtures("running_powerpoint")
def test_from_source_code_to_slide(windows_python, tmp_path, capfd, monkeypatch):
    """Two scenes on two slides, used from a folder that knows nothing of this repository."""
    from PIL import Image

    from manim_studio.cli import main

    def run(*command):
        code = main([*command, "--json"])
        return code, json.loads(capfd.readouterr().out)

    text = 'deck = "talk.pptx"\n' + SMALL + part("a", "Three") + part("b", "Two")
    make_project(tmp_path, text)
    deck = new_deck(tmp_path / "talk.pptx", slides=2)
    monkeypatch.setenv("MANIM_STUDIO_WINDOWS_PYTHON", windows_python)
    monkeypatch.chdir(tmp_path)
    for command in (["a", "--slide", "1"], ["b", "--slide", "1"], ["a", "--slide", "2"]):
        assert run("insert", *command)[0] == 0
    before = deck.read_bytes()
    assert run("sync")[1]["updated"] == [] and deck.read_bytes() == before

    scenes = tmp_path / "scenes.py"
    scenes.write_text(scenes.read_text().replace("color=BLUE", "color=PURPLE"))
    status = run("status")[1]
    assert status["deck"] == "talk.pptx" and status["open"] is False
    parts = status["parts"]
    assert [(p["slides"], p["update_needed"]) for p in parts] == [([1, 2], True), ([1], False)]
    result = run("sync")[1]
    assert [r["part"] for r in result["rendered"]] == ["a"] and result["unchanged"] == ["b"]
    assert [(u["part"], u["slide"]) for u in result["updated"]] == [("a", 1), ("a", 2)]
    assert deck.read_bytes() != before

    # Text and layout can be edited by other programs in between.
    from pptx import Presentation

    edited = Presentation(deck)
    placed = next(shape for shape in edited.slides[1].shapes if shape.name == "a")
    placed.left, placed.top, placed.width, placed.height = (12700 * n for n in (40, 200, 320, 180))
    edited.slides[1].shapes[0].text_frame.text = "edited"
    edited.save(deck)
    assert len(run("sync", "--force", "a")[1]["updated"]) == 2
    placed = next(shape for shape in Presentation(deck).slides[1].shapes if shape.name == "a")
    assert [round(n / 12700) for n in (placed.left, placed.top, placed.width)] == [40, 200, 320]

    before = deck.read_bytes()
    (picture,) = run("preview", "2")[1]["files"]
    with Image.open(picture) as image:  # purple turned into a red square at the left
        assert image.size == (1280, 720)
        assert image.convert("RGB").getpixel((1280 * 132 // 960, 1280 * 290 // 960))[0] > 200
        assert image.convert("RGB").getpixel((1200, 40)) == (255, 255, 255)
    assert deck.read_bytes() == before

    code, result = run("insert", "a", "--slide", "9")
    assert code == 1 and "there is no slide 9" in result["error"]
    assert deck.read_bytes() == before
