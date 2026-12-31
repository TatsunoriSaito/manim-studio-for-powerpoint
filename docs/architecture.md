# Architecture

```
            command line  <-  Skills for AI agents, PowerPoint add-in, scripts
                 |
             engine.py    render / sync / insert / status / preview / figure / latex / doctor
        ┌────────┴───────────────────────┐
     Rendering                        PowerPoint
 project.py    reads manim-studio.toml   bridge.py      from WSL, asks a Python in Windows (JSON)
 freshness.py  picks what is out of date powerpoint.py  ── COM ──>  PowerPoint
 render.py  ─> worker.py (child process)        ^
               Manim + PyAV                     | reads; never runs code from here
                   | writes                     |
                   v                            |
      .manim-studio/parts/<id>/  manifest.json / step_NN.mp4 / step_NN.png / final.png
```

The two halves meet only in the folder of a part. That is why Manim can run in WSL while PowerPoint runs in Windows, and
why a part can be reused by handing over its folder. The engine prints nothing: it returns dictionaries, and the command
line, the add-in and other programs show them.

Figures for papers are a second way out of the same project file. They never touch PowerPoint:

```
 engine.py ─> figures.py       what is out of date, replacing the output, records, LaTeX code
                  |
                  v
          figure_worker.py     (child process) runs the code of a figure once, with the
                  |            fonts, sizes and defaults of the venue from style.py
                  ├─ manim_figure.py   last state of a scene ─> Cairo ─> PDF / SVG / PNG
                  └─ plot_figure.py    Matplotlib function   ─> PDF / SVG / PNG
                  |
             quality.py        compares pictures with and without text, reads the PDF
                  v
          figures/  overview.pdf, .svg, .png …, and the record manim-studio.json
```

For a part with `figure = "…"`, `worker.py` runs the same code with the same settings and makes videos.

## Where things are recorded

| What | Where | Why |
|---|---|---|
| Part id -> source file and scene | `manim-studio.toml` | Can be kept in Git, and read by people and agents |
| Shape -> part id and hash of the content | tags in the PPTX | Follows copies and moves; says nothing about the repository |
| Position, size, effects, triggers | only in the PPTX | The user changes them in PowerPoint. Two copies would contradict each other |
| What a part was made from | `manifest.json` in the folder of the part | Can be deleted and made again |

## What `sync` does

1. Makes sure that the deck exists, and renders the parts that are out of date, at most four at a time.
2. If one fails, reports all errors and stops. The deck has not been touched. Finished parts are kept for next time.
3. Opens the deck once and replaces every part whose hash differs. If none does, nothing is written.

## A part on the slide

One group. From bottom to top, all in the same size:

| Element | Effects | Purpose |
|---|---|---|
| Video of step 1 | "Appear" on click, with "Play" | Its poster picture is its first frame |
| Videos of the other steps | the same | Each covers the one before; its first frame equals the last state before it |
| A still of the first frame of each video | appears with the video, disappears after 0.15 s | Lies right above its video, and hides the old last frame when a step is played again (E18) |
| A still of the final state | "Appear" after the last video | Hidden until the end of the show, but always visible in PDFs and in the editor |

The price of the stills is that nothing moves for about 0.2 s after a click. If the user plays a video in another way,
for example with a button, its still is hidden so that it does not cover the video.

Clips are changed when they are rendered: 0.25 s of the true final state are added at the end (E2), and colours are
converted from BT.601 to BT.709 and tagged (E3).

## Decisions

E-numbers refer to the [feasibility study](feasibility-study.md).

### D1. One video per step, stacked

| Option | From click to movement | Next click during a step | Videos | |
|---|---|---|---|---|
| **Stacked videos** | within the sampling interval (30 ms) | the next video covers the last one | one per step | chosen |
| One video with bookmarks | about 490 ms | stops at the start of the next step | 1 | 13 of 36 steps did not play |
| One slide per step, as in Manim Slides | not measured | not measured | one per slide | many pages in the PDF, text on every slide |

The price is the number of videos: by default, PowerPoint stops playing new ones after about 31 in one show (E8). The
tool warns, and names the setting that lifts the limit.

### D2. A part is a group

Loose videos fall apart when they are dragged. Grouping removes effects, but effects that are given to the children
**after** grouping survive saving, duplicating, pasting and ungrouping (E5).

### D3. PowerPoint is controlled from Python through COM

| Option | Video | Animations | |
|---|---|---|---|
| **Python and COM** | yes | yes | Chosen. Users of Manim can read it, and tests use the same language |
| C# / VSTO | yes | yes | Tied to .NET Framework 4.8 |
| Office.js | no | no | Microsoft's recommendation for add-ins, but without an interface for either |
| python-pptx and XML | partly | hand-written XML | Cannot edit an open presentation. To be looked at again if Mac is to be supported |

### D4. No server

The callers are programs on the same computer, so starting a process is enough. A local HTTP server that runs Python
code would also be open to other programs and to web pages.

### D5. Independent of Manim Slides

All that is needed is a way to divide a scene, and Manim has one: `next_section()`. Existing scenes work as they are.

### D6. No FFmpeg command

Manim depends on PyAV, so PyAV edits the clips, and there is one thing less to install.

### D7. "Out of date" means: the code of this scene, and the files that it really read

| Option | |
|---|---|
| Hash of the file | Changing one scene would render all scenes of the file |
| Manim's cache | Works per animation, and can miss changes in data files |
| **Hash of the definitions that the scene uses, from the syntax tree, and a record of the files that it read** | Chosen |

Only definitions that certainly do not matter are left out: undecorated functions and classes whose name appears
nowhere. With `eval`, `globals` and the like, the whole file counts. The hash of a part is taken from the decoded
pixels, because x264 sometimes writes the same pictures as different bytes (E13).

Not noticed: files that are read outside Python (`\input` in LaTeX, HDF5), and new versions of libraries other than
Manim.

### D8. A closed deck is edited as a copy

The copy lies in the same folder. It is edited, saved and checked, and then replaces the original in one step. If the
original has changed in the meantime, nothing is replaced. An open presentation is work in progress: it is edited in
place, and saving is left to the user.

### D9. Effects are moved to the new shape, not made again

`Effect.Shape` accepts a new shape, and every setting stays, including those that COM cannot read (E10). Steps are
matched by number. If the number changes, effects that the user placed between the steps may shift, and the tool warns.

### D10. The add-in is Python in a process of its own

| Option | |
|---|---|
| C# (VSTO or a COM DLL) | Written and dropped: Windows' Smart App Control blocked the unsigned program. The same would happen to users |
| Python inside PowerPoint | tkinter would take over PowerPoint's thread, and a crash would take the open decks with it |
| **Python in a separate process, registered as a COM server** | Chosen. The ribbon uses Office's regular interface; nothing to build; a crash does not hurt PowerPoint |

The price is a separate window instead of a task pane. The add-in only runs the command line with `--json` and shows the
result. It names the presentation by its `FullName` (`--open`), so switching to another one during a rendering does no
harm. Which project belongs to which presentation is stored on the computer, not in the deck.

### D11. Paper figures: Manim's own drawing, sent to a vector surface

Manim CE cannot write PDF or SVG figures (checked in the code of 0.22.1).

| Option | |
|---|---|
| A large PNG inside a PDF | Blurs when enlarged, and text is a picture |
| Building SVG from the coordinates of the objects | Line joins, gradients, stacking and 3D projection would have to be made again, and would drift from the video |
| **Drawing the outlines, colours and widths that Manim hands to Cairo on a `PDFSurface` or `SVGSurface`** | Chosen. The camera of Manim does the rest, so the figure equals the last frame of the video |

The scene runs to its end without drawing frames. Updaters run as often as in the video, so the last state is the same.

One unit is one inch, because then `font_size` of `Text` is exactly in points, and sizes are counted as in Matplotlib.

### D12. The code of a figure is plain Manim or Matplotlib

There is no library of shapes and no common language for the two: their own documentation applies. The tool sets size,
fonts and defaults, and then calls the code. For the talk, a Matplotlib function runs once, and what did not exist yet
at a `step()` is hidden afterwards; running it once per click would move axes and layout.

### D13. Checks compare what was drawn

Three pictures are compared: text only, everything but text, and everything. This does not report lines that a fill
hides, and works the same for Manim and Matplotlib. Sizes, boxes and overlapping text are calculated from coordinates.
Fonts, resolution and page size are read from the finished PDF.

A figure with errors is still written, because one has to see it to correct it. The exit code is 3, because `argparse`
uses 2.

### D14. One record next to the figures

`manim-studio.json` belongs in Git, so it contains no absolute paths and no dates. Output that differs from the record
is taken for edited by hand, and is not overwritten.

### D15. Paper figures do not change existing parts

Only parts that are made from a figure have additional fields in their record. Otherwise every existing deck would be
rendered and replaced once.

## Security

| Threat | What is done |
|---|---|
| A malicious scene | Cannot be prevented: scenes are programs. The documentation says so. They run in a child process with a time limit, and their processes end with it |
| Code in a deck or a part folder from somebody else | Never run. Neither contains code, and only scenes in `manim-studio.toml` are run |
| A repository from somebody else | `sync` runs its code. `status` does not, so one can look first |
| A deck with a project next to it, opened with the add-in | Asks once per project, shows its place, and the default answer is no |
| A crafted `manifest.json` that points outside its folder | Only plain file names are accepted, and formats are checked |
| Information in shared decks and figures | No source code, file names or paths. PowerPoint itself writes the name of the account that saves a file |

Report problems as described in [SECURITY.md](../SECURITY.md).

## Licences

The project is under the MIT licence. Manim CE (MIT), PyAV (BSD-3-Clause), Matplotlib (PSF-based), pypdf (BSD-3-Clause)
and pywin32 (PSF) are installed by the user and not distributed with it. The PyAV packages contain FFmpeg libraries; an
installer that bundles them would have to follow the LGPL or GPL.
