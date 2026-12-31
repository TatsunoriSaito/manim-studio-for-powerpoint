# Manim Studio for PowerPoint: notes for contributors and coding agents

A tool that puts Manim animations on PowerPoint slides as parts, and replaces them when the code changes. The same
definitions also give figures for papers. Users read [README.md](README.md); this file is for changing the code.

## What is where

- `cli.py` the command line, thin; no logic
- `engine.py` everything the commands do (render / sync / insert / status / preview / figure / latex / doctor). User
  interfaces call this or the command line
- `project.py` reads `manim-studio.toml`, the only place that connects scenes and part ids
- `freshness.py` decides what has to be rendered again
- `render.py` starts the worker, and replaces a part folder only when the new one is complete
- `worker.py` child process: runs the user's scene and writes the part folder
- `bundle.py` the part folder (`manifest.json`), the only contact between rendering and PowerPoint
- `bridge.py` one JSON request from WSL to a Python in Windows
- `powerpoint.py` everything with COM. Windows only; `pywin32` is imported inside functions
- `addin.py` registers the add-in and answers PowerPoint; runs in a process of its own. `addin_texts.py` its texts in
  English and Japanese. `panel.py` its window (tkinter): decides nothing, runs the command line with `--json`

Figures for papers ([guide](docs/figures.md), decisions D11 to D15):

- `style.py` widths, fonts and sizes of the venues; no other dependencies
- `figures.py` parent process: what is out of date, replacing the output, the record (`manim-studio.json`), LaTeX code
- `figure_worker.py` child process: runs the code of the figure, writes and checks it
- `figure.py` what the code of a figure imports (`style`, `step`, `tint`, `center_in`). A public promise: keep the names
- `manim_figure.py` draws the last state of a scene as vectors, and adapts Manim's defaults to paper
- `plot_figure.py` runs a Matplotlib function, and makes the clips for the talk
- `drawing.py` what the two have in common for the checks. `quality.py` the checks, `color.py` colour calculations

Only `worker.py` and `figure_worker.py` (and the `*_figure.py` that they call) may run the user's code, or import Manim
and Matplotlib.

`powerpoint.py`, `bundle.py` and `bridge.py` also run in a Python in Windows that has neither Manim nor this package. Do
not import `engine.py` or `worker.py` there. `addin.py`, `addin_texts.py` and `panel.py` are copied to
`%LOCALAPPDATA%\manim-studio-addin` and run there alone: they must not import other modules of the package. After
changing them, run `manim-studio addin install`.

`skills/` holds the Skills with which Claude Code uses this tool from other repositories. If a command, an option, an
output, an error message or the name of a check changes, change `SKILL.md`, too. `evals/` holds requests and criteria to
try them out.

Reasons for the design: [docs/architecture.md](docs/architecture.md). Measurements:
[docs/feasibility-study.md](docs/feasibility-study.md).

## Commands

```bash
pytest -m "not powerpoint"       # no PowerPoint needed
pytest -m powerpoint             # the real PowerPoint; in WSL needs MANIM_STUDIO_WINDOWS_PYTHON
ruff check . && ruff format .
```

## Rules

- Do not guess what PowerPoint does. Try it, and record it in `docs/feasibility-study.md`. Take constants from the type
  library: a value written from memory once turned out to be another effect.
- Do not claim anything unchecked, neither in the documentation nor in the interface.
- Never run code that comes from a PPTX or a part folder. Only scenes in `manim-studio.toml` may run.
- Never edit a closed PPTX directly. Go through `open_deck`, which edits a copy, checks it and replaces the original.
- When in doubt, render. Waiting is better than an old figure on a slide.
- Raise `freshness.REVISION` if the output of `worker.py` changes. All parts in all decks are then rendered again, so do
  not do it for a change that only concerns paper figures; those have `freshness.FIGURE_REVISION`.
- Values of venues come from the official format or are measured in the class. Write source and date into
  `docs/figures.md`.
- After changing a check, try it on both lists in `tests/test_figures.py`: figures that are wrong, and figures that look
  suspicious but are right.
- No source code and no local paths in a PPTX.
- There is only one PowerPoint process. Never close the user's presentations, not even through `Quit`, and never run two
  scripts at once that control PowerPoint.
- `experiments/measure_playback.py` takes over the screen and the mouse. Do not run it while somebody works.
- PowerPoint writes the account of the person who saves into every PPTX. Before a PPTX is added to the repository, take
  it out (`examples/demo/make_deck.py --clean`); `tests/test_repository.py` checks this.

## Traps

PowerPoint:

- Grouping removes effects. Group first, then give effects to the **children**.
- When replacing, do not make effects again: give `Effect.Shape` the new shape, and all settings stay. COM cannot tell
  "with previous" from "after previous" for effects that a button starts, so making them again would lose this.
- The play effect remembers the length of the old video. Without a new `Timing.Duration`, the show jumps to the final
  picture too early. **The video export does not show this**, so do not check with the export alone.
- Changing `TriggerShape` moves the effect into another sequence, and the numbers shift. Collect all effects first.
- Effects that vanish together with their shape do not come back with "undo". Call `Effect.Delete()` first.
- `SaveCopyAs` cannot overwrite an existing file in a WSL folder.
- No full-screen slide show can start while the screen is locked.
- `AddMediaObject2` adds a "pause on click" trigger and a "play on click" action on its own. Unless both are removed, a
  click on the video does not go on.
- By default, about 31 videos play in one show. Lower resolution or hiding earlier videos does not help; turning off
  hardware acceleration for the slide show does (a setting of the computer).
- PowerPoint stops a video about two frames before its end. Keep the still time at the end of the clips.
- After going back, a video still stands where it stopped. When it plays again, the old last frame shows for about 60 ms
  until it has been rewound. A still of the first frame covers it for 0.15 s. Delaying "appear" does not help.
- A damaged PNG is inserted without an error. `Bundle.load` checks for it.
- Late binding does not give `HWND`, neither for `SlideShowWindow` nor for `Application`. Look for the window class:
  `screenClass` for the show, `PPTFrameClass` for the editor.
- Files in Protected View are not in `Presentations`. Look at `ProtectedViewWindows.Count` before `Quit`.

Windows and tkinter:

- Smart App Control blocks unsigned programs, even those built on the same computer. Do not ship binaries.
- Do not receive COM calls in tkinter's thread: the process crashed. Receive them in another thread, and use a queue.
- `GetForegroundWindow` can return 0, and the window that it returns can close before the next call. Every call with its
  handle can fail.
- Messages from other processes can stop tkinter's timer. Keep `_keep_awake`.

Manim:

- The camera draws with red and blue swapped, to match the pixels of a video. Swap them back for vectors.
- `Text` and `Tex` have different sizes at the same `font_size` (4 to 3). Figures change `SCALE_FACTOR_PER_FONT_POINT`
  so that both are in points. One unit is one inch because then `font_size` of `Text` is in points.
- For videos, the camera changes `frame_height` to fit the shape of the pixels. The talk version of a figure is wider by
  its margin, so this is stopped, and the frame is only widened while drawing (`film_the_margin`). Otherwise lines at the
  edge are cut in half, or everything is squeezed.
- `Text` wraps at `pixel_width`. Use similar values for paper and talk, or the lines break differently.
- `self.wait()` leaves a finished background (`renderer.static_image`). Drawing on top of it makes translucent shapes
  darker.

Matplotlib and Python:

- The list of fonts is a cache and may miss fonts that were installed later. `pick_font` looks again.
- PostScript-flavoured OpenType fonts (`OTTO`) are embedded in the place for TrueType, against the standard. Draw them as
  outlines.
- Text with a path effect is drawn as outlines, a fraction of a pixel away from ordinary text. Compare like with like, or
  halos count as hidden.
- In Matplotlib 3.11, removing `text._bboxpatch` does not remove the box. Use `box.set_visible(False)`.
- `loc="best"` places a legend by the lines that are drawn. `_freeze_legends` fixes it first, so that it does not move
  between clicks.
- Audit hooks report the listing of a folder (`os.listdir`, `os.scandir`, `glob`) as an event of its own. The import
  system lists folders, too, so only calls from the user's code count.
