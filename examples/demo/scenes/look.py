"""Colours and fonts that all scenes of the deck share. A change here updates all of them.

Use them as `look.BLUE`: `from manim import *` has colours of the same names.
"""

from manim import MathTex, Text

INK, SOFT, FAINT = "#1F2933", "#7B8794", "#D9DEE3"
BLUE, ORANGE, GREEN = "#0072B2", "#D55E00", "#009E73"

Text.set_default(color=INK, font="Arial")
MathTex.set_default(color=INK)
