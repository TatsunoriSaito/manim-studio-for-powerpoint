"""For figure code: the look of the figure being made, and the clicks of its slide version.

    from manim_studio.figure import center_in, step, style, tint

``style`` is filled in before the code runs. One unit of a scene is one inch on paper, and
``font_size`` and ``stroke_width`` are in points, like in Matplotlib.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Style:
    width: float = 3.45  # inches, without the margin
    height: float = 2.0
    font: str = ""
    font_size: float = 9
    small_size: float = 8  # tick labels, legends, secondary text
    line_width: float = 0.8
    va: str = "center_baseline"  # Matplotlib: puts a number in the middle, whatever the font
    ink: str = "#000000"  # text and lines
    background: str = "#FFFFFF"
    colors: list[str] = field(default_factory=lambda: ["#0072B2", "#D55E00", "#009E73"])


style = Style()
_steps: list = []  # what the tool wants to be told about step(); empty while making a paper figure


def step(name: str = "") -> None:
    """In a Matplotlib figure: what was drawn since the last step appears with the next click.

    Does nothing in the paper version. A Manim scene uses ``self.next_section()`` instead.
    """
    for listener in _steps:
        listener(name)


def tint(color: str, amount: float = 0.15) -> str:
    """The colour mixed into the background: an opaque fill on which text stays readable."""
    color = color.to_hex() if hasattr(color, "to_hex") else color  # one of Manim's own
    front, back = [[int(c[i : i + 2], 16) for i in (1, 3, 5)] for c in (color, style.background)]
    mixed = [round(amount * f + (1 - amount) * b) for f, b in zip(front, back, strict=True)]
    return "#" + "".join(f"{value:02X}" for value in mixed)


def center_in(text, shape):
    """Move a Manim ``Text`` to the middle of a shape, judged by its capital letters.

    ``move_to`` takes the ink as a whole, which puts "Input" higher than "Encoder" next to it.
    Every line of a text with several lines is centred.
    """
    from manim import RIGHT, UP, Text, VGroup

    text.move_to(shape)
    if not isinstance(text, Text):
        return text
    options = {key: getattr(text, key) for key in ("font", "slant", "weight", "disable_ligatures")}
    lines = [line.strip() for line in text.original_text.splitlines() if line.strip()]
    # Measured next to a capital H, which says where the line would have its top and its bottom.
    probes = [Text("H" + line, font_size=text._font_size, **options) for line in lines]
    models = [VGroup(*(g for g in probe[1:] if g.height)) for probe in probes]
    glyphs = [g for g in text if g.height]
    if sum(map(len, models)) != len(glyphs):
        return text
    made, center = [], text.get_center()
    for model in models:
        made.append(VGroup(*glyphs[: len(model)]))
        del glyphs[: len(model)]
    scale = made[0].height / models[0].height
    if abs(made[0].width / models[0].width - scale) > 0.05 * scale:
        return text  # it has been turned
    for line in made:
        line.shift((center - line.get_center()) * RIGHT)
    top = made[0].get_top() + scale * (probes[0][0].get_top() - models[0].get_top())
    bottom = made[-1].get_bottom() + scale * (probes[-1][0].get_bottom() - models[-1].get_bottom())
    return text.shift((center - (top + bottom) / 2) * UP)
