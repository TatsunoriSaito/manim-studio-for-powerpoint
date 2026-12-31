# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
versions follow [Semantic Versioning](https://semver.org); [the roadmap](docs/roadmap.md#versions) says what counts as
the interface.

## [Unreleased]

## [0.1.0] - not released yet

First public release.

### Added

- `insert`, `sync`, `status`, `render` and `preview`: Manim scenes as parts of a PowerPoint deck. Each
  `next_section()` is one click. `sync` renders what has changed and replaces it, and keeps position, size, order,
  effects and triggers.
- `figure` and `latex`: figures for papers as PDF, SVG and PNG, from Manim scenes and Matplotlib functions, in the
  format of 12 venues, with checks for legibility and a record of code and data.
- `addin`: a ribbon tab in PowerPoint, in English and Japanese.
- `doctor`: checks the installation.
- Skills for Claude Code: `manim-studio` for decks, `paper-figures` for papers.
- Runs in WSL 2 with PowerPoint in Windows, and on Windows alone.

### Known limits

- Editing decks needs PowerPoint for Windows.
- With PowerPoint's default settings, about 31 videos play in one slide show
  ([what to do](docs/user-guide.md#many-animations-in-one-deck)).
- Not tested: playback on Mac and on the web, 32-bit Office, presentations on OneDrive, formulas on Windows without WSL.

[Unreleased]: https://github.com/TatsunoriSaito/manim-studio-for-powerpoint/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/TatsunoriSaito/manim-studio-for-powerpoint/releases/tag/v0.1.0
