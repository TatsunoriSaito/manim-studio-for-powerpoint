"""Drives the installed add-in in a real PowerPoint and prints what happened as JSON.

Runs in Windows Python: addin_scenario.py DECK LANGUAGE (the project is in the same folder)
"""

import json
import os
import sys
import time
from pathlib import Path

import pythoncom
import win32con
import win32gui
from win32com.client import Dispatch, DispatchEx, GetActiveObject

deck = Path(sys.argv[1])
scenes = deck.with_name("scenes.py")
settings = Path(os.environ["LOCALAPPDATA"]) / "manim-studio-addin" / "settings.json"
YES, NO = 6, 7


def running():
    try:
        app = GetActiveObject("PowerPoint.Application")
        return app.Presentations.Count + app.ProtectedViewWindows.Count
    except pythoncom.com_error:
        return None


def until(condition, seconds=40):
    end = time.monotonic() + seconds
    while not (found := condition()):
        if time.monotonic() > end:
            raise TimeoutError(f"waited for {condition}")
        time.sleep(0.05)
    return found


def idle(addin):
    """The add-in takes its orders within 0.1 s."""
    time.sleep(0.4)
    until(lambda: not json.loads(addin.State())["busy"])
    return json.loads(addin.State())


def answer(button):
    question = until(lambda: win32gui.FindWindow("#32770", "Manim Studio"))
    win32gui.PostMessage(question, win32con.WM_COMMAND, button, 0)
    until(lambda: not win32gui.IsWindow(question))


def content(slide):
    return [s.Tags("MANIM_STUDIO_CONTENT") for s in slide.Shapes if s.Name == "a"]


def scenario(app):
    facts = {"contents": []}
    presentation = app.Presentations.Open(str(deck))
    try:
        found = [a for a in app.COMAddIns if a.ProgId == "ManimStudio.AddIn"]
        facts["connected"] = bool(found) and found[0].Connect
        addin, slide = Dispatch("ManimStudio.AddIn"), presentation.Slides(2)
        addin.OnPanel(None)
        facts["listed"] = idle(addin)
        app.ActiveWindow.View.GotoSlide(2)
        addin.Select("a")
        addin.Press("insert")
        answer(NO)
        idle(addin)
        facts["refused"] = [shape.Name for shape in slide.Shapes]
        addin.Press("insert")
        answer(YES)
        facts["inserted"] = idle(addin)
        facts["contents"].append(content(slide))

        code = scenes.read_text(encoding="utf-8")
        scenes.write_text(code.replace("color=BLUE", "color=PURPLE"), encoding="utf-8")
        addin.OnSync(None)
        facts["updated"] = idle(addin)
        facts["contents"].append(content(slide))
        app.CommandBars.ExecuteMso("Undo")
        until(lambda: content(slide) != facts["contents"][1])
        facts["contents"].append(content(slide))

        scenes.write_text(code.replace("Create(shape)", "Create(nonsense)"), encoding="utf-8")
        addin.Press("sync")
        facts["failed"] = idle(addin)
        facts["contents"].append(content(slide))
    finally:
        presentation.Saved = True
        presentation.Close()
    return facts


if running():
    print(json.dumps({"skip": "PowerPoint has open presentations"}))
    sys.exit()
before = settings.read_bytes()
settings.write_text(json.dumps({**json.loads(before), "language": sys.argv[2]}), encoding="utf-8")
powerpoint = DispatchEx("PowerPoint.Application")
try:
    facts = scenario(powerpoint)
finally:
    if powerpoint.Presentations.Count + powerpoint.ProtectedViewWindows.Count == 0:
        powerpoint.Quit()
    del powerpoint
    settings.write_bytes(before)
until(lambda: running() is None and not win32gui.FindWindow("TkTopLevel", "Manim Studio"), 15)
print(json.dumps({**facts, "ended": True}))
