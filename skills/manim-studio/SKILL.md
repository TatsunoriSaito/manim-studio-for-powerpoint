---
name: manim-studio
description: Make and update PowerPoint decks (PPTX) with Manim animations that advance click by click, from the contents of a repository (paper, equations, results, code), with the manim-studio CLI. Use this when slides for a talk, seminar or lecture need a moving figure, a derivation, or the steps of an algorithm; when a Manim figure is added to or replaced in an existing PPTX; when changed code or data must reach the slides; and whenever the folder has a manim-studio.toml, even if the user does not name the tool. ゼミ・学会・講義のスライドやパワポに、クリックで段階的に進むアニメーションや動く図を入れる・直す・データの変更を反映するときに使う。 Not for slides that need no motion, nor for a video file alone. Figures for a paper belong to paper-figures.
---

# manim-studio

Only the moving figures are made with Manim. They are placed in PowerPoint as "parts"; text and layout stay in
PowerPoint, so that the user can edit them later. Each `self.next_section()` in the scene is one click in the talk.

Answer the user, and write the slides, in the language that the user works in.

## First, look at the state

```bash
manim-studio status --json    # changes nothing and runs no scene
```

- **No such command:** do not install it on your own. Point to
  https://github.com/TatsunoriSaito/manim-studio-for-powerpoint/blob/main/docs/installation.md and ask whether to go
  ahead. `manim-studio doctor` shows what an incomplete installation lacks. (`pip install manim-studio` is another
  project.)
- **No `manim-studio.toml`:** make one; see "A new animation".
- **Parts are listed:** to update an existing deck, go to "Change and update". If `open` is `true`, the deck is open in
  PowerPoint right now: read "Handling the PPTX" first.

`sync`, `render` and `insert` run the Python code of the scenes. If the repository is not the user's own, read the code
first, and if something looks suspicious, tell the user instead of running it.

## A new animation

1. **Choose what should move.** Read the paper, results and code. Make a part only of what needs motion to be
   understood: a process, a change, a correspondence. One point per click, and two to five clicks per part. Lists of
   results and conclusions are ordinary text and pictures. Take every number from the repository's results. If a drawing
   is only schematic, say so on the slide.
2. **Prepare the deck.** Use the user's PPTX or template if there is one; otherwise make one with python-pptx. Titles and
   text are editable text (placeholders of the layout). Leave room for the part. python-pptx is installed
   together with the tool: `"$(dirname "$(readlink -f "$(command -v manim-studio)")")/python"`.
   - The default template of python-pptx is 4:3. Set `slide_width` and `slide_height` to 16:9, and the place and size of
     the placeholders. For Japanese and similar text, set a font for it, too (such as `Meiryo`).
   - For plots that do not move, native PowerPoint charts are handy, because the user can edit them. `sync` does not
     update them: say so.
   - A deck that the user has not touched yet can be made again from scratch, including `insert`. After you have handed it
     over, never do that. A script that writes the deck would wipe out the user's edits when it runs again, so delete it
     or say so clearly.
3. **Write the scene and the settings** (next section).
4. **`manim-studio render`, then look at the pictures.** In `.manim-studio/parts/<id>/`, `step_00.png`, `step_01.png`, …
   show the start of each click, and `final.png` the last state. Overlaps, clipped text, and colours that vanish in the
   background are found here.
5. **Insert.** The origin is the top left corner, in points (16:9 has 960x540; the default of python-pptx is 720x540).
   `manim-studio insert <id> --slide 3 --left 480 --top 130 --width 440`
6. **`manim-studio preview`, then look at the slides.** Correct overlaps between parts and text, and the margins.
7. **Tell the user** which click does what on which slide, where the numbers come from, and what was not checked. Pictures
   do not show the playback, so recommend playing the slide show once.

## Scene and settings

```toml
# manim-studio.toml, in the root of the repository or the folder of the talk
deck = "talk.pptx"

[defaults]
background = "#FFFFFF"      # the colour of the slide; MP4 cannot be transparent

[parts.convergence]         # the id of the part. The deck stores it: do not change it after inserting
source = "scenes/convergence.py"
scene = "Convergence"
size = "1320x1080"          # the shape of its place on the slide; even numbers
```

```python
from pathlib import Path

import numpy as np
from manim import *

for kind in (Text, Tex, MathTex, DecimalNumber, Integer, Axes, NumberLine):
    kind.set_default(color=BLACK)  # white by default. With Axes alone, lines and numbers would stay white

DATA = Path(__file__).parent.parent / "results" / "loss.csv"


class Convergence(Scene):
    def construct(self):
        steps, loss = np.loadtxt(DATA, delimiter=",", skiprows=1, unpack=True)
        self.next_section("axes")  # click 1
        ...
        self.next_section("curve")  # click 2
        ...
```

- The picture is always 8 units high and `8 * width / height` wide; `size` changes only the width. Use
  `self.camera.frame_width` instead of fixed numbers near the edges.
- For about 0.2 s after a click, a still of the first frame covers the movement. Do not start a section with a very short
  one.
- Nothing of a part is visible before its first click. What should be there from the start belongs on the slide.
- A section without `self.play(...)` or `self.wait(...)` is not a click and is ignored.
- PDFs and handouts show the last state. End with a picture that makes sense on its own.
- Read data from files. If you copy values into the code, `sync` cannot notice that the results have changed.
- Colours in a module of your own: write `look.BLUE`, not `from look import BLUE`. A later `from manim import *` would
  bring back Manim's colours of the same names.
- Research packages are usually missing in the environment of Manim. Do not import them in a scene: write the results to
  CSV or npy in the user's own environment, and read that. Changes in HDF5 and other formats that are read outside Python
  are not noticed.
- Without LaTeX, `Tex` and `MathTex` fail; `Text` works.
- If the same `manim-studio.toml` has the figure for the paper as `[figures.<id>]`, writing `figure = "<id>"` under
  `[parts.<id>]` is enough to make it a part. Its rules differ (one unit is one inch, text in points, white background):
  follow the Skill paper-figures.
- Keep sentences on the slide, not in Manim. Inside the figure, use short labels and formulas only.

## Change and update

Whether you change a scene, a module that it uses, data, or settings, this is enough. It renders only what has changed and
replaces it on every slide. Place, size, click order, and effects that the user added stay.

```bash
manim-studio sync --json
```

- `updated` lists what was replaced, and `warnings` what the user should know. If the look has changed, check it with
  `preview`.
- After a change of data, compare the numbers in the text of the slides with the new values (python-pptx can read the
  text). `sync` does not change text. Correct what no longer fits, or tell the user with a proposal; and say so if the
  conclusion changes.
- If rendering fails, the deck has not changed. Read `error`, correct the scene, and run it again.
- If the number of clicks changes, text effects between the clicks can shift. The warning names the objects: pass this
  on, with the slide.
- Do not use `insert` to update. Every run adds another copy.

## Handling the PPTX

- **Open in PowerPoint** (`open` is `true` in `status`): `sync` and `insert` change the presentation on the screen and do
  not save it. Tell the user to look at it and save; one Ctrl+Z takes it back. Do not write to the file with python-pptx
  now: it would clash with unsaved edits, and one of the two would be lost. If text has to change, ask the user to close
  the file, or propose the new text.
- **Closed:** python-pptx can add text, and move and scale parts (groups named `<id>`). It must not delete, copy or
  ungroup parts, because that breaks the animation data. Ask the user to do this in PowerPoint.
- Never quit PowerPoint, and do not write scripts of your own that control it. They could take the user's open work with
  them.
- Run one `manim-studio` command at a time.
- With more than 30 clicks in total, PowerPoint's default settings stop playing the later ones. If this warning appears,
  tell the user which setting the presenting computer needs.

## When something goes wrong

| Message | What to do |
|---|---|
| `open somewhere else`, `in use`, `write-protected` | Another computer or program uses it. Do not force it; ask the user to close it |
| `a slide show is running` | They may be presenting. Wait until it has ended |
| `PowerPoint is busy` | A dialog is open. Ask the user to close it |
| `no Windows Python` | The Windows side is not set up. Point to the installation guide |
| `Tex and MathTex need LaTeX` | Use `Text`, or ask the user whether to install LaTeX |
| `plays no animation` | There is no `self.play` in the scene. If a still is enough, put an ordinary picture on the slide |
| `is a Manim Slides scene` | Make a copy with `Scene` as the base class, and `next_section()` instead of `next_slide()` |
| After going back, the old last picture flashes | The part was inserted with an old version. `sync --force` replaces it |
| `no need to render`, although something has changed | A file that is read outside Python. `sync --force <id>` |
