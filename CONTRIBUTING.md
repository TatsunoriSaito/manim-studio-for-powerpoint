# Contributing

Thank you for looking into this. Reports from computers other than the author's are the most useful contribution right
now: other versions and languages of Office, other fonts, other screens.

## Reporting a problem

Open an issue and include:

- the output of `manim-studio doctor`
- the command and its complete output
- if it is about playback: whether hardware acceleration for the slide show is on, and whether you use Remote Desktop
- if possible, a small scene that shows it. Please do not attach unpublished work or decks with personal data

Security problems: see [SECURITY.md](SECURITY.md).

## Development

```bash
git clone https://github.com/TatsunoriSaito/manim-studio-for-powerpoint
cd manim-studio-for-powerpoint
# Linux and WSL
conda create -n manim-studio --override-channels -c conda-forge python=3.12 manim matplotlib-base pypdf python-pptx
conda activate manim-studio
pip install -e ".[dev]"
# Windows: py -m venv .venv, activate it, then: pip install -e ".[render,dev]"
```

```bash
pytest -m "not powerpoint"                 # needs Manim, but no PowerPoint
pytest -m powerpoint                       # drives the real PowerPoint
ruff check . && ruff format .
```

- Tests that need something that is missing (LaTeX, PowerPoint) are skipped, and say so.
- The PowerPoint tests need desktop PowerPoint for Windows. They are skipped while a presentation is open, so that they
  never touch your work. In WSL, set `MANIM_STUDIO_WINDOWS_PYTHON` first (see [Installation](docs/installation.md)).
- The tests of the add-in use the installed one: run `manim-studio addin install` after changing `addin.py`,
  `addin_texts.py` or `panel.py`.
- GitHub runs the tests without PowerPoint, on Linux and Windows. PowerPoint tests are run by a maintainer before a
  merge. Say in your pull request whether you could run them.

[AGENTS.md](AGENTS.md) explains what each file does, and the traps in PowerPoint and Manim that have already cost
somebody a day. It is written for coding agents and is just as useful for people. The reasons for the design are in the
[architecture](docs/architecture.md).

## Ground rules

- **Measure PowerPoint, do not guess.** If a change relies on how PowerPoint behaves, try it in the real program and
  record the result in the [feasibility study](docs/feasibility-study.md).
- **Do not claim what was not checked,** in the documentation or in messages.
- **Keep the user's deck safe.** Closed files are edited through `open_deck` only, open ones are never saved, and other
  presentations are never closed.
- **Run only code that the project file names.** Never code that comes from a deck or a part folder.
- **Keep it small.** New dependencies and new options need a reason that existing ones cannot serve.
- If the output of `worker.py` changes, raise `freshness.REVISION`. All users then render everything once, so say so in
  the changelog.

## Pull requests

One topic per pull request, with a test for what it fixes or adds, and a line in [CHANGELOG.md](CHANGELOG.md) if users
will notice. For larger changes, please open an issue first. By contributing, you agree that your work is published
under the [MIT licence](LICENSE).

Issues and pull requests are welcome in English and Japanese.
