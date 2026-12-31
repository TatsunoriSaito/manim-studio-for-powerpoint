"""Insert, replace and list parts in PowerPoint through COM (Windows only).

On a slide, a part is one group of native PowerPoint objects of identical size, bottom to top:

    step n  one video per click: "Appear" on click + "Play" with previous.
    cover n picture of the clip's first frame, on top of it for the first moment of each playback.
            After going back, PowerPoint shows a clip where it stopped before it rewinds it.
    still   picture of the final state. Hidden until the last clip has ended, but always printed,
            which is what makes PDF export correct.

Grouping makes the part a single thing to move, resize, copy and layer. PowerPoint discards
animations when it groups shapes, so the group is made first and its *members* are animated after.

Nothing but native objects ends up in the file, so decks play without this package. Ownership is
recorded in tags, which survive saving, copy and paste, and slide duplication.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .bundle import Bundle

TAG_PART, TAG_ROLE = "MANIM_STUDIO_PART", "MANIM_STUDIO_ROLE"
TAG_CONTENT, TAG_SIZE = "MANIM_STUDIO_CONTENT", "MANIM_STUDIO_SIZE"
STILL = "still"
COVER = "cover "  # + number of the step

# Values read from the type library of PowerPoint 16.0.
APPEAR, PLAY = 1, 83  # MsoAnimEffect
ON_CLICK, WITH_PREVIOUS, AFTER_PREVIOUS = 1, 2, 3  # MsoAnimTriggerType
SEND_BACKWARD = 3  # MsoZOrderCmd
MOUSE_CLICK, NO_ACTION = 1, 0  # PpMouseActivation, PpActionType
MSO_TRUE, MSO_FALSE = -1, 0
GROUP, MEDIA = 6, 16  # MsoShapeType
BUSY = {-2147418111, -2147417846}  # RPC_E_CALL_REJECTED, RPC_E_SERVERCALL_RETRYLATER

# With default settings, PowerPoint silently stops playing new videos after about 31 in one show,
# whatever their resolution. Turning off hardware acceleration for slide shows lifts the limit
# (60 of 60 played), but that is a setting of each PC, not of the file. See E8 in
# docs/feasibility-study.md.
VIDEO_LIMIT = 30
# Seconds. On screen, the old last frame of a clip that is played again was visible for about 60 ms.
# The clip runs on underneath, so a longer cover would hide more of its beginning. See E18.
COVER_TIME = 0.15
PREVIEW_WIDTH = 1280  # pixels; enough to judge a layout and to read the text


class PowerPointError(RuntimeError):
    pass


def installed() -> dict:
    """What there is to work with, found without starting PowerPoint."""
    import winreg
    from importlib.metadata import version

    def value(root: int, key: str, name: str = "") -> str | None:
        try:
            with winreg.OpenKey(root, key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                return winreg.QueryValueEx(k, name)[0]
        except OSError:
            return None

    office = r"SOFTWARE\Microsoft\Office\ClickToRun\Configuration"
    program = value(winreg.HKEY_CLASSES_ROOT, r"PowerPoint.Application\CurVer")
    exact = value(winreg.HKEY_LOCAL_MACHINE, office, "VersionToReport")
    platform = value(winreg.HKEY_LOCAL_MACHINE, office, "Platform")
    try:
        pywin32 = version("pywin32")
    except ImportError:  # PackageNotFoundError
        pywin32 = None
    return {
        "python": sys.version.split()[0],
        "pywin32": pywin32,
        "powerpoint": program and (exact or program.rpartition(".")[2]),
        "platform": platform,
    }


# --- opening and saving -------------------------------------------------------------------------


@dataclass
class Deck:
    presentation: object
    saved: bool  # False: open on the user's screen, who decides whether to save
    changed: bool = False


class OpenDeck(str):
    """The full name of a presentation that is open in PowerPoint, as PowerPoint reports it.

    A path, a web address (OneDrive), or just the title of a presentation that was never saved.
    """


@contextmanager
def open_deck(file: Path | OpenDeck | None) -> Iterator[Deck]:
    """The given file, or the presentation in front if there is none.

    If the file is open in PowerPoint, it is edited there and left unsaved. Otherwise a copy is
    edited in the background and takes the file's place only after it was saved and checked, so
    that a failure at any point leaves the original as it was.
    """
    if sys.platform != "win32":
        raise PowerPointError("PowerPoint can only be driven from Windows Python")
    import pythoncom
    from win32com.client import DispatchEx, GetActiveObject

    try:
        app, started = GetActiveObject("PowerPoint.Application"), False
    except pythoncom.com_error:
        if file is None or isinstance(file, OpenDeck):
            raise PowerPointError("no presentation is open in PowerPoint") from None
        app, started = DispatchEx("PowerPoint.Application"), True
    try:
        with _readable_errors():
            _wait_until_ready(app)
            presentation = _find_open(app, file)
        if presentation is not None:
            with _readable_errors(hint="; press Ctrl+Z in PowerPoint to undo a partial change"):
                app.StartNewUndoEntry()  # one Ctrl+Z reverts the whole operation
                yield Deck(presentation, saved=False)
        else:
            yield from _edit_copy(app, file)
    finally:
        with _even_if_powerpoint_died():
            # A file from the web or an e-mail is in neither list but the second.
            if started and app.Presentations.Count + app.ProtectedViewWindows.Count == 0:
                app.Quit()


def _find_open(app, file: Path | OpenDeck | None):
    if file is None:
        if app.Presentations.Count == 0:
            raise PowerPointError("no presentation is open in PowerPoint")
        found = app.ActivePresentation
    elif isinstance(file, OpenDeck):
        found = next((p for p in app.Presentations if p.FullName == file), None)
        if found is None:
            raise PowerPointError(f"{file} is not open in PowerPoint any more")
    else:
        found = None
        for presentation in app.Presentations:
            if _same_file(presentation.FullName, file):
                found = presentation
            elif presentation.Name.lower() == file.name.lower():
                # E.g. OneDrive reports a web address, so this may well be the same file.
                raise PowerPointError(
                    f"another {file.name} is open in PowerPoint ({presentation.FullName}); "
                    "close it, or leave out the deck to edit the open one"
                )
    if found is not None and any(
        show.Presentation.FullName == found.FullName for show in app.SlideShowWindows
    ):
        raise PowerPointError("a slide show is running; end it first")
    if found is not None and found.ReadOnly:
        raise PowerPointError(f"{found.Name} is open read-only")
    return found


def _same_file(name: str, file: Path) -> bool:
    try:
        return os.path.samefile(name, file)
    except (OSError, ValueError):  # new and never saved, or a web address
        return False


def _edit_copy(app, file: Path) -> Iterator[Deck]:
    if not file.is_file():
        raise PowerPointError(f"no such presentation: {file}")
    if not os.access(file, os.W_OK):
        raise PowerPointError(f"{file.name} is write-protected")
    if (file.parent / f"~${file.name}").exists():
        raise PowerPointError(f"{file.name} is open somewhere else (found ~${file.name})")
    before = file.read_bytes()
    handle, name = tempfile.mkstemp(prefix=f".{file.stem}-", suffix=file.suffix, dir=file.parent)
    copy = Path(name)
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(before)
        with _readable_errors(hint=f"; {file.name} was not changed"):
            # No window: this happens in the background.
            presentation = app.Presentations.Open(name, MSO_FALSE, MSO_FALSE, MSO_FALSE)
            try:
                deck = Deck(presentation, saved=True)
                yield deck
                if deck.changed:
                    presentation.Save()
            finally:
                with _even_if_powerpoint_died():
                    presentation.Saved = MSO_TRUE
                    presentation.Close()
        if deck.changed:
            _check_file(copy, file)
            if file.read_bytes() != before:
                raise PowerPointError(f"{file.name} was changed by someone else; nothing was saved")
            try:
                os.replace(copy, file)
            except PermissionError:
                raise PowerPointError(f"{file.name} is in use; nothing was saved") from None
    finally:
        try:
            copy.unlink(missing_ok=True)
        except OSError:
            pass  # still held by a PowerPoint that crashed


def _check_file(copy: Path, file: Path) -> None:
    try:
        with zipfile.ZipFile(copy) as z:
            intact = z.testzip() is None and "ppt/presentation.xml" in z.namelist()
    except zipfile.BadZipFile:
        intact = False
    if not intact:
        raise PowerPointError(f"PowerPoint wrote a damaged file; {file.name} was not changed")


def _wait_until_ready(app, seconds: float = 15) -> None:
    """PowerPoint refuses calls while a dialog is open."""
    import pythoncom

    end = time.monotonic() + seconds
    while True:
        try:
            return app.Presentations.Count
        except pythoncom.com_error as e:
            if e.hresult not in BUSY:
                raise
            if time.monotonic() > end:
                raise PowerPointError("PowerPoint is busy; close any open dialog") from None
            time.sleep(0.3)


@contextmanager
def _even_if_powerpoint_died() -> Iterator[None]:
    """For cleaning up, where a second error would hide the first one."""
    import pythoncom

    try:
        yield
    except (pythoncom.com_error, AttributeError):  # the latter from win32com's late binding
        pass


@contextmanager
def _readable_errors(hint: str = "") -> Iterator[None]:
    import pythoncom

    try:
        yield
    except pythoncom.com_error as e:
        details = e.excepinfo[2] if e.excepinfo and e.excepinfo[2] else e.strerror
        raise PowerPointError(f"PowerPoint refused the operation: {details}{hint}") from e


# --- operations ---------------------------------------------------------------------------------


def insert(deck: Deck, bundle: Bundle, slide_index: int | None = None, **position) -> dict:
    presentation = deck.presentation
    slide = _slide(presentation, slide_index)
    warnings = []
    if any(shape.Tags(TAG_PART) == bundle.id for shape in slide.Shapes):
        warnings.append(f"slide {slide.SlideIndex} already had {bundle.id}; added another copy")
    deck.changed = True
    group = _add_group(slide, bundle, *_box(presentation, bundle, **position))
    timeline = slide.TimeLine.MainSequence
    members = _members(group)
    for number in range(len(bundle.steps)):
        _add_step(timeline, members, number)
        _add_cover(timeline, members, number)
    timeline.AddEffect(members[STILL], APPEAR, 0, AFTER_PREVIOUS)
    return {**_describe(slide, group), "warnings": warnings + _too_many_videos(presentation)}


def update(deck: Deck, bundles: dict[str, Bundle], force: bool = False) -> dict:
    """Replace every occurrence of the given parts that shows something else than the bundle."""
    result = {"updated": [], "current": [], "other": [], "warnings": []}
    for slide, group in _parts(deck.presentation):
        bundle = bundles.get(group.Tags(TAG_PART))
        if bundle is None:
            result["other"].append(_describe(slide, group))
        elif group.Tags(TAG_CONTENT) == bundle.content and not force:
            result["current"].append(_describe(slide, group))
        else:
            deck.changed = True
            new, warnings = _replace(slide, group, bundle)
            result["updated"].append(_describe(slide, new))
            result["warnings"] += [
                f"slide {slide.SlideIndex}, {bundle.id}: {warning}" for warning in warnings
            ]
    result["warnings"] += _taken_apart(deck.presentation)
    if result["updated"]:
        result["warnings"] += _too_many_videos(deck.presentation)
    return result


def listing(deck: Deck) -> dict:
    parts = [_describe(slide, group) for slide, group in _parts(deck.presentation)]
    return {"parts": parts, "warnings": _taken_apart(deck.presentation)}


def preview(deck: Deck, out: Path, slides: list[int]) -> dict:
    """Save slides (default: all) as pictures. Parts show their final state."""
    page = deck.presentation.PageSetup
    size = PREVIEW_WIDTH, round(PREVIEW_WIDTH * page.SlideHeight / page.SlideWidth)
    files = {}
    for number in slides or range(1, deck.presentation.Slides.Count + 1):
        files[number] = f"slide_{number:03d}.png"
        slide = _slide(deck.presentation, number)
        slide.Export(str(out / files[number]), "PNG", *size)
    return {"files": files}


def _taken_apart(presentation) -> list[str]:
    """Without its own group a part has no identity any more; tell, do not guess."""
    slides = []
    for slide in presentation.Slides:
        for shape in slide.Shapes:
            members = shape.GroupItems if shape.Type == GROUP else [shape]
            if not shape.Tags(TAG_PART) and any(member.Tags(TAG_ROLE) for member in members):
                slides.append(slide.SlideIndex)
                break
    return [
        f"slide {n} has a part that was ungrouped or put into another group, so it cannot be "
        "updated. Delete it and insert it again"
        for n in slides
    ]


def _too_many_videos(presentation) -> list[str]:
    shapes = [shape for slide in presentation.Slides for shape in slide.Shapes]
    members = [m for shape in shapes if shape.Type == GROUP for m in shape.GroupItems]
    count = sum(shape.Type == MEDIA for shape in shapes + members)
    if count <= VIDEO_LIMIT:
        return []
    return [
        f"the presentation has {count} videos, but by default PowerPoint plays only about "
        f"{VIDEO_LIMIT} per show. On every PC you present from, disable slide show hardware "
        "graphics acceleration (File > Options > Advanced > Display), then rehearse"
    ]


def _parts(presentation) -> list[tuple]:
    return [(s, shape) for s in presentation.Slides for shape in s.Shapes if shape.Tags(TAG_PART)]


def _describe(slide, group) -> dict:
    return {
        "part": group.Tags(TAG_PART),
        "slide": slide.SlideIndex,
        "steps": _steps(_members(group)),
        "content": group.Tags(TAG_CONTENT),
    }


# --- replacing ----------------------------------------------------------------------------------


def _replace(slide, old, bundle: Bundle) -> tuple[object, list[str]]:
    """Put the new part where the old one is and hand everything the user has set over to it."""
    height, warnings = old.Height, []
    if native := old.Tags(TAG_SIZE):
        old_width, old_height = (int(n) for n in native.split("x"))
        ratio = (bundle.height / bundle.width) / (old_height / old_width)
        if abs(ratio - 1) > 0.01:
            height *= ratio
            warnings.append("the aspect ratio has changed, so the height was adapted")
    # Create everything first: if a file cannot be inserted, the slide is left as it was.
    new = _add_group(slide, bundle, old.Left, old.Top, old.Width, height)
    before, after = _members(old), _members(new)
    # Steps correspond by position. What belonged to a step that is gone goes with it, except
    # that the whole part takes over as the button of a trigger.
    heirs = {shape.Id: after[role] for role, shape in before.items() if role in after}
    heirs[old.Id] = new
    buttons = {shape.Id: new for shape in before.values()} | heirs

    timeline = slide.TimeLine
    # Collect first: changing a trigger moves the effect to another sequence, and what is left
    # behind with a deleted button would turn into an ordinary click.
    sequences = (timeline.MainSequence, *timeline.InteractiveSequences)
    effects = [effect for sequence in sequences for effect in sequence]
    others = {effect.Shape.Name for effect in effects if effect.Shape.Id not in buttons}
    if _steps(before) != _steps(after) and others:
        warnings.append(
            f"{_steps(after)} steps instead of {_steps(before)}; "
            f"check when the other animated objects appear ({', '.join(sorted(others))})"
        )
    for effect in effects:
        _hand_over(effect, heirs, buttons)
    for number in range(_steps(before), _steps(after)):
        _add_step(timeline.MainSequence, after, number)
    for number in range(_steps(after)):
        if f"{COVER}{number}" not in before:  # a new step, or a part from before there were covers
            _add_cover(timeline.MainSequence, after, number)
        elif not before[f"{COVER}{number}"].Visible:
            after[f"{COVER}{number}"].Visible = MSO_FALSE

    while new.ZOrderPosition > old.ZOrderPosition:
        new.ZOrder(SEND_BACKWARD)
    new.Name, new.AlternativeText = old.Name, old.AlternativeText
    new.Rotation = old.Rotation
    old.Delete()
    return new, warnings


def _hand_over(effect, heirs: dict, buttons: dict) -> None:
    """Point an existing effect at the new shapes.

    This keeps all its settings. Recreating it would not: COM does not even tell whether an effect
    behind a button starts with or after the previous one.
    """
    trigger = effect.Timing.TriggerShape
    if trigger is not None and trigger.Id in buttons:
        effect.Timing.TriggerShape = buttons[trigger.Id]
    heir = heirs.get(effect.Shape.Id)
    if heir is None and effect.Shape.Id in buttons:
        effect.Delete()  # a step that is gone; if deleted with its shape, Undo would not restore it
    elif heir is not None:
        effect.Shape = heir
        if effect.EffectType == PLAY and heir.Type == MEDIA:
            # The effect remembers the length of the old clip. In a show (though not in a video
            # export) the final picture would come too early and hide the rest of a longer one.
            effect.Timing.Duration = heir.MediaFormat.Length / 1000


# --- building blocks ----------------------------------------------------------------------------


def _add_group(slide, bundle: Bundle, left, top, width, height):
    """Add the part's pictures and videos as one group, without animations."""
    created = []
    try:
        for number, step in enumerate(bundle.steps):
            clip = slide.Shapes.AddMediaObject2(
                str(bundle.path(step.clip)), MSO_FALSE, MSO_TRUE, left, top, width, height
            )
            created.append(clip)
            clip.MediaFormat.SetDisplayPictureFromFile(str(bundle.path(step.poster)))
            _ignore_clicks(slide, clip)
            clip.Name = f"{bundle.id} step {number + 1}: {step.name}"
            clip.Tags.Add(TAG_ROLE, str(number))
            # PowerPoint may adapt a clip's width a little; a cover that differs would jump.
            box = clip.Left, clip.Top, clip.Width, clip.Height
            cover = slide.Shapes.AddPicture(
                str(bundle.path(step.poster)), MSO_FALSE, MSO_TRUE, *box
            )
            created.append(cover)
            cover.Name = f"{clip.Name} (first frame)"
            cover.Tags.Add(TAG_ROLE, f"{COVER}{number}")
        still = slide.Shapes.AddPicture(
            str(bundle.path(bundle.still)), MSO_FALSE, MSO_TRUE, left, top, width, height
        )
        created.append(still)
        still.Name = f"{bundle.id} final state"
        still.Tags.Add(TAG_ROLE, STILL)
        count = slide.Shapes.Count
        group = slide.Shapes.Range(list(range(count - len(created) + 1, count + 1))).Group()
    except Exception:
        for shape in created:
            shape.Delete()
        raise
    group.Name = bundle.id
    group.AlternativeText = f"Animation {bundle.scene} (final state)"
    group.LockAspectRatio = MSO_TRUE
    group.Tags.Add(TAG_PART, bundle.id)
    group.Tags.Add(TAG_CONTENT, bundle.content)
    group.Tags.Add(TAG_SIZE, f"{bundle.width}x{bundle.height}")
    return group


def _members(group) -> dict[str, object]:
    """{"0": first clip, "cover 0": its first frame, "1": second clip, ..., "still": picture}"""
    return {shape.Tags(TAG_ROLE): shape for shape in group.GroupItems}


def _steps(members: dict) -> int:
    return sum(role.isdigit() for role in members)


def _ignore_clicks(slide, clip) -> None:
    """Let a click on the video advance the slide show.

    By default PowerPoint gives a new video both a "play" click action and a "pause" trigger.
    Either one swallows the click, so the show would not go on to the next step.
    """
    clip.ActionSettings(MOUSE_CLICK).Action = NO_ACTION
    sequences = slide.TimeLine.InteractiveSequences
    for i in range(sequences.Count, 0, -1):
        sequence = sequences(i)
        for j in range(sequence.Count, 0, -1):
            if sequence(j).Shape.Id == clip.Id:
                sequence(j).Delete()


def _add_step(timeline, members: dict, number: int) -> None:
    """One click: show the clip and play it. It comes behind the previous step, or at the end."""
    behind = None
    for effect in timeline if number else ():
        if effect.Shape.Id == members[str(number - 1)].Id and effect.EffectType == PLAY:
            behind = effect
        elif behind and (
            effect.Timing.TriggerType == ON_CLICK or effect.Shape.Id == members[STILL].Id
        ):
            break
        elif behind:
            behind = effect  # something that runs along with the previous step
    clip = members[str(number)]
    show = timeline.AddEffect(clip, APPEAR, 0, ON_CLICK)
    play = timeline.AddEffect(clip, PLAY, 0, WITH_PREVIOUS)
    if behind:
        show.MoveAfter(behind)
        play.MoveAfter(show)


def _add_cover(timeline, members: dict, number: int) -> None:
    """Show the first frame on top of the clip while PowerPoint rewinds it."""
    clip, cover = members[str(number)], members[f"{COVER}{number}"]
    plays = [e for e in timeline if e.Shape.Id == clip.Id and e.EffectType == PLAY]
    if not plays:  # the user plays it in another way, e.g. with a button; do not hide it then
        cover.Visible = MSO_FALSE
        return
    delay = plays[0].Timing.TriggerDelayTime
    show = timeline.AddEffect(cover, APPEAR, 0, WITH_PREVIOUS)
    hide = timeline.AddEffect(cover, APPEAR, 0, WITH_PREVIOUS)
    hide.Exit = MSO_TRUE
    show.Timing.TriggerDelayTime, hide.Timing.TriggerDelayTime = delay, delay + COVER_TIME
    show.MoveAfter(plays[0])
    hide.MoveAfter(show)


def _slide(deck, index: int | None):
    if index is None:
        try:
            return deck.Windows(1).View.Slide
        except Exception:
            raise PowerPointError("cannot tell the current slide; pass --slide") from None
    if not 1 <= index <= deck.Slides.Count:
        raise PowerPointError(f"there is no slide {index} (the deck has {deck.Slides.Count})")
    return deck.Slides(index)


def _box(deck, bundle: Bundle, left=None, top=None, width=None) -> tuple:
    """Left, top, width, height in points. Default: 60 % of the slide width, centred."""
    page = deck.PageSetup
    width = width or page.SlideWidth * 0.6
    height = width * bundle.height / bundle.width
    left = (page.SlideWidth - width) / 2 if left is None else left
    top = (page.SlideHeight - height) / 2 if top is None else top
    return left, top, width, height
