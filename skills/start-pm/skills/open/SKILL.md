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
   work, except that `SETTLE` is a landed ticket whose line only needs its state written; `UNKNOWN` is a source to ask again, not a pass. Without a brief it says so, and step 2 is the whole
   check.
2. **Check what it cannot see.** Reread the session, compacted parts included, then ask the live source of each:
   - every request the operator made: done, with what shows it (a merged sha, a run, the page seen); done but not
     proven; partly done; never started
   - every question you asked that they have not answered
   - in each repo you touched: uncommitted files, unpushed commits, stashes, worktrees, open PRs and their CI
   - your own subagents, background commands, schedules, servers, containers and browser tabs
   - test records, temporary access and cloud resources that you or a lane's `LEFT:` line named
   - a secret seen in a chat, log or file, still to rotate
   - this repo's lines in `~/.local/state/start-pm/open.md`, left by swept sessions
   - work promised for later, with a date or a trigger: it needs an issue, because no session will remember

   Another session's work stays out, unless the operator asks for all of it.
3. **Answer** in the operator's language, headings included, in the shape below.

```md
**Can this session close? <Yes | No: the one thing that must happen first>**

**Waiting on you**
1. **<the decision, in plain words>**: <what it changes for you>. I suggest <choice>. <link or command>

**Still running**
- <what>: ends when <event>

**Left for later**
- <what>: starts at <date or trigger>. <issue, or where it is written down>

**Not checked**: <source>, <why>
```

- Leave out a heading with nothing under it. With nothing open at all, the first line and what you checked are
  the whole answer.
- Number the decisions, one each, so that "1 yes, 2 delete" answers them. Most urgent first; a secret
  to rotate, by name, comes before the rest.
- One or two lines an item. Say what it is before its number, branch or file name: the reader has not followed
  the work. Many small items of one kind are one line with a count, and what was
  checked and clean is one line at the end.
- Work that waits only on the operator or on a date does not hold a session open once it is written down.

Done when every item above was looked up in this turn and is in the answer, finished, or named as not checked.
