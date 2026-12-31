# Use with AI agents

A talk about your results usually starts in a repository: data, code, a draft. A coding agent can read these, write the
Manim scenes, put them on slides, and look at the result. The tool gives it commands that do not need a mouse, print
JSON, and never save over an open presentation.

The tool itself contains no AI and calls no AI service. Everything runs on your computer. What the agent sends to its
provider depends on the agent.

## Claude Code

The repository contains two Skills, which tell Claude Code when and how to use the tool:

| Skill | For |
|---|---|
| [manim-studio](../skills/manim-studio/SKILL.md) | Decks: making, updating and checking animated slides |
| [paper-figures](../skills/paper-figures/SKILL.md) | Figures for papers |

First [install](installation.md) the tool itself; the Skills only use it. Then, in Claude Code:

```
/plugin install manim-studio --marketplace TatsunoriSaito/manim-studio-for-powerpoint
```

(Before version 2.1.275 of Claude Code: `/plugin marketplace add TatsunoriSaito/manim-studio-for-powerpoint`, and then
`/plugin install manim-studio@manim-studio-for-powerpoint`.)

Or, if you have cloned the repository, link the Skills, so that they follow your copy:

```bash
mkdir -p ~/.claude/skills
ln -s "$PWD/skills/manim-studio" "$PWD/skills/paper-figures" ~/.claude/skills/
```

Then open your research repository and ask in your own words:

> I'll present these results in our seminar. Make about three slides, and show the convergence step by step.

> I have updated results/. Please bring the figures on the slides up to date.

> Draw the architecture of our method for a two-column IEEE paper. I also want to use it in the talk.

The Skills are in English and also work with requests in other languages; Japanese has been tried.

## Other agents

The Skills are Markdown files with instructions, and everything in them is an ordinary command. For an agent that reads
`AGENTS.md` or a similar file, add a line to the file of your repository:

```
To make or update animated PowerPoint slides, follow /path/to/manim-studio-for-powerpoint/skills/manim-studio/SKILL.md
```

This has not been tested with agents other than Claude Code.

## What helps every agent

- `manim-studio status --json` changes nothing and runs no scene. It is a safe first step.
- `manim-studio --help` contains the format of the project file.
- `render` writes a picture of every step to `.manim-studio/parts/<id>/`, and `preview` writes pictures of the slides, so
  that an agent can look at what it has made.
- With `--json`, errors come as `{"error": …, "kind": …}`, and the exit code is not 0.

## What stays with you

- **Agents run code.** Scenes are Python programs, written by the agent and run on your computer. The usual care
  applies.
- **Check the content.** A clean picture can still show a wrong formula or a number from the wrong file. The Skills ask
  the agent to read numbers from your files and to say where they come from.
- **Play the slide show once.** Pictures of slides show neither the clicks nor the movement.
