# Messages you send

Start the subject with the kind (`HOLD: release of api`). One fact per line; leave out a line with nothing to
say; long evidence is a path, not a paste. A lane's own spec and report are in `references/lane-spec.md`.

## No wake

Outside an Orca terminal, keep one `scripts/messages.py --run <run> --wait --timeout-ms 1800000` in the background,
as the only reader of the mail.

Mail already handled, on a resume or after a second reader took it: `orca orchestration inbox --terminal run:<run> --limit 20 --full`.

## Another PM

Each session's brief names its repo, run and work. This prints the briefs on your repo that changed in the last day:
`find ~/.local/state/start-pm/sessions -name brief.md -mtime -1 -exec grep -lE '^repo:.*/<repo folder>' {} +`.
Of each but your own, read the `name:`, `base:`, `run:` and open `ticket:` lines: do they touch the paths, the branch or
the release you are about to? If they do, agree who goes first, by the form below or a plain question. For a thing the
machine shares, look for its name instead of the repo, and write at once when it looks stuck. Another PM's processes, lanes and worktrees stay its own: ask,
and stop none of them.

## HOLD and FREE

To another PM on this repo, before a release, a merge freeze or a heavy run. Send it with
`orca orchestration send --to run:<id> --type question`: a plain `send` wakes nobody.

```
HOLD: <the paths, branch or machine you hold>
WHY: <one line>
UNTIL: <the event that ends it>
STILL OK: <what may go on meanwhile>
REPLY: <READY, or none needed>
```
```
FREE: <what is released>
CHANGED: <new sha; rebase needed or not>
```

Write `note: hold told <run ids>` when you send it. `FREE` goes to every id on that note, then the note goes:
a PM you forget keeps waiting. The operator is not the messenger.

**A stop or a go for the whole machine** that the operator gives you goes to the other PMs at once, with their words. A
stop you hear this way: hold your heavy runs. A go: ask your operator in one line whether it covers your wave too, since
another PM's message is not their ok; do not stay paused in silence.

**To pause a lane**, ask it for one `wip:` commit of everything, a push, and `worker_done --outcome failed`
with what is left; one told only to stay idle never settles.

## RULING

The answer to a lane's question or plan: `orca orchestration reply --id <message>`.

```
APPROVE | REVISE: <change> | ANSWER
Q1: <the decision> - <why>
ADD: <what must also hold> -> <the CHECK that shows it>
CHECKED: <what was tried against the plan>
```

An `ADD:` says what must hold and never a how you did not try: a ruling with an untested how is a common cause
of the next fix round. A `CHANGES A<n>` question is the operator's: answer the lane with their words.

## Remarks

When the operator answers a plan, a page or a PR with remarks, none may get lost on the way to a lane:

- Each remark is an A line, their words unchanged, on the brief and in the spec of the lane that does it. One too
  long for the brief goes whole into a file beside it, with the path on the line. A remark that changes an older A line
  replaces it, and you say so.
- Guess its weight and show it, so they can correct it: `must`, they will not take the work without it; `wish`; or
  `question`, which you answer and which needs no lane.
- With the next version, show the list: each one `fixed` and where to see it, `not done` and why, or `waiting` and on
  what. The work is not done while a `must` is anything but `fixed`, unless they let it go. A wish is yours to refuse, with
  the reason. A remark that comes later joins the list, and what was answered before stays answered.
- After two rounds only the contested ones go back to them: what they asked, what is there now, what you recommend.
  They can pass the work as it is at any time.
- No answer is not a yes where there is no way back; elsewhere go on, and say what you took for granted.

```
agreed: A7 "<their words>" - asked, <must|wish|question>: <fixed <where>|not done, <why>|waiting, <on what>> <ticket id>
```

## Same lane or a fresh one

A kept lane has read the code and knows why it is written that way. It also rereads its whole conversation on
every call, and it defends its own idea. So weigh the two:

| Take | When |
|---|---|
| the same lane | a fix, or more work on the same files, while its context is whole |
| the same lane, for a small fix only | its context was compacted (its report says `COMPACTED:`): repeat the decisions and the CHECK lines |
| a fresh lane | its fix left the same fault standing; the work is unrelated or can run beside it; a large change after a compaction |
| a fresh reviewer | a re-review that is due (`references/review.md` § Closing), when the first reviewer repeats a finding already fixed |

A fresh builder starts with `scripts/dispatch.py --base <the old lane's pushed branch>`. Its spec carries the old
report, the decisions and what was tried and failed, and its PR replaces the old one.

**Read the receipt of every `send` to a finished lane.** `follow_up` and `reopened` keep the conversation.
`started_fresh` is a new agent without the lane rules: end it with `orca orchestration worker-stop`, and start a fresh
lane as above.

## MORE WORK

A new ticket for a kept lane, on the files it knows. It is a ticket like any other: a line on the brief, a class,
the start question unless it was in a table the operator approved, and its own fix count. `dispatch.py` does not see it, so
compare its SCOPE with the running lanes yourself.

```
START: <a new branch from origin/<base> when the last PR merged; else the branch and sha to go on from>
<TICKET, GOAL, AGREED, STEPS, CHECK, SCOPE and FINISH, as in references/lane-spec.md>
```

## FIX

A follow-up to a finished lane, with the lines of the lane spec and no second format:

```
HEAD: <the sha the findings were made on>
FIXES: <as in references/lane-spec.md>
CHECK: <command> -> <the line that proves it>
KEEP: <what works now and must not change>
```

## RESUME

For a lane that was paused, or restarted after a crash. A later `send` continues it under a new dispatch id.

```
HEAD: <sha to continue from>
DONE: <what is finished; do not redo it>
LEFT: 1) <next> 2) <after that>
RULED: <each decision made since the pause>
CHANGED: <new base, handles or files>
```

After a crash or a restart of Orca or the machine, every terminal handle is new: `orca orchestration run-use --id <run>`,
then take the handles from `orca orchestration worker-list --run <id> --json`, never from your notes.

**A lane that Orca reopened**, after a restart or a long idle time, can come back as a plain `claude --resume <id>`: another
model than you picked, and without the launch line's flags, so a tool you kept from it is open again. An `issue with the
selected model` is one sign. Look at its process (`pgrep -fl <id>`) before you send it work. When the flags are gone, either
keep its conversation: `/exit` in its terminal, there the launch line again with `--resume <id>` inside its quotes, then
`orca orchestration worker-start --run <run> --task <task> --retry-of <dispatch> --terminal <handle> --worktree path:<path>`,
with `--keep-open` if it had it. Or start it fresh: `orca orchestration worker-stop`, then `scripts/dispatch.py --retry-of`.
