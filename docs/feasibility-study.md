# Feasibility study and measurements

What PowerPoint really does, measured rather than assumed. Comments in the code refer to the numbers E1 to E19.

Unless noted otherwise: December 2026, PowerPoint 16.0.20625 (Microsoft 365, x64), Windows 11 Pro, a 1920x1200
screen, Manim CE 0.22.1 in WSL 2 with Python 3.12.

## Result

**It works,** with standard features of PowerPoint only: embedded videos, playback by click, replacement, and PDF export.
With the default settings, about 30 videos can play in one slide show. With hardware acceleration for the slide show
turned off on the presenting computer, 60 played (E8).

## 1. Existing projects

Looked up in December 2026.

| Project | Approach | What it means here |
|---|---|---|
| [Manim Slides](https://github.com/jeertmans/manim-slides) 5.7.1 (MIT), code read at commit `c887676` | A presentation in Python. The PowerPoint export (`convert.py`) makes one slide per step, with a full-screen video that starts by itself | A PDF gets one page per step, and text would have to be edited on every slide. The idea of using the first frame as the poster picture came from here; no code was copied |
| [manim2pptx](https://github.com/DeLnlyMthrLvr/manim2pptx) (GPL-3) | An add-in that turns frames into native shapes, moved by Morph and timed effects. Keeps settings and code in the deck, and can rebuild the slides of an animation in place | The closest project (judged from its README). Its shapes are editable, and an animation is a set of slides. This tool plays Manim's own frames within one slide, and keeps the code out of the deck |
| [manim-ppt](https://github.com/udiram/manim-ppt) (MIT) | Native shapes and Morph, written to a new deck. Calls itself an approximation, with more slides than clicks | No way to update an existing deck is described |
| [Manimble](https://github.com/pachterlab/Manimble) (BSD-2) | Its own slide editor, with import and export of PowerPoint files | Does not work inside PowerPoint |
| [manim-pptx](https://github.com/RythenGlyth/manim-pptx) (MIT) | One slide per step | Archived in 2024 |

[Issue 392 of Manim Slides](https://github.com/jeertmans/manim-slides/issues/392) (open) describes that media stop
playing in decks with many videos; see E8.

## 2. Interfaces of PowerPoint

| Interface | Video | Animations | Source |
|---|---|---|---|
| COM | `Shapes.AddMediaObject2` | `Sequence.AddEffect` | [AddMediaObject2](https://learn.microsoft.com/en-us/office/vba/api/powerpoint.shapes.addmediaobject2), [AddEffect](https://learn.microsoft.com/en-us/office/vba/api/powerpoint.sequence.addeffect) |
| Office.js | none | none | In neither the [released requirement sets (up to 1.10)](https://learn.microsoft.com/en-us/javascript/api/requirement-sets/powerpoint/powerpoint-api-requirement-sets) nor the [preview](https://learn.microsoft.com/en-us/javascript/api/requirement-sets/powerpoint/powerpoint-preview-apis) |
| VSTO | as COM | as COM | [.NET Framework 4.8 is the last supported version](https://learn.microsoft.com/en-us/visualstudio/vsto/visual-studio-tools-for-office-runtime) |

The clips are [H.264 in MP4](https://support.microsoft.com/en-us/office/video-and-audio-file-formats-supported-in-powerpoint-d8b12450-26db-4c7b-a5c1-593d3418fb59),
which Microsoft recommends for all platforms.

## 3. Experiments

Test clips carried the number of each frame as a bar code. They were played in PowerPoint, and the numbers were read
back from the picture. **Screen** means a capture of the slide show; **export** means PowerPoint's own video export
(`CreateVideo`). The export uses another drawing path than the slide show, so it counts as supporting evidence only.

### E1. How to play on click (screen, every 31 ms)

| | Stacked videos | One video with bookmarks |
|---|---|---|
| From the click to the next step | within the sampling interval | 492 ms, 495 ms |
| Blank frames between steps | none found | none found |
| Flash of the poster picture | none found | none found |

Stacked videos were chosen. The finished product was measured in E7. Bookmarks were tried again after E8, to save
videos: 13 of 36 steps did not play, although each click came after the end of the step before.

### E2. The last frame

- **PowerPoint (screen):** a video with frames 0 to 29 stops at 27, not at 29.
- **Manim:** the last frame of a section is one frame short of the finished state, and does not match the first frame
  of the next section.

So 0.25 seconds of the true final state are added to each clip. Pixels that differ by more than 48 at the two joints of
a scene with three steps (720p):

| | Joint 1 | Joint 2 |
|---|---|---|
| Before | 9 | 960 |
| After | 0 | 0 |

With a threshold of 16, 824 and 1,454 pixels remain. The same picture as a still and as a video differs in 849 pixels, so
most of this is colour bleeding from the compression.

### E3. Colour (export)

Manim converts with BT.601 and does not tag the video. The same red appeared as (241, 96, 82) in the video and as
(237, 81, 86) in the still, so the colour jumped at the end. After conversion to BT.709 with tags, both showed the same
value (134, 204, 106) in a green step.

### E4. PDF

- The topmost object is printed, even if an animation hides it. One slide is one page.
- With a still of the final state on top, the PDF shows what was wanted.

### E5. Groups

| Action | Effects |
|---|---|
| Group shapes that have effects | All 7 are lost |
| Group first, then give the children effects | All 7 are there, and play correctly in the export |
| Then move, scale, save and reopen, or duplicate the slide | Kept |
| Paste on the same slide | The copy has effects and tags of its own |
| Ungroup | Kept |

### E6. The whole product (export)

An inserted part with three steps showed all 90 frames once and in order (the first frame of each step stays for four
frames). No blank frames; every step stops at its final state; no change of colour when the still takes over.

### E7. The finished product on the screen (every screen refresh)

| Action | Result |
|---|---|
| Three clicks | Passed. No blank, backward or flashing frames. Starts within 21 to 51 ms. Colour differs by 1/255 when the still takes over |
| Clicking on while a step plays | Passed. The next step starts at once; the last one stops at the final state |
| Going back | Shows the final state of the step before |
| Mouse click on the video | **Failed, then fixed.** The same video played again instead of the next step |
| Coming back from the next slide | Passed. Shows the final state |

- `AddMediaObject2` adds two behaviours by itself: an interactive sequence "pause on click", and the click action "play"
  of the shape. Both must be removed.
- After the fix, everything passed on the screen, with clicks of a real mouse.
- If you go on during the last step, its final state is shown first. One more click leaves the slide.

### E8. How many videos play in one slide show

All videos were different; three per slide, played in one go.

| Condition | First video that did not play |
|---|---|
| 1080p, 60 videos (screen) | No. 32. Almost all later ones stayed at their first frame |
| 1080p (asked through COM) | No. 31, three times out of three |
| 360p | No. 33 |
| 1080p, hiding or stopping each video when the next one starts | No. 31 in both cases |

- The **number** matters, not the resolution or the memory. Moving to another slide, hiding and stopping do not help.
- Ending the slide show seems to release the videos: ten or more played just before did not lower the limit.
- These runs were probably made over Remote Desktop, on a computer with AMD Radeon Graphics and an NVIDIA GeForce RTX
  5090. Whether the limit is the same elsewhere is not known. `experiments/measure_video_limit.py` measures it without
  using the screen or the mouse.

**Remedy: turn off hardware acceleration for the slide show** (`DisableHardwareAcceleration` under
`PowerPoint\SlideShow` in the registry; in the options, see the [User Guide](user-guide.md#many-animations-in-one-deck)).

| | Before | After |
|---|---|---|
| 60 different 1080p videos in one show | fails from no. 31 or 32 | **all 60 play** |
| Picture of 39 videos (screen: final state, blanks, order, dropped frames) | fails from no. 32 | all correct |
| Load, videos 1 to 12 against 49 to 60 | not measured | response constant at about 83 ms, no growth in CPU use |

- The setting belongs to the computer, not to the deck.
- Playback stayed smooth: all 30 frames of all 39 videos appeared, and the next step was visible at most 89 ms after
  the click. This was a fast computer; rehearse on a slow one.
- Microsoft [recommends acceleration](https://support.microsoft.com/en-us/office/tips-for-improving-audio-and-video-playback-and-compatibility-in-powerpoint-a3458b91-684a-4104-9a3f-697967a34755)
  for video playback. Leave it on for decks with 30 videos or fewer.

`insert` and `sync` point to this setting when a deck has more than 30 videos.

### E9. Other findings

- `AddPicture` accepts a damaged PNG without an error. Files are checked before they are inserted.
- Editing and PDF export work without a window.
- One "undo" takes back a whole insertion or replacement in an open presentation.
- `SaveCopyAs` cannot overwrite an existing file in a WSL folder (`\\wsl.localhost`). `Save` can.
- While the screen is locked, a full-screen slide show cannot start. In a window it can, and 36 videos played.

### E10. Replacing a part and keeping its effects

| Method | Result |
|---|---|
| Make the same effects again with `AddEffect`, and copy their settings | For effects that a button starts, COM always reports 4 as the way of starting. "With" and "after previous" cannot be told apart |
| **Give `Effect.Shape` the new shape** | Kind, direction, duration, delay, repetition and way of starting stay. Chosen |

What had to be handled:

| What happens | What the tool does |
|---|---|
| The play effect remembers the length of the old video. A video of 1.77 s was replaced by the final still after 0.45 s (twice out of twice) | Sets `Timing.Duration`. Then it played to the end, like a new part |
| The same mistake does not show in PowerPoint's video export | Does not rely on the export alone |
| Changing `TriggerShape` moves the effect into another sequence and renumbers the rest | Collects all effects first |
| Deleting a button turns the effects that it triggered into click effects | Moves them to the new shape first |
| Effects that vanish together with a shape do not come back with "undo" | Deletes the effects explicitly first |

A deck with replaced parts and a deck with newly inserted parts gave exports that were equal in all 124 frames.

### E11. Failures and the deck

| What was done | The original file |
|---|---|
| Exception while editing, missing part file, damaged result | Unchanged |
| PowerPoint killed while editing | Unchanged; the next `sync` worked |
| File in use, read-only, or open elsewhere | Unchanged, with the reason |
| Somebody else changes the file in the meantime | Their version stays, and the update stops |

### E12. Times (this computer, two scenes in three places)

| Action | Time |
|---|---|
| `sync` without changes | about 4 s, nearly all of it for starting PowerPoint; 1 s if it is running |
| `sync` after changing a short scene of 640x360 | about 6 s |
| `sync` after changing `Derivative` (1080p, three steps) | about 13 s, of which 9 s are rendering |

### E13. Reproducibility and speed of encoding

A part was rendered five times. The pixels were always the same, but one file differed in its bytes. Encoding alone,
repeated 40 times, gave two or three different files, whatever the number of threads. The hash of a part is therefore
taken from the decoded pixels. Four threads encode faster than the automatic choice on this computer with 32 cores
(68 frames of 1080p: 0.39 s against 1.49 s).

### E14. Editing by other programs

After python-pptx had changed text and moved and scaled a part, the animations were still there, and `sync` worked and
kept the new place. Deleting and duplicating parts this way was not tried.

### E15. Skill for Claude Code

The same request went to separate sessions of Claude, with and without the Skill, once each. The requests and the
criteria are in `skills/manim-studio/evals/`.

| Request | With the Skill | Without |
|---|---|---|
| A new deck from a CSV file with results | 408 s, 97.6k tokens | 763 s, 121.8k tokens |
| Bring new data into a deck | 84 s, 49.0k tokens | 82 s, 47.0k tokens |
| Add a click to a part of an open deck | 87 s, 58.5k tokens | 105 s, 57.1k tokens |

- All six runs met all criteria. The Skill saves trial and error with new decks; for updates, the command line is enough.
- One run each, with waiting for PowerPoint included: the differences are only a hint.
- In eight other requests, the Skill was chosen in the four cases where it should be, and in none of the others (a
  static plot, slides with text only, a translation, a Matplotlib video).

The Skill was Japanese at that time. After it had been rewritten in English for the release, two requests were repeated
in new sessions, once each. Both runs met all criteria: a new deck, asked for in English (348 s, 106k tokens), and new
data, asked for in Japanese (78 s, 65k tokens). The results were checked in the files, not only in the replies.

### E16. Translucent shapes became darker in the last frame (fixed)

If a section ended with `self.wait()`, Manim kept a finished background with the shapes that do not move. The final
state was drawn on top of it, so translucent shapes were drawn twice. The background is now removed first. The final
state equals Manim's own last frame in every pixel (before: about 11,700 different pixels at 640x360).

### E17. The add-in

| Checked | Result |
|---|---|
| An unsigned `.exe` of our own | Blocked by Smart App Control on this computer |
| Python in a separate process, registered as an add-in | Office connects to it, and the ribbon works (PowerPoint, Excel) |
| Update from the ribbon, then one Ctrl+Z | Both places replaced, and both back |
| Stopping a rendering; an error in a scene | Presentation unchanged, no process left |
| A presentation that was never saved | Works after choosing the project |
| Closing PowerPoint | The add-in ends within 3 s, and does not hold PowerPoint back |
| Killing PowerPoint | The add-in ended after 28 s |
| Start of PowerPoint (median of 5) | 0.78 s with the add-in, 0.66 s without |
| A file in Protected View while the tool finishes | Stays open (an earlier version could have closed it) |

- If tkinter's thread received the calls from PowerPoint, the process crashed. They now arrive in a thread of their own.
- When another process photographs the window (`PrintWindow`), tkinter's timer can stop until the next message. An empty
  message every 0.2 s prevents it.

Which window is on top was checked with a stand-in for the slide show, not with a real full-screen show.

### E18. The old last frame flashed after going back (fixed)

Each of three steps was played, taken back, and played again, on the screen, sampled every 31 ms.

| Method | Old last frame visible in the second run | Side effect |
|---|---|---|
| None | about 60 ms, all three steps | none |
| Delay "appear" by 0.15 s | about 30 ms, all three steps | starts 0.2 s later |
| **A still of the first frame on top for 0.15 s** | **not found, all three steps** | no movement for 0.2 s; 4 to 5 frames are hidden |
| The same for 0.25 s | not found, all three steps | no movement for 0.3 s; 7 to 8 frames are hidden |

PowerPoint shows the video first and rewinds it afterwards. Flashes shorter than the sampling interval could have been
missed. The measurement was made with stills added by hand. The product uses the same effects, and their order is
tested, but it was not measured on the screen again.

### E19. Windows without WSL

Windows 11 with Smart App Control on, Python 3.13 from python.org, `pip install` into a new environment (26 s), no
compiler, no LaTeX.

| Checked | Result |
|---|---|
| Manim installs and renders | Yes |
| Automated tests without PowerPoint | Passed; tests that need LaTeX are skipped |
| Automated tests with PowerPoint | Passed; one is skipped for lack of Poppler |
| The Quick Start, command by command, with a closed deck | Works as written |
| Installing the add-in from Windows, and using it in PowerPoint | Works |

Not checked there: formulas (LaTeX).

### E20. Before the first release

| Checked | Result |
|---|---|
| Ubuntu 24.04 container with only the packages of the installation guide | All tests without PowerPoint pass. This found a missing LaTeX package in the guide, and a check that took halos around text for hidden text with some fonts; both are fixed |
| The lowest versions in `pyproject.toml` (Manim 0.22.1, Matplotlib 3.10.0, pypdf 4.3.0) | The tests of the figures pass |
| 36 videos in one show, with the stills of E18, hardware acceleration as set in E8 | All play |
| `examples/demo/demo.pptx` in a real show, 13 clicks, 3.2 s and 0.6 s apart | Every click plays its clip |

The last two asked PowerPoint for the position of each clip. Nobody looked at the screen, so they say nothing about how
smooth it was.

## 4. Open risks

| Item | State | Weight |
|---|---|---|
| More than 30 videos (E8) | Solved by a setting on the presenting computer, which can be forgotten. The tool warns | medium |
| Smooth playback on a slow computer without acceleration | Not measured | medium |
| Playback on other computers | One other Windows computer worked. Mac, web and LibreOffice: not checked | medium |
| The limit of videos without Remote Desktop, and on other computers | Not measured | medium |
| Playing again after going back (E18) | Method measured, final product not | low |
| `sync` with very large decks | Not measured. A closed file is copied every time | low |
| Presentations open from OneDrive | Not checked. The command line stops if it cannot be sure which file is meant | low |
| The add-in with 32-bit Office, or screens with different scaling | Not checked | low |
| Edges of thin coloured lines when the still takes over | Slight change, because video has a lower resolution for colour (1,646 pixels at 1080p in one scene) | low |

## 5. Repeating the measurements

The Windows Python needs `pip install pywin32 numpy pillow mss dxcam`. Close PowerPoint first.

```bash
python experiments/make_probe_part.py parts/playback-probe
WIN="$MANIM_STUDIO_WINDOWS_PYTHON -X utf8"

# Playback: about 40 s. Takes over the screen and the mouse; may ask you to bring the show to the front.
$WIN "$(wslpath -w experiments/measure_playback.py)" "$(wslpath -w parts/playback-probe)"

# Number of videos: about 30 s, does not use the screen
for i in $(seq 1 12); do python experiments/make_probe_part.py parts/stress-$i $i; done
$WIN "$(wslpath -w experiments/measure_video_limit.py)" $(for i in $(seq 1 12); do wslpath -w parts/stress-$i; done)
```
