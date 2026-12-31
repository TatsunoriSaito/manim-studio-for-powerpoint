"""The PowerPoint add-in: a ribbon tab that opens the window in panel.py. Windows Python only.

An add-in is usually a DLL inside PowerPoint. This one is a process of its own, which Office allows
as well. So nothing has to be compiled (Windows blocks unsigned programs when Smart App Control is
on), and a crash here does not take PowerPoint and the user's work with it.

``install`` copies this file, addin_texts.py and panel.py to the user's profile, where PowerPoint
starts them; they must not import the rest of the package. Nothing here needs an administrator.
"""

from __future__ import annotations

import json
import os
import queue
import shutil
import sys
import threading
from pathlib import Path

PROG_ID = "ManimStudio.AddIn"
CLASS_ID = "{6E0F7C52-3B7B-4C0E-9C39-0B1D5D1C7A41}"
CLASSES = r"Software\Classes"
OFFICE = rf"Software\Microsoft\Office\PowerPoint\Addins\{PROG_ID}"
FILES = ["__init__.py", "addin.py", "addin_texts.py", "panel.py"]
START = "from manim_studio.addin import serve\n\nserve()\n"
RIBBON = """
<customUI xmlns="http://schemas.microsoft.com/office/2009/07/customui"><ribbon><tabs>
  <tab id="manimStudio" label="Manim Studio"><group id="manimStudioParts" label="{group}">
    <button id="manimStudioSync" size="large" imageMso="Refresh" label="{update}"
      onAction="OnSync" screentip="{update tip}" supertip="{update help}"/>
    <button id="manimStudioPanel" size="large" imageMso="AnimationCustom" label="{list}"
      onAction="OnPanel" screentip="{list tip}" supertip="{list help}"/>
  </group></tab>
</tabs></ribbon></customUI>"""


def install(command: list[str]) -> dict:
    """``command``: how Windows starts manim-studio."""
    folder = _folder()
    (folder / "manim_studio").mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copyfile(Path(__file__).with_name(name), folder / "manim_studio" / name)
    (folder / "start.py").write_text(START, encoding="utf-8")
    settings = folder / "settings.json"
    known = json.loads(settings.read_text(encoding="utf-8")) if settings.exists() else {}
    settings.write_text(json.dumps({**known, "command": command}), encoding="utf-8")

    python = Path(sys.executable).with_name("pythonw.exe")  # without a console window
    _write(rf"{CLASSES}\{PROG_ID}\CLSID", {"": CLASS_ID})
    _write(rf"{CLASSES}\CLSID\{CLASS_ID}\ProgID", {"": PROG_ID})
    _write(rf"{CLASSES}\CLSID\{CLASS_ID}\PythonCOM", {"": "manim_studio.addin.AddIn"})
    server = f'"{python}" "{folder / "start.py"}"'
    _write(rf"{CLASSES}\CLSID\{CLASS_ID}\LocalServer32", {"": server})
    texts = {"FriendlyName": "Manim Studio", "Description": "Manim scenes as parts of a slide"}
    _write(OFFICE, {**texts, "LoadBehavior": 3})  # 3: load when PowerPoint starts
    return {"done": f"installed in {folder}", "warnings": []}


def remove() -> dict:
    """Take away everything that ``install`` and the add-in itself have written."""
    for key in (OFFICE, rf"{CLASSES}\CLSID\{CLASS_ID}", rf"{CLASSES}\{PROG_ID}"):
        _delete(key)
    shutil.rmtree(_folder(), ignore_errors=True)
    # A running PowerPoint still has errors.log open.
    left = [f"{_folder()} is in use; delete it later"] if _folder().exists() else []
    return {"done": "removed", "warnings": left}


def _folder() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / "manim-studio-addin"


def _texts() -> dict[str, str]:
    """For the running add-in, whose settings are next to start.py."""
    from .addin_texts import texts

    settings = Path(sys.argv[0]).with_name("settings.json")
    return texts(json.loads(settings.read_text(encoding="utf-8")))


def _write(key: str, values: dict) -> None:
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
        for name, value in values.items():
            kind = winreg.REG_DWORD if isinstance(value, int) else winreg.REG_SZ
            winreg.SetValueEx(k, name, 0, kind, value)


def _delete(key: str) -> None:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            children = [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
        for child in children:
            _delete(rf"{key}\{child}")
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
    except FileNotFoundError:
        pass


# --- the running add-in, started by PowerPoint ----------------------------------------------------
#
# Two threads. PowerPoint's calls arrive on one, the window lives on the other. They only share a
# queue: Tk crashes if it is used while a call from outside is being handled on its own thread.

_calls: queue.Queue = queue.Queue()  # for the thread of the window, each with the panel


class AddIn:
    """What PowerPoint calls. pywin32 finds the class through the registry."""

    _com_interfaces_ = ["_IDTExtensibility2", "IRibbonExtensibility"]
    _public_methods_ = ["OnSync", "OnPanel", "State", "Press", "Select"]

    def OnConnection(self, application, mode, addin, custom):
        pass  # keep nothing: PowerPoint does not end as long as someone holds on to it

    def OnDisconnection(self, mode, custom):
        import win32api

        win32api.PostQuitMessage(0)

    def OnAddInsUpdate(self, custom):
        pass

    def OnStartupComplete(self, custom):
        pass

    def OnBeginShutdown(self, custom):
        pass

    def GetCustomUI(self, ribbon):
        return RIBBON.format_map(_texts())

    def OnSync(self, control):
        _calls.put(lambda panel: panel.show(then=panel.sync))

    def OnPanel(self, control):
        _calls.put(lambda panel: panel.show())

    # For tests:
    def State(self):
        answer = queue.Queue()
        _calls.put(lambda panel: answer.put(json.dumps(panel.state())))
        return answer.get(timeout=20)

    def Press(self, button):
        _calls.put(lambda panel: panel.buttons[button].invoke())

    def Select(self, part):
        _calls.put(lambda panel: panel.select(part))


def _answer_powerpoint() -> None:
    import pythoncom
    from win32com import universal

    pythoncom.CoInitialize()
    # The interfaces as described by the type libraries that come with Office.
    addins = "{AC0714F2-3D04-11D1-AE7D-00A0C90F26F4}"
    office = "{2DF8D04C-5BFA-101B-BDE5-00AA0044DE52}"
    universal.RegisterInterfaces(addins, 0, 1, 0, ["_IDTExtensibility2"])
    universal.RegisterInterfaces(office, 0, 2, 8, ["IRibbonExtensibility"])
    factory = pythoncom.MakePyFactory(CLASS_ID)
    where, how = pythoncom.CLSCTX_LOCAL_SERVER, pythoncom.REGCLS_MULTIPLEUSE
    registration = pythoncom.CoRegisterClassObject(CLASS_ID, factory, where, how)
    pythoncom.PumpMessages()  # until PostQuitMessage
    pythoncom.CoRevokeClassObject(registration)


def serve() -> None:
    from .panel import Panel

    folder = Path(sys.argv[0]).parent
    sys.stdout = sys.stderr = open(folder / "errors.log", "w", encoding="utf-8", buffering=1)
    com = threading.Thread(target=_answer_powerpoint, daemon=True)
    com.start()
    panel = Panel(folder / "settings.json", _texts())

    def look_for_calls() -> None:
        if not com.is_alive():  # PowerPoint has said goodbye
            panel.close()
            return
        panel.window.after(100, look_for_calls)
        while not _calls.empty():
            _calls.get()(panel)

    def look_for_powerpoint() -> None:
        """It may have crashed, or it was not PowerPoint that started us."""
        if panel.powerpoint.is_running():
            panel.window.after(5000, look_for_powerpoint)
        else:
            panel.close()

    look_for_calls()
    panel.window.after(30_000, look_for_powerpoint)
    panel.window.mainloop()
