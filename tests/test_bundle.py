import json

import pytest

from manim_studio.bundle import MANIFEST, Bundle, BundleError, Step, check_id


@pytest.fixture
def bundle(tmp_path):
    (tmp_path / "a.mp4").write_bytes(b"\0\0\0\x20ftypisom")
    for name in ("a.png", "final.png"):
        (tmp_path / name).write_bytes(b"\x89PNG\r\n\x1a\n...")
    b = Bundle(
        folder=tmp_path,
        id="p",
        scene="S",
        width=640,
        height=360,
        steps=(Step("one", "a.mp4", "a.png", 1.0),),
        still="final.png",
        content="0",
        recipe={"source": "s.py"},
        inputs={"data.csv": None},
    )
    b.save()
    return b


def edit(bundle, change):
    path = bundle.folder / MANIFEST
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_round_trip(bundle):
    assert Bundle.load(bundle.folder) == bundle


def test_manifest_does_not_reveal_local_paths(bundle):
    assert str(bundle.folder) not in (bundle.folder / MANIFEST).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["../a.mp4", "/etc/passwd", "sub/a.mp4", "..\\a.mp4", "..", ""])
def test_manifest_cannot_reach_outside_its_folder(bundle, name):
    edit(bundle, lambda d: d["steps"][0].update(clip=name))
    with pytest.raises(BundleError, match="illegal file name"):
        Bundle.load(bundle.folder)


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda d: d.update(schema=99), "schema"),
        (lambda d: d.update(steps=[]), "at least one step"),
        (lambda d: d.pop("still"), "malformed"),
        (lambda d: d.update(still="gone.png"), "missing file"),
    ],
)
def test_bad_manifests_are_reported(bundle, change, message):
    edit(bundle, change)
    with pytest.raises(BundleError, match=message):
        Bundle.load(bundle.folder)


def test_damaged_files_are_reported(bundle):
    (bundle.folder / "final.png").write_bytes(b"not a picture")
    with pytest.raises(BundleError, match="not a PNG or MP4"):
        Bundle.load(bundle.folder)


def test_folder_without_manifest(tmp_path):
    with pytest.raises(BundleError, match="not a part"):
        Bundle.load(tmp_path)


@pytest.mark.parametrize("part_id", ["", "a b", "a/b", "../x", "-x", "é"])
def test_invalid_ids(part_id):
    with pytest.raises(BundleError):
        check_id(part_id)
