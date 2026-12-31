"""Looks for what makes a figure unfit for print. Runs in the child process, after drawing.

An *error* is something a reader or a submission system would stumble over; a *warning* needs a
look. Most checks compare pictures of the figure with and without its texts, so they work for
Manim and Matplotlib alike, and see what a reader would see. They do not judge the content.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .color import contrast, lab
from .drawing import Drawing, Issue, Text, quote

DPI = 400
DIFFERENT = 20  # distance in CIELAB from which two colours count as different


def check(figure: Drawing, look: dict, pdf: Path) -> list[Issue]:
    issues = [*figure.issues, *_sizes(figure, look), *_outside(figure)]
    overlapping = _overlaps(figure.texts)
    issues += [issue for issue, _ in overlapping]
    skip = {id(text) for _, pair in overlapping for text in pair}
    issues += _side_by_side(figure.texts)
    boxes = _boxes(figure, skip)
    issues += [issue for issue, _ in boxes]
    skip |= {id(text) for issue, text in boxes if issue.level == "error"}
    issues += _legibility(figure, skip)
    issues += _tips(figure)
    issues += _invisible(figure)
    issues += _margins(figure, look)
    issues += _pdf(figure, look, pdf)
    return _shortened(sorted(issues, key=lambda i: (i.level, i.line or 0, i.code)))


def _shortened(issues: list[Issue], limit: int = 3) -> list[Issue]:
    """A row of colliding labels is one mistake; do not fill the screen with it."""
    groups: dict = {}
    for issue in issues:
        groups.setdefault((issue.level, issue.line, issue.code), []).append(issue)
    for group in groups.values():
        if len(group) > limit:
            group[limit - 1].message += f" (and {len(group) - limit} more like this)"
    return [issue for group in groups.values() for issue in group[:limit]]


def _short(text: Text) -> str:
    return quote(text.name)


def _sizes(figure: Drawing, look: dict):
    small = look["min_font_size"]
    for text in figure.texts:
        if text.size is None:
            message = f"cannot tell the font size of {_short(text)}, which another text turned into"
            yield Issue("warning", "text-size-unknown", message, text.line)
        elif text.size < 0.99 * small:
            message = f"{_short(text)} is {text.size:.1f} pt; the minimum is {small:g} pt"
            yield Issue("error", "text-small", message, text.line)
    thin = [s for s in figure.strokes if s[0] < 0.99 * look["min_line_width"]]
    for line, what in sorted({(line or 0, what) for _, what, line in thin}):
        width = min(w for w, name, n in thin if (n or 0, name) == (line, what))
        message = f"{what} has a line of {width:.2f} pt; the minimum is {look['min_line_width']:g}"
        yield Issue("warning", "thin-line", message + " pt", line or None)
    for dpi, what, line in figure.pictures:
        if dpi < 0.99 * look["min_dpi"]:
            message = f"{what} has only {dpi:.0f} dpi at this size; use {look['min_dpi']:g} or more"
            yield Issue("error", "low-resolution", message, line)


def _outside(figure: Drawing):
    worst: dict = {}  # one per line of code: an arrow and its tip are the same mistake
    for amount, what, line in figure.outside:
        if amount > max(0.5, worst.get(line, (0,))[0]):
            worst[line] = amount, what
    for line, (amount, what) in worst.items():
        message = f"{what} reaches {amount:.1f} pt beyond the edge of the figure"
        yield Issue("error", "outside", message, line)


def _side_by_side(texts: list[Text]):
    """Two texts with less than a space between them read as one."""
    texts = [text for text in texts if len(text.hull) and not text.turned]
    boxes = [(text.hull.min(axis=0), text.hull.max(axis=0)) for text in texts]
    for i, (low, high) in enumerate(boxes):
        for j, (other_low, other_high) in enumerate(boxes[:i]):
            gap, shared = np.maximum(low, other_low) - np.minimum(high, other_high)
            height = min(high[1] - low[1], other_high[1] - other_low[1])
            space = 0.2 * min(texts[i].size or 8, texts[j].size or 8)
            if 0 <= gap < space and -shared > 0.5 * height:
                pair = f"{_short(texts[j])} and {_short(texts[i])}"
                message = f"{pair} are only {gap:.1f} pt apart and read as one"
                yield Issue("warning", "text-tight", message, texts[i].line)


def _overlaps(texts: list[Text]):
    found = []
    texts = [text for text in texts if len(text.hull) > 2]
    low = np.array([text.hull.min(axis=0) for text in texts]).reshape(-1, 2)
    high = np.array([text.hull.max(axis=0) for text in texts]).reshape(-1, 2)
    for i, a in enumerate(texts):
        near = ((low[:i] < high[i]) & (low[i] < high[:i])).all(axis=1)
        for b in (texts[j] for j in np.nonzero(near)[0]):
            depth = penetration(a.hull, b.hull)
            if depth > 0.3:
                message = f"{_short(b)} and {_short(a)} overlap by {depth:.1f} pt"
                found.append((Issue("error", "text-overlap", message, a.line), (a, b)))
    return found


def penetration(a: np.ndarray, b: np.ndarray) -> float:
    """How far two convex shapes would have to be moved apart; 0 if they do not touch."""
    depth = np.inf
    for shape in (a, b):
        edges = np.roll(shape, -1, axis=0) - shape
        normals = np.stack([edges[:, 1], -edges[:, 0]], axis=1)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)
        pa, pb = a @ normals.T, b @ normals.T
        depth = min(depth, (pa.max(axis=0) - pb.min(axis=0)).min(), depth)
        depth = min(depth, (pb.max(axis=0) - pa.min(axis=0)).min())
        if depth <= 0:
            return 0
    return float(depth)


def _boxes(figure: Drawing, skip: set[int]):
    """Texts that stick out of the smallest shape around their centre, or nearly touch it."""
    found = []
    for text in figure.texts:
        if id(text) in skip or len(text.hull) < 3:
            continue
        center = (text.hull.min(axis=0) + text.hull.max(axis=0)) / 2
        around = [
            box
            for box in sorted(figure.boxes, key=lambda box: box.order)
            if box.order < text.order and _inside(box.outline, center[None])[0]
        ]
        for number, box in reversed([*enumerate(around)]):
            if box.opaque:  # what lies under it cannot be seen
                around = around[number:]
                break
        if not around:
            continue
        smallest = 1.02 * min(_area(box.outline) for box in around)
        box = [b.outline for b in around if _area(b.outline) <= smallest][-1]
        if text.parts and not any(_cut(box, part) for part in text.parts):
            continue  # it marks some of the terms of a formula
        inside = _inside(box, text.hull)
        gaps = _distance(box, text.hull)
        if not inside.all():
            out = gaps[~inside].max()
            if out > 0.3:
                message = f"{_short(text)} sticks out of its box by {out:.1f} pt"
                found.append((Issue("error", "text-overflow", message, text.line), text))
        elif gaps.min() < 1:
            message = f"{_short(text)} is only {gaps.min():.1f} pt away from the edge of its box"
            found.append((Issue("warning", "text-tight", message, text.line), text))
    return found


def _cut(box: np.ndarray, shape: np.ndarray) -> bool:
    """Is a part of the shape inside the box and another outside, or very close to it?"""
    inside = _inside(box, shape)
    return inside.any() and (not inside.all() or _distance(box, shape).min() < 1)


def _area(shape: np.ndarray) -> float:
    x, y = shape.T
    return abs(float(x @ np.roll(y, -1) - y @ np.roll(x, -1))) / 2


def _inside(shape: np.ndarray, points: np.ndarray) -> np.ndarray:
    x, y = points[:, :1], points[:, 1:]
    (x1, y1), (x2, y2) = shape.T, np.roll(shape, -1, axis=0).T
    crosses = (y1 > y) != (y2 > y)
    slope = np.divide((x2 - x1) * (y - y1), y2 - y1, where=crosses, out=np.zeros(crosses.shape))
    return (crosses & (x < x1 + slope)).sum(axis=1) % 2 == 1


def _distance(shape: np.ndarray, points: np.ndarray) -> np.ndarray:
    """From each point to the outline."""
    a, d = shape[None], (np.roll(shape, -1, axis=0) - shape)[None]
    p = points[:, None]
    length = np.maximum((d**2).sum(axis=2), 1e-12)
    t = np.clip(((p - a) * d).sum(axis=2) / length, 0, 1)[..., None]
    return np.linalg.norm(p - a - t * d, axis=2).min(axis=1)


def _legibility(figure: Drawing, skip: set[int]):
    """Can each text be read on what lies behind it, and does anything lie on top of it?"""
    shapes, letters, full = figure.shapes(DPI), figure.letters(DPI), figure.everything(DPI)
    k = DPI / 72
    for text in figure.texts:
        if id(text) in skip or len(text.hull) < 3:
            continue
        parts = [_pixels_in(part * k, shapes.shape[:2]) for part in text.parts or [text.hull]]
        rows, columns = np.concatenate(parts, axis=1)
        if not len(rows):
            continue  # outside, which is reported elsewhere
        behind = shapes[rows, columns]
        usual = np.median(behind, axis=0)
        crossed = np.linalg.norm(lab(behind) - lab(usual), axis=1) > DIFFERENT
        area = crossed.sum() / k**2
        ink = letters[rows, columns]
        alpha = ink[:, 3:] / 255
        solid = alpha[:, 0] > 0.9 * alpha.max()  # the middle of the strokes
        if alpha.any():
            wanted = (alpha * ink[:, :3] + (1 - alpha) * usual)[solid]
            seen = full[rows, columns][solid]
            hidden = np.linalg.norm(lab(seen) - lab(wanted), axis=1) > DIFFERENT
            if hidden.mean() > 0.03:
                message = f"{hidden.mean():.0%} of {_short(text)} is hidden behind something else"
                yield Issue("error", "text-hidden", message, text.line)
                continue
            ratio = contrast(np.median(seen, axis=0), usual)
            if ratio < 3:
                level = "error" if ratio < 1.5 else "warning"
                ratio = np.floor(100 * ratio) / 100
                message = f"{_short(text)} is hard to see: contrast {ratio:.2f}, should be 3"
                yield Issue(level, "low-contrast", message, text.line)
        if area > 1:
            message = f"a line, an edge or a picture runs behind {_short(text)}"
            yield Issue("error", "text-crossed", message, text.line)


def _tips(figure: Drawing):
    """An arrow that lost its head under a shape drawn later is only a line."""
    full = figure.everything(DPI)
    for hull, color, line in figure.tips:
        seen = full[_pixels_in(hull * DPI / 72, full.shape[:2])]
        hidden = np.linalg.norm(lab(seen) - lab(color[None]), axis=1) > DIFFERENT
        if len(seen) and hidden.mean() > 0.25:
            message = "the head of an arrow is hidden under a shape that is drawn later"
            yield Issue("error", "arrow-hidden", message, line)


def _pixels_in(hull: np.ndarray, shape: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
    """Rows and columns of the pixels in a shape given with the origin in the lower left."""
    corners = np.stack([hull[:, 0], shape[0] - hull[:, 1]], axis=1)
    low = np.maximum(np.floor(corners.min(axis=0)).astype(int), 0)
    high = np.minimum(np.ceil(corners.max(axis=0)).astype(int), [shape[1], shape[0]])
    columns, rows = np.meshgrid(np.arange(low[0], high[0]), np.arange(low[1], high[1]))
    points = np.stack([columns.ravel(), rows.ravel()], axis=1)
    if not len(points):
        return np.array([], int), np.array([], int)
    # Clearly inside only: half a pixel of a neighbour must not count.
    deep = np.ones(len(points), bool)
    middle = corners.mean(axis=0)
    for a, b in zip(corners, np.roll(corners, -1, axis=0), strict=True):
        normal = np.array([b[1] - a[1], a[0] - b[0]]) / max(np.linalg.norm(b - a), 1e-9)
        side = np.sign((middle - a) @ normal) or 1
        deep &= side * ((points + 0.5 - a) @ normal) > 1
    return points[deep, 1], points[deep, 0]


def _invisible(figure: Drawing):
    for what, line in figure.invisible:
        message = f"{what} cannot be seen, because it has the colour of what is behind it"
        yield Issue("warning", "invisible", message, line)


def _margins(figure: Drawing, look: dict):
    """Room that nothing uses makes the figure smaller than it could be."""
    full = figure.everything(100).astype(int)
    background = np.median(np.concatenate([full[0], full[-1], full[:, 0], full[:, -1]]), axis=0)
    ink = np.abs(full - background).max(axis=2) > 12
    if not ink.any():
        yield Issue("error", "invisible", "the figure is empty: nothing in it can be seen")
        return
    rows, columns = np.nonzero(ink.any(axis=1))[0], np.nonzero(ink.any(axis=0))[0]
    scale, margin = 0.72, look["margin"]
    top, bottom = rows[0] * scale - margin, (len(ink) - 1 - rows[-1]) * scale - margin
    left, right = columns[0] * scale - margin, (ink.shape[1] - 1 - columns[-1]) * scale - margin
    if top + bottom > max(12, 0.1 * figure.height):
        needed = (figure.height - max(top, 0) - max(bottom, 0)) / 72
        message = (
            f"{max(top, 0):.0f} pt at the top and {max(bottom, 0):.0f} pt at the bottom are "
            f"empty; a height of {needed:.2f}in ({2.54 * needed:.1f}cm) would do"
        )
        yield Issue("warning", "empty-margin", message)
    if left + right > max(12, 0.1 * figure.width):
        message = (
            f"{max(left, 0):.0f} pt on the left and {max(right, 0):.0f} pt on the right are "
            "empty; use the full width, so that the figure can be larger"
        )
        yield Issue("warning", "empty-margin", message)


def _pdf(figure: Drawing, look: dict, path: Path):
    """What ends up in the file is what counts, so look into it."""
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    page = reader.pages[0]
    size = float(page.mediabox.width), float(page.mediabox.height)
    if len(reader.pages) != 1 or not np.allclose(size, (figure.width, figure.height), atol=0.5):
        yield Issue("error", "page-size", f"the PDF is {size[0]:.1f} x {size[1]:.1f} pt")
    for name, problem in sorted(_fonts(page.get("/Resources"))):
        yield Issue("error", problem, _FONT_PROBLEMS[problem].format(name))
    worst = min(_picture_dpi(reader, page, page.get("/Resources"), np.eye(3)), default=None)
    if (
        worst
        and worst < 0.95 * look["min_dpi"]
        and not any(dpi < 0.99 * look["min_dpi"] for dpi, *_ in figure.pictures)
    ):
        message = f"the PDF contains a picture of only {worst:.0f} dpi"
        yield Issue("error", "low-resolution", message)


_FONT_PROBLEMS = {
    "font-type3": "the PDF uses the Type 3 font {}, which many venues refuse",
    "font-not-embedded": "the font {} is not part of the PDF",
    "font-damaged": "the font {} is embedded in a way that some programs cannot read",
}


def _fonts(resources) -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    resources = resources.get_object() if resources else {}
    for font in (resources.get("/Font") or {}).values():
        font = font.get_object()
        name = str(font.get("/BaseFont", "")).lstrip("/") or "without a name"
        inner = font.get("/DescendantFonts")
        described = (inner.get_object()[0].get_object() if inner else font).get("/FontDescriptor")
        described = described.get_object() if described else {}
        if font.get("/Subtype") == "/Type3":
            found.add((name, "font-type3"))
        elif not any(key.startswith("/FontFile") for key in described):
            found.add((name, "font-not-embedded"))
        elif "/FontFile2" in described:  # reserved for TrueType
            if described["/FontFile2"].get_object().get_data()[:4] == b"OTTO":
                found.add((name, "font-damaged"))
    for form in (resources.get("/XObject") or {}).values():
        form = form.get_object()
        if form.get("/Subtype") == "/Form":
            found |= _fonts(form.get("/Resources"))
    return found


def _picture_dpi(reader, content, resources, matrix: np.ndarray):
    """Resolution of each picture on the page, following the current transformation matrix."""
    from pypdf.generic import ContentStream

    resources = resources.get_object() if resources else {}
    stack = []
    stream = content.get_contents() if hasattr(content, "get_contents") else content
    for operands, operator in ContentStream(stream, reader).operations if stream else []:
        if operator == b"q":
            stack.append(matrix)
        elif operator == b"Q" and stack:
            matrix = stack.pop()
        elif operator == b"cm":
            matrix = _matrix(operands) @ matrix
        elif operator == b"Do":
            item = resources["/XObject"][operands[0]].get_object()
            if item["/Subtype"] == "/Image":
                yield 72 * int(item["/Width"]) / max(np.hypot(*matrix[0, :2]), 1e-9)
            else:
                inner = _matrix(item.get("/Matrix", [1, 0, 0, 1, 0, 0])) @ matrix
                yield from _picture_dpi(reader, item, item.get("/Resources") or resources, inner)


def _matrix(values) -> np.ndarray:
    a, b, c, d, e, f = map(float, values)
    return np.array([[a, b, 0], [c, d, 0], [e, f, 1]])
