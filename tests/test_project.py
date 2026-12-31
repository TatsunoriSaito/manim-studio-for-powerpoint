import pytest

from manim_studio.project import CONFIG, Project, ProjectError


def load(folder, text):
    (folder / CONFIG).write_text(text, encoding="utf-8")
    return Project.find(folder)


PART = '[parts.a]\nsource = "s.py"\nscene = "A"\n'


def test_defaults_can_be_set_for_all_and_per_part(tmp_path):
    text = 'deck = "talk.pptx"\n[defaults]\nfps = 60\nsize = "640x360"\n'
    text += PART + '[parts.b]\nsource = "x/s.py"\nscene = "B"\nsize = "360x360"\n'
    project = load(tmp_path, text)
    a, b = project.select([])
    assert (a.width, a.height, a.fps, a.background) == (640, 360, 60, "#000000")
    assert (b.width, b.height, b.fps, b.source) == (360, 360, 60, "x/s.py")
    assert project.deck == tmp_path / "talk.pptx"


def test_the_project_is_found_from_below(tmp_path):
    (tmp_path / "scenes" / "deep").mkdir(parents=True)
    load(tmp_path, PART)
    assert Project.find(tmp_path / "scenes" / "deep").root == tmp_path


@pytest.mark.parametrize(
    "text, message",
    [
        ("parts = 3", "must be tables"),
        ("[parts.a]\nsource = 's.py'", "needs scene"),
        (PART + "sise = '1x1'", "unknown key in .*sise"),
        ("dek = 'x'\n" + PART, "unknown key in the top level: dek"),
        (PART + "size = '641x360'", "even numbers"),
        (PART + "size = '640'", "even numbers"),
        (PART + "fps = '30'", "wrong type for fps"),
        (PART + "fps = 0", "must be positive"),
        (PART + "background = 'white'", "must look like"),
        (PART.replace('"A"', '"A.b"'), "class name"),
        (PART.replace("parts.a", 'parts."../a"'), "invalid part id"),
        (PART + PART.replace("parts.a", "parts.A"), "differ only in case"),
        ("figures = 3", "must be tables"),
        ("[parts", "manim-studio.toml"),
    ],
)
def test_mistakes_are_explained(tmp_path, text, message):
    with pytest.raises(ProjectError, match=message):
        load(tmp_path, text)


def test_unknown_parts_and_empty_projects(tmp_path):
    with pytest.raises(ProjectError, match="known parts: a"):
        load(tmp_path, PART).select(["b"])
    with pytest.raises(ProjectError, match="defines no"):
        load(tmp_path, "").select([])


def test_no_project(tmp_path):
    with pytest.raises(ProjectError, match="no manim-studio.toml"):
        Project.find(tmp_path)
