# Tests: optional, and the PM's call

The goal is a small suite and fast shipping. Whether to write a test, run one, or run e2e is your choice for each
ticket, by what a mistake would cost and what would show it soonest; most tickets need none. Prefer changing a
test over adding one, and drop one that guards nothing. Evidence is still owed: when no test runs, say what you
looked at. A repo rule that demands more than you would choose is a question for the operator (SKILL.md, When
sources disagree). Required CI checks stay on: let them do the work where they cover the ticket.

`TEST:` in the spec says what you chose. Without the line, the lane picks the cheapest check that would
show its change wrong.

| `TEST:` | Worth it for | The lane |
|---|---|---|
| `new` | money, access, stored data, a bug that came back | writes the test beside the change, and sees it fail once for the right reason |
| `run` | a refactor, shared code | runs the tests that cover it, the fast suite when you name it; writes none |
| `none` | docs, copy, styling, config, a spike, or what CI covers | runs none and says so |

On `new` for money or stored data, the test takes the writers from the router or the schema and fails on one it
does not know, since a hand-made list misses some; or every write goes through one guard, and the test covers
that. It also does the allowed action through the route the user's screen calls: a guard that refuses
everything would pass.

## e2e

Off unless a `CHECK` names it. It is slow, so name it only when a flow through several pages or services is
what could break, and nothing cheaper would show it: name that flow's specs, not the set. A look at the
running page, or one call to the endpoint, is usually enough.

## When tests run

- While it edits: the one test that covers the edit, or the one that is red. A set that takes minutes runs
  once, after the last edit and the rebase, and only when you asked for it.
- One heavy run at a time, in the background, with a timeout. A run still alive at 20 minutes, not counting
  a wait in a `GATE:` queue, ends: report it, and change something before running it again.
- Three reds in a row is a real red; one red that passes on retry is flaky, and reported.
- A lane's worktree is a fresh checkout: a test that needs a gitignored fixture or `.env` says how to make
  it, and a red from a missing one is the setup's, not the code's.
- A red the base already has rides in the brief as `rules: known red <base sha> <tests>`, so no lane
  rebuilds the base to prove it. In a test the diff touches, it is the lane's to fix.
- A restructured test keeps every assertion and expected value; `verify.py` prints `LOOSENED` on a drop.

## What a CHECK reads

| State | When | Then |
|---|---|---|
| `PASS` | it ran, printed the line, and nothing it covers changed since | counts as passed; nothing else does |
| `FAIL` | it ran and did not | a fix |
| `NOT RUN` | not started, cut off (exit 130, 143 or none), or no CI job runs it | run it, or name it in the digest |
| `FLAKY` | one sha, different results | find the cause or prove the criterion another way; a green retry is no `PASS` |
| `BASE RED` | it fails on the base too | a `rules: known red` line, and another check for this criterion |

## A result holds until its code changes

A `PASS` is not run again by a reviewer or by you: spend that run on a state no test covers. One from an earlier
sha still counts when the diff since then cannot change its result; the line keeps the sha it ran at. Run
again only what the later change can break, or when the output is missing or does not name the tests, a finding
needs it, or the review spec asks for one try with the guard taken out.

## After the wave

Faults hide where the pieces meet: each ticket passed alone, and the feature is not switched on. When the
wave built one feature from several tickets, have one subagent open the running app on the merged base and walk
the path a user takes, once, from the real entry point. Skip it when nothing a user or caller reaches changed.

A full run on the merged base is optional too, once, in the background. It is worth its time when tickets
touched the same behaviour, stored data, a shared fixture, a dependency or the wiring, or an integration
branch goes into its base. When you leave it out, the digest says so in one line. A red is a fix ticket before the next wave.
