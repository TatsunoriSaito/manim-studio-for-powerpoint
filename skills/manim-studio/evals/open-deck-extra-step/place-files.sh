#!/usr/bin/env bash
# Needs manim-studio, PowerPoint, and a "python" with python-pptx. Afterwards open lecture.pptx in
# PowerPoint and type something without saving, before the prompt is run.
set -eu
cp -R "$(dirname "$0")/files/." .
python - <<'PY'
from pptx import Presentation
from pptx.util import Pt

deck = Presentation()
deck.slide_width, deck.slide_height = Pt(960), Pt(540)
for title in ("微分とは", "接線の傾き"):
    slide = deck.slides.add_slide(deck.slide_layouts[5])
    slide.shapes.title.text = title
    slide.shapes.title.left, slide.shapes.title.top, slide.shapes.title.width, slide.shapes.title.height = Pt(40), Pt(20), Pt(880), Pt(60)
deck.save("lecture.pptx")
PY
manim-studio insert derivative --slide 2 --left 240 --top 110 --width 480
