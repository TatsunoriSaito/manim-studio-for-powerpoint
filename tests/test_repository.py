"""The repository itself: links, versions, examples, and nothing private in published files."""

import json
import re
import subprocess
import zipfile
from pathlib import Path

import pytest

from manim_studio import __version__
from manim_studio.project import CONFIG, Project

ROOT = Path(__file__).parents[1]


def tracked(pattern: str = "*") -> list[Path]:
    try:
        run = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", pattern]
        names = subprocess.run(run, cwd=ROOT, capture_output=True, check=True, encoding="utf-8")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a Git repository")
    return [ROOT / name for name in names.stdout.split("\0") if name and (ROOT / name).is_file()]


def prose(file: Path) -> str:
    return re.sub(r"```.*?```", "", file.read_text("utf-8"), flags=re.S)


def anchors(file: Path) -> set[str]:
    """The anchors that GitHub makes from headings, and those written by hand."""
    text = prose(file)
    titles = re.findall(r"^#+ (.+)$", text, re.M)
    made = {re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-") for title in titles}
    return made | set(re.findall(r'<a id="([^"]+)">', text))


def test_links_lead_somewhere():
    broken = []
    for file in tracked("*.md"):
        for link in re.findall(r"\]\(([^)\s]+)\)", prose(file)):
            if link.startswith("http"):
                continue
            path, _, anchor = link.partition("#")
            target = (file.parent / path).resolve() if path else file
            if not target.exists() or (anchor and anchor not in anchors(target)):
                broken.append(f"{file.relative_to(ROOT)}: {link}")
    assert not broken


def test_versions_agree():
    plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text("utf-8"))
    assert plugin["version"] == __version__
    assert f"## [{__version__}]" in (ROOT / "CHANGELOG.md").read_text("utf-8")


@pytest.mark.parametrize("name", ["quickstart", "demo", "paper"])
def test_examples_load(name):
    project = Project.load(ROOT / "examples" / name / CONFIG)
    assert project.parts
    for part in project.parts.values():
        assert (project.root / part.source).is_file()


def test_quick_start_shows_the_example():
    guide = (ROOT / "docs/quickstart.md").read_text("utf-8")
    example = ROOT / "examples/quickstart"
    assert (example / "scenes/derivative.py").read_text("utf-8") in guide


def test_published_decks_name_nobody():
    """PowerPoint writes the account of whoever saves a file into it."""
    for file in tracked("*.pptx"):
        with zipfile.ZipFile(file) as deck:
            core = deck.read("docProps/core.xml").decode()
            everything = b"".join(deck.read(n) for n in deck.namelist() if n.endswith(".xml"))
        for field in ("dc:creator", "cp:lastModifiedBy"):
            assert not re.search(rf"<{field}>[^<]", core), f"{file.name}: {field} is not empty"
        assert not re.search(rb"[\w.]+@[\w.]+\.\w+|/home/\w|:\\Users", everything), file.name


def test_no_local_paths():
    place = re.compile(r"/home/(?!me\b|you\b|user\b)\w+|[A-Z]:\\\\?Users\\\\?(?!me\b|you\b|x\b)\w+")
    found = []
    for file in tracked():
        try:
            text = file.read_text("utf-8")
        except UnicodeDecodeError:
            continue
        found += [f"{file.relative_to(ROOT)}: {m.group()}" for m in place.finditer(text)]
    assert not found
