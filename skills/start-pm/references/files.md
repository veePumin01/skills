# Notes, scratch and handing over

A **note** would cost you if a restart lost it. **Scratch** would not. Each has its own home, so the notes
stay few and scratch clears itself.

| File | Home | What clears it |
|---|---|---|
| the brief, `done.md`, a waiting spec, an undo list the brief names | the session's folder | `sweep_husks.py --delete-pm-state`, once the work is settled and idle for 7 days, or after 30 idle days |
| a handoff the operator asks for | `~/.claude/handoffs/<YYYY-MM-DD>-<repo>-<topic>.md`, with what it needs in a folder of that name | the PM that takes it over |
| shots, logs, clones, drafts, probe scripts | your scratchpad | the same sweep, after 3 untouched days, on every system |
| a lane's logs and report | its `{{SCRATCH}}` folder | `lane_close.py`, with the worktree |
| what a lane's tests and builds drop | the system's temp folder; `lane-settings.json` makes that `/tmp` on macOS and Linux | the test itself, then the system, as below |

Systems differ in what they clear, so count on the sweep and on tests that tidy up:

- **macOS**: `/tmp` after 3 untouched days and at a restart. The per-user `$TMPDIR` under `/var/folders` was seen
  to keep files longer, which is why lanes use `/tmp`.
- **Linux**: `/tmp` after 10 days where systemd's default rule is on; some distributions change it, and a container
  may have none.
- **Windows**: `%TEMP%` has no such rule; Storage Sense clears it only when it is on. Tools there read `TEMP`, so
  `TMPDIR` changes nothing for most of them.

## What a line asks of you

- **`WARN size`** names a ceiling passed: brief 150 lines or 16 KB, session folder 1 MB, scratchpad 500 MB. It
  is a nudge. Shorten the brief's live lines, delete spent clones and logs, move scratch out of the folder. A
  brief still over it is a reason to offer the operator a fresh session.
- **`CHECK temp`** names a test or script of the repo that makes temp folders and leaves them. Clearing the
  folders treats the symptom: propose a ticket that makes that file remove what it creates, pass or fail.
- **`CHECK home`** names something new at the top of the home folder since this session began. If you or a lane
  made it, move it to its home above, or delete it; the rest is the operator's.
- **`LEFT stray`** names a file beside `sessions/`, or a handoff idle for 30 days. The operator decides.

## Handing over

Given `/start-pm continue <path>`, the path is a brief or a handoff:

1. Copy `repo:`, `base:`, the `rules:` and every unsettled line into your own brief. Check each against live
   state as you copy: a line can have been settled since.
2. Leave each line one owner. From a brief: `scripts/trim_brief.py <old brief> --wave --handed-on`. From a
   handoff: delete the file and its folder.
3. Ask the questions of `SKILL.md` § 1 and § 2 anew: approvals and models do not carry over.

Done when the old brief holds no `open:` line, or the handoff is gone, and yours holds every line still live.
