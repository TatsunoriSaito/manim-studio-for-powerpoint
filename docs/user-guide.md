# User Guide

- [The project file](#the-project-file)
- [Commands](#commands)
- [Writing scenes](#writing-scenes)
- [Working on the deck](#working-on-the-deck)
- [What is rendered again, and when](#what-is-rendered-again-and-when)
- [How your deck is protected](#how-your-deck-is-protected)
- [Many animations in one deck](#many-animations-in-one-deck)
- [Before the talk](#before-the-talk)
- [Buttons in PowerPoint](#buttons-in-powerpoint)
- [Messages](#messages)

## The project file

`manim-studio.toml` lies next to the deck or in a folder above it. It is the only place that connects scenes and parts;
keep it in Git together with the scenes.

```toml
deck = "talk.pptx"             # default: the presentation that is in front in PowerPoint

[defaults]                     # optional; every key can also be set for one part
background = "#FFFFFF"         # default: Manim's own, black
size = "1920x1080"             # pixels of the clips, even numbers
fps = 30
timeout = 600                  # seconds for one scene

[parts.derivative]             # the id of the part. The deck stores it, so do not change it later
source = "scenes/calculus.py"
scene = "Derivative"
size = "1320x1080"             # the shape of the place on the slide
```

Paths are relative to the file. `manim-studio --help` shows the same format. The keys for figures in papers are in
[Figures for papers](figures.md).

## Commands

| Command | What it does | PowerPoint |
|---|---|---|
| `insert PART --slide 3 --left 350 --top 130 --width 580` | Puts a part on a slide. Needed once per place | yes |
| `sync [PART ...]` | Renders what has changed and replaces it everywhere in the deck | yes |
| `status` | Shows what is out of date and on which slides each part is. Runs no scene | if the deck is there |
| `render [PART ...]` | Renders what has changed, and stops there | no |
| `preview [SLIDE ...]` | Saves slides as pictures, to check the layout | yes |
| `figure`, `latex` | [Figures for papers](figures.md) | no |
| `addin install`, `addin remove` | [Buttons in PowerPoint](#buttons-in-powerpoint) | yes |
| `doctor` | Checks the installation | no |

- Positions and sizes are in points from the top left corner. A 16:9 slide has 960 x 540. By default a part is centred
  and takes 60 % of the width.
- `--force` renders and replaces even if nothing has changed.
- `--json` prints the result for scripts. The exit code is 0 for success, 1 for failure, 2 for a wrong command line,
  and 3 if `figure` found mistakes in a figure.
- `--project FOLDER` works on another project, and `--deck FILE` on another deck.
- Run one command at a time.

Rendered parts lie in `.manim-studio/parts/<id>/`. The folder ignores itself in Git, and can be deleted at any time:
the next `sync` makes it again. `insert FOLDER` puts such a part into another deck, without its source.

## Writing scenes

Scenes are ordinary Manim Community scenes with the Cairo renderer.

- **`self.next_section("name")` starts a click.** A section without `self.play()` or `self.wait()` is ignored.
- **Nothing is visible before the first click.** What should be there from the start belongs on the slide.
- **The last state is what PDFs, print and the editor show.** End with a picture that makes sense on its own.
- **Colours:** Manim draws white lines by default. On a white slide, set colours for lines and text, including the
  numbers of axes. If you keep your own colours in a module, write `look.BLUE`, not `from look import BLUE`: a
  `from manim import *` after it brings back Manim's `BLUE`.
- **Size:** a scene is always 8 units high, and its width follows from `size`. Use `self.camera.frame_width` instead of
  fixed numbers for the edges.
- **Data:** read it from files. Numbers that are typed into the code do not change when the results change.
- **The first 0.2 seconds** of a click show a still picture. Do not start a section with a very short movement.

## Working on the deck

A part is a PowerPoint group. Move, scale, rotate, copy, and restack it freely; duplicate its slide; use the same part
on several slides. `sync` finds every copy by the id that is stored in it.

You can add PowerPoint effects of your own: text that appears between two clicks of a part, a delay, or a button that
starts a step. `sync` keeps the kind, order, delay and trigger of every effect.

If the **number of clicks** of a scene changes, text that you placed between its clicks may end up in another place in
the order. `sync` prints a warning with the names of these objects.

To remove a part, delete it from the slide, and its entry from `manim-studio.toml`. Do not ungroup it if you still want
to update it.

Other programs may edit the text of the deck, for example python-pptx. The animations survive this.

## What is rendered again, and when

A scene is rendered again if one of these has changed: its code; the functions, classes and modules that it uses; data
files that it reads in Python; `manim.cfg`; its settings; the version of Manim. Changes in comments, or in another scene
in the same file, do not count.

Files that are read outside Python are not noticed, for example `\input` in LaTeX and HDF5 files. After such a change,
use `sync --force PART`. When in doubt, the tool renders.

The same input gives the same picture: the random seeds are fixed. A part whose pixels have not changed is not replaced
in the deck.

## How your deck is protected

- **Closed file:** a copy is edited, saved and checked, and then takes the place of the original in one step. If
  something fails on the way, or PowerPoint crashes, the original has not changed. If somebody else changes the file in
  the meantime, their version stays and the update stops.
- **Open presentation:** it is changed in place and **not saved**. One Ctrl+Z takes back the whole `sync`.
- **Failed scene:** if one scene fails, the deck is not touched at all.

## Many animations in one deck

One click of a part is one video. With PowerPoint's default settings, new videos stop playing after about 31 in one
slide show, and their first frame stays on the screen. `insert` and `sync` warn when a deck has more than 30.

The remedy, **on every computer that presents the deck**: File > Options > Advanced > Display > *Disable Slide Show
hardware graphics acceleration*. With this setting, 60 different videos played in one show, without dropped frames on a
fast computer. The setting is not stored in the deck. With 30 videos or fewer, leave it as it is.

## Before the talk

1. Play the whole deck once on the computer and the screen that you will use.
2. PowerPoint writes your account name, often an e-mail address, into every file that it saves. If you share the deck,
   remove it with File > Info > Check for Issues > Inspect Document. The parts themselves contain the id, the names of
   the scene and its sections, and no code or paths.

## Buttons in PowerPoint

```bash
manim-studio addin install   # from the next start of PowerPoint; addin remove takes it away
```

The ribbon gets a **Manim Studio** tab:

- **Update** does what `sync` does, for the presentation in front.
- **Parts** opens a window that lists the parts, their state and their slides. From there you can insert a part on the
  current slide, render it again, or stop a rendering.

The add-in finds the project if `manim-studio.toml` lies next to the presentation or above it. Otherwise, choose the
project in the window. For every new project it asks once whether its Python code may run.

It is for the person who makes the animations. A computer that only plays the deck does not need it. The installation
is for the current Windows user and needs no administrator rights. The labels are English, or Japanese on a Japanese
Windows. It has not been tested with 32-bit Office or with presentations that are open from OneDrive.

## Messages

| Message | What to do |
|---|---|
| `open somewhere else`, `in use`, `write-protected` | Another program or computer uses the file. Close it there |
| `a slide show is running` | End the slide show first |
| `PowerPoint is busy` | A dialog is open in PowerPoint. Close it |
| `plays no animation` | The scene has no `self.play()`. Put a picture on the slide instead |
| `is a Manim Slides scene` | Use `Scene` as the base class, and `next_section()` instead of `next_slide()` |
| `no need to render`, although you changed something | The change is in a file that is not read in Python. Use `--force` |
| After going back, the old last picture flashes when a step is played again | The part was inserted with an early version. Run `sync --force` |
