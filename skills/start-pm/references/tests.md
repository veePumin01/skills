# Tests: optional, and the PM's call

Writing tests, running them and running e2e are each a choice you make per ticket. What is not a choice is
saying what was not tested. A repo rule that demands more than you would choose is a question for the operator
(SKILL.md, When sources disagree). Required CI checks stay on: let them do the work where they cover the ticket.

`TEST:` in the spec says what you chose. Without the line, the lane picks the cheapest check that would
show its change wrong.

| `TEST:` | Worth it for | The lane |
|---|---|---|
| `new` | money, access, stored data, a bug that came back | writes the failing test first, beside the change |
| `run` | a refactor, shared code | runs the touched tests, writes none |
| `none` | docs, copy, styling, config, a spike, or what CI covers | runs none and says so |

## e2e

Off unless a `CHECK` names it. It is slow, so name it only when a flow through several pages or services is
what could break, and nothing cheaper would show it: name that flow's specs, not the set. A look at the
running page, or one call to the endpoint, is usually enough. Where the
repo's rules demand e2e, ask the operator once whether this work follows that.

## When tests run

- While it edits: the one test that covers the edit, or the one that is red. A set that takes minutes runs
  once, after the last edit and the rebase. One lane ran its e2e set 35 times in 162 minutes (2026-12-24).
- One heavy run at a time, in the background, with a timeout. A run still alive at 20 minutes ends:
  report it, and change something before running it again.
- Three reds in a row is a real red; one red that passes on retry is flaky, and reported.
- A lane's worktree is a fresh checkout: a test that needs a gitignored fixture or `.env` says how to make
  it, and a red from a missing one is the setup's, not the code's.
- A red the base already has rides in the brief as `rules: known red <base sha> <tests>`, so no lane
  rebuilds the base to prove it. In a test the diff touches, it is the lane's to fix.
- Go: `-run '<regex>'` with `-timeout`, leaving the test cache on. Vitest: `vitest related '<file>' --run`.
- A restructured test keeps every assertion and expected value; `verify.py` prints `LOOSENED` on a drop.

## A result holds for its sha

Evidence at the sha under review or merge is not run again by a reviewer or by you: spend that run on a
state no test covers. Run it again when the sha changed, the output is missing or does not name the
tests, or a finding needs it.

## After the wave

Faults hide where the pieces meet: each ticket passed alone, and the feature is not switched on. When the
wave built one feature from several tickets, have one subagent open the running app on the merged base and walk
the path a user takes, once, from the real entry point. Skip it when nothing a user or caller reaches changed.

A test run is optional too, once, in the background. The full suite, or the tickets' `CHECK` commands on the merged base, is
worth its time when tickets touched the same behaviour, or the wave held something that naming tests cannot
see: a migration or stored data, a schema or shared fixture, a dependency bump, router or build wiring, a
deleted route, or an integration branch going into its base. When you leave it out, the digest says so in one
line. A red is a fix ticket before the next wave.
