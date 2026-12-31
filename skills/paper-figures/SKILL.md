---
name: paper-figures
description: Make, check and update figures for a research paper with the manim-studio CLI - diagrams, architectures and block diagrams (Manim) and plots of results (Matplotlib) as PDF, SVG and PNG in the column width and font of the venue (IEEE, ACM, NeurIPS, CVPR and others). Use this to draw or correct a figure of a paper, to redraw it after the data changed, to fit it to another venue, to find overlapping, clipped or too small text, for the LaTeX code that includes it, or to reuse it as an animation in a talk, even if the user does not name the tool. 論文の図（構成図、概念図、実験結果のグラフ）を作る・直す・投稿先に合わせる・検査するときに使う。 Animations that are only for slides belong to manim-studio. Not for the text of the paper, nor for a quick plot to look at data.
---

# paper-figures

Makes the figures of a paper from code and data. Each figure has one definition (`[figures.<id>]` in `manim-studio.toml`,
and a Manim scene or a Matplotlib function), which gives PDF, SVG and PNG for the paper, and an animation for the talk.

## First, look at the state

```bash
manim-studio status --json    # changes nothing and runs no figure
```

- **No such command:** do not install it on your own. Point to
  https://github.com/TatsunoriSaito/manim-studio-for-powerpoint/blob/main/docs/installation.md and ask whether to go
  ahead. (`pip install manim-studio` is another project.)
- **No `manim-studio.toml`:** make one in the folder of the paper, where `main.tex` is. Only read the results in the
  research repository.
- **The repository already has scripts for its figures:** do not replace them silently. Ask whether to keep using them or
  to move the figures.

`figure` runs the Python code of the figures. If the repository is not the user's own, read the code first.

## Make a figure

1. **Say in one sentence what readers should learn from it.** If you cannot, do not make it. Many values are better in a
   table.
2. **Fix venue and width.** If the venue is unknown, look at `\documentclass`, or ask. Use one column if it is readable.
3. **Write settings and code** (next section). The code belongs in `src/` in the folder of the figures.
4. **Run `manim-studio figure <id> --json`.** Exit code 3 means that the figure was made, but the checks found errors.
   Correct it until `errors` is 0; `line` in `findings` is the place. Make sure that `read` lists every data file that you
   used: a change in a file that is not listed will not be noticed. Do not lower `min_font_size` or add to `allow` just to
   pass. Use them only if the user agrees that it is meant so.
5. **Open the PNG and look.** The checks do not see whether the content is right, overlapping shapes, crossing lines,
   where arrows lead, uneven gaps, or missing names and units of axes. Compare the names, connections, symbols and
   dimensions one by one with the code and the text of the paper.
6. **Put the output of `manim-studio latex <id>` into the paper.** Unless you were asked to edit the paper, only show the
   code. The figure has its final size: do not scale it in `\includegraphics`.
7. **Tell the user** what the figure shows, where the data come from, which warnings are left, and what was not checked.

The title of the figure belongs in `caption`, not in the picture. Never invent or fill in values. If a figure is only
schematic, say so in `caption`.

## Settings and code

```toml
# manim-studio.toml, in the folder of the paper
[paper]
style = "ieee"          # acm-sigconf, acm-sigplan, acm-tog, acm-small, acm-large, neurips, iclr, icml, cvpr, aaai, acl
main = "main.tex"

[figures.overview]
source = "figures/src/overview.py"
scene = "Overview"      # a Manim scene; for Matplotlib: plot = "function_name"
width = "double"        # "single", "double", or "8cm"
height = "1.25in"
caption = "Overview of the network."
```

**Diagrams (Manim):**

```python
from manim import *
from manim_studio.figure import center_in, style, tint


class Overview(Scene):
    def construct(self):
        frames = VGroup(*[Rectangle(width=0.8, height=0.4, fill_color=tint(style.colors[0]), fill_opacity=1)
                          for _ in range(3)])
        frames.arrange(RIGHT, buff=(style.width - 3 * 0.8) / 2)   # use the full width
        names = [center_in(Text(t), f) for t, f in zip(["Input", "Encoder", "Head"], frames)]
        arrows = [Arrow(a.get_right(), b.get_left()) for a, b in zip(frames, frames[1:])]
        self.add(frames, *names, *arrows)
```

- **One unit is one inch; text and lines are in points.** With habits from videos (8 units high, `font_size=48`,
  `buff=0.5`), everything sticks out.
- Fonts, font sizes, line widths, and black lines and text need not be set. Calculate positions from `style.width` and
  `style.height`.
- Write variables with `MathTex`, in the same style as in the text of the paper (`\mathbf` for vectors). By default,
  formulas are in a Times font. If the paper does not load `newtxmath` or similar (IEEEtran with `amsmath` only), its
  formulas are in Computer Modern: set `tex_preamble = "\\usepackage{amssymb}"` in `[paper]` to match.
- Two lines of text: `center_in(Text("Cross-\nattention"), frame)` centres each line.
- Arrows with a bend: draw `VMobject().set_points_as_corners([...])` to a little past the corner, and an `Arrow(...)` from
  the corner on top. Two lines that only touch leave a notch.
- Text on a line needs a `BackgroundRectangle(text, fill_opacity=1)` under it. The default is translucent.
- An area around several boxes gets `z_index=-1`. Drawn later, it would hide arrow tips.
- Give each colour one meaning, and keep it in all figures. Use `tint(color)` for fills.

**Results (Matplotlib):**

```python
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parents[2] / "data" / "training.csv"


def training(fig):                                  # receives a Figure with size and fonts set
    epochs, baseline, proposed = np.loadtxt(DATA, delimiter=",", skiprows=1, unpack=True)
    ax = fig.subplots()
    ax.set(xlabel="Epoch", ylabel="Validation error (mm)")
    ax.plot(epochs, baseline, label="Baseline")
    ax.plot(epochs, proposed, label="Proposed")
    ax.legend()
```

- Read values from files; copied values go stale unnoticed. Name formats that are read outside Python (HDF5), and files
  that are only tested with `exists()`, in `inputs = ["results/raw.h5"]`.
- For Japanese and similar text, add a font for it: `font = ["Times New Roman", "IPAexMincho"]`.
- Do not use `plt.subplots()`, `figsize`, `tight_layout()` or `savefig()`. Draw into the `fig` that you are given.
- Bars start at 0. If you draw a spread (standard deviation, confidence interval), say in `caption` what it is. Do not
  make differences look larger through the range of an axis or through smoothing.
- Numbers in the cells of a matrix: `ax.text(x, y, "87", ha="center", va=style.va)`. `va="center"` is off by an amount that
  depends on the font.
- With a fixed aspect ratio, as in `imshow`, draw the colour bar into `cax=ax.inset_axes([1.04, 0, 0.05, 1])`. In axes of
  its own, its height would not match.
- Axes have units. For black and white, bars need `hatch`; line styles change by themselves.
- Research packages are usually missing here. Write results to CSV or npy in the user's environment, and read that.

All settings, the values of each venue with their sources, and how to correct what the checks find:
https://github.com/TatsunoriSaito/manim-studio-for-powerpoint/blob/main/docs/figures.md (in a clone of the repository,
`docs/figures.md`, two folders above this file; a complete example is in `examples/paper/`).

## Change and make again

Whether code, data or settings change, `manim-studio figure` is enough. It makes what has changed, and checks everything.

- After a change of data, compare the numbers and trends in `caption` and in the text, too. `figure` does not change text.
- `not made by manim-studio, or edited since`: there is another figure of this name, or the output was edited by hand.
  `--force` deletes it, so ask first.
- For another venue: (1) change `style`; (2) calculate the gaps of figures that stick out from `style.width` again;
  (3) correct `height` where the aspect ratio is fixed; (4) replace the LaTeX code with the output of `manim-studio latex`;
  (5) look at the PNG and at the typeset page. ACM needs a `\Description` for readers who cannot see the figure: describe
  it in plain text in `alt` of `[figures.<id>]` (no LaTeX there; `caption` is LaTeX).
- `manim-studio.json` records which data belong to which figure. Keep it in Git with the figures, do not edit it, and do
  not submit it with the paper.

## Use it in the talk

```toml
deck = "talk.pptx"      # at the top of the file

[parts.overview]
figure = "overview"     # makes the same figure a part of a slide
```

- One click is `self.next_section("name")` with `self.play(...)` in Manim, and `step("name")` in Matplotlib
  (`from manim_studio.figure import step`). The figure in the paper does not change: it is the last state in both. A scene
  with only `self.add` cannot be a part.
- `manim-studio render` renders it. Look at `.manim-studio/parts/<id>/`: `step_00.png`, `step_01.png`, … show the start of
  each click (the first may be empty), and `final.png` the last state.
- Text is only enlarged from its size on paper. If it is too small on the slide, define a figure of its own for the part.
- For inserting and updating, follow the Skill manim-studio.

## When something goes wrong

| Message | What to do |
|---|---|
| `figures need the package …` | The installation is incomplete. Point to the installation guide |
| `none of these fonts is installed` | Install the font, or add another to `font`. Tell the user if you used a substitute |
| `shows nothing at its end` | The scene removes everything at the end. The last state is the figure in the paper |
| `must draw into the figure that it is given` | It uses `plt.subplots()`. Use `fig.subplots()` |
| `cannot be drawn as vectors` | A point cloud, or a shape coloured with an image. Use a VGroup of `Dot`, or Matplotlib |
| The paper still shows the old figure | Typeset it again after `figure` |
