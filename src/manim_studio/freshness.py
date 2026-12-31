"""Does a part have to be rendered again?

A rendered part remembers what it was made from: a *recipe* (scene code, settings, versions) and
its *inputs* (every project file the scene read, recorded while it ran). It is stale as soon as
one of these differs. When in doubt we render: a needless render costs time, a missed one puts a
wrong figure in front of an audience.
"""

from __future__ import annotations

import ast
import hashlib
import os
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from .bundle import Bundle, BundleError
from .project import PartSpec, Project

REVISION = 3  # raise when worker.py starts to produce different files from the same scene
FIGURE_REVISION = 1  # the same for figure.py and the *_figure.py modules
# Code that can reach any name in the file defeats the analysis below.
_DYNAMIC = {"globals", "locals", "vars", "eval", "exec"}


def recipe(project: Project, spec: PartSpec) -> dict:
    made_from = {
        "source": spec.source,
        "scene": spec.scene,
        "code": scene_digest((project.root / spec.source).read_bytes(), spec.scene),
        "size": f"{spec.width}x{spec.height}",
        "fps": spec.fps,
        "background": spec.background,
        "manim": library_version("manim"),
        "revision": REVISION,
    }
    if figure := spec.figure:  # the slide version of a figure of a paper
        made_from["figure"] = [round(figure.width, 4), round(figure.height, 4), figure.look]
        made_from["engine"] = f"{figure.engine} {library_version(figure.engine)}"
        made_from["figure revision"] = FIGURE_REVISION
    return made_from


def why_stale(project: Project, spec: PartSpec) -> str | None:
    """A short reason, or None if the rendered part is still good."""
    if not (project.root / spec.source).is_file():
        return f"{spec.source} is missing"
    folder = project.folder(spec.id)
    if not folder.exists():
        return "not rendered yet"
    try:
        bundle = Bundle.load(folder)
    except BundleError as e:
        return f"unusable: {e}"
    wanted = recipe(project, spec)
    for key, value in wanted.items():
        if bundle.recipe.get(key) != value:
            special = {"code": "scene code changed", "revision": "manim-studio was updated"}
            special["figure revision"] = special["revision"]
            return special.get(key, f"{key} changed")
    for path, digest in bundle.inputs.items():
        if file_digest(project.root / path) != digest:
            return f"{path} changed"
    for path in spec.figure.inputs if spec.figure else ():
        if path not in bundle.inputs:
            return f"{path} was added to the inputs"
    return None


def file_digest(path: Path) -> str | None:
    """Of the content of a file, or of the names in a folder."""
    try:
        if path.is_dir():
            names = sorted(n for n in os.listdir(path) if n[0] != "." and n != "__pycache__")
            return hashlib.sha256("\n".join(names).encode("utf-8", "surrogateescape")).hexdigest()
        with path.open("rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest()
    except OSError:
        return None


def scene_digest(source: bytes, scene: str) -> str:
    """Hash the part of a file that a scene can depend on.

    Everything at module level counts, except functions and classes that the scene does not
    mention, directly or through others. So editing one scene does not touch its neighbours, and
    neither do comments or formatting.
    """
    try:
        body = ast.parse(source).body
    except (SyntaxError, ValueError):
        return hashlib.sha256(source).hexdigest()  # rendering will explain what is wrong
    optional: dict[str, list[ast.stmt]] = {}
    for node in body:
        plain = isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
        if plain and not node.decorator_list:  # a decorator may do anything, so keep those
            optional.setdefault(node.name, []).append(node)
    if scene in optional:
        skippable = {id(node) for nodes in optional.values() for node in nodes}
        pending = [node for node in body if id(node) not in skippable] + optional.pop(scene)
        kept = set()
        while pending:
            node = pending.pop()
            kept.add(id(node))
            names = _mentions(node)
            if names & _DYNAMIC:
                break
            for name in names & optional.keys():
                pending += optional.pop(name)
        else:
            body = [node for node in body if id(node) in kept]
    return hashlib.sha256("\n".join(ast.dump(node) for node in body).encode()).hexdigest()


def _mentions(node: ast.AST) -> set[str]:
    found = set()
    for child in ast.walk(node):
        if isinstance(child, ast.Name):
            found.add(child.id)
        elif isinstance(child, ast.Constant) and isinstance(child.value, str):
            found.add(child.value)  # e.g. getattr(module, "Helper")
    return found


def library_version(library: str) -> str:
    try:
        return version(library)
    except PackageNotFoundError:
        return "missing"
