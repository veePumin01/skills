# Messages you send

Start the subject with the kind (`HOLD: release of api`). One fact per line; leave out a line with nothing to
say; long evidence is a path, not a paste. A lane's own spec and report are in `references/lane-spec.md`.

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
Read the lane's model before you send: a lane that Orca reopened can run on another model than you picked. Only
when it does, end it with `orca orchestration worker-stop` and start it again with `scripts/dispatch.py --retry-of`.
