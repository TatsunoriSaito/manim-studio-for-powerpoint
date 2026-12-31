#!/usr/bin/env bash
# The deck is made here instead of being stored: PowerPoint writes the account name into it.
# Needs manim-studio, PowerPoint, and a "python" with numpy and python-pptx.
set -eu
cp -R "$(dirname "$0")/files/." .
mkdir -p results
python - <<'PY'
import numpy as np
from pptx import Presentation
from pptx.util import Pt

epoch = np.arange(21)
def results(name, base, ours):
    curve = lambda top, speed: top - (top - 52) * np.exp(-epoch / speed)
    np.savetxt(name, np.c_[epoch, curve(base, 5), curve(ours, 3)], "%.1f", ",", header="epoch,baseline,proposed", comments="")
results("results/accuracy.csv", 84.0, 91.2)
results("new.csv", 86.5, 88.9)

deck = Presentation()
deck.slide_width, deck.slide_height = Pt(960), Pt(540)
for title, body in (("手法", "中間表現 h を介して y を予測する"), ("結果", "提案手法の精度は 91.2%（ベースライン 83.4%）")):
    slide = deck.slides.add_slide(deck.slide_layouts[5])
    slide.shapes.title.text = title
    slide.shapes.title.left, slide.shapes.title.top, slide.shapes.title.width, slide.shapes.title.height = Pt(40), Pt(20), Pt(880), Pt(60)
    box = slide.shapes.add_textbox(Pt(40), Pt(100), Pt(380), Pt(120)); box.name = "body"
    box.text_frame.word_wrap = True; box.text_frame.text = body
deck.save("talk.pptx")
PY
manim-studio insert method --slide 1 --left 460 --top 110 --width 460
manim-studio insert accuracy --slide 2 --left 440 --top 100 --width 480
mv new.csv results/accuracy.csv
