"""What the figures of a paper look like: the rules of each venue, and the project's own choices.

Column widths are measured from the LaTeX class of the venue, so that a figure fits without being
scaled and its text keeps the size it was made with. Where each number comes from, and which ones
are only our own defaults, is written in docs/figures.md.
"""

from __future__ import annotations

import re

INCH = {"in": 1.0, "cm": 1 / 2.54, "mm": 1 / 25.4, "pt": 1 / 72.27}  # pt as LaTeX prints it
PALETTES = {
    # Okabe-Ito in an order in which neighbours stay apart for colour-blind readers.
    "okabe-ito": ["#0072B2", "#D55E00", "#009E73", "#E69F00", "#CC79A7", "#56B4E9"],
    "gray": ["#000000", "#6E6E6E", "#A8A8A8"],
}
_TIMES = ["Times New Roman", "TeX Gyre Termes", "Nimbus Roman", "Liberation Serif", "STIXGeneral"]
_BASE = {
    "font": _TIMES,  # the first one that is installed
    "tex_preamble": r"\usepackage{newtxtext}\usepackage{newtxmath}",
    "font_size": 9,  # points, like all sizes below; tick labels and legends are 1 pt smaller
    "min_font_size": 7,
    "line_width": 0.8,
    "min_line_width": 0.5,
    "margin": 2,  # empty border around the drawing
    "palette": "okabe-ito",
    "dpi": 600,  # of PNG files and of anything that cannot be a vector
    "min_dpi": 300,  # of pictures inside a figure
}
_ACM = {
    "font": ["Linux Libertine O", "Libertinus Serif", *_TIMES],
    "tex_preamble": r"\usepackage{libertine}\usepackage[libertine]{newtxmath}",
    "font_size": 8,
}
STYLES = {
    "ieee": {"single": "252pt", "double": "516pt"},
    "acm-sigconf": {"single": "241.147pt", "double": "506.295pt", **_ACM},
    "acm-sigplan": {"single": "240.945pt", "double": "505.89pt", **_ACM},
    "acm-tog": {"single": "243.147pt", "double": "510.295pt", **_ACM},
    "acm-small": {"single": "395.82pt", **_ACM},
    "acm-large": {"single": "452.295pt", **_ACM},
    "neurips": {"single": "5.5in"},
    "iclr": {"single": "5.5in"},
    "icml": {"single": "3.25in", "double": "6.75in"},
    "cvpr": {"single": "3.25in", "double": "6.875in"},
    "aaai": {"single": "3.3125in", "double": "7in", "min_font_size": 9},
    "acl": {"single": "7.7cm", "double": "16cm"},
}
_LENGTHS = {"single", "double"}
_TEXTS = {"tex_preamble"}
_NUMBERS = {k for k, v in _BASE.items() if isinstance(v, int | float)}
KEYS = {*_BASE, *_LENGTHS}


class StyleError(ValueError):
    pass


def inches(text: object) -> float:
    match = re.fullmatch(r"(\d+(?:\.\d+)?|\.\d+) ?(in|cm|mm|pt)", text if type(text) is str else "")
    if not match or not 0.2 <= (length := float(match[1]) * INCH[match[2]]) <= 40:
        raise StyleError(f'{text!r} is not a length like "8.8cm", "3.5in" or "252pt"')
    return length


def resolve(style: object, *overrides: dict) -> dict:
    """All settings of a figure as plain values; later overrides win. Lengths are in inches."""
    if style not in STYLES:
        raise StyleError(f"unknown style {style!r} (known: {', '.join(STYLES)})")
    look = {**_BASE, "double": None, **STYLES[style]}
    for override in overrides:
        look |= override
    for key in _NUMBERS:
        if (
            type(look[key]) not in (int, float)
            or look[key] < 0
            or (key != "margin" and not look[key])
        ):
            raise StyleError(f"{key} must be a positive number, not {look[key]!r}")
    for key in _LENGTHS:
        look[key] = look[key] and inches(look[key])
    if type(look["tex_preamble"]) is not str:
        raise StyleError("tex_preamble must be a string")
    fonts = [look["font"]] if type(look["font"]) is str else look["font"]
    if type(fonts) is not list or not fonts or not all(type(f) is str and f for f in fonts):
        raise StyleError('font must be a name like "Arial", or a list of names')
    colors = look.pop("palette")
    colors = PALETTES.get(colors, colors) if type(colors) is str else colors
    if type(colors) is not list or not colors or not all(_is_color(c) for c in colors):
        known = ", ".join(PALETTES)
        raise StyleError(f'palette must be one of {known}, or a list like ["#0072B2", "#D55E00"]')
    small = min(look["font_size"], max(look["min_font_size"], look["font_size"] - 1))
    return {"style": style, **look, "font": fonts, "small_size": small, "colors": colors}


def _is_color(value: object) -> bool:
    return type(value) is str and bool(re.fullmatch(r"#[0-9A-Fa-f]{6}", value))
