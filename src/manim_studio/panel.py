"""The add-in's window: the parts of a project and their state in the presentation in front.

It decides nothing itself. Every button runs "manim-studio ... --json" and shows the answer. That
happens in the background, because PowerPoint and this window have to stay responsive while the
tool changes the presentation. Runs in Windows Python; see addin.py.
"""

from __future__ import annotations

import contextlib
import ctypes
import json
import os
import queue
import subprocess
import threading
import time
import tkinter as tk
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tkinter import filedialog, font, messagebox, ttk
from typing import NamedTuple

from .addin_texts import CONFIG

NO_WINDOW = 0x08000000


class Front(NamedTuple):
    """The presentation in front."""

    name: str  # path, web address (OneDrive), or the title if it was never saved
    title: str
    folder: str  # empty if it was never saved
    slide: int | None  # None if no single slide is shown


class PowerPoint:
    """Asks PowerPoint on a thread of its own, so that it cannot block the window for long."""

    def __init__(self):
        import pythoncom

        self._thread = ThreadPoolExecutor(1, initializer=pythoncom.CoInitialize)

    def front(self) -> Front | None:
        return self._ask(_front)

    def is_running(self) -> bool:
        return self._ask(_is_running) is not False  # when in doubt, it is

    def _ask(self, question: Callable):
        try:
            return self._thread.submit(question).result(timeout=10)
        except TimeoutError:
            return None


def _is_running() -> bool:
    import pythoncom
    from win32com.client import GetActiveObject

    try:
        GetActiveObject("PowerPoint.Application")
        return True
    except pythoncom.com_error:
        return False


def _front() -> Front | None:
    import pythoncom
    from win32com.client import GetActiveObject

    try:
        window = GetActiveObject("PowerPoint.Application").ActiveWindow
        deck = window.Presentation
        try:
            slide = window.View.Slide.SlideIndex
        except (pythoncom.com_error, AttributeError):  # e.g. in the slide sorter
            slide = None
        return Front(deck.FullName, deck.Name, deck.Path, slide)
    except (pythoncom.com_error, AttributeError):  # nothing is open, or only for viewing
        return None


def _keep_awake(window: int) -> None:
    """When other programs send messages to a window (to take its picture, for instance), Tk may
    miss its own timers until the next message arrives. So there is always a next message.
    """
    while ctypes.windll.user32.PostMessageW(ctypes.c_void_p(window), 0, 0, 0):
        time.sleep(0.2)


class Tool:
    """One run of the command line. ``events`` gets its progress lines, then its answer."""

    def __init__(self, command: list[str]):
        self.events: queue.Queue[str | dict] = queue.Queue()
        self.process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
            creationflags=NO_WINDOW,
            cwd=os.environ["SYSTEMROOT"],  # exists for WSL as well
            env={**os.environ, "WSL_UTF8": "1"},  # for messages of wsl.exe itself
        )
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        lines: list[str] = []

        def progress() -> None:
            for line in self.process.stderr:
                lines.append(line)
                self.events.put(line.strip())

        reader = threading.Thread(target=progress, daemon=True)
        reader.start()
        output = self.process.stdout.read()
        reader.join()
        self.process.wait()
        try:
            answer = json.loads(output)
        except ValueError:
            text = (output + "".join(lines)).strip()
            answer = {"error": text or "manim-studio ended without an answer", "kind": ""}
        self.events.put(answer)

    def kill(self) -> None:
        """The tool takes this like Ctrl+C: it stops the scenes and leaves the deck alone."""
        command = ["taskkill", "/T", "/F", "/PID", str(self.process.pid)]
        subprocess.run(command, capture_output=True, creationflags=NO_WINDOW)


class Panel:
    def __init__(self, settings: Path, texts: dict[str, str]):
        self.settings_file = settings
        self.texts = texts
        self.powerpoint = PowerPoint()
        self.deck: Front | None = None  # the list below is about this presentation ...
        self.folder: str | None = None  # ... and the project found from this folder,
        self.project: str | None = None  # which the tool calls this
        self.chosen: dict[str, str] = {}  # for presentations that were never saved
        self.tool: Tool | None = None  # running now
        self.stopped = False  # by the user
        self._build()

    def _text(self, name: str, /, **values) -> str:
        return self.texts[name].format(**values)

    # --- the window -----------------------------------------------------------------------------

    def _build(self) -> None:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        self.window = w = tk.Tk(className="ManimStudio")
        w.withdraw()
        w.title("Manim Studio")
        icon = tk.PhotoImage(width=32, height=32)  # "play", instead of Tk's feather
        icon.put("#1F6FB2", to=(0, 0, 32, 32))
        for x in range(10, 25):
            half = (25 - x) * 10 // 15
            icon.put("white", to=(x, 16 - half, x + 1, 16 + half))
        w.iconphoto(True, icon)
        w.protocol("WM_DELETE_WINDOW", w.withdraw)
        w.report_callback_exception = self._unexpected
        for name in ("TkDefaultFont", "TkTextFont", "TkHeadingFont"):
            font.nametofont(name).configure(family=self.texts["font"], size=9)
        line = font.nametofont("TkDefaultFont").metrics("linespace")
        ttk.Style().configure("Treeview", rowheight=round(line * 1.4))
        w.geometry(f"{line * 22}x{line * 30}")
        w.minsize(line * 17, line * 20)
        gap = line // 2

        body = ttk.Frame(w, padding=gap)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(2, weight=1)
        self.title = ttk.Label(body)
        self.title.grid(sticky="w")
        self.link = ttk.Label(body, foreground="#0563C1", cursor="hand2")
        self.link.grid(sticky="w", pady=(0, gap))
        self.link.bind("<Button-1>", lambda event: self.choose())

        columns = {"part": 10, "state": 5, "slides": 5}
        self.parts = ttk.Treeview(
            body, columns=list(columns), show="headings", selectmode="browse", height=5
        )
        for name, width in columns.items():
            self.parts.heading(name, text=self.texts[name], anchor="w")
            self.parts.column(name, width=width * line, minwidth=3 * line)
        self.parts.grid(sticky="nsew")
        self.parts.bind("<<TreeviewSelect>>", lambda event: self._enable())

        row = ttk.Frame(body)
        row.grid(sticky="w", pady=gap)
        self.buttons = {}
        for name in ("sync", "insert", "redraw", "reload"):
            self.buttons[name] = self._button(row, name, getattr(self, name))
            self.buttons[name].pack(side="left", padx=(0, gap // 2))

        self.progress = ttk.Frame(body)
        self.progress.grid(sticky="ew", pady=(0, gap))
        self.progress.columnconfigure(0, weight=1)
        self.step = ttk.Label(self.progress)
        self.step.grid(row=0, column=0, sticky="w")
        self.bar = ttk.Progressbar(self.progress, mode="indeterminate")
        self.bar.grid(row=1, column=0, sticky="ew")
        self.buttons["stop"] = self._button(self.progress, "stop", self.stop)
        self.buttons["stop"].grid(row=0, column=1, rowspan=2, padx=(gap, 0))

        # A text field instead of a label: errors can be long, and are worth copying.
        area = ttk.Frame(body)
        area.grid(sticky="ew")
        self.message = tk.Text(
            area, height=9, width=1, wrap="word", relief="flat", font="TkTextFont"
        )
        bar = ttk.Scrollbar(area, command=self.message.yview)
        self.message.configure(yscrollcommand=bar.set, state="disabled")
        bar.pack(side="right", fill="y")
        self.message.pack(side="left", fill="both", expand=True)

        w.update_idletasks()
        threading.Thread(target=_keep_awake, args=[int(w.wm_frame(), 16)], daemon=True).start()
        # Later, because a click on a button comes with the focus and should count first.
        w.bind("<FocusIn>", lambda event: event.widget is w and w.after(300, self._look_again))
        self._fill(None)

    def _button(self, parent: tk.Widget, name: str, action: Callable) -> ttk.Button:
        text = self.texts[name]
        width = sum(1 if c.isascii() else 2 for c in text) + 1
        return ttk.Button(parent, text=text, command=action, width=width)

    def show(self, then: Callable[[], None] | None = None) -> None:
        import win32gui

        if self.window.state() == "withdrawn":
            with contextlib.suppress(win32gui.error):  # no window is in front, or it just closed
                powerpoint = win32gui.GetForegroundWindow()
                if win32gui.GetClassName(powerpoint) == "PPTFrameClass":
                    left, top, right, bottom = win32gui.GetWindowRect(powerpoint)
                    self.window.update_idletasks()
                    x = max(left, right - self.window.winfo_reqwidth() - (bottom - top) // 20)
                    self.window.geometry(f"+{x}+{top + (bottom - top) // 5}")
            self.window.deiconify()
            self._stay_with_powerpoint()
        if then:
            then()
        else:
            self.reload()

    def _stay_with_powerpoint(self) -> None:
        """Above PowerPoint's windows, but neither above other programs nor above a slide show."""
        import win32con as c
        import win32gui

        if self.window.state() == "withdrawn":
            return
        self.window.after(300, self._stay_with_powerpoint)
        me, active = int(self.window.wm_frame(), 16), win32gui.GetForegroundWindow()
        flags = c.SWP_NOMOVE | c.SWP_NOSIZE | c.SWP_NOACTIVATE
        on_top = win32gui.GetWindowLong(me, c.GWL_EXSTYLE) & c.WS_EX_TOPMOST
        with contextlib.suppress(win32gui.error):  # the window in front can close at any time
            if active and win32gui.GetClassName(active) == "PPTFrameClass":
                if not on_top:
                    win32gui.SetWindowPos(me, c.HWND_TOPMOST, 0, 0, 0, 0, flags)
            elif on_top and active and active != me:
                win32gui.SetWindowPos(me, c.HWND_NOTOPMOST, 0, 0, 0, 0, flags)
                win32gui.SetWindowPos(me, active, 0, 0, 0, 0, flags)  # just below it

    def close(self) -> None:
        if self.tool:
            self.tool.kill()
        self.window.destroy()

    def _unexpected(self, kind, error, trace) -> None:
        import traceback

        traceback.print_exception(kind, error, trace)  # into errors.log
        self._say(self._text("error", text=error))

    # --- what the buttons do --------------------------------------------------------------------

    def reload(self) -> None:
        self._look()

    def sync(self) -> None:
        self._with_project(lambda: self._change("sync"))

    def redraw(self) -> None:
        if part := self._selected():
            self._with_project(lambda: self._change("sync", "--force", part))

    def insert(self) -> None:
        if not (part := self._selected()):
            return

        def go() -> None:
            now = self.powerpoint.front()
            if now is None or now.slide is None:
                self._say(self.texts["no slide"])
            else:
                self._change("insert", part, "--slide", str(now.slide))

        self._with_project(go)

    def stop(self) -> None:
        if self.tool:
            self.stopped = True
            self.tool.kill()

    def choose(self) -> None:
        deck = self.powerpoint.front()
        if self.tool or not deck:
            return
        file = filedialog.askopenfilename(
            parent=self.window,
            title=self._text("choose for", deck=deck.title),
            filetypes=[(CONFIG, CONFIG)],
            initialdir=self._folder_of(deck),
        )
        if not file:
            return
        folder = str(Path(file).parent)
        if deck.folder:  # remembered on this computer, never in the presentation
            settings = self._settings()
            self._save(
                {**settings, "projects": {**settings.get("projects", {}), deck.name: folder}}
            )
        else:
            self.chosen[deck.name] = folder
        self.reload()

    def select(self, part: str) -> None:
        self.parts.selection_set([i for i in self.parts.get_children() if i == part])
        self._enable()

    # --- calling the tool -----------------------------------------------------------------------

    def _settings(self) -> dict:
        return json.loads(self.settings_file.read_text(encoding="utf-8"))

    def _save(self, settings: dict) -> None:
        self.settings_file.write_text(json.dumps(settings), encoding="utf-8")

    def _folder_of(self, deck: Front) -> str | None:
        known = self.chosen.get(deck.name) or self._settings().get("projects", {}).get(deck.name)
        beside = deck.folder if "://" not in deck.folder else None  # OneDrive: a web address
        return known or beside or None

    def _look_again(self) -> None:
        """The user may have turned to another presentation."""
        now = self.powerpoint.front()
        if not self.tool and now and (self.deck is None or now.name != self.deck.name):
            self.reload()

    def _look(self, then: Callable[[], None] | None = None) -> None:
        """Bring the list up to date and then, if that worked, do something else."""
        if self.tool:
            return
        self.deck, self.project = self.powerpoint.front(), None
        self.folder = self._folder_of(self.deck) if self.deck else None
        if self.folder is None:
            self._fill(None)
            self._say(self.texts["no project" if self.deck else "no deck"])
            return

        def done(status: dict) -> None:
            self._fill(status)
            if error := self._error(status):
                self._say(error)
                return
            self.project = status["project"]
            self._say("\n\n".join(status["warnings"]))
            if then:
                then()

        self._run(["status"], self.texts["looking"], done)

    def _with_project(self, action: Callable[[], None]) -> None:
        now = self.powerpoint.front()
        same = now and self.deck and now.name == self.deck.name and self.project
        if same:
            self._if_trusted(action)
        else:
            self._look(then=lambda: self._if_trusted(action))

    def _if_trusted(self, action: Callable[[], None]) -> None:
        """Rendering runs the project's code, which may have come along with a presentation."""
        settings = self._settings()
        trusted = settings.get("trusted", [])
        if self.project not in trusted:
            if not messagebox.askyesno(
                "Manim Studio",
                self._text("trust", project=self.project),
                icon="warning",
                default="no",
                parent=self.window,
            ):
                return
            self._save({**settings, "trusted": [*trusted, self.project]})
        action()

    def _change(self, *command: str) -> None:
        def done(result: dict) -> None:
            if error := self._error(result):
                self._look(then=lambda: self._say(error))
                return
            if command[0] == "insert":
                text = self._text("inserted", part=result["part"], slide=result["slide"])
            elif updated := result["updated"]:
                places = [self._text("place", part=r["part"], slide=r["slide"]) for r in updated]
                text = self._text("replaced", places=self.texts["and"].join(places))
            else:
                text = self.texts["nothing"]
            notes = [self.texts["unsaved"]] if result["unsaved"] else []
            notes += [self._text("warning", text=warning) for warning in result["warnings"]]
            text = "\n\n".join([text, *notes])
            self._look(then=lambda: self._say(text))

        self._run(list(command), self.texts["preparing"], done)

    def _run(self, command: list[str], first_step: str, done: Callable[[dict], None]) -> None:
        if self.tool:
            return
        place = ["--json", "--project", self.folder, "--open", self.deck.name]
        self._say("")
        self.stopped = False
        try:
            self.tool = Tool([*self._settings()["command"], *command, *place])
        except OSError as e:
            self._say(self._text("error", text=e))
            return
        self.step.configure(text=first_step)
        self._enable()
        self._wait(self.tool, done)

    def _wait(self, tool: Tool, done: Callable[[dict], None]) -> None:
        while not tool.events.empty():
            event = tool.events.get()
            if isinstance(event, dict):
                self.tool = None
                self._enable()
                if self.stopped:
                    self._say(self.texts["stopped"])
                else:
                    done(event)
                return
            if event.startswith("rendering "):
                self.step.configure(text=self._text("rendering", part=event.split()[1]))
            elif event.startswith("updating "):
                self.step.configure(text=self.texts["applying"])
                self.buttons["stop"].state(["disabled"])  # half a change is worse than a second
        self.window.after(100, self._wait, tool, done)

    def _error(self, result: dict) -> str | None:
        if "error" not in result:
            return None
        if result["kind"] == "ProjectError" and result["error"].startswith(f"no {CONFIG}"):
            return self.texts["not beside"]
        return self._text("error", text=result["error"])

    # --- showing --------------------------------------------------------------------------------

    def _fill(self, status: dict | None) -> None:
        selected = self._selected()
        self.parts.delete(*self.parts.get_children())
        ok = status is not None and "error" not in status
        for part in status["parts"] if ok else []:
            slides, state = part.get("slides"), ""
            if slides is not None:
                name = "out of date" if part["update_needed"] else "up to date"
                state = self.texts[name if slides else "not placed"]
            places = ", ".join(map(str, dict.fromkeys(slides or [])))
            self.parts.insert("", "end", part["part"], values=(part["part"], state, places))
        if selected:
            self.select(selected)
        self.title.configure(text=self.deck.title if self.deck else "")
        name = Path(status["project"]).name if ok else None
        self.link.configure(text=self._text("project", name=name) if ok else self.texts["choose"])
        self._enable()

    def _selected(self) -> str | None:
        return next(iter(self.parts.selection()), None)

    def _say(self, text: str) -> None:
        self.message.configure(state="normal")
        self.message.delete("1.0", "end")
        self.message.insert("1.0", text)
        self.message.see("end")  # where Python says what went wrong
        self.message.configure(state="disabled")

    def _enable(self) -> None:
        idle = self.tool is None
        possible = {
            "sync": idle and bool(self.parts.get_children()),
            "insert": idle and bool(self._selected()),
            "redraw": idle and bool(self._selected()),
            "reload": idle,
            "stop": not idle,
        }
        for name, enabled in possible.items():
            self.buttons[name].state(["!disabled" if enabled else "disabled"])
        if idle:
            self.bar.stop()
            self.progress.grid_remove()
        else:
            self.progress.grid()
            self.bar.start()

    def state(self) -> dict:
        """What the user sees, for tests."""
        return {
            "busy": self.tool is not None,
            "deck": self.title.cget("text"),
            "project": self.link.cget("text"),
            "parts": [list(self.parts.item(i, "values")) for i in self.parts.get_children()],
            "step": self.step.cget("text"),
            "message": self.message.get("1.0", "end").strip(),
            "enabled": [n for n, b in self.buttons.items() if not b.instate(["disabled"])],
        }
