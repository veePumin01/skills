# Tests: the touched ones by name, the full suite where the repo asks

The repo's own test rules win. Pick a depth per ticket:

| `TEST:` | When | The lane |
|---|---|---|
| `new` | new behaviour, a bug fix, money, access or data | writes the failing test first, beside the change |
| `run` | refactor, layout, config, rename | runs the touched tests, writes none |
| `none` | docs, copy, styling, a spike | writes none and says so |

## What a lane runs

Defaults: a spec may say otherwise, with its reason.

- Tests in changed test files, and tests that name a changed symbol. The compile or type check runs once,
  whole. A test that cannot fail on this diff proves nothing.
- While it edits: the one test that covers the edit, or the one that is red. A set that takes minutes, e2e
  above all, runs once whole after the last edit and the rebase, and once more after a fix round's last
  edit. One lane ran its e2e set 35 times in 162 minutes (2026-12-24).
- e2e proves a flow a user or a caller goes through. Name the specs of the touched flow in a `CHECK`; a new
  spec is for a flow that has none, and a rule inside one function gets a unit test.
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

## The full suite

The repo's rules say when it runs. Where they ask for it, run it once on the merged base, in the
background, 60 minutes at most, with no builder live. Where they do not, run the repo's own check command
and the related tests, and name the suites that did not run in the digest, above all when the wave held
one of these, which naming tests cannot see:

- a migration, stored data, or an index or storage change
- a golden or schema file, a shared fixture or a test helper
- a dependency bump
- router, hook or build wiring
- a deleted source file, route or handler
- an integration branch going into its base, or a production deploy

A red is a fix ticket before the next wave.

A wave that merged two or more code tickets also gets one subagent that reruns every ticket's `CHECK`
commands on the merged base, because until then each ticket was only proved on its own branch. Where the repo
has e2e, that run includes the specs of the flows the wave touched, once for the wave.
