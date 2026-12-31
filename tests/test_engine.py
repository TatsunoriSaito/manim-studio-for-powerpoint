"""The rules of the engine, with rendering and PowerPoint replaced by stand-ins."""

import json
import shutil
from types import SimpleNamespace

import pytest

from conftest import make_project, part
from manim_studio import __version__, engine
from manim_studio.cli import main
from manim_studio.powerpoint import OpenDeck, PowerPointError
from manim_studio.render import RenderError


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Two parts, both stale. ``stale``, ``broken`` and ``answer`` can be changed by the tests."""
    text = 'deck = "talk.pptx"\n' + part("a", "Three") + part("b", "Two")
    w = SimpleNamespace(project=make_project(tmp_path, text), calls=[], rendered=[], broken=set())
    w.stale = {"a", "b"}
    w.answer = {"deck": "talk.pptx", "unsaved": False, "warnings": []}
    w.answer |= {"updated": [], "current": [], "other": []}
    w.project.deck.write_bytes(b"")

    def render_part(project, spec):
        if spec.id in w.broken:
            raise RenderError("boom")
        w.rendered.append(spec.id)
        w.stale.discard(spec.id)
        return SimpleNamespace(steps=[1, 2])

    def call(operation, deck, folders, **options):
        w.calls.append((operation, deck, list(folders), options))
        if isinstance(w.answer, Exception):
            raise w.answer
        return dict(w.answer)

    monkeypatch.setattr(
        engine, "why_stale", lambda _, spec: "changed" if spec.id in w.stale else None
    )
    monkeypatch.setattr(engine, "render_part", render_part)
    monkeypatch.setattr(engine.bridge, "call", call)
    monkeypatch.chdir(tmp_path)
    return w


def test_sync_renders_only_what_is_stale(world):
    world.stale = {"b"}
    world.answer["updated"] = [{"part": "b", "slide": 1}]
    world.answer["other"] = [{"part": "x", "slide": 2}]
    result = engine.sync(world.project)
    assert world.rendered == ["b"]
    assert [r["part"] for r in result["rendered"]] == ["b"] and result["unchanged"] == ["a"]
    assert result["not_placed"] == ["a"]
    assert result["not_in_project"] == [{"part": "x", "slide": 2}]
    assert world.calls == [("update", world.project.deck, ["a", "b"], {"force": False})]


def test_a_failed_render_leaves_the_deck_alone(world):
    world.broken = {"b"}
    with pytest.raises(engine.EngineError, match="b: boom"):
        engine.sync(world.project)
    assert world.calls == []
    assert world.rendered == ["a"]  # not lost: the next attempt does not repeat it


def test_a_missing_deck_is_noticed_before_rendering(world):
    world.project.deck.unlink()
    with pytest.raises(engine.EngineError, match="no such presentation"):
        engine.sync(world.project)
    assert world.rendered == []


def test_parts_can_be_chosen_and_forced(world):
    world.stale = set()
    world.answer["other"] = [{"part": "b", "slide": 1}]
    result = engine.sync(world.project, ["a"], force=True)
    assert world.rendered == ["a"] and result["not_in_project"] == []


def test_insert_renders_first_if_needed(world, monkeypatch):
    monkeypatch.setattr(engine.Bundle, "load", lambda folder: SimpleNamespace(id=folder.name))
    world.answer = {"deck": "talk.pptx", "part": "a", "slide": 2, "warnings": []}
    engine.insert(world.project, "a", slide=2)
    assert world.rendered == ["a"]
    assert world.calls[0][0] == "insert" and world.calls[0][3]["slide_index"] == 2
    with pytest.raises(engine.EngineError, match="neither a part of the project"):
        engine.insert(world.project, "nope")


def test_status_works_without_powerpoint(world):
    world.answer = PowerPointError("no Windows here")
    result = engine.status(world.project)
    assert [p["render_needed"] for p in result["parts"]] == ["changed", "changed"]
    assert "no Windows here" in result["warnings"][0]
    assert world.rendered == []


def test_command_line_output(world, capsys):
    world.answer["updated"] = [{"part": "a", "slide": 3}]
    assert main(["sync", "--json"]) == 0
    out, err = capsys.readouterr()
    assert json.loads(out)["updated"] == [{"part": "a", "slide": 3}]
    assert "rendering a (changed)" in err
    assert main(["sync"]) == 0
    assert "replaced a on slide 3 of talk.pptx" in capsys.readouterr().out


def test_an_open_presentation_is_addressed_by_its_name(world):
    """As the add-in does it; such a presentation may not even have a file."""
    assert main(["sync", "--open", "Präsentation 1"]) == 0
    deck = world.calls[-1][1]
    assert isinstance(deck, OpenDeck) and deck == "Präsentation 1"
    with pytest.raises(SystemExit):
        main(["sync", "--open", "a", "--deck", "b"])


def test_command_line_errors(world, capsys):
    world.broken = {"a", "b"}
    assert main(["sync", "--json"]) == 1
    answer = json.loads(capsys.readouterr().out)
    assert "a: boom" in answer["error"] and answer["kind"] == "EngineError"
    assert main(["sync"]) == 1
    assert "error: a: boom" in capsys.readouterr().err
    shutil.rmtree(world.project.root / ".manim-studio", ignore_errors=True)
    (world.project.root / "manim-studio.toml").unlink()
    assert main(["sync"]) == 1
    assert "no manim-studio.toml" in capsys.readouterr().err


def test_doctor_tells_what_is_missing(monkeypatch, capsys):
    there = {"manim": "0.22.1", "matplotlib": "3.11.2"}
    monkeypatch.setattr(engine, "library_version", lambda name: there.get(name, "missing"))
    monkeypatch.setattr(engine.shutil, "which", lambda name: None)
    windows = {"python": "3.13.1", "pywin32": "312", "powerpoint": "16.0.1", "platform": "x64"}
    monkeypatch.setattr(engine.bridge, "call", lambda *request: dict(windows))
    assert main(["doctor", "--json"]) == 0  # LaTeX and the figures are optional
    result = json.loads(capsys.readouterr().out)
    states = {row["name"]: row["state"] for row in result["checks"]}
    assert states == {
        "manim": "ok",
        "LaTeX": "optional",
        "matplotlib": "ok",
        "pypdf": "optional",
        "pywin32": "ok",
        "PowerPoint": "ok",
    }
    windows["powerpoint"] = windows["platform"] = None
    there["manim-studio"] = "0.7.4"  # another project, with the same module and command
    assert main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert "missing   PowerPoint: no desktop PowerPoint found" in out
    assert "missing   name clash" in out


def test_doctor_without_windows(monkeypatch, capsys):
    def call(*request):
        raise PowerPointError("PowerPoint needs Windows, or WSL on Windows")

    monkeypatch.setattr(engine.bridge, "call", call)
    assert main(["doctor"]) == 1
    assert "missing   PowerPoint: PowerPoint needs Windows" in capsys.readouterr().out


def test_version(capsys):
    with pytest.raises(SystemExit) as end:
        main(["--version"])
    assert end.value.code == 0
    assert capsys.readouterr().out == f"manim-studio-for-powerpoint {__version__}\n"
