"""Run by Windows Python: performs one editing session in PowerPoint and prints facts as JSON.

usage: powerpoint_scenario.py SRC THREE TWO SQUARE OTHER DECK PDF   (parts, then files)
"""

import json
import re
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import pythoncom
from win32com.client import GetActiveObject

from manim_studio import powerpoint as pp
from manim_studio.bundle import Bundle

*folders, deck_path, pdf = (Path(a) for a in sys.argv[2:])
three, two, square, other = (Bundle.load(f) for f in folders)

try:
    running = GetActiveObject("PowerPoint.Application")
    if running.Presentations.Count + running.ProtectedViewWindows.Count:
        print(json.dumps({"skip": "PowerPoint has open presentations"}))
        sys.exit()
except pythoncom.com_error:
    pass

FADE, SPIN = 10, 61
ON_SHAPE_CLICK = 4


def timeline(sequence):
    return [[e.Shape.Name, e.EffectType, e.Timing.TriggerType] for e in sequence]


def state(slide):
    return {
        "timeline": timeline(slide.TimeLine.MainSequence),
        "buttons": [
            [q(1).Timing.TriggerShape.Name, [[e.Shape.Name, e.EffectType] for e in q]]
            for q in slide.TimeLine.InteractiveSequences
            if q.Count
        ],
        "z": [s.Name for s in slide.Shapes],
        "parts": [
            [round(v, 1) for v in (s.Left, s.Top, s.Width, s.Height, s.Rotation)]
            for s in slide.Shapes
            if s.Tags(pp.TAG_PART)
        ],
    }


def covers(slide):
    """{name: [visible, [is an exit, delay] of each effect]} for the pictures of first frames."""
    group = next(s for s in slide.Shapes if s.Tags(pp.TAG_PART))
    return {
        item.Name: [
            bool(item.Visible),
            [
                [bool(e.Exit), round(e.Timing.TriggerDelayTime, 2)]
                for e in slide.TimeLine.MainSequence
                if e.Shape.Id == item.Id
            ],
        ]
        for item in group.GroupItems
        if item.Tags(pp.TAG_ROLE).startswith(pp.COVER)
    }


def play_times(slide):
    """[effect duration, clip length] in seconds, for all effects that play a clip."""
    sequences = [slide.TimeLine.MainSequence, *slide.TimeLine.InteractiveSequences]
    return [
        [round(e.Timing.Duration, 2), round(e.Shape.MediaFormat.Length / 1000, 2)]
        for q in sequences
        for e in q
        if e.EffectType == pp.PLAY
    ]


def button_starts(presentation, slide):
    """How the effects behind buttons start. COM does not tell, the file does."""
    # PowerPoint cannot save a copy over an existing file in a WSL folder, so use a new name.
    path = pdf.with_name(f"look{len(list(pdf.parent.iterdir()))}.pptx")
    presentation.SaveCopyAs(str(path))
    with zipfile.ZipFile(path) as z:
        xml = z.read(f"ppt/slides/slide{slide.SlideIndex}.xml").decode()
    return re.findall(r'nodeType="(\w+)Effect"', xml[xml.index('nodeType="interactiveSeq"') :])


def error(action):
    try:
        action()
    except pp.PowerPointError as e:
        return str(e)


def update(deck, *bundles, **options):
    return pp.update(deck, {b.id: b for b in bundles}, **options)


facts = {}
with pp.open_deck(deck_path) as deck:
    presentation = deck.presentation
    slide = presentation.Slides(1)
    sequence = slide.TimeLine.MainSequence
    pp.insert(deck, three, 1, left=100, top=120, width=640)
    facts["inserted"] = state(slide)
    facts["layers"] = [item.Name for item in slide.Shapes("probe").GroupItems]
    facts["covers"] = covers(slide)
    clips = [slide.Shapes("probe").GroupItems(i) for i in (1, 3, 5)]
    facts["click_actions"] = [i.ActionSettings(1).Action for i in slide.Shapes("probe").GroupItems]
    facts["embedded"] = [bool(clip.MediaFormat.IsEmbedded) for clip in clips]
    facts["unchanged"] = update(deck, three)

    # What a user does by hand: text between two steps, other triggers and effects, something on
    # top, a duplicated slide, and the part moved, resized and rotated.
    note = slide.Shapes.AddTextbox(1, 10, 10, 200, 30)
    note.Name = "note"
    note.TextFrame.TextRange.Text = "editable"
    sequence.AddEffect(note, pp.APPEAR, 0, pp.ON_CLICK, 5)  # behind step 1
    second = next(e for e in sequence if e.Shape.Name == clips[1].Name)
    second.Timing.TriggerType = pp.AFTER_PREVIOUS
    copy = slide.Duplicate().Item(1)
    still = sequence(sequence.Count)
    still.EffectType = FADE
    still.Timing.Duration, still.Timing.TriggerDelayTime = 0.75, 0.25
    part = slide.Shapes("probe")
    sequence.AddEffect(part, SPIN, 0, pp.ON_CLICK)
    button = slide.Shapes.AddShape(1, 10, 500, 50, 30)
    button.Name = "button"
    replay = slide.TimeLine.InteractiveSequences.Add()
    replay.AddTriggerEffect(clips[0], pp.PLAY, ON_SHAPE_CLICK, button)
    replay.AddEffect(note, FADE, 0, pp.AFTER_PREVIOUS)
    for trigger in (part, clips[2]):  # the last step will disappear, the button must not
        slide.TimeLine.InteractiveSequences.Add().AddTriggerEffect(
            note, SPIN, ON_SHAPE_CLICK, trigger
        )
    part.Left, part.Width, part.Rotation = 200, 320, 10
    part.AlternativeText = "my description"
    facts["edited"], facts["edited_starts"] = state(slide), button_starts(presentation, slide)

    facts["fewer"] = update(deck, two)
    facts["after_fewer"], facts["copy_after_fewer"] = state(slide), state(copy)
    facts["fewer_starts"] = button_starts(presentation, slide)
    facts["fewer_times"] = play_times(slide)
    still = next(e for e in sequence if e.Shape.Name == "probe final state")
    facts["still"] = [round(still.Timing.Duration, 2), round(still.Timing.TriggerDelayTime, 2)]
    facts["alt"] = slide.Shapes("probe").AlternativeText
    update(deck, three)
    facts["after_more"], facts["more_times"] = state(slide), play_times(slide)

    facts["square"] = update(deck, square)
    facts["after_square"] = state(slide)
    update(deck, three)

    # The same part twice on one slide by copy and paste, and another part next to it.
    copy.Shapes("probe").Copy()
    copy.Shapes.Paste().Left = 300
    pp.insert(deck, other, 2, left=0, top=0, width=100)
    facts["pasted"] = update(deck, two)
    facts["after_pasted"] = state(copy)
    facts["only_other"] = update(deck, other, force=True)
    copy.Shapes("other").Delete()
    copy.Shapes(copy.Shapes.Count).Delete()
    update(deck, three)

    normal, pp.VIDEO_LIMIT = pp.VIDEO_LIMIT, 5
    facts["six_videos"] = update(deck, three, force=True)["warnings"]
    pp.VIDEO_LIMIT = normal

    broken = pdf.with_name("broken")
    shutil.copytree(two.folder, broken)
    vanishing = Bundle.load(broken)
    (broken / two.still).unlink()
    facts["before_broken"] = state(slide)
    try:
        update(deck, vanishing)
    except pythoncom.com_error as e:
        facts["update_broken"] = str(e)
    facts["after_broken"] = state(slide)

    # A part from before there were covers. Its first clip starts late, its second by a button.
    extra = presentation.Slides.AddSlide(3, slide.CustomLayout)
    pp.insert(deck, three, 3)
    old = pp._members(extra.Shapes(1))
    for role in [role for role in old if role.startswith(pp.COVER)]:
        old[role].Delete()
    facts["old_layers"] = [item.Name for item in extra.Shapes(1).GroupItems]
    plays = [e for e in extra.TimeLine.MainSequence if e.EffectType == pp.PLAY]
    plays[0].Timing.TriggerDelayTime = 0.5
    plays[1].Delete()
    facts["old"] = update(deck, three, force=True)
    facts["old_state"], facts["old_covers"] = state(extra), covers(extra)
    update(deck, three, force=True)
    facts["old_again"] = [state(extra), covers(extra)] == [
        facts["old_state"],
        facts["old_covers"],
    ]
    extra.Delete()

    extra = presentation.Slides.AddSlide(3, slide.CustomLayout)
    pp.insert(deck, other, 3)
    extra.Shapes(1).Ungroup()
    facts["ungrouped"] = pp.listing(deck)
    extra.Shapes.Range(list(range(1, extra.Shapes.Count + 1))).Delete()
    pp.insert(deck, other, 3)
    extra.Shapes.AddShape(1, 0, 0, 9, 9)
    extra.Shapes.Range([1, 2]).Group()
    facts["nested"] = pp.listing(deck)
    extra.Delete()
    facts["listing"] = pp.listing(deck)
    presentation.SaveCopyAs(str(pdf), 32)

# The file must survive whatever goes wrong while it is being edited.
# On a Windows drive, because WSL folders do not know "in use".
temporary = tempfile.TemporaryDirectory()
trial = Path(temporary.name) / "trial 日本語.pptx"
shutil.copy(deck_path, trial)
original = trial.read_bytes()


def edit(during=lambda deck: None):
    with pp.open_deck(trial) as deck:
        update(deck, two)
        during(deck)


def crash(deck):
    raise RuntimeError("crash")


def outcome(action):
    try:
        action()
        message = None
    except (RuntimeError, pythoncom.com_error) as e:
        message = str(e)
    return [message, trial.read_bytes() == original]


facts["crash"] = outcome(lambda: edit(crash))
facts["lost_file"] = outcome(lambda: edit(lambda deck: update(deck, vanishing, force=True)))
check = pp._check_file


def damage(copy, file):
    copy.write_bytes(copy.read_bytes()[:5000])
    check(copy, file)


pp._check_file = damage
facts["damaged"] = outcome(edit)
pp._check_file = check
lock = trial.with_name(f"~${trial.name}")
lock.write_bytes(b"")
facts["locked"] = outcome(edit)
lock.unlink()
facts["other_writer"] = outcome(lambda: edit(lambda deck: trial.write_bytes(b"theirs")))
facts["theirs_kept"] = trial.read_bytes() == b"theirs"
trial.write_bytes(original)
with trial.open("rb"):  # e.g. a sync client or virus scanner
    facts["in_use"] = outcome(edit)
trial.chmod(0o444)
facts["read_only"] = outcome(edit)
trial.chmod(0o666)
trial.write_bytes(original)

# A presentation that is already open is edited in place and not saved.
with pp.open_deck(trial) as outer:  # only to have a running PowerPoint
    app = outer.presentation.Application
    opened = app.Presentations.Open(str(trial))
    opened.Windows(1).WindowState = 2  # minimised; Undo needs a window
    before = [state(slide) for slide in opened.Slides]
    with pp.open_deck(trial) as deck:
        update(deck, two)
        facts["open"] = [deck.saved, bool(opened.Saved), trial.read_bytes() == original]
    facts["replaced"] = [state(slide) for slide in opened.Slides] != before
    app.CommandBars.ExecuteMso("Undo")
    time.sleep(1)
    facts["undone"] = [state(slide) for slide in opened.Slides] == before
    facts["still_open"] = opened.Slides.Count
    elsewhere = trial.parent / "elsewhere"
    elsewhere.mkdir()
    shutil.copy(trial, elsewhere)
    facts["same_name"] = error(lambda: pp.open_deck(elsewhere / trial.name).__enter__())
    opened.Saved = pp.MSO_TRUE
    opened.Close()
facts["leftovers"] = sorted(p.name for f in (deck_path, trial) for p in f.parent.iterdir())
temporary.cleanup()
print(json.dumps(facts))
