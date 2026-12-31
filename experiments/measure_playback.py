"""Play the probe part in a real full-screen show and judge what reaches the screen.

Windows Python with: pywin32 numpy pillow mss (and dxcam for full refresh-rate capture)
usage: python experiments/measure_playback.py PROBE_PART [MORE_PARTS ...]

The first part gets the behaviour checks (about 40 s). Further parts are for a stress test: one per
slide, all played in a single show, about 5 s each.

Windows may refuse to let PowerPoint come to the front by itself; the script then waits for you to
bring the slide show forward. After that leave the PC alone: the script uses the whole screen and
clicks the mouse, and it stops if any other window comes to the front.
Results are recorded in docs/feasibility-study.md.
"""

import ctypes
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import numpy as np
import pythoncom
import win32api
import win32gui
from win32com.client import DispatchEx, GetActiveObject

from manim_studio import powerpoint as pp
from manim_studio.bundle import Bundle

LEFT, TOP, WIDTH = 160, 90, 640  # points, on a 960 x 540 slide
REST, STILL, NOTHING = 255, 0xF02, -1


class Capture(threading.Thread):
    """Logs (time, code, colour) for every captured frame of the part's area."""

    camera = None  # there can be only one per screen

    def __init__(self, left, top, width):
        super().__init__(daemon=True)
        self.box, self.k = (left, top, left + width, top + int(width * 0.2)), width / 1280
        self.log, self.running = [], True

    def run(self):
        grab = self._grabber()
        while self.running:
            image = grab()
            if image is None:
                time.sleep(0.001)
                continue
            self.log.append((time.perf_counter(), *self._decode(image)))

    def _grabber(self):
        try:
            import dxcam

            camera = Capture.camera = Capture.camera or dxcam.create(output_color="BGRA")
            self.method = "desktop duplication (every refresh)"
            return lambda: camera.grab(region=self.box)
        except Exception:
            import mss

            screen = mss.MSS()
            keys = ("left", "top", "width", "height")
            x0, y0, x1, y1 = self.box
            area = dict(zip(keys, (x0, y0, x1 - x0, y1 - y0), strict=True))
            self.method = "BitBlt (about 31 ms apart; a 16 ms flash can be missed)"
            return lambda: np.asarray(screen.grab(area))[:, :, :3]

    def _decode(self, image):
        k = self.k
        blue, green, red = image[int(30 * k), int(640 * k)][:3]
        code = NOTHING
        if blue > 200 and green < 80 and red > 200:
            code = 0
            for bit in range(12):
                code = code << 1 | int(
                    image[int(120 * k), int((90 + bit * 100) * k)][:3].mean() > 127
                )
        return code, tuple(int(v) for v in image[int(230 * k), int(640 * k)][:3])


def show_window() -> int:
    found = []

    def visit(window, _):
        if win32gui.GetClassName(window) == "screenClass" and win32gui.IsWindowVisible(window):
            found.append(window)
        return True

    win32gui.EnumWindows(visit, None)
    return found[0]


def in_front(window: int, point: tuple[int, int]) -> bool:
    return win32gui.GetAncestor(win32gui.WindowFromPoint(point), 2) == window


def wait_until_in_front(window: int, point: tuple[int, int], seconds: float = 100) -> None:
    if in_front(window, point):
        return
    print("waiting: please bring the PowerPoint slide show to the front", flush=True)
    end = time.monotonic() + seconds
    while not in_front(window, point):
        if time.monotonic() > end:
            raise SystemExit("the slide show never came to the front; nothing was measured")
        time.sleep(0.2)
    time.sleep(1.5)  # let the user take the hand off the mouse


def require_in_front(window: int, point: tuple[int, int]) -> None:
    """Otherwise we would measure, or even click into, somebody else's window."""
    if not in_front(window, point):
        raise SystemExit("another window covers the show: leave the PC alone and run this again")


def play(deck, slide: int, actions, last: int | None = None):
    """Run a show; actions are (name, seconds to wait). Returns (events, colours, method)."""
    settings = deck.SlideShowSettings
    settings.ShowType, settings.RangeType = 1, 2  # full screen, slide range
    settings.StartingSlide, settings.EndingSlide = slide, last or slide
    show = settings.Run()
    time.sleep(1.0)
    window = show_window()
    _, _, width, height = win32gui.GetClientRect(window)
    k = min(width / 960, height / 540)
    x0, y0 = (width - 960 * k) / 2, (height - 540 * k) / 2
    point = int(x0 + 480 * k), int(y0 + 300 * k)
    wait_until_in_front(window, point)
    capture = Capture(int(x0 + LEFT * k), int(y0 + TOP * k), int(WIDTH * k))
    capture.start()
    time.sleep(0.4)
    events = []
    for action, wait in actions:
        start = time.perf_counter()
        if action == "next":
            show.View.Next()
        elif action == "previous":
            show.View.Previous()
        else:  # a real click in the middle of the video
            require_in_front(window, point)
            before = win32api.GetCursorPos()
            win32api.SetCursorPos(point)
            win32api.mouse_event(2, 0, 0)
            win32api.mouse_event(4, 0, 0)
            time.sleep(0.05)
            win32api.SetCursorPos(before)
        time.sleep(wait)
        events.append((action, start, time.perf_counter()))
    require_in_front(window, point)
    capture.running = False
    capture.join()
    show.View.Exit()
    time.sleep(0.3)
    if not capture.log:
        raise SystemExit("nothing could be captured: is the screen locked?")
    result = []
    for action, start, end in events:
        seen = [(t, code) for t, code, _ in capture.log if start <= t < end]
        codes = [c for i, (_, c) in enumerate(seen) if i == 0 or c != seen[i - 1][1]]
        result.append((action, start, seen, codes))
    colours = {code: colour for _, code, colour in capture.log}
    return result, colours, capture.method


def text(code: int) -> str:
    named = {NOTHING: "nothing", STILL: "STILL"}
    return named.get(code) or f"s{code >> 8}f{code & 255}"


def judge(name: str, events, expected_rest: list[int]) -> bool:
    """Rest state after each action is as expected, and no gap once something is visible."""
    ok, visible, lines = True, False, []
    for (action, start, seen, codes), rest in zip(events, expected_rest, strict=True):
        shown = [c for c in codes if c != NOTHING]
        gap = visible and NOTHING in codes
        first = next((t for t, c in seen if c >> 8 == rest >> 8 or rest == STILL), None)
        delay = f"{(first - start) * 1000:.0f} ms" if first else "-"
        good = bool(codes) and codes[-1] == rest and not gap
        backwards = sum(a >> 8 == b >> 8 and b < a for a, b in zip(shown, shown[1:], strict=False))
        ok, visible = ok and good, visible or bool(shown)
        lines.append(
            f"    {'ok ' if good else 'BAD'} {action}: rests at {text(codes[-1]) if codes else '?'}"
            f" (expected {text(rest)}), first frame after {delay},"
            f" {len(shown)} pictures, gap={gap}, backward jumps={backwards}"
        )
    print(f"{'PASS' if ok else 'FAIL'}  {name}", *lines, sep="\n", flush=True)
    return ok


def main() -> None:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # capture in physical pixels
    bundles = [Bundle.load(Path(a).resolve()) for a in sys.argv[1:]]
    if not win32gui.GetForegroundWindow():
        raise SystemExit("the screen is locked: unlock Windows and run this again")
    try:
        if GetActiveObject("PowerPoint.Application").Presentations.Count:
            raise SystemExit("close all presentations first; this script needs PowerPoint alone")
    except pythoncom.com_error:
        pass
    app = DispatchEx("PowerPoint.Application")
    deck = app.Presentations.Add(True)
    try:
        deck.PageSetup.SlideWidth, deck.PageSetup.SlideHeight = 960, 540
        for i, bundle in enumerate([bundles[0], *bundles], 1):
            deck.Slides.AddSlide(i, deck.SlideMaster.CustomLayouts(7))
            pp.insert(pp.Deck(deck, saved=False), bundle, i, left=LEFT, top=TOP, width=WIDTH)
        results = behaviour(deck)
        if len(bundles) > 1:
            results += stress(deck, first=3)
    finally:
        deck.Saved = True
        deck.Close()
        if app.Presentations.Count + app.ProtectedViewWindows.Count == 0:
            app.Quit()
    print(f"{sum(results)} of {len(results)} checks passed")
    sys.exit(not all(results))


STEP_1, STEP_2 = REST, 1 << 8 | REST


def behaviour(deck) -> list[bool]:
    results = []
    events, colours, method = play(deck, 1, [("next", 1.7)] * 3)
    print("capture:", method)
    results.append(judge("three clicks", events, [STEP_1, STEP_2, STILL]))
    if {2 << 8 | REST, STILL} <= colours.keys():
        jump = np.abs(np.subtract(colours[2 << 8 | REST], colours[STILL])).max()
        print(f"    colour step from last clip to still: {jump} of 255")
    events, *_ = play(deck, 1, [("next", 0.4), ("next", 0.4), ("next", 1.7)])
    results.append(judge("impatient clicks", events[2:], [STILL]))
    events, *_ = play(deck, 1, [("next", 1.7), ("next", 1.7), ("previous", 0.7)])
    print("INFO  stepping back shows", [text(c) for c in events[2][3]])
    events, *_ = play(deck, 1, [("mouse click", 1.7)] * 2)
    results.append(judge("mouse clicks on the video", events, [STEP_1, STEP_2]))
    leave = [("next", 1.7)] * 3 + [("next", 0.8), ("previous", 0.8)]
    events, *_ = play(deck, 1, leave, last=2)
    results.append(judge("coming back from the next slide", events[4:], [STILL]))
    return results


def stress(deck, first: int) -> list[bool]:
    slides = deck.Slides.Count - first + 1
    actions = [*[("next", 1.4)] * 3, ("next", 0.5)] * slides  # three steps, then the next slide
    events, _, method = play(deck, first, actions[:-1], last=deck.Slides.Count)
    print("capture:", method)
    return [
        judge(f"stress, slide {i + 1}", events[4 * i : 4 * i + 3], [STEP_1, STEP_2, STILL])
        for i in range(slides)
    ]


if __name__ == "__main__":
    main()
