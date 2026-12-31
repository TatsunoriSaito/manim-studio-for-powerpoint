"""Draws the last state of a Manim scene as vectors. Runs in the child process only.

Manim draws with Cairo, but only into pixels. Here the same outlines, colours and line widths go
to a PDF or SVG surface. Texts become outlines too, so the result needs no fonts.
"""

from __future__ import annotations

import functools
import inspect
import warnings
from pathlib import Path

import cairo
import manimpango
import numpy as np
from manim import (
    WHITE,
    Camera,
    DecimalNumber,
    LabeledDot,
    ManimColor,
    MarkupText,
    Mobject,
    Paragraph,
    PMobject,
    Polygram,
    Rectangle,
    Scene,
    SingleStringMathTex,
    Text,
    TexTemplate,
    ThreeDCamera,
    TipableVMobject,
    VMobject,
    tempconfig,
)
from manim.camera.camera import CAP_STYLE_MAP, LINE_JOIN_MAP
from manim.mobject.geometry import labeled
from manim.mobject.geometry.tips import ArrowTip
from manim.mobject.text import tex_mobject
from manim.mobject.types.image_mobject import AbstractImageMobject
from manim.renderer.cairo_renderer import CairoRenderer
from manim.utils.iterables import list_update

from . import drawing, figure
from .drawing import Drawing, FigureError

TEXTS = (Text, MarkupText, SingleStringMathTex, DecimalNumber, Paragraph)
LETTERS = (Text, MarkupText, SingleStringMathTex)  # the classes that make glyphs
POINT = 1 / 72  # one unit of a scene is an inch
FPS = 30


def settings(look: dict, width: float, height: float) -> dict:
    """Manim settings that make a scene as large as the figure."""
    preamble = r"\usepackage{amsmath}" + look["tex_preamble"]
    return {
        "frame_width": width,
        "frame_height": height,
        "tex_template": TexTemplate(preamble=preamble),
    }


def pick_font(look: dict) -> str:
    installed = set(manimpango.list_fonts())
    for name in look["font"]:
        if name in installed:
            return name
    raise FigureError(f"none of these fonts is installed: {', '.join(look['font'])}")


def prepare(source: Path) -> None:
    """Give Manim's classes defaults for paper instead of for a video; see ``figure.style``."""
    style = figure.style
    tex_mobject.SCALE_FACTOR_PER_FONT_POINT = POINT / 10  # font_size in points, like Text
    camera_init = Camera.__init__

    def init(self, *args, **kwargs):
        camera_init(self, *args, **{"cairo_line_width_multiple": POINT, **kwargs})

    Camera.__init__ = init
    drawing.note_lines(Mobject, str(source))
    for cls in LETTERS:
        _note_size(cls)
    changes = {cls: _defaults(cls, style) for cls in [Mobject, *_subclasses(Mobject)]}
    for cls, new in changes.items():  # each class once, although some have several parents
        if new:
            cls.set_default(**new)
    LabeledDot.set_default(color=figure.tint(style.ink))  # its label is black
    labeled.WHITE, labeled.DEFAULT_FONT_SIZE = ManimColor(style.ink), style.small_size


def film_the_margin(margin: float) -> None:
    """Show the empty border of the figure on a slide, too, or lines at the edge are cut in half.

    The scene must not notice: it places things by the size of the frame.
    """
    style, update_frame = figure.style, CairoRenderer.update_frame
    grow = [1 + 2 * margin / 72 / side for side in (style.width, style.height)]

    def with_margin(self, *args, **kwargs):
        camera = self.camera
        width, height = camera.frame_width, camera.frame_height
        camera.frame_width, camera.frame_height = width * grow[0], height * grow[1]
        try:
            update_frame(self, *args, **kwargs)
        finally:
            camera.frame_width, camera.frame_height = width, height

    CairoRenderer.update_frame = with_margin
    Camera.resize_frame_shape = lambda *_, **__: None  # would fit the frame to the larger picture


def _defaults(cls: type, style) -> dict:
    if "__init__" not in vars(cls):
        return {}
    given = inspect.signature(vars(cls)["__init__"]).parameters
    old = {name: p.default for name, p in given.items() if p.default is not p.empty}
    new: dict = {}
    if isinstance(old.get("color"), ManimColor) and old["color"] != ManimColor("#000000"):
        new["color"] = style.ink  # white, but also yellow and the like: made for black
    for key in ("stroke_color", "fill_color"):
        if isinstance(old.get(key), ManimColor) and old[key] == WHITE:
            new[key] = style.ink
    if old.get("stroke_width", 0):
        new["stroke_width"] = style.line_width
    sizes = {
        "font_size": style.font_size,
        "font": style.font,
        "line_spacing": 0.6,  # 1.2 times the font size, once Manim has turned it into pixels
        "tip_length": 0.08,
        "tip_width": 0.08,
        "tip_height": 0.08,
        "tick_size": 0.03,
        "line_to_number_buff": 0.05,
        "corner_radius": 0.05,
        "max_stroke_width_to_length_ratio": 1000,  # short arrows are not drawn thinner
        "max_tip_length_to_length_ratio": 0.5,
    }
    new |= {key: v for key, v in sizes.items() if old.get(key) or (key == "font" and key in old)}
    if cls.__name__ in ("Dot", "Arrow"):
        new |= {"radius": 0.03} if cls.__name__ == "Dot" else {"buff": 0}
    return new


def _subclasses(cls: type):
    for sub in cls.__subclasses__():
        if "opengl" not in sub.__module__:
            yield sub
            yield from _subclasses(sub)


def _note_size(cls: type) -> None:
    original = cls.__init__

    @functools.wraps(original)
    def init(self, *args, **kwargs):
        original(self, *args, **kwargs)
        self._studio_size = (self._font_size, *_measure(self))

    cls.__init__ = init


def _measure(mobject: Mobject) -> tuple[float, int]:
    """A length that grows with the size of a text, but not when it is moved or rotated."""
    parts = [m.points for m in mobject.get_family() if len(m.points) and _is_glyph(m)]
    total = sum(np.linalg.norm(np.diff(p, axis=0), axis=1).sum() for p in parts)
    return float(total), sum(map(len, parts))


def _is_glyph(part: Mobject) -> bool:
    """Not a box or a line that was added to a text. (Fraction bars are plain rectangles.)"""
    return type(part) is Rectangle or not isinstance(part, Polygram | TipableVMobject)


def draw(root: Path, source: Path, name: str, media: Path, spec: dict, load) -> Drawing:
    """Play the scene without filming it, and take hold of what is there at the end."""
    width, height = figure.style.width, figure.style.height
    options = {
        "renderer": "cairo",
        "media_dir": str(media),
        "input_file": str(source),
        "progress_bar": "none",
        "verbosity": "WARNING",
        "disable_caching": True,
        "seed": 0,
        "dry_run": True,
        "preview": False,
        "frame_rate": FPS,
        # Text is laid out for this width, so take the same one as for a slide.
        "pixel_width": 1920,
        "pixel_height": 2 * round(960 * height / width),
        "background_color": figure.style.background,
        **settings(spec["look"], width, height),
    }
    with tempconfig(options):
        prepare(source)
        scene_class = load(root, source, name)

        class Played(scene_class):
            def play_internal(self, skip_rendering: bool = False) -> None:
                super().play_internal(skip_rendering=True)

        Played.__name__ = name
        scene: Scene = Played()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            scene.render()
        found = _Scene(scene, width, height, spec["look"]["margin"])
        if not found.items:
            raise FigureError(f"{name} shows nothing at its end")
        result = found.drawing(spec["look"]["min_dpi"])
        result.issues += drawing.python_warnings(caught, source)
        return result


class _Scene:
    """The objects of a scene and how they lie on the paper."""

    def __init__(self, scene: Scene, width: float, height: float, margin: float):
        self.camera = scene.camera
        if isinstance(self.camera, ThreeDCamera):
            self.camera.reset_rotation_matrix()
        self.width, self.height = 72 * width + 2 * margin, 72 * height + 2 * margin
        self.scale = 72 * width / self.camera.frame_width
        self.center = np.array(self.camera.frame_center[:2])
        shown = list_update(scene.mobjects, scene.foreground_mobjects)
        drawable = VMobject, PMobject, AbstractImageMobject  # and not, say, a ValueTracker
        displayed = self.camera.get_mobjects_to_display(shown)
        self.items = [item for item in displayed if isinstance(item, drawable)]
        self.background = ManimColor(self.camera.background_color).to_rgb()
        for item in self.items:
            if isinstance(item, PMobject):
                raise FigureError(
                    f"{type(item).__name__} is made of pixels and cannot be drawn as vectors; "
                    "use a VGroup of Dot, or a Matplotlib figure"
                )
            if isinstance(item, VMobject) and item.get_background_image():
                raise FigureError("objects coloured by an image cannot be drawn as vectors")
        self.texts = list({id(t): t for top in shown for t in _find_texts(top)}.values())
        self.letters = {id(m) for t in self.texts for m in t.get_family() if _is_glyph(m)}

    def drawing(self, min_dpi: float) -> Drawing:
        self.min_dpi = min_dpi
        result = Drawing(
            self.width,
            self.height,
            save=self.save,
            shapes=lambda dpi: self.picture(dpi, letters=False)[:, :, :3],
            everything=lambda dpi: self.picture(dpi)[:, :, :3],
            letters=lambda dpi: self.picture(dpi, shapes=False),
        )
        shown = {id(item): number for number, item in enumerate(self.items)}
        outside: dict = {}
        for text in self.texts:
            family = [m for m in text.get_family() if id(m) in self.letters]
            glyphs = [m for m in family if id(m) in shown and _visible(m)]
            if glyphs:
                outlines = [self.on_paper(m, m.points) for m in glyphs]
                corners = np.concatenate(outlines)
                line, hull = _line(text), drawing.convex_hull(corners)
                order = min(shown[id(m)] for m in glyphs)
                item = drawing.Text(_name(text), line, hull, self.size(text), order)
                if isinstance(text, SingleStringMathTex):  # often marked or boxed in part
                    item.parts = [drawing.convex_hull(outline) for outline in outlines]
                result.texts.append(item)
                self._outside(outside, drawing.quote(item.name), line, corners, 0)
        flat = not isinstance(self.camera, ThreeDCamera)  # light and depth change arrow heads
        for order, item in enumerate(self.items):
            if id(item) in self.letters:
                continue
            what, line = type(item).__name__, _line(item)
            corners = self.on_paper(item, item.points)
            if isinstance(item, AbstractImageMobject):
                pixels = item.get_pixel_array().shape
                shown_width = np.linalg.norm(corners[1] - corners[0])
                if item.resampling_algorithm != 0:  # nearest: the pixels are meant to be seen
                    result.pictures.append((72 * pixels[1] / shown_width, what, line))
                self._outside(outside, what, line, corners, 0)
            elif isinstance(item, VMobject) and _visible(item):
                stroke = item.get_stroke_width() if item.get_stroke_opacity() > 0 else 0
                stroke *= self.camera.cairo_line_width_multiple * self.scale
                if stroke:
                    result.strokes.append((stroke, what, line))
                self._outside(outside, what, line, corners, stroke / 2)
                if flat and isinstance(item, ArrowTip) and item.get_fill_opacity() == 1:
                    color = 255 * item.get_fill_color().to_rgb()
                    result.tips.append((drawing.convex_hull(corners), color, line))
                if (outline := self.closed(item)) is not None:
                    opaque = flat and item.get_fill_opacity() == 1
                    result.boxes.append(drawing.Box(outline, order, opaque))
        result.outside = [(amount, *key) for key, amount in outside.items()]
        result.invisible = self.invisible()
        return result

    def invisible(self, dpi: float = 100) -> list[tuple[str, int | None]]:
        """Lines that change nothing where they are drawn, such as white ones on white."""
        found, k = [], dpi / 72
        width, height = round(self.width * k), round(self.height * k)
        surface = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
        ctx = cairo.Context(surface)
        ctx.set_source_rgb(*self.background)
        ctx.paint()
        ctx.scale(k, k)
        self._place(ctx)
        pixels = np.ndarray((height, width, 4), np.uint8, surface.get_data())[:, :, :3]
        for item in self.items:
            area = None
            if isinstance(item, VMobject) and id(item) not in self.letters and _visible(item):
                corners = self.on_paper(item, item.points) * k
                low, high = np.floor(corners.min(axis=0)) - 3, np.ceil(corners.max(axis=0)) + 3
                (x0, y0), (x1, y1) = np.clip([low, high], 0, [width, height]).astype(int)
                if x0 < x1 and y0 < y1 and item.get_stroke_width() and item.get_stroke_opacity():
                    area = pixels[height - y1 : height - y0, x0:x1]
                    before = area.copy()
            self._draw(ctx, item)
            surface.flush()
            if area is not None and np.abs(area.astype(int) - before).max() < 8:
                found.append((type(item).__name__, _line(item)))
        return found

    def on_paper(self, item: Mobject, points: np.ndarray) -> np.ndarray:
        points = self.camera.transform_points_pre_display(item, points)[:, :2]
        return (points - self.center) * self.scale + [self.width / 2, self.height / 2]

    def _outside(self, found: dict, what, line, corners: np.ndarray, extra: float) -> None:
        low, high = corners.min(axis=0) - extra, corners.max(axis=0) + extra
        amount = max(*-low, *(high - [self.width, self.height]))
        found[what, line] = max(amount, found.get((what, line), 0))

    def size(self, text: Mobject) -> float | None:
        """The smallest font size used. A text that turned into another one cannot be judged."""
        sizes = []
        parts = [(part, part) for part in text.get_family()]
        if isinstance(text, Paragraph):
            parts = [(text.lines_text, text)]  # it took the letters out of this one
        for made, part in parts:
            if hasattr(made, "_studio_size"):
                size, length, points = made._studio_size
                now, count = _measure(part)
                if count != points or not length:
                    return None
                sizes.append(size * now / length * self.scale / 72)
        return min(sizes, default=None)

    def closed(self, item: VMobject) -> np.ndarray | None:
        paths = item.get_subpaths()
        if len(paths) != 1 or len(paths[0]) < 12:
            return None
        points = self.on_paper(item, paths[0])
        if np.linalg.norm(points[0] - points[-1]) > 0.5:
            return None
        starts, ends = points[0::4], points[3::4]
        middle = (starts + 3 * points[1::4] + 3 * points[2::4] + ends) / 8
        return np.stack([starts, middle], axis=1).reshape(-1, 2)

    def save(self, path: Path, dpi: float) -> None:
        if path.suffix == ".png":
            from PIL import Image

            picture = Image.fromarray(self.picture(dpi)[:, :, :3])
            picture.save(path, dpi=(dpi, dpi))
            return
        kind = {".pdf": cairo.PDFSurface, ".svg": cairo.SVGSurface}[path.suffix]
        surface = kind(str(path), self.width, self.height)
        if path.suffix == ".pdf":
            surface.set_metadata(cairo.PDF_METADATA_CREATE_DATE, "2000-01-01T00:00:00Z")
        else:
            surface.set_document_unit(cairo.SVG_UNIT_PT)
        ctx = cairo.Context(surface)
        if not np.allclose(self.background, ManimColor(figure.style.background).to_rgb()):
            ctx.set_source_rgb(*self.background)
            ctx.paint()
        self._place(ctx)
        for item in self.items:
            self._draw(ctx, item)
        surface.finish()

    def picture(self, dpi: float, *, shapes=True, letters=True) -> np.ndarray:
        """RGBA. Without shapes the background is empty, otherwise it is that of the scene.

        A halo (a stroke behind the letters) counts as a shape: it is there to be written on.
        """
        width, height = (round(v * dpi / 72) for v in (self.width, self.height))
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
        ctx = cairo.Context(surface)
        if shapes:
            ctx.set_source_rgb(*self.background)
            ctx.paint()
        ctx.scale(width / self.width, height / self.height)
        self._place(ctx)
        for item in self.items:
            if id(item) in self.letters:
                self._draw(ctx, item, halo=shapes, ink=letters)
            elif shapes:
                self._draw(ctx, item)
        surface.flush()
        data = np.frombuffer(surface.get_data(), np.uint8).reshape(height, surface.get_stride(), -1)
        data = data.reshape(height, -1, 4)[:, :width, [2, 1, 0, 3]].astype(float)
        alpha = data[:, :, 3:]
        data[:, :, :3] = np.divide(255 * data[:, :, :3], alpha, where=alpha > 0, out=data[:, :, :3])
        return data.round().astype(np.uint8)

    def _place(self, ctx: cairo.Context) -> None:
        """From here on, the context takes the coordinates of the scene."""
        k, (x, y) = self.scale, self.center
        ctx.transform(cairo.Matrix(k, 0, 0, -k, self.width / 2 - k * x, self.height / 2 + k * y))

    def _draw(self, ctx: cairo.Context, item: Mobject, halo: bool = True, ink: bool = True) -> None:
        if isinstance(item, AbstractImageMobject):
            self._paint_image(ctx, item)
        else:
            self._paint_outline(ctx, item, [True] * halo + [False] * ink)

    def _paint_outline(self, ctx: cairo.Context, item: VMobject, backgrounds: list[bool]) -> None:
        """Like Camera.display_vectorized, which has red and blue swapped to suit its pixels."""
        cam = self.camera
        cam.set_cairo_context_path(ctx, item)
        for background in backgrounds:
            if not background and self._color(ctx, item, cam.get_fill_rgbas(item)):
                ctx.fill_preserve()
            width = item.get_stroke_width(background) * cam.cairo_line_width_multiple
            if width and self._color(ctx, item, cam.get_stroke_rgbas(item, background)):
                ctx.set_line_width(width)
                ctx.set_line_join(LINE_JOIN_MAP[item.joint_type])
                ctx.set_line_cap(CAP_STYLE_MAP[item.cap_style])
                ctx.stroke_preserve()
        ctx.new_path()

    def _color(self, ctx: cairo.Context, item: VMobject, rgbas: np.ndarray) -> bool:
        if not len(rgbas) or not np.any(np.asarray(rgbas)[:, 3]):
            return False
        if len(rgbas) == 1:
            red, green, blue, alpha = map(float, rgbas[0])
            if alpha < 1:
                ctx.set_source_rgba(red, green, blue, alpha)
            else:
                ctx.set_source_rgb(red, green, blue)
            return True
        ends = self.camera.transform_points_pre_display(
            item, np.array(item.get_gradient_start_and_end_points())
        )
        gradient = cairo.LinearGradient(*ends[0][:2], *ends[1][:2])
        for offset, rgba in zip(np.linspace(0, 1, len(rgbas)), rgbas, strict=True):
            gradient.add_color_stop_rgba(offset, *map(float, rgba))
        ctx.set_source(gradient)
        return True

    def _paint_image(self, ctx: cairo.Context, item) -> None:
        pixels = item.get_pixel_array()
        corners = self.camera.transform_points_pre_display(item, item.points)[:, :2]
        if item.resampling_algorithm == 0:
            # Viewers blur magnified pictures, so magnify it here, where the pixels stay sharp.
            shown = np.linalg.norm(corners[1] - corners[0]) * self.scale / 72
            times = max(1, int(np.ceil(self.min_dpi * shown / pixels.shape[1])))
            pixels = pixels.repeat(times, axis=0).repeat(times, axis=1)
        height, width = pixels.shape[:2]
        opaque = bool((pixels[:, :, 3] == 255).all())
        data = pixels.astype(float)
        data[:, :, :3] *= data[:, :, 3:] / 255  # Cairo wants colours multiplied by alpha
        data = np.ascontiguousarray(data.round().astype(np.uint8)[:, :, [2, 1, 0, 3]])
        kind = cairo.FORMAT_RGB24 if opaque else cairo.FORMAT_ARGB32
        surface = cairo.ImageSurface.create_for_data(data, kind, width, height)
        origin, right, down = corners[0], corners[1] - corners[0], corners[2] - corners[0]
        ctx.save()
        ctx.transform(cairo.Matrix(*right / width, *down / height, *origin))
        ctx.set_source_surface(surface)
        ctx.get_source().set_filter(cairo.FILTER_BEST)
        ctx.paint()
        ctx.restore()


def _find_texts(mobject: Mobject):
    if isinstance(mobject, TEXTS):
        yield mobject
    else:
        for part in mobject.submobjects:
            yield from _find_texts(part)


def _visible(item: Mobject) -> bool:
    if not isinstance(item, VMobject):
        return True
    return item.get_fill_opacity() > 0 or (
        item.get_stroke_opacity() > 0 and item.get_stroke_width() > 0
    )


def _line(item: Mobject) -> int | None:
    return getattr(item, "_studio_line", None)


def _name(text: Mobject) -> str:
    if isinstance(text, DecimalNumber):
        return text._get_num_string(text.number)
    if isinstance(text, Paragraph):
        return text.lines_text.original_text
    for attribute in ("original_text", "text", "tex_string"):
        if value := getattr(text, attribute, None):
            return str(value)
    return "text"
