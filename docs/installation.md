# Installation

There are two ways to run the tool. In both, PowerPoint is the normal desktop version for Windows.

| | [Windows only](#windows) | [WSL and Windows](#wsl) |
|---|---|---|
| Manim runs in | Windows | WSL 2 (Linux) |
| Choose it if | you do not use WSL | your research code and tools live in WSL |
| Checked with | Windows 11, Python 3.13, Manim 0.22.1 | Ubuntu on WSL 2, Python 3.12, Manim 0.22.1 |

You need Python 3.11 or later, Manim Community 0.22.1 or later (installed below), and Microsoft PowerPoint. LaTeX is needed only for scenes with `Tex` or `MathTex`.

Use a new environment. An unrelated project on PyPI is called `manim-studio`, and has the same command and the same
module name; the two cannot share an environment. This package is not on PyPI.

<a id="windows"></a>
## Windows

In PowerShell or the command prompt:

```bash
py -m venv manim-env
manim-env\Scripts\activate
pip install "manim-studio-for-powerpoint[render] @ git+https://github.com/TatsunoriSaito/manim-studio-for-powerpoint"
manim-studio doctor
```

This needs [Git](https://git-scm.com/download/win). Without Git, download the source as a ZIP file from GitHub, unpack
it, and run `pip install ".[render]"` in its folder.

<a id="wsl"></a>
## WSL and Windows

Manim runs in WSL. PowerPoint runs in Windows and is controlled by a small Python environment there, which holds only
`pywin32`. Files on both sides work: decks can lie in the WSL home folder or under `/mnt/c`.

**1. The tool and Manim, in WSL.** Manim needs Cairo and Pango, which conda-forge provides:

```bash
conda create -n manim-studio --override-channels -c conda-forge python=3.12 manim matplotlib-base pypdf python-pptx
conda activate manim-studio
pip install "manim-studio-for-powerpoint @ git+https://github.com/TatsunoriSaito/manim-studio-for-powerpoint"
```

`--override-channels` keeps Anaconda's own channel out, which has terms of its own. Without conda, install the
[system packages that Manim asks for](https://docs.manim.community/en/stable/installation/uv.html), and then
`pip install "manim-studio-for-powerpoint[render] @ git+https://github.com/TatsunoriSaito/manim-studio-for-powerpoint"`
in a virtual environment.

**2. Python on the Windows side,** started from WSL:

```bash
WINHOME=$(wslpath "$(cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r')")
(cd "$WINHOME" && py.exe -m venv manim-studio-venv)
"$WINHOME/manim-studio-venv/Scripts/python.exe" -m pip install pywin32
```

The tool finds it in this place. For another place, set the environment variable `MANIM_STUDIO_WINDOWS_PYTHON` to the
path of its `python.exe`.

**3. Check:**

```bash
manim-studio doctor
```

To use the command without activating the environment first:

```bash
mkdir -p ~/.local/bin && ln -s "$(command -v manim-studio)" ~/.local/bin/
```

## LaTeX

`Text` and plots work without LaTeX. `Tex` and `MathTex` need `latex` and `dvisvgm`.

- **Linux and WSL:** `sudo apt install texlive-latex-extra texlive-fonts-extra texlive-plain-generic dvisvgm`
- **Windows:** [MiKTeX or TeX Live](https://docs.manim.community/en/stable/installation/uv.html), as for Manim itself.
  Scenes with formulas have been tested with LaTeX in WSL only.

## The check

```
$ manim-studio doctor
manim-studio-for-powerpoint 0.1.0, Python 3.12.16, WSL
ok        manim: 0.22.1  (for rendering)
ok        LaTeX: /usr/bin/latex  (for Tex and MathTex)
ok        matplotlib: 3.11.2  (for figures for papers)
ok        pypdf: 7.4.2  (for figures for papers)
ok        pywin32: 312, Python 3.13.17  (for insert, sync, preview, addin)
ok        PowerPoint: 16.0.20625.20254 x64  (for insert, sync, preview, addin)
```

It changes nothing and does not start PowerPoint. What is missing is listed with the reason why you may need it.

## Buttons in PowerPoint

Optional. [The add-in](user-guide.md#buttons-in-powerpoint) adds a tab to the ribbon:

```bash
manim-studio addin install
```

## Update and remove

- **Update:** run the `pip install` command again with `--force-reinstall --no-deps`. If you use the add-in, run
  `manim-studio addin install` again.
- **Remove:** `manim-studio addin remove`, then delete the environment, and in Windows the folder
  `%LOCALAPPDATA%\manim-studio-venv` (WSL only). Decks keep working: they do not need the tool.

## If something does not work

| What you see | What to do |
|---|---|
| `manim-studio` starts something else | The other `manim-studio` from PyPI is installed. Use a new environment |
| `no Windows Python` (WSL) | Step 2 above is missing |
| `py.exe` is not found (WSL) | Install Python for Windows from [python.org](https://www.python.org/downloads/windows/) or the Microsoft Store |
| Installing Manim fails with an error about Cairo or Pango (Linux) | Use conda-forge, or install the system packages |
| `Tex and MathTex need LaTeX` | Install LaTeX, or use `Text` instead of `Tex` |

For anything else, please [open an issue](https://github.com/TatsunoriSaito/manim-studio-for-powerpoint/issues) with
the output of `manim-studio doctor`.
