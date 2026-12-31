"""Make the slides of demo.pptx: titles and text that stay editable in PowerPoint.

    python make_deck.py            write demo.pptx, without its animations
    manim-studio insert ...        put the animated parts on the slides, see README.md
    python make_deck.py --clean    remove your name from the finished file

PowerPoint writes the account of the person who saves a file into it, often an e-mail address.
Take it out before you share a deck. In PowerPoint: File > Info > Check for Issues > Inspect.
"""

import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Pt

if "--clean" in sys.argv:
    deck = Presentation("demo.pptx")
    deck.core_properties.author = deck.core_properties.last_modified_by = ""
    deck.save("demo.pptx")
    sys.exit()

INK = RGBColor(0x1F, 0x29, 0x33)

deck = Presentation()
deck.slide_width, deck.slide_height = Pt(960), Pt(540)
TITLE_ONLY = deck.slide_layouts[5]


def write(frame, paragraphs, size, bold=False, space=0):
    frame.word_wrap = True
    for i, text in enumerate(paragraphs):
        p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        run = p.add_run()
        run.text, run.font.size, run.font.bold = text, Pt(size), bold
        run.font.name, run.font.color.rgb = "Arial", INK
        p.space_after = Pt(space)
        p.alignment = PP_ALIGN.LEFT


def slide(title, paragraphs, left, top, width, height):
    page = deck.slides.add_slide(TITLE_ONLY)
    heading = page.shapes.title
    heading.left, heading.top, heading.width, heading.height = Pt(48), Pt(28), Pt(864), Pt(52)
    heading.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    write(heading.text_frame, [title], 30, bold=True)
    box = page.shapes.add_textbox(Pt(left), Pt(top), Pt(width), Pt(height))
    write(box.text_frame, paragraphs, 18, space=12)
    return page


first = slide(
    "Manim animations as parts of a slide",
    ["This text is ordinary PowerPoint text.", "Start the slide show and click."],
    *(48, 270, 700, 100),
)
first.shapes.title.top = Pt(200)
slide(
    "A square wave is a sum of sines",
    [
        "Each circle turns at an odd multiple of the base frequency.",
        "The more circles, the closer the sum comes to the square wave.",
        "The amplitudes fall as 1/k.",
    ],
    *(48, 130, 270, 300),
)
slide(
    "Attention is a weighted average",
    [
        "Every query is compared with every key.",
        "Softmax turns each row of scores into weights.",
        "The output of a word is the average of the values, by these weights.",
    ],
    *(48, 130, 270, 300),
)
slide(
    "The encoder block",
    ["The shortcuts carry the input past each layer. Layer normalisation is left out here."],
    *(48, 456, 864, 40),
)
deck.core_properties.title = "Manim Studio for PowerPoint: demo"
deck.core_properties.author = deck.core_properties.comments = ""
deck.save("demo.pptx")
