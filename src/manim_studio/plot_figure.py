"""Runs a Matplotlib figure function, for paper or for a slide. Runs in the child process only."""

from __future__ import annotations

import contextlib
import functools
import logging
import random
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("agg")

import matplotlib.colors as mcolors  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.backend_bases import RendererBase  # noqa: E402
from matplotlib.backends.backend_agg import FigureCanvasAgg, RendererAgg  # noqa: E402
from matplotlib.backends.backend_pdf import RendererPdf  # noqa: E402
from matplotlib.collections import Collection, PathCollection  # noqa: E402
from matplotlib.container import BarContainer  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.image import AxesImage  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.patheffects import Normal, Stroke  # noqa: E402
from matplotlib.text import Text  # noqa: E402

from . import drawing, figure  # noqa: E402
from .color import lightness  # noqa: E402
from .drawing import Drawing, FigureError, Issue  # noqa: E402

LINE_STYLES = ["-", "--", "-.", ":", (0, (5, 1, 1, 1, 1, 1)), (0, (1, 1))]
REVEAL_SECONDS = 0.6


def pick_font(look: dict) -> str:
    fonts = font_manager.fontManager
    if len(_installed(look)) < len(look["font"]):
        # Matplotlib's list is a cache that may be older than a font.
        for path in sorted({*font_manager.findSystemFonts()} - {f.fname for f in fonts.ttflist}):
            with contextlib.suppress(Exception):  # some fonts cannot be read
                fonts.addfont(path)
    if found := _installed(look):
        return found[0]
    raise FigureError(f"none of these fonts is installed: {', '.join(look['font'])}")


def _installed(look: dict) -> list[str]:
    known = {f.name for f in font_manager.fontManager.ttflist}
    return [name for name in look["font"] if name in known]


def _file(font: str) -> str:
    return font_manager.findfont(font_manager.FontProperties(family=font))


def own_folders() -> set[Path]:
    """What Matplotlib reads for itself: fonts, and the list of them that it keeps."""
    found = {Path(f.fname).resolve().parent for f in font_manager.fontManager.ttflist}
    return found | {Path(matplotlib.get_cachedir()).resolve()}


@functools.cache
def _middle(font: str) -> str:
    """The vertical alignment that puts a number level with its tick; it depends on the font."""

    def offset(how: str) -> float:
        fig = Figure(figsize=(1, 1), dpi=400)
        fig.text(0.5, 0.5, "60", family=font, size=20, va=how)
        FigureCanvasAgg(fig).draw()
        rows = np.nonzero(np.asarray(fig.canvas.buffer_rgba())[:, :, 0].min(axis=1) < 128)[0]
        return abs(rows[0] + rows[-1] - 399)

    return min(("center_baseline", "center"), key=offset)


def settings(look: dict) -> dict:
    """Matplotlib settings that make every plot follow the style, whatever the user's own are."""
    style = figure.style
    thin = max(look["min_line_width"], 0.75 * look["line_width"])
    cycle = matplotlib.cycler(color=style.colors)
    cycle += matplotlib.cycler(linestyle=[LINE_STYLES[i % 6] for i in range(len(style.colors))])
    names = "text.color axes.labelcolor axes.edgecolor xtick.color ytick.color patch.edgecolor "
    # Other fonts of the list help out where the first one lacks a character. Those that would
    # have to become outlines do not, because that would turn all texts into outlines.
    helpers = [f for f in _installed(look) if f != style.font and not _postscript(_file(f))]
    names += "hatch.color boxplot.boxprops.color boxplot.whiskerprops.color boxplot.capprops.color"
    ink = dict.fromkeys(names.split(), style.ink)
    return {
        **ink,
        "figure.facecolor": style.background,
        "axes.facecolor": style.background,
        "legend.facecolor": style.background,
        "savefig.facecolor": "auto",  # that of the figure, which may have its own
        "figure.constrained_layout.use": True,
        "figure.constrained_layout.w_pad": look["margin"] / 72,
        "figure.constrained_layout.h_pad": look["margin"] / 72,
        "savefig.dpi": look["dpi"],
        "font.family": [style.font, *helpers, "DejaVu Sans"],
        "font.size": style.font_size,
        "axes.titlesize": style.font_size,
        "axes.labelsize": style.font_size,
        "figure.titlesize": style.font_size,
        "xtick.labelsize": style.small_size,
        "ytick.labelsize": style.small_size,
        "legend.fontsize": style.small_size,
        "legend.title_fontsize": style.small_size,
        "mathtext.fontset": "custom",
        "mathtext.rm": style.font,
        "mathtext.it": f"{style.font}:italic",
        "mathtext.bf": f"{style.font}:bold",
        "mathtext.cal": "cmsy10",  # comes with Matplotlib; the default is any cursive font
        "mathtext.fallback": "stix",
        "axes.prop_cycle": cycle,
        "axes.linewidth": thin,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.axisbelow": True,
        "lines.linewidth": 1.5 * look["line_width"],
        "lines.markersize": 4,
        "patch.linewidth": thin,
        "hatch.linewidth": thin,
        "grid.linewidth": look["min_line_width"],
        "grid.color": "#DDDDDD",
        "grid.linestyle": "-",
        "ytick.alignment": style.va,
        "xtick.major.width": thin,
        "ytick.major.width": thin,
        "xtick.minor.width": look["min_line_width"],
        "ytick.minor.width": look["min_line_width"],
        "xtick.major.size": 2.5,
        "ytick.major.size": 2.5,
        "xtick.minor.size": 1.5,
        "ytick.minor.size": 1.5,
        "legend.frameon": False,
        "legend.handlelength": 2.2,
        "errorbar.capsize": 2,
        "pdf.fonttype": 42,  # TrueType: Type 3 fonts are refused by several venues
        "ps.fonttype": 42,
        "svg.hashsalt": "manim-studio",  # the same ids every time
    }


def run(root: Path, source: Path, name: str, spec: dict, load, on_step=None):
    """The finished Matplotlib figure and the warnings that matter for its look."""
    matplotlib.rcdefaults()  # not what this user happens to have in matplotlibrc
    figure.style.va = _middle(figure.style.font)
    matplotlib.rcParams.update(settings(spec["look"]))
    random.seed(0)  # the same code gives the same picture
    np.random.seed(0)  # noqa: NPY002
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    drawing.note_lines(matplotlib.artist.Artist, str(source))
    margin = 2 * spec["look"]["margin"] / 72
    size = (figure.style.width + margin, figure.style.height + margin)
    fig = plt.figure(figsize=size)
    function = load(root, source, name, "function")
    if on_step:
        figure._steps.append(lambda label: on_step(fig, label))
    logged = _Logged()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        logging.getLogger("matplotlib.mathtext").addHandler(logged)
        function(fig)
        if len(plt.get_fignums()) != 1 or not fig.get_children()[1:]:
            raise FigureError(f"{name}(fig) must draw into the figure that it is given")
        fig.draw_without_rendering()
    if not np.allclose(fig.get_size_inches(), size, atol=0.005):
        raise FigureError(
            f"{name} changed the size of the figure; set width and height in manim-studio.toml"
        )
    fig.set_layout_engine("none")  # keep everything where it is now
    _freeze_legends(fig)
    issues = _issues([str(warning.message) for warning in caught] + logged.messages)
    known = {issue.message for issue in issues}
    told = drawing.python_warnings(caught, source)
    return fig, issues + [w for w in told if not any(w.message in text for text in known)]


def _freeze_legends(fig) -> None:
    """The best place for a legend is found anew for every resolution, and may be another one."""
    for axes in fig.axes:
        if (legend := axes.get_legend()) and legend._loc == 0:
            place, whole = legend.get_window_extent(), legend.get_bbox_to_anchor()
            corner = np.subtract(place.min, whole.min) / (whole.width, whole.height)
            legend.set_loc(tuple(corner))


class _Logged(logging.Handler):
    """Mathtext does not warn about a missing character; it only writes to the log."""

    def __init__(self):
        super().__init__(logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


def _issues(messages: list[str]) -> list[Issue]:
    found = {}
    for text in messages:
        if "missing from font" in text or "does not have a glyph" in text:
            found[text] = Issue("error", "missing-glyph", text)
        elif "constrained_layout not applied" in text or "Tight layout not applied" in text:
            found[text] = Issue("error", "layout", f"there is not enough room: {text}")
    return list(found.values())


def draw(root: Path, source: Path, name: str, spec: dict, load) -> Drawing:
    fig, issues = run(root, source, name, spec, load)
    width, height = 72 * fig.get_size_inches()
    layers = _Layers(fig)
    result = Drawing(
        width,
        height,
        save=lambda path, dpi: _save(fig, path, dpi),
        shapes=layers.shapes,
        everything=lambda dpi: _pixels(fig, dpi)[:, :, :3],
        letters=layers.letters,
        issues=issues + _same_looks(fig) + _cut_bars(fig),
    )
    result.texts = layers.texts()
    fig.draw_without_rendering()  # back to positions for the usual resolution
    renderer = fig.canvas.get_renderer()
    scale = 72 / fig.dpi
    for text in layers.found + layers.lost:
        box = text.get_window_extent(renderer)
        out = max(-box.x0, -box.y0, box.x1 - fig.bbox.x1, box.y1 - fig.bbox.y1)
        result.outside.append((out * scale, drawing.quote(text.get_text()), _line(text)))
    box = fig.get_tightbbox(renderer)
    out = max(-box.x0, -box.y0, box.x1 - width / 72, box.y1 - height / 72)
    result.outside.append((out * 72, "part of the plot", None))
    for item in fig.findobj(lambda a: isinstance(a, Line2D | Patch | Collection)):
        if (stroke := _stroke(item)) and _shown(item):
            result.strokes.append((stroke, type(item).__name__, _line(item)))
    for item in fig.findobj(AxesImage):
        pixels = item.get_array()
        if pixels.ndim == 3 and _shown(item):  # two dimensions: data, whose cells may be large
            shown = item.get_window_extent(renderer).width / fig.dpi
            result.pictures.append((pixels.shape[1] / shown, "imshow", _line(item)))
    return result


def _save(fig, path: Path, dpi: float) -> None:
    dates = {".pdf": {"CreationDate": None}, ".svg": {"Date": None}}
    original = RendererPdf.draw_text

    def draw_text(self, gc, x, y, s, prop, *args, **kwargs):
        # Matplotlib embeds OpenType fonts with PostScript outlines in a way that the PDF
        # standard does not allow. Such texts become outlines, as in Manim figures.
        used = (font_manager.findfont(p) for p in (prop, figure.style.font))
        method = RendererBase.draw_text if any(map(_postscript, used)) else original
        method(self, gc, x, y, s, prop, *args, **kwargs)

    RendererPdf.draw_text = draw_text
    try:
        fig.savefig(path, dpi=dpi, metadata=dates.get(path.suffix))
    finally:
        RendererPdf.draw_text = original


@functools.cache
def _postscript(font: str) -> bool:
    with open(font, "rb") as file:
        return file.read(4) == b"OTTO"


def _pixels(fig, dpi: float) -> np.ndarray:
    before = fig.dpi
    fig.dpi = dpi
    try:
        fig.canvas.draw()
        return np.array(fig.canvas.buffer_rgba())
    finally:
        fig.dpi = before


class _Halo:
    """The part of a path effect that lies behind the letters."""

    def __init__(self, effect: Stroke):
        self.effect = effect

    def draw_path(self, *args) -> None:
        Stroke.draw_path(self.effect, *args)


class _Layers:
    """Draws texts and everything else separately, by watching ``Text.draw``."""

    DPI = 400

    def __init__(self, fig):
        self.fig, self.pictures = fig, {}
        self.found: list[Text] = []
        self.lost: list[Text] = []  # not on the page at all
        self.hulls: list[np.ndarray] = []

    def shapes(self, dpi: float) -> np.ndarray:
        return self._draw(dpi)[0]

    def letters(self, dpi: float) -> np.ndarray:
        return self._draw(dpi)[1]

    def texts(self) -> list[drawing.Text]:
        self._draw(self.DPI)
        return [
            drawing.Text(
                t.get_text(), _line(t), hull, float(t.get_fontsize()), turned=t.get_rotation() != 0
            )
            for t, hull in zip(self.found, self.hulls, strict=True)
        ]

    def _draw(self, dpi: float) -> tuple[np.ndarray, np.ndarray]:
        if dpi in self.pictures:
            return self.pictures[dpi]
        original, found, lost, hulls, sheets = Text.draw, [], [], [], {}

        def separately(text, renderer, *args, **kwargs):
            if not text.get_visible() or not text.get_text().strip():
                return
            if not sheets:
                size = int(renderer.width), int(renderer.height)
                sheets["one"] = RendererAgg(*size, renderer.dpi)
                sheets["all"] = np.zeros((size[1], size[0], 4), np.uint8)
            box, effects = text.get_bbox_patch(), text.get_path_effects()
            if seen := box is not None and box.get_visible():
                text.update_bbox_position_size(renderer)
                box.draw(renderer)  # what is there to be written on belongs to the shapes
                box.set_visible(False)
            try:
                if halos := [_Halo(e) for e in effects if isinstance(e, Stroke)]:
                    text.set_path_effects(halos)
                    original(text, renderer, *args, **kwargs)
                # With an effect, Matplotlib draws outlines instead of glyphs, slightly elsewhere.
                text.set_path_effects([Normal()] if effects else [])
                original(text, sheets["one"], *args, **kwargs)
            finally:
                if seen:
                    box.set_visible(True)
                text.set_path_effects(effects)
            # Only look where the text is, with some room for slanted letters.
            pixels = np.asarray(sheets["one"].buffer_rgba())
            extent = text.get_window_extent(renderer)
            room = 4 + 0.05 * dpi
            x0, x1 = np.clip([extent.x0 - room, extent.x1 + room], 0, pixels.shape[1]).astype(int)
            y0, y1 = np.clip([extent.y0 - room, extent.y1 + room], 0, pixels.shape[0]).astype(int)
            top = pixels.shape[0] - y1
            new, old = (p[top : top + y1 - y0, x0:x1] for p in (pixels, sheets["all"]))
            rows, columns = np.nonzero(new[:, :, 3] > 127)
            if len(rows):
                old[:] = np.where(new[:, :, 3:] > old[:, :, 3:], new, old)
                y = pixels.shape[0] - 1 - top - rows
                hulls.append(drawing.convex_hull(_ends(columns + x0, y)) * 72 / dpi)
                found.append(text)
            elif not text.get_clip_on():
                lost.append(text)
            new[:] = 0

        Text.draw = separately
        try:
            shapes = _pixels(self.fig, dpi)[:, :, :3]
        finally:
            Text.draw = original
        self.found, self.lost, self.hulls = found, lost, hulls
        letters = sheets["all"] if sheets else np.zeros((*shapes.shape[:2], 4), np.uint8)
        self.pictures[dpi] = shapes, letters
        return shapes, letters


def _ends(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """The outermost pixels of every row, as corners; the others cannot be part of a hull."""
    corners = []
    for row in np.unique(y):
        inside = x[y == row]
        for column in (inside.min(), inside.max() + 1):
            corners += [(column, row), (column, row + 1)]
    return np.array(corners, float)


def _line(item) -> int | None:
    return getattr(item, "_studio_line", None)


def _shown(item) -> bool:
    return item.get_visible() and (item.axes is None or item.axes.get_visible())


def _stroke(item) -> float:
    """The thinnest line that the item draws, in points; 0 for none."""
    if isinstance(item, Line2D):
        widths = []
        if item.get_linestyle() not in ("None", "", " ") and len(item.get_xdata()) > 1:
            widths.append(item.get_linewidth())
        if item.get_marker() in ("|", "_", "+", "x", "1", "2", "3", "4", 0, 1, 2, 3):
            widths.append(item.get_markeredgewidth())
        return min((w for w in widths if w > 0), default=0)
    if isinstance(item, Collection) and not item.get_paths():
        return 0
    colors = mcolors.to_rgba_array(item.get_edgecolor())
    if not len(colors) or not colors[:, 3].any():
        return 0
    return min((w for w in np.atleast_1d(item.get_linewidth()) if w > 0), default=0)


def _same_looks(fig) -> list[Issue]:
    """Lines, points or bars that differ only in a colour that looks the same in gray."""
    found = []
    for axes in fig.axes:
        series = []  # label, what sets it apart besides the colour, colour, line of code
        for x in axes.get_lines():
            if len(x.get_xdata()) > 1 and _shown(x):
                look = str(x.get_linestyle()), x._dash_pattern, str(x.get_marker())
                series.append((x.get_label(), look, x.get_color(), _line(x)))
        for x in axes.collections:
            if isinstance(x, PathCollection) and _shown(x) and len(x.get_facecolor()) == 1:
                look = "points", *(len(p.vertices) for p in x.get_paths())
                series.append((x.get_label(), look, x.get_facecolor()[0], _line(x)))
        for x in axes.containers:
            if isinstance(x, BarContainer) and len({b.get_facecolor() for b in x}) == 1:
                look = "bars", x[0].get_hatch()
                series.append((x.get_label(), look, x[0].get_facecolor(), _line(x[0])))
        series = [s for s in series if not str(s[0]).startswith("_")]
        shades = [lightness(np.array(mcolors.to_rgb(color)) * 255) for _, _, color, _ in series]
        for i, (label, look, _, line) in enumerate(series):
            for j in range(i):
                if look == series[j][1] and abs(shades[i] - shades[j]) < 12:
                    message = f"“{series[j][0]}” and “{label}” differ only in colour and look the "
                    found.append(Issue("warning", "color-only", message + "same in gray", line))
    return found


def _cut_bars(fig) -> list[Issue]:
    """The length of a bar is its message, so the axis must show where it begins."""
    found = []
    for axes in fig.axes:
        for bars in axes.containers:
            if not isinstance(bars, BarContainer) or not len(bars):
                continue
            upright = bars.orientation != "horizontal"
            low, high = sorted(axes.get_ylim() if upright else axes.get_xlim())
            start = bars[0].get_y() if upright else bars[0].get_x()
            linear = (axes.get_yscale() if upright else axes.get_xscale()) == "linear"
            if linear and not low <= start <= high:
                message = f"the bars start at {start:g}, but the axis shows {low:g} to {high:g}"
                found.append(Issue("warning", "bar-cut", message, _line(bars[0])))
                break
    return found


def record(root: Path, source: Path, name: str, spec: dict, load, media: Path, size, fps: int):
    """Slide version: like worker.record, [(step name, clip, end state as an RGB array)].

    The function runs once. What had not been drawn at a step is hidden again to make the picture
    of that step, so that axes and labels stay where they are from the first click to the last.
    """
    marks: list[tuple[str, dict, dict]] = []  # name, what was there by then, legend of each axes

    def parts(fig) -> dict:
        found = {id(a): a for a in fig.get_children()[1:]}
        for axes in fig.axes:
            found |= {id(a): a for a in axes.get_children()}
        return found

    def mark(fig, label: str) -> None:
        marks.append((label, parts(fig), {axes: axes.get_legend() for axes in fig.axes}))

    fig, _ = run(root, source, name, spec, load, mark)
    everything = parts(fig)
    if not marks or everything.keys() - marks[-1][1].keys():
        mark(fig, "")
    dpi = max(side / inch for side, inch in zip(size, fig.get_size_inches(), strict=True))
    background = np.array(mcolors.to_rgb(figure.style.background)) * 255
    before = np.broadcast_to(background.round().astype(np.uint8), (size[1], size[0], 3))
    visible = {key: item.get_visible() for key, item in everything.items()}
    steps = []
    for number, (label, drawn, legends) in enumerate(marks):
        for key, item in everything.items():
            item.set_visible(visible[key] and key in drawn)
        for axes, legend in legends.items():  # calling legend() again replaces the old one
            axes.legend_ = legend
        after = _fit(_pixels(fig, dpi)[:, :, :3], size)
        clip = media / f"reveal_{number:02d}.mp4"
        _reveal(before, after, clip, fps, wipe=number > 0)
        steps.append((label or f"step {number + 1}", clip, after))
        before = after
    return steps


def _fit(picture: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    from PIL import Image

    if picture.shape[1::-1] == tuple(size):
        return picture.copy()
    return np.array(Image.fromarray(picture).resize(size, Image.Resampling.LANCZOS))


def _reveal(before: np.ndarray, after: np.ndarray, clip: Path, fps: int, wipe: bool) -> None:
    """Fade the first picture in; let later ones appear from left to right."""
    import av

    count = max(2, round(REVEAL_SECONDS * fps))
    columns = np.linspace(0, 1, after.shape[1])[None, :, None]
    with av.open(str(clip), "w") as out:
        stream = out.add_stream("libx264", rate=fps, options={"crf": "10", "threads": "4"})
        stream.width, stream.height, stream.pix_fmt = after.shape[1], after.shape[0], "yuv420p"
        for number in range(count):
            t = number / (count - 1)
            t = t * t * (3 - 2 * t)
            share = np.clip((t * 1.15 - columns) / 0.15, 0, 1) if wipe else t
            picture = (before + (after.astype(float) - before) * share).round().astype(np.uint8)
            out.mux(stream.encode(av.VideoFrame.from_ndarray(picture, format="rgb24")))
        out.mux(stream.encode())
