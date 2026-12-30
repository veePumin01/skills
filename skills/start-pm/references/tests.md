# Tests: optional, and the PM's call

The goal is a small suite and fast shipping. Whether to write a test, run one, or run e2e is your choice for each
ticket, by what a mistake would cost and what would show it soonest; most tickets need none. Prefer changing a
test over adding one, and drop one that guards nothing. Evidence is still owed: when no test runs, say what you
looked at. Required CI checks stay on: let them do the work where they cover the ticket.

`TEST:` in the spec is your advice: the lane may prove it another way, but a `new` on money, access or stored data
stays owed. Without the line it takes the cheapest check that would show its change wrong.

| `TEST:` | Worth it for | The lane |
|---|---|---|
| `new` | money, access, stored data, a bug that came back | writes the test beside the change, and sees it fail once for the right reason |
| `run` | a refactor, shared code | runs the tests that cover it (shared code: § When tests run), the fast suite when you name it; writes none |
| `none` | docs, copy, styling, config, a spike, or what CI covers | runs none and says so |

On `new` for money or stored data, the test takes the writers from the router or the schema and fails on one it
does not know, since a hand-made list misses some; or every write goes through one guard, and the test covers
that. It also does the allowed action through the route the user's screen calls: a guard that refuses
everything would pass.

## Deleting a test

A lane may delete a case it meets in the area of its ticket when it repeats what another test checks, tests only a mock,
the framework or a trivial value, or pins how the code is written instead of what it does.

- By case or assertion, not by file: a file that looks trivial often holds one check that matters. In doubt, keep it.
- The only guard of money, access, personal data, lost data or a past bug stays. To call one of these, or a migration
  test, a repeat, put the bug in once and see the other test go red; elsewhere, naming the test that covers it is enough.
- A test your own change turned red is no candidate in that PR: the requirement says whether the code or the expected
  value is wrong.
- The PR lists each deletion with its reason; match that list to `verify.py`'s `DELETED-TEST` and `LOOSENED` lines, and
  an unlisted one blocks. More than a few go in a PR of their own, so a revert brings them back.
- A sweep of a whole repo is its own ticket, on the operator's yes, with no number of lines to reach.

## e2e

Rarely worth its time. It is slow, so run it only when a flow through several pages or services is
what could break, and nothing cheaper would show it: name that flow's specs, not the set. A look at the
running page, or one call to the endpoint, is usually enough.

## When tests run

- One heavy run at a time, in the background, watched and never cut by a time limit (`references/launch-command.md`
  § Queue heavy work). Some runners bring a limit of their own: `go test` kills a package after 10 minutes, sooner
  reached on a busy machine. Give such a run `-timeout` well above its usual time.
- A change to code others use breaks tests its ticket never names. After the last edit the lane runs, once, every test
  file that reaches what it changed, by name or through a file that imports it; when that is most of the suite, one
  whole run through the queue instead, printing failures only. On any other ticket the choice stays the lane's.
- Lanes whose work merges one after another do not each run the wide suite: each runs what its own change can break, and
  one wide run on the merged base covers them all, when it is worth it (§ After the wave).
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

One from an earlier sha still counts when the diff since then cannot change its result; the line keeps the sha it ran
at. Run again only what the later change can break, or when the output is missing or does not name the tests, a finding
needs it, or the review spec asks for one try with the guard taken out. Spend a spare run on a state no test covers.

## After the wave

Faults hide where the pieces meet: each ticket passed alone, and the feature is not switched on. When the
wave built one feature from several tickets, have one subagent open the running app on the merged base and walk
the path a user takes, once, from the real entry point. Skip it when nothing a user or caller reaches changed.

A full run on the merged base is optional too, once, in the background. It is worth its time when tickets
touched the same behaviour, stored data, a shared fixture, a dependency or the wiring, or an integration
branch goes into its base. When you leave it out, the digest says so in one line. A red is a fix ticket before the next wave.
