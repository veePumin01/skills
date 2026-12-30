# The launch command

`launch.<job>` starts one lane of that job and carries its model. `dispatch.py` takes it from this
session's brief only; the machine file holds what to suggest.

## The operator's own command

Everyone opens Claude Code their own way, usually through a shortcut they named themselves (`hro`, `occ`,
anything) that points it at Ollama cloud with their key. The kit knows no name. With no launch line on
this machine, ask: "Which command do you type to open Claude Code, and how do you give it a model?" Then
record what starts it from a fresh terminal:

| The shortcut is | Launch line |
|---|---|
| a program, script or `.cmd` on the `PATH` | `occ --model <m>` |
| a zsh or bash function or alias | `zsh -ic 'occ --model <m>'`, `bash -ic 'occ --model <m>'` |
| a PowerShell function in the profile | `powershell -Command "occ --model <m>"` |
| none: the Ollama app, signed in | `ollama launch claude --model <m>:cloud --yes` |
| none: a Claude subscription | `claude --model <m>` |

`occ` stands for their name, and the flags are whatever their shortcut takes; one with a fixed model needs
none. With no shortcut yet, offer `references/shortcut-example.md`.

Prove a new line once before saving it: run it with `-p "reply with ok"` added, in a fresh shell. Two things
it must also do, which you ask about or see in the shortcut's text, never by printing a key:

- **Subagents use the same model.** It sets `ANTHROPIC_DEFAULT_OPUS_MODEL`, `ANTHROPIC_DEFAULT_SONNET_MODEL`,
  `ANTHROPIC_DEFAULT_HAIKU_MODEL` and `CLAUDE_CODE_SUBAGENT_MODEL`, or `ollama launch` does it. Without
  them a subagent asks Ollama for a Claude model and fails.
- **Lanes do not sit at permission prompts.** Ask which permission mode the operator wants for lanes, and
  add it when the shortcut has none. Add `--settings <absolute path of this skill>/lane-settings.json`
  too: it turns a call that would wait on a prompt into a refusal, so the lane rewrites the command and
  goes on. Claude Code asks even in bypass mode when it cannot read a shell line for certain. Keep it on
  lane lines only: in `~/.claude/settings.json` it would refuse your own prompts as well. Needs Claude
  Code 2.1.319.

## Queue heavy work

Lanes and the PM start their heavy commands through `scripts/gate.py -- <command>`, which lets one run per four
CPU cores (1 to 4) and holds the rest until a slot is free. `dispatch.py` tells each lane; you start your own
that way. A `load.gate:` line in `~/.claude/start-pm.md` changes the command for both:

- `load.gate: off`: no queue.
- `load.gate: <command> --`: this machine's own queue, where other tools wait too. It must pass on the exit
  code of what it runs; `{lane}` in it becomes the lane's name; for your own run, write `pm`. When the program is not
  installed, `dispatch.py` warns and gives the lane `gate.py`; use that for your own runs too.

One suite can use every core, so on a small machine one slot is often faster than two. Every caller uses the
same number of slots: change it when the queue is empty, and tell the lanes that run.

Beside a run of your own that may take over 10 minutes, start `scripts/watch.py`: it wakes you when the run looks
stuck, and stops nothing. The lanes have the same rule.

## When a lane compacts

Every call rereads the lane's whole context, and `ollama launch` lets a 1M model fill nearly all of it.
So `dispatch.py` starts a lane whose `--model` is not a Claude one at the operator's own auto-compact
window: the number they saved for the model you run on, else 400k, which is Claude Code's `auto`. It sets
the variable for that lane only, and their settings stay as they are. For another size, write
`CLAUDE_CODE_AUTO_COMPACT_WINDOW=<tokens>` in the launch line; it wins, and over `--autocompact` too.

## Switching a running lane's model

When the operator asks for it: type `/model <id>` in the lane's terminal and answer `1` (an empty Enter does
nothing). It keeps its context. This also saves `model` in `~/.claude/settings.json` as the default of every
new session, so note that key before and put it back at once.

## Per session

Ask one question for all three, in the same `AskUserQuestion` call as the start question, in the operator's
language: **Builder** (`launch.build`), **Reviewer** (`launch.review`), **Risk reviewer**
(`launch.review.risk`). The first option is the machine file's three lines, its label the three models and its
description the full commands; the next ones are other sets that make sense, and the last says "change one",
after which you ask for that one only. With no lines saved, ask for each. Another session's brief, a continued
plan or a request that is already clear answers nothing here. Write the three
answers to the brief; they hold for this session, a compaction and a resume included. When a pick differs
from the machine file, save the whole picked command as that line, keeping its lane flags (`--settings`,
permission mode, blocked tools); prove a command this machine has not run first. Say in the question that
a different pick becomes the next session's suggestion; one the operator calls a one-off stays in this
brief only. In away mode, for a model not yet picked, write the machine file's line plus an `open:` line
saying so, and name it in the digest.

Model names change: take them from the operator, the machine file or the
[cloud model list](https://ollama.com/search?c=cloud), and pick one that supports tools.
