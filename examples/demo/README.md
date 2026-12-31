# Demo deck

[demo.pptx](demo.pptx) is a normal PowerPoint file. Open it, start the slide show, and click.
It plays on a computer without this tool, without Manim and without Python. The titles and the
text are PowerPoint text; only the figures come from Manim.

| Slide | Part | Clicks |
|---|---|---|
| 2 | [scenes/fourier.py](scenes/fourier.py) | one, three and ten sines; the formula |
| 3 | [scenes/attention.py](scenes/attention.py) | words, scores, softmax, outputs |
| 4 | [scenes/encoder.py](scenes/encoder.py) | input, attention, shortcut, feed-forward, repetition |

![Slide 3](../../docs/images/demo-attention.png)

## Change something

Edit a scene, for example the numbers in `CLICKS` in `scenes/fourier.py`. Move or resize the
figure in PowerPoint if you like, save, and run:

```bash
cd examples/demo
manim-studio sync
```

Only `fourier` is rendered again, and it is replaced where it now is on the slide. The first time
all three are rendered, because your computer has no rendered parts yet.

## Make the deck from nothing

Needs Manim with LaTeX, and PowerPoint for Windows; see [Installation](../../docs/installation.md).

```bash
cd examples/demo
python make_deck.py                                                  # the slides and their text
manim-studio insert fourier   --slide 2 --left 350 --top 96  --width 562
manim-studio insert attention --slide 3 --left 350 --top 96  --width 562
manim-studio insert encoder   --slide 4 --left 48  --top 104 --width 864
manim-studio preview                                                 # pictures, to check the layout
python make_deck.py --clean                                          # your name out of the file
```

The animation at the top of the project's README is a video export of this deck by PowerPoint
(File > Export > Create a Video), cut to slides 2 and 3 and played at 1.25 times the speed.
