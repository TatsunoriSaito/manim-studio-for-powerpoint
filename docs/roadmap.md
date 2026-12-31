# Roadmap

What exists is described in the [README](../README.md) and the [User Guide](user-guide.md). This page lists what does
not exist yet, and how releases are made.

## Next

In this order, unless reports from users say otherwise:

1. **Other computers.** Playback and the limit of videos on more machines, other versions of Office, 32-bit Office, and
   presentations on OneDrive. Most of this needs reports from users.
2. **Formulas on Windows without WSL:** test with MiKTeX and TeX Live.
3. **Background colour** taken from the slide instead of from `manim-studio.toml`.
4. **Pictures of the parts** in the list of the add-in.
5. **PyPI.** Needs a decision about the name of the command, which an unrelated package already uses there.

## Ideas

Not planned in detail, and possibly never done:

- Steps that loop until the next click
- Templates for common figures, and a searchable library of parts
- A task pane inside PowerPoint. It would need a signed program, or video and animation support in Office.js
- Editing decks on a Mac, where COM does not exist
- A check that figures are not scaled in the finished paper

## Not planned

- Slides that consist of text only: PowerPoint and existing libraries do this well
- A cloud service, or any feature that sends slides or code elsewhere

## Versions

The project follows [Semantic Versioning](https://semver.org). The following is the interface that version numbers refer
to: the commands, their options, exit codes and JSON fields; the keys of `manim-studio.toml`; the module
`manim_studio.figure`; and decks and records written by earlier versions.

- **0.x:** the interface can change in a minor version (0.1 to 0.2). The [changelog](../CHANGELOG.md) says what to do. Decks
  that contain parts will stay updatable.
- **1.0** will come when the tool has proved itself on computers other than the author's, and the interface has not
  changed for some time.
- A release that makes `sync` render everything again once says so in the changelog.

## Acceptance tests

Before every release. "Auto" is checked by the test suite; the others by the scripts in `experiments/` or by hand.

| # | Action | Passes if | |
|---|---|---|---|
| A1 | Present a part with three steps | Three clicks play it in order, without blank or backward frames | `measure_playback.py` |
| A2 | Go on while a step plays | The next step starts at once, and the last one stops at the final state | `measure_playback.py` |
| A3 | Click on the video with the mouse | The next step starts | `measure_playback.py` |
| A4 | Come back from the next slide | The final state is shown | `measure_playback.py` |
| A5 | Put a text effect between two steps, move the part, and replace it | Place, order, triggers and stacking stay | auto |
| A6 | Export to PDF | One page per slide, with the final state | auto |
| A7 | Play the file on a computer without the tool | As A1 to A4 | by hand |
| A8 | Play a deck with many videos | All steps play, above 30 with the setting from the User Guide | `measure_video_limit.py` |
| A9 | Let a replacement fail | The slide and the old part have not changed | auto |
| A10 | Change one of two scenes and run `sync` | Only this scene is rendered, and it is replaced on all slides | auto |
| A11 | Kill PowerPoint while it saves | The original opens, and the next `sync` works | by hand |
| A12 | Run `sync` on an open presentation, then Ctrl+Z | Everything is back | auto |
| A13 | Follow the Quick Start in a new environment | It works as written | by hand |

A1 to A4 were last measured before the stills of E18 were added. A8 was measured again with them. See the
[feasibility study](feasibility-study.md).
