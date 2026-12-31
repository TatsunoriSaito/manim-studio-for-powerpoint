# Security

## What this tool runs

`render`, `sync`, `insert` and `figure`, and the buttons of the add-in, **run the Python code that `manim-studio.toml`
names**, with your rights on your computer. There is a time limit, but no sandbox. Treat a project from somebody else
like any other program: read it before you run it. `manim-studio status` shows what a project contains without running
its scenes.

The tool never runs code from a PowerPoint file or from the folder of a rendered part. It opens no network port and
sends nothing over the network. Scenes can do so, because they are programs.

## What your files contain

- Decks: the id of each part, the names of its scene and sections, its size, and a hash. No source code and no paths.
- PowerPoint itself writes the account name of the person who saves a file into it, often an e-mail address. Remove it
  with File > Info > Check for Issues > Inspect Document before you share a deck.
- `manim-studio.json`, next to the figures of a paper, contains relative paths of code and data. It is not needed for a
  submission.

## Supported versions

Only the latest release gets fixes.

## Reporting a vulnerability

Please do not open a public issue. Use **Report a vulnerability** on the
[Security page](https://github.com/TatsunoriSaito/manim-studio-for-powerpoint/security) of the repository. You should
get an answer within two weeks. Examples of what counts:

- code from a deck or a part folder that is run
- a file outside the project that is read or written because of a crafted part folder or project file
- a deck that is damaged, or a presentation that is closed or saved without being asked

That a scene can run any Python code is how the tool works, and is not a vulnerability.
