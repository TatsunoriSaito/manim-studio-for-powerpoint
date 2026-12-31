# Figures for papers

One definition of a figure gives both the static figure for the paper (PDF, SVG, PNG) and the animation for the talk
(a part in PowerPoint). Write diagrams as Manim scenes, and plots of results as Matplotlib functions.

![A figure made this way](../examples/paper/figures/overview.png)

[examples/paper](../examples/paper) is a complete example. Its data are simulated.

- [Use](#use)
- [Venues](#venues)
- [Checks](#checks)
- [Records and reproducibility](#records-and-reproducibility)
- [LaTeX, VS Code and other tools](#latex-vs-code-and-other-tools)
- [Limits](#limits)

## Use

Put a `manim-studio.toml` into the folder of the paper. It can be the same file as for the slides.

```toml
[paper]
style = "ieee"                  # the venue: sets column widths, fonts and font sizes (see below)
out = "figures"                 # folder for the figures; this is the default
main = "main.tex"               # paths in the LaTeX code start from the folder of this file

[figures.overview]
source = "figures/src/overview.py"
scene = "Overview"              # a Manim scene
width = "double"                # "single" or "double" column, or a length such as "8cm"
height = "1.25in"
caption = "Overview of the network."

[figures.training]
source = "figures/src/plots.py"
plot = "training"               # a Matplotlib function
height = "2.0in"                # the default width is "single"

[parts.overview]                # use the same figure as an animation in the talk
figure = "overview"
```

```bash
manim-studio figure             # makes what has changed, and checks all figures
manim-studio figure overview    # only this one; --force makes it in any case
manim-studio latex overview     # prints the LaTeX code that includes it
manim-studio insert overview    # puts the animation on a slide; after that, use sync
manim-studio status             # shows what is out of date; runs nothing
```

The exit code of `figure` is 0 if all is well, 3 if the figures were made but the checks found errors, and 1 if a
figure could not be made. (2 means a mistake in the command line.)

`caption` is LaTeX: formulas and `\cite` work, and only `%` is escaped for you. `alt` is plain text.

### Manim scenes

```python
from manim import *
from manim_studio.figure import center_in, style, tint


class Overview(Scene):
    def construct(self):
        frame = Rectangle(width=0.8, height=0.45, fill_color=tint(style.colors[0]), fill_opacity=1)
        label = center_in(Text("Encoder"), frame)
        self.next_section("encoder")  # one click in the talk
        self.play(FadeIn(frame, label))
```

- **One unit is one inch.** `font_size` and `stroke_width` are in points. These are the sizes on paper, and the same
  way of counting as in Matplotlib.
- **The figure in the paper is the last state of the scene.** A scene that only calls `self.add(...)` is fine, too.
- Fonts, font sizes, line widths, and black lines and text fit the venue without being set. Manim's default gaps
  (`buff`) are meant for videos and are too wide here: write, for example, `buff=0.1`.
- `style.width` and `style.height` are the size of the figure without its margin. If you derive the gaps from them, the
  same code fits the columns of another venue (see `overview.py` in the example).
- `style.colors` is the palette, `style.ink` the colour of text and lines, and `style.small_size` the size of small
  text. `tint(color)` is a light fill that text can stand on.
- `center_in(text, shape)` centres text by the height of its capitals, and every line on its own. `move_to` centres the
  whole outline, so that text with a descender, such as the p in "Input", sits higher than the text in the next box.
- To put text on a line, lay a `BackgroundRectangle(text, fill_opacity=1)` under it. By default it is translucent, and
  the line shines through.

### Matplotlib functions

```python
from manim_studio.figure import step


def training(fig):  # receives a Figure in its final size
    ax = fig.subplots()
    ax.set(xlabel="Epoch", ylabel="Error")
    step("axes")  # the first click of the talk ends here; no effect in the paper
    ax.plot(epochs, baseline, label="Baseline")
    step("baseline")
    ax.plot(epochs, proposed, label="Proposed")
```

- Fonts, sizes, colours and line styles are set. Your own `matplotlibrc` is not read.
- `style.va` is the value of `va` that centres digits exactly, for numbers in the cells of a matrix. It depends on the
  font.
- Lines differ in colour and in line style, so that they can be told apart in black and white.
- In the talk, the first click fades everything in, and later clicks reveal what was added from left to right. The
  axes and the layout are those of the final figure from the beginning. If you recolour or remove something that already
  exists after a `step`, the earlier steps do not show it.

## Venues

The column widths were measured in the LaTeX class or taken from the official format. A figure that is wider than the
column is scaled down by LaTeX, or sticks out.

| `style` | `"single"` | `"double"` | Font | Source |
|---|---|---|---|---|
| `ieee` | 252 pt | 516 pt | Times | Measured in IEEEtran. [Resolution and size](https://journals.ieeeauthorcenter.ieee.org/create-your-ieee-journal-article/create-graphics-for-your-article/resolution-and-size/) gives 3.5 in and 7.16 in |
| `acm-sigconf` | 241.147 pt | 506.295 pt | Linux Libertine | Measured in acmart |
| `acm-sigplan` | 240.945 pt | 505.89 pt | same | same |
| `acm-tog` | 243.147 pt | 510.295 pt | same | same (acmtog) |
| `acm-small`, `acm-large` | 395.82 pt, 452.295 pt | none | same | same |
| `neurips` | 5.5 in | none | Times | NeurIPS 2026 style file |
| `iclr` | 5.5 in | none | Times | ICLR 2026 style file |
| `icml` | 3.25 in | 6.75 in | Times | ICML 2026 style file |
| `cvpr` | 3.25 in | 6.875 in | Times | [cvpr-org/author-kit](https://github.com/cvpr-org/author-kit) |
| `aaai` | 3.3125 in | 7 in | Times | AAAI-26 author kit. **Text in figures must have at least 9 pt** |
| `acl` | 7.7 cm | 16 cm | Times | [ACLPUB format](https://acl-org.github.io/ACLPUB/formatting.html) |

Checked on 27 December 2026. The rules change every year: look at the official format before you submit. If a value
differs, set `single` and `double` yourself. For other venues and for a thesis, take a similar style and set the widths.

These keys can be set in `[paper]` and for each figure:

| Key | Default | Meaning |
|---|---|---|
| `font` | see above | A name, or a list; the first one that is installed is used. Matplotlib takes missing characters from the others, for example `["Times New Roman", "IPAexMincho"]` (not from PostScript-flavoured fonts) |
| `tex_preamble` | newtx (for ACM with libertine) | The fonts of `Tex` and `MathTex`. If the formulas in your text are in Computer Modern: `"\\usepackage{amssymb}"`. Change it together with `font` |
| `font_size` | 9 (ACM: 8) | Tick labels and legends are 1 pt smaller |
| `min_font_size` | 7 (AAAI: 9) | Smaller text is an error |
| `line_width` | 0.8 | |
| `min_line_width` | 0.5 | Thinner lines get a warning |
| `margin` | 2 | Around the figure, in points |
| `palette` | `"okabe-ito"` | Or `"gray"`, or a list such as `["#0072B2", …]` |
| `dpi` | 600 | For the PNG, and for what cannot be a vector |
| `min_dpi` | 300 | The lowest resolution for photos in the figure |
| `single`, `double` | see above | Column widths |

The venues set the column widths, the fonts (a recommendation in IEEE and AAAI), 9 pt in AAAI, lines of at least 0.5 pt
in AAAI and ICML, 300 dpi for colour and grey and 600 dpi for line art in IEEE, and no Type 3 fonts in NeurIPS and AAAI.
The other values are choices of this tool. IEEE recommends text of about 9 to 10 pt but sets no minimum.

The order of `"okabe-ito"` was chosen by calculation, so that neighbouring colours can be told apart with every type of
colour vision. Orange and sky blue have little contrast on white: write names next to lines instead of relying on the
colour alone.

## Checks

The tool compares pictures of the figure with and without its text, and looks into the PDF. It does the same for Manim
and Matplotlib.

| Name | Level | What it finds | What to do |
|---|---|---|---|
| `text-overlap` | error | Text on text | Move it apart; with tick labels, use fewer or rotate them |
| `text-crossed` | error | A line, an edge or a photo behind text | Move the text, or lay a `BackgroundRectangle` (`fill_opacity=1`) under it |
| `text-hidden` | error | Text under a shape | Change the drawing order |
| `text-overflow` | error | Text that sticks out of its box (Manim) | Widen the box |
| `text-tight` | warning | Text less than 1 pt from the edge of its box (Manim); pieces of text so close that they read as one | Move it apart |
| `text-small` | error | Text below `min_font_size`; subscripts do not count | Make it larger |
| `text-size-unknown` | warning | `Transform` has turned text into other text, so its size is not known | Use `ReplacementTransform` |
| `low-contrast` | error, warning | Text that fades into the background (contrast below 1.5: error, below 3: warning) | Change the colour |
| `arrow-hidden` | error | An arrow tip under a shape that was drawn later (Manim, not in 3D) | Change the order or `z_index` |
| `outside` | error | Something outside the figure | Make it smaller or move it |
| `invisible` | error, warning | An empty figure (error); lines and shapes in the colour of what is behind them (warning, Manim) | Change the colour or delete them |
| `thin-line` | warning | Lines below `min_line_width` | Make them thicker |
| `low-resolution` | error | Photos below `min_dpi` at the printed size | Use a larger picture |
| `empty-margin` | warning | Unused space; the height that would fit is given | Correct `height`, or use the full width |
| `font-type3`, `font-not-embedded`, `font-damaged` | error | Fonts that venues refuse or that cannot be read | Use another font |
| `page-size` | error | A PDF of another size than asked for | Probably a bug in this tool |
| `missing-glyph` | error | Characters that the font does not have (Matplotlib) | Change the font or the text |
| `layout` | error | No room for axes or legend (Matplotlib) | Enlarge the figure or remove something |
| `color-only` | warning | Lines, points or bars that look the same in black and white (Matplotlib) | Change line style, marker or `hatch` |
| `bar-cut` | warning | Bars that start outside the axis, so that their lengths mislead (Matplotlib) | Start the axis at 0, or draw points |
| `python-warning` | warning | A warning from your code, such as the logarithm of 0 | Remove the cause |

Results look like `file:line: error: explanation [name]`. The line is where the text or the shape was made.

If something is meant to be so, write `allow = ["text-crossed"]` for that figure. The check still runs, and its result is
shown and recorded as `allowed`.

**What the checks cannot see:** whether the content is right and easy to understand; crossing lines; overlapping shapes
without text; arrows that do not reach their box; text too close to a line; uneven gaps; data cut off by the range of an
axis; missing names or units of axes; the resolution of two-dimensional arrays drawn with `imshow`. Always look at the
picture.

## Records and reproducibility

`manim-studio.json` in the folder of the figures records, for every figure: the source file and the name of the scene or
function, a hash of the code, the SHA-256 of the data that were read and of the files that were made, style, fonts,
library versions, and the results of the checks. Keep it in Git with the figures.

- A figure is made again if its code, the data that it read, its style, or the version of a library has changed.
- If you have edited a figure by hand, the tool stops instead of overwriting it. `--force` discards your edits.
- `figure` lists the data that were read as `made from …`. If the code lists a folder (`glob` and the like), new and
  deleted files are noticed, too. Files that are read outside Python, such as HDF5, and files that are only tested with
  `exists()`, are not: name them with `inputs = ["results/raw.h5"]`.
- A font that you install later is not noticed. Use `--force`.
- In the same environment, the same code and data give exactly the same bytes. No dates, names or places are written.
  On a computer with other fonts or library versions, figures can look slightly different.

## LaTeX, VS Code and other tools

**LaTeX:** `manim-studio latex` prints `figure*` for two columns, and `\Description` for ACM; write the description for
readers who cannot see the figure into `alt`. The figures have exactly the width of the column. Do not scale them in
`\includegraphics`: their text would become smaller than what was checked.

**VS Code:** put the [tasks.json](../examples/paper/.vscode/tasks.json) of the example into the folder of your paper. The
results of the checks then appear in the Problems panel and lead to the line of code.

**Make, Snakemake and similar tools** can call `manim-studio figure training --force`. Use the exit code, or `--json`.

## Limits

- Text in Manim figures becomes outlines. No fonts need to be embedded, but the text cannot be searched or selected in
  the PDF. IEEE and ACM accept outlined text. The same applies to Matplotlib figures with PostScript-flavoured OpenType
  fonts such as Linux Libertine, because Matplotlib embeds them in a way that violates the PDF standard.
- Point clouds (`PMobject`) and shapes that are coloured with an image cannot be vectors, and are refused.
- 3D scenes work as vectors, but many faces make large files.
- Titles, the explanation of symbols, and the same meaning of a colour in all figures are up to you.
