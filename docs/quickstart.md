# Quick Start

From an empty folder to an animated slide, and then the part that saves the time: changing the animation later.

You need the tool [installed](installation.md) and PowerPoint. LaTeX is not needed here.

## 1. A folder with a deck and a scene

Make a folder, for example `mytalk`. In PowerPoint, make a new presentation with a blank slide, save it in this folder
as `talk.pptx`, and close it.

Next to it, make `scenes/derivative.py`. This file is also in
[examples/quickstart](../examples/quickstart/scenes/derivative.py):

```python
"""Three click steps on a white background, to sit seamlessly on a default PowerPoint slide."""

from manim import *


class Derivative(Scene):
    def construct(self):
        axes = Axes(x_range=[-1, 4], y_range=[-1, 5], x_length=9, y_length=6).set_color(BLACK)

        def f(x):
            return 0.3 * x**2 + 0.5

        self.next_section("curve")
        curve = axes.plot(f, x_range=[-1, 3.6], color=BLUE_E, stroke_width=6)
        self.play(Create(axes), Create(curve), run_time=1.5)

        self.next_section("secant")
        h = ValueTracker(2.0)
        secant = always_redraw(
            lambda: axes.plot(
                lambda x: f(1) + (f(1 + h.get_value()) - f(1)) / h.get_value() * (x - 1),
                x_range=[-0.8, 3.6],
                color=RED_D,
                stroke_width=5,
            )
        )
        second = always_redraw(
            lambda: Dot(axes.c2p(1 + h.get_value(), f(1 + h.get_value())), color=RED_D)
        )
        self.play(FadeIn(Dot(axes.c2p(1, f(1)), color=BLACK)), FadeIn(second), Create(secant))

        self.next_section("limit")
        self.play(h.animate.set_value(0.01), run_time=2)
```

This is an ordinary Manim scene. Each `self.next_section()` starts a new click.

## 2. Say which scene belongs to the deck

Make `manim-studio.toml` in the same folder:

```toml
deck = "talk.pptx"

[defaults]
background = "#FFFFFF"      # the colour of your slides; Manim's own default is black

[parts.derivative]          # the id of the part
source = "scenes/derivative.py"
scene = "Derivative"
```

## 3. Put it on the slide

```bash
cd mytalk
manim-studio insert derivative --slide 1
```

```
rendering derivative (not rendered yet)
updating PowerPoint
rendered derivative (not rendered yet, 9.4 s)
inserted derivative on slide 1 of talk.pptx
```

Open `talk.pptx`, start the slide show, and click three times. In the editor, the part is one object that shows its
final state. Move it, make it smaller, write a title above it, and save. Leave the presentation open.

## 4. Change the animation

In `scenes/derivative.py`, change `color=BLUE_E` to `color=GREEN_E`, and run:

```bash
manim-studio sync
```

The figure in the open presentation is replaced where it now is, in the size that you gave it. Nothing is saved yet:
look at it, and then save, or press Ctrl+Z once to go back.

## Next

- [User Guide](user-guide.md): several scenes, effects between the clicks, sizes, the ribbon buttons
- [Example deck](../examples/demo): longer scenes with formulas and computed data
- [Use with AI agents](agents.md): describe the slide and let an agent write the scene
