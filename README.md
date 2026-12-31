# Manim Studio for PowerPoint

Put [Manim](https://www.manim.community/) animations on ordinary PowerPoint slides, as parts that play click by
click and that you can update with one command.

[日本語](README.ja.md) · [Installation](docs/installation.md) · [Quick Start](docs/quickstart.md) ·
[User Guide](docs/user-guide.md) · [Example deck](examples/demo)

![Two slides of the example deck, played click by click](docs/images/demo.gif)

The titles and the text on these slides are PowerPoint text. Only the figures come from Manim. The deck is
[examples/demo/demo.pptx](examples/demo); it plays without this tool, without Manim and without Python.

## Why

Manim draws what PowerPoint cannot: a derivation that transforms, an algorithm that converges, a network that is
built up step by step. But a talk is more than its animations. If the whole talk is a Manim program, every change of
a title is a code change. If the animations are videos that you insert by hand, every change of the code means
exporting, deleting, inserting, resizing, and setting the click order again.

This tool keeps the two apart. You write the deck in PowerPoint and the moving figures in Python. A file next to the
deck says which Manim scene is which part of the deck, and `manim-studio sync` brings the deck up to date.

## How it works

Every `self.next_section()` in a scene starts a new click:

```python
class Derivative(Scene):
    def construct(self):
        self.next_section("curve")  # first click
        self.play(Create(axes), Create(curve))
        self.next_section("secant")  # second click
        self.play(Create(secant))
```

`manim-studio.toml`, next to the deck:

```toml
deck = "talk.pptx"

[parts.derivative]
source = "scenes/derivative.py"
scene = "Derivative"
```

Put the part on a slide once. From then on, `sync` is all you need:

```bash
manim-studio insert derivative --slide 3
manim-studio sync
```

`sync` renders only the scenes whose code, data or settings have changed, and replaces them on every slide where they
are used. Position, size, stacking order, click order, and the effects and triggers that you set in PowerPoint stay.

| Before | After `10` became `4` in the code, and `manim-studio sync` |
|---|---|
| ![Slide with ten sines](docs/images/sync-before.png) | ![The same slide with four sines](docs/images/sync-after.png) |

- **A part is one object.** Move it, resize it, copy it, or duplicate its slide, as with any group.
- **The deck is self-contained.** The clips are embedded as H.264 video with standard PowerPoint effects. There are no
  macros, and the computer that plays the deck needs nothing installed.
- **A PDF has one page per slide,** with the final state of every animation.
- **Your deck is protected.** A closed file is edited as a copy, and is replaced only after the copy has been checked.
  An open presentation is changed in place and never saved; one Ctrl+Z takes back the whole update.
- **The same scene can be a figure in a paper.** `manim-studio figure` writes vector PDF and SVG in the column width
  and font of the venue, for Manim scenes and Matplotlib functions, and checks them for overlapping, clipped or too
  small text. See [Figures for papers](docs/figures.md).
- **Scripts and AI agents can use all of it.** Every command has `--json`. The repository contains
  [Skills for Claude Code](docs/agents.md); the tool itself does not use any AI service.

## Requirements

| To | You need |
|---|---|
| play a deck | PowerPoint. Checked with Microsoft 365 on Windows; Mac, web and LibreOffice are not checked |
| insert and update parts | **PowerPoint for Windows**, desktop version. Checked with Microsoft 365, 64-bit |
| render scenes, make figures | Python 3.11 or later and Manim Community 0.22.1 or later, on Windows or Linux. LaTeX only for `Tex` and `MathTex` |

The tool runs on Windows, or in WSL 2 with PowerPoint on the Windows side. PowerPoint is controlled through its COM
interface, which exists only on Windows. On Linux without Windows, `render` and `figure` work, but `insert` and `sync`
do not. macOS is not supported.

## Install

On Windows, in a new virtual environment:

```bash
py -m venv manim-env
manim-env\Scripts\activate
pip install "manim-studio-for-powerpoint[render] @ git+https://github.com/TatsunoriSaito/manim-studio-for-powerpoint"
manim-studio doctor
```

`doctor` says what is installed and what is missing. For WSL, conda and LaTeX, see [Installation](docs/installation.md).
Then follow the [Quick Start](docs/quickstart.md): from an empty folder to a slide that plays.

> The package is not on PyPI. `pip install manim-studio` installs an unrelated project with the same command name;
> do not install both in one environment.

## Limits

This is an early release. Rehearse on the computer that you present on.

- Parts are **videos**, not editable shapes. In return, anything that Manim's Cairo renderer
  can draw works, 3D scenes included.
- By default, PowerPoint stops playing new videos after about 31 in one slide show, and every click is one video. For
  larger decks, turn off hardware acceleration for the slide show on the presenting computer. 60 videos played well
  that way. [Details](docs/user-guide.md#many-animations-in-one-deck)
- MP4 has no transparency. Give the scene the background colour of the slide.
- Sound, looping steps, ManimGL and Manim's OpenGL renderer are not supported.
- Rendering a scene **runs its Python code**. Use only projects that you trust. [Security](SECURITY.md)

What was tested, and how, is in the [feasibility study](docs/feasibility-study.md).

## Other tools

| Tool | How it differs |
|---|---|
| [manim2pptx](https://github.com/DeLnlyMthrLvr/manim2pptx) | A PowerPoint add-in that turns scenes into native shapes moved by Morph, and can update them in place. Also for Mac and LibreOffice. The code is stored in the deck. Choose it to edit the drawing itself in PowerPoint |
| [manim-ppt](https://github.com/udiram/manim-ppt) | Writes a new deck with native shapes and Morph |
| [Manim Slides](https://github.com/jeertmans/manim-slides) | The whole presentation is written in Python and has its own presenter. Its PowerPoint export makes one full-screen slide per step. Choose it if you do not need PowerPoint |
| [Manimble](https://github.com/pachterlab/Manimble) | A slide editor of its own, for macOS (Windows: preview). Imports and exports PowerPoint files |
| Inserting a rendered video by hand | Enough for one clip that never changes |

Manim Studio for PowerPoint plays Manim's own frames, so a scene looks on the slide as it does in Manim, whatever it
draws. The code stays in your repository, under version control, next to the data that it reads, and not in the deck.
One command, which a script or an agent can run as well, updates all figures of the deck at once.

## Documentation

- [Installation](docs/installation.md), [Quick Start](docs/quickstart.md), [User Guide](docs/user-guide.md)
- [Figures for papers](docs/figures.md), [Use with AI agents](docs/agents.md), [Examples](examples)
- [Architecture](docs/architecture.md), [Feasibility study and measurements](docs/feasibility-study.md),
  [Roadmap](docs/roadmap.md), [Changelog](CHANGELOG.md)
- [日本語の説明](README.ja.md)

## Contributing

Bug reports from other PowerPoint versions, languages and computers are especially useful: include the output of
`manim-studio doctor`. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence and trademarks

[MIT](LICENSE). Manim and the other dependencies are installed separately and have their own licences.

This is an independent project. It is not affiliated with, endorsed by or sponsored by Microsoft or the Manim
Community. Microsoft and PowerPoint are trademarks of the Microsoft group of companies.
