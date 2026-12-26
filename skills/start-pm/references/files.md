# Notes, scratch and handing over

A **note** would cost you if a restart lost it. **Scratch** would not. Each has its own home, so the notes
stay few and scratch clears itself.

| File | Home | What clears it |
|---|---|---|
| the brief, `done.md`, a waiting spec, an undo list the brief names | the session's folder | `sweep_husks.py --delete-pm-state`, once the work is settled and idle for 7 days, or after 30 idle days; never while an `open:` line names a file in it. Its `open:` lines move to `open.md` first |
| a handoff the operator asks for | the system's temp folder, as the handoff skill does; the brief stays the durable copy | the PM that takes it over, or the system |
| shots, logs, clones, drafts, probe scripts | your scratchpad | the same sweep, after 3 untouched days, on every system |
| a lane's logs and report | its `{{SCRATCH}}` folder | `lane_close.py`, with the worktree |
| what a lane's tests and builds drop | the system's temp folder, as the system sets it | the test itself; do not count on the system |

## What a line asks of you

- **`WARN size`** names a ceiling passed: brief 150 lines or 16 KB, session folder 1 MB, scratchpad 500 MB. It
  is a nudge. Shorten the brief's live lines, delete spent clones and logs, move scratch out of the folder. A
  brief still over it is a reason to offer the operator a fresh session.
- **`CHECK temp`** names a test or script of the repo that makes temp folders and leaves them. Clearing the
  folders treats the symptom: propose a ticket that makes that file remove what it creates, pass or fail.
- **`LEFT stray`** names a file beside `sessions/`. The operator decides.

## Before you delete a workspace or a chat

An old, quiet workspace can be another PM's home: its chats resume only from that path, and its brief may
say what is not saved yet. "Clean the disk" does not tell you the operator knows that. For each one:

- **Who lives there**: the chats whose `cwd` is that path (`~/.claude/projects/`), by title and last use.
- **Who holds it**: `grep` its path and name in every `sessions/*/brief.md` and in `open.md`. A `kept:`,
  `open:` or "do not remove" line is a hold: settle it first.
- **What exists only there**: unpushed commits, and uncommitted, untracked and ignored files (`.env`, data)
  that no branch at origin holds. Save them, or name them.

Put those three answers in the question itself, one row each. A yes to a question without them is not an ok
for what they would have shown.

## Writing a handoff

The reader has none of this conversation, so every item carries its path, issue, PR or command. In English,
at the home named above, with what the next session needs from your scratchpad copied beside the brief:

- **Goal and state**: repo, branch, commit, what works now
- **Done**: one line each, so it is not redone
- **Open**, in order of priority: state, next concrete action, what blocks it
- **Waiting on the operator**: each decision, with your recommendation
- **Rotate**: leaked secrets, by name only
- **Left in place**: what, where and why
- **Traps**: what cost time and would again
- **Skills to load**

If this session itself began from a handoff, carry over what is still open and delete the old one.

## Handing over

Given `/start-pm continue <path>`, the path is a brief or a handoff:

1. Copy `repo:`, `base:`, the `rules:` and every unsettled line into your own brief. Check each against live
   state as you copy: a line can have been settled since.
2. Leave each line one owner. From a brief: `scripts/trim_brief.py <old brief> --wave --handed-on`. From a
   handoff: delete that one file, and nothing beside it: it sits in the shared temp folder.
3. Ask the questions of `SKILL.md` § 1 and § 2 anew: approvals and models do not carry over.

Done when the old brief holds no `open:` line, or the handoff is gone, and yours holds every line still live.
