"""Child process of render.py: runs the user's scene and writes the bundle.

Figures for a paper are made by figure_worker.py; ``record_figure`` turns them into bundles.

Every ``self.next_section()`` starts a new click step. Two facts drive the post-processing
(measurements in docs/feasibility-study.md):

* Manim's last frame of a section is one frame short of the finished animation, and PowerPoint
  stops a clip about two frames early. So each clip is extended with a short hold of the true end
  state, captured from the scene itself.
* Manim encodes BT.601 colours without tagging them, while HD players assume BT.709. So clips are
  converted to, and tagged as, BT.709; otherwise colours jump between clip and still.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import time
import traceback
from fractions import Fraction
from pathlib import Path

from .bundle import Bundle, Step
from .freshness import file_digest
from .project import STORE

HOLD_SECONDS = 0.25
# More threads make clips of this size slower, and several scenes are rendered at the same time.
ENCODER = {"crf": "16", "preset": "medium", "threads": "4"}
BT709 = 1  # code point for matrix, primaries and transfer in H.264 VUI


WINDOWS_FOLDERS = ("WINDIR", "PROGRAMDATA", "PROGRAMFILES", "APPDATA", "LOCALAPPDATA")


class InputRecorder:
    """Notes which project files the scene uses, so that a change to one makes the part stale."""

    def __init__(self, root: Path, source: Path):
        self.root, self.source, self.started = root, source, time.time()
        self.read, self.written, self.listed = set(), set(), set()
        self.ignored = {Path(__file__).resolve().parent}  # this package and the libraries
        self.ignored |= {Path(p).resolve() for p in (sys.prefix, sys.base_prefix)}
        system = ["/usr", "/etc", "/lib", "/proc", "/sys", "/dev", "/var", tempfile.gettempdir()]
        system += [os.environ.get(v) for v in WINDOWS_FOLDERS]
        # A project may itself be in such a folder; then its neighbours are data like any other.
        self.system = {Path(p).resolve() for p in system if p} - {root, *root.parents}
        sys.addaudithook(self._hook)  # cannot be removed; fine for a short-lived process

    def _hook(self, event: str, args: tuple) -> None:
        if event in ("os.listdir", "os.scandir") and isinstance(args[0], str | os.PathLike):
            if self._asked_by_the_scene():
                self.listed.add(os.path.abspath(args[0]))
        if event == "open" and isinstance(args[0], str | os.PathLike):
            path, mode, flags = args
            writes = set(mode) & set("wax+") if mode else flags & (os.O_WRONLY | os.O_RDWR)
            (self.written if writes else self.read).add(os.path.abspath(path))

    def _asked_by_the_scene(self) -> bool:
        """Python lists folders, too, to find modules; that says nothing about the picture."""
        frame = sys._getframe(2)
        if "importlib" in frame.f_code.co_filename:
            return False
        while frame:
            file = frame.f_code.co_filename
            if file == str(self.source) or file.startswith(f"{self.root}{os.sep}"):
                return True
            frame = frame.f_back
        return False

    def result(self) -> dict[str, str | None]:
        """Paths are relative to the project; files of the system and of libraries do not count."""
        # Modules are listed separately because Python may have read a cached .pyc instead.
        modules = [getattr(m, "__file__", None) for m in list(sys.modules.values())]
        opened = {*(self.read - self.written), *(m for m in modules if m)}
        paths = {Path(p).resolve() for p in opened if not p.endswith(".pyc")}
        found: dict[str, str | None] = {"manim.cfg": file_digest(self.root / "manim.cfg")}
        for path in sorted(p for p in paths if self._counts(p)):
            changed = path.stat().st_mtime >= self.started  # we cannot know what was read
            name = Path(os.path.relpath(path, self.root)).as_posix()
            found[name] = "changed while rendering" if changed else file_digest(path)
        for path in sorted(Path(p).resolve() for p in self.listed):
            if self._counts(path):  # a new file in it may belong into the picture
                found[Path(os.path.relpath(path, self.root)).as_posix()] = file_digest(path)
        return found

    def _counts(self, path: Path) -> bool:
        if not path.exists() or path == self.source:  # the source is judged scene by scene
            return False
        if self.ignored & set(path.parents) or "site-packages" in path.parts:
            return False
        if any(p.endswith((".egg-info", ".dist-info")) for p in path.parts):  # looked for plugins
            return False
        if self.root in path.parents:
            return path.relative_to(self.root).parts[0] not in (STORE, ".git")
        # Hidden folders hold settings and caches, unless the project is in the same one.
        shared = os.path.commonpath([path, self.root])
        hidden = any(p.startswith(".") for p in path.relative_to(shared).parts)
        return not (hidden or self.system & set(path.parents))


@contextlib.contextmanager
def explain_missing_latex():
    """Manim starts LaTeX without looking whether there is one."""
    try:
        yield
    except FileNotFoundError as e:
        if not any("tex_file_writing" in f.filename for f in traceback.extract_tb(e.__traceback__)):
            raise
        sys.exit(
            "Tex and MathTex need LaTeX and dvisvgm, and at least one of them was not found; see "
            "docs/installation.md. Text works without them"
        )


def load(root: Path, source: Path, name: str, kind: str = "scene"):
    """Run the user's file and return the scene class or function called ``name``."""
    sys.path[:0] = [str(source.parent), str(root)]
    spec = importlib.util.spec_from_file_location("manim_studio_user_scene", source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    found = getattr(module, name, None)
    if found is None:
        sys.exit(f"{source.name} has no {kind} called {name}")
    return found


def record(root: Path, source: Path, scene_name: str, media: Path, **options) -> list[tuple]:
    """Render and return [(section name, clip path, true end state as an RGB array)]."""
    import numpy as np
    from manim import config, tempconfig

    settings = {
        "renderer": "cairo",
        "media_dir": str(media),
        "input_file": str(source),
        "save_sections": True,
        "progress_bar": "none",
        "verbosity": "WARNING",
        "disable_caching": True,  # every render starts clean, so there is nothing to look up
        "seed": 0,  # the same code gives the same picture; a scene may set its own
        # A project's manim.cfg may style scenes, but not change what we get back.
        "format": "mp4",
        "write_to_movie": True,
        "save_last_frame": False,
        "dry_run": False,
        "preview": False,
        "frame_width": config.frame_height * options["pixel_width"] / options["pixel_height"],
        **options,
    }
    with tempconfig(settings):
        scene_class = load(root, source, scene_name)
        if any(c.__module__.split(".")[0] == "manim_slides" for c in scene_class.__mro__):
            sys.exit(
                f"{scene_name} is a Manim Slides scene; derive it from Scene and use "
                "self.next_section() in place of self.next_slide()"
            )

        ends: list[np.ndarray] = []

        class Recorded(scene_class):
            def _capture_end(self):
                sections = self.renderer.file_writer.sections
                if sections and not sections[-1].is_empty() and len(ends) < len(sections):
                    # self.wait() leaves a picture of the static objects behind. Drawn on top of
                    # it they would appear twice, and see-through ones too dark.
                    self.renderer.static_image = None
                    self.renderer.update_frame(self)
                    ends.append(np.array(self.renderer.get_frame())[:, :, :3])

            def next_section(self, *args, **kwargs):
                self._capture_end()
                super().next_section(*args, **kwargs)

            def construct(self):
                super().construct()
                self._capture_end()
                if not ends:
                    sys.exit(f"{scene_name} plays no animation, so there is nothing to insert")

        Recorded.__name__ = scene_name
        scene = Recorded()
        scene.render()
        writer = scene.renderer.file_writer
        sections = [s for s in writer.sections if s.video]
        if len(sections) != len(ends):
            sys.exit(f"internal error: {len(sections)} sections but {len(ends)} end states")
        folder = Path(writer.sections_output_dir)
        return [(s.name, folder / s.video, end) for s, end in zip(sections, ends, strict=True)]


def finish_clip(raw: Path, end, clip: Path, poster: Path) -> tuple[float, str]:
    """Write the PowerPoint-ready clip and its first frame; return the duration and a digest.

    ``end`` is the true end state as an RGB array.
    """
    import av
    import numpy as np
    from av.video.reformatter import Colorspace
    from PIL import Image

    options = {"movflags": "+faststart"}
    with av.open(str(raw)) as src, av.open(str(clip), "w", options=options) as dst:
        # Ask the file: the scene may have changed the setting.
        fps = round(float(src.streams.video[0].average_rate))
        hold = max(3, round(HOLD_SECONDS * fps))
        out = dst.add_stream("libx264", rate=fps, options=ENCODER)
        codec = out.codec_context
        codec.height, codec.width = end.shape[:2]
        codec.pix_fmt = "yuv420p"
        codec.colorspace = codec.color_primaries = codec.color_trc = BT709
        codec.color_range = 1  # limited ("tv")

        def frames():
            for frame in src.decode(video=0):
                yield frame.reformat(
                    format="yuv420p",
                    src_colorspace=Colorspace.ITU601,
                    dst_colorspace=Colorspace.ITU709,
                )
            still = av.VideoFrame.from_ndarray(np.ascontiguousarray(end), format="rgb24")
            for _ in range(hold):
                yield still.reformat(format="yuv420p", dst_colorspace=Colorspace.ITU709)

        count = 0
        for count, frame in enumerate(frames(), 1):  # noqa: B007
            frame.pts = count - 1
            frame.time_base = Fraction(1, fps)
            frame.pict_type = 0
            dst.mux(out.encode(frame))
        dst.mux(out.encode())
    with av.open(str(clip)) as done:
        # Not of the file: x264 now and then writes the same pictures as different bytes.
        digest = hashlib.sha256(str(fps).encode())
        for number, frame in enumerate(done.decode(video=0)):
            digest.update(frame.to_ndarray())
            if number == 0:
                rgb = frame.reformat(format="rgb24", src_colorspace=Colorspace.ITU709)
                Image.fromarray(rgb.to_ndarray()).save(poster)
    return count / fps, digest.hexdigest()


def content_digest(steps: list[Step], clips: list[str], still: Path) -> str:
    shown = [[step.name, clip] for step, clip in zip(steps, clips, strict=True)]
    return hashlib.sha256(json.dumps([shown, file_digest(still)]).encode()).hexdigest()


def record_figure(
    root: Path, source: Path, job: dict, media: Path, recorder: InputRecorder
) -> list[tuple]:
    """Like ``record``, for a part that is the slide version of a figure of a paper."""
    from .figure_worker import set_style

    spec, size = job["figure"], (job["width"], job["height"])
    backend = set_style(spec, job["background"])
    if spec["engine"] == "matplotlib":
        recorder.ignored |= backend.own_folders()
        return backend.record(root, source, spec["name"], spec, load, media, size, job["fps"])
    from . import figure

    backend.prepare(source)
    backend.film_the_margin(spec["look"]["margin"])
    options = backend.settings(spec["look"], figure.style.width, figure.style.height)
    options |= {"pixel_width": size[0], "pixel_height": size[1], "frame_rate": job["fps"]}
    return record(root, source, spec["name"], media, background_color=job["background"], **options)


def main() -> None:
    job = json.loads(sys.argv[1])
    root, out = Path(job["root"]), Path(job["out"])
    source = (root / job["source"]).resolve()
    recorder = InputRecorder(root, source)  # before Manim, which reads the project's manim.cfg

    from PIL import Image

    with tempfile.TemporaryDirectory() as media, explain_missing_latex():
        recorder.ignored.add(Path(media).resolve())
        if job["figure"]:
            sections = record_figure(root, source, job, Path(media), recorder)
        else:
            sections = record(
                root,
                source,
                job["scene"],
                Path(media),
                pixel_width=job["width"],
                pixel_height=job["height"],
                frame_rate=job["fps"],
                background_color=job["background"],
            )
        steps, digests = [], []
        for i, (name, raw, end) in enumerate(sections):
            clip, poster = f"step_{i:02d}.mp4", f"step_{i:02d}.png"
            duration, digest = finish_clip(raw, end, out / clip, out / poster)
            digests.append(digest)
            steps.append(Step(name=name, clip=clip, poster=poster, duration=duration))
    inputs = recorder.result()
    for path in job["figure"]["inputs"] if job["figure"] else ():
        inputs[path] = file_digest(root / path)
    still = "final.png"
    height, width = sections[-1][2].shape[:2]
    Image.fromarray(sections[-1][2]).save(out / still)
    Bundle(
        folder=out,
        id=job["id"],
        scene=job["scene"],
        width=width,
        height=height,
        steps=tuple(steps),
        still=still,
        content=content_digest(steps, digests, out / still),
        recipe=job["recipe"],
        inputs=inputs,
    ).save()


if __name__ == "__main__":
    main()
