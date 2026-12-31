"""How many videos does PowerPoint play in one show on this PC?

usage (Windows Python with pywin32): python experiments/measure_video_limit.py PART PART ...

Puts one part on each slide, clicks through a single show and asks PowerPoint whether each clip
really advances. Works in the background: neither the screen nor the mouse is needed. Use parts
made with a VARIANT (see make_probe_part.py), so that all media files differ.
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pythoncom
from win32com.client import DispatchEx, GetActiveObject

from manim_studio import powerpoint as pp
from manim_studio.bundle import Bundle


def advances(view, clip) -> bool:
    try:
        player = view.Player(clip.Id)
        before = player.CurrentPosition
        time.sleep(0.12)
        return player.CurrentPosition > before
    except pythoncom.com_error:
        return False


def main() -> None:
    bundles = [Bundle.load(Path(a).resolve()) for a in sys.argv[1:]]
    try:
        if GetActiveObject("PowerPoint.Application").Presentations.Count:
            raise SystemExit("close all presentations first; this script needs PowerPoint alone")
    except pythoncom.com_error:
        pass
    app = DispatchEx("PowerPoint.Application")
    deck = app.Presentations.Add(True)
    app.WindowState = 2  # minimised
    played = []
    try:
        groups = []
        for i, bundle in enumerate(bundles, 1):
            slide = deck.Slides.AddSlide(i, deck.SlideMaster.CustomLayouts(7))
            pp.insert(pp.Deck(deck, saved=False), bundle, i)
            groups.append(slide.Shapes(bundle.id))
        settings = deck.SlideShowSettings
        settings.ShowType, settings.ShowPresenterView = 1, False
        view = settings.Run().View
        time.sleep(1)
        for i, (bundle, group) in enumerate(zip(bundles, groups, strict=True), 1):
            clips = pp._members(group)
            for number in range(len(bundle.steps)):
                view.Next()
                time.sleep(0.18)
                played.append(advances(view, clips[str(number)]))
            while i < len(bundles) and view.CurrentShowPosition == i:
                view.Next()
                time.sleep(0.2)
        view.Exit()
    finally:
        deck.Saved = True
        deck.Close()
        if app.Presentations.Count + app.ProtectedViewWindows.Count == 0:
            app.Quit()
    failed = [i for i, ok in enumerate(played, 1) if not ok]
    print(f"{len(played)} videos, {len(failed)} did not play: {failed}")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
