---
name: open
description: >-
  Open work of this session, checked live. Use when the operator says สรุปงานค้าง, or asks what is left or
  whether the session can close. Not for a report of work done on a date.
---
# What is still open?

Read-only: nothing is closed, merged or deleted here. Answer from **live state**: a brief, a memory or a
summary can say merged while the PR is open.

1. **Run `python3 "${CLAUDE_SKILL_DIR}/../../scripts/closing.py"`** when this session has a PM brief. Each line it prints is open
   work; `UNKNOWN` is a source to ask again, not a pass. Without a brief it says so, and step 2 is the whole
   check.
2. **Check what it cannot see.** Reread the session, compacted parts included, then ask the live source of each:
   - every request the operator made: done, partly done or never started
   - every question you asked that they have not answered
   - in each repo you touched: uncommitted files, unpushed commits, stashes, worktrees, open PRs and their CI
   - your own subagents, background commands, schedules, servers, containers and browser tabs
   - test records, temporary access and cloud resources that you or a lane's `CLEAN:` line named
   - a secret seen in a chat, log or file, still to rotate
   - work promised for later, with a date or a trigger: it needs an issue, because no session will remember

   Another session's work stays out, unless the operator asks for all of it.
3. **Answer** in the operator's language, in this order, leaving out an empty part. Say what each item is in
   plain words; a number or a branch name alone tells them nothing.
   - **Waiting on you**: each decision, with your recommendation
   - **Still running**: what, and what ends it
   - **Left for later**: the issue, or the `open:` line a fresh session continues from
   - **Not checked**: each source that did not answer
   - **Can this session close?** Yes; or no, and the one thing that must happen first. Work that only waits on
     the operator or on a date does not hold a session open once it is written down.

Done when every item above was looked up in this turn and is in the answer, finished, or named as not checked.
