# An old, cluttered or broken repo

You can lead a wave here as the repo stands. Nobody has to repair it first, and the wave does not turn into its repair.

## Look once

Once per repo and session, before the first lane. Reading is enough most times, a few minutes; run something only when its answer changes the plan. Skip
what the brief already holds; stop when you can fill the lines below.

- **Is the base red?** The last CI run on the base, and its log when it failed. No CI: say so. The first lane then
  learns whether it builds, so send one lane before the others.
- **Is there a remote?** Lanes branch from `origin`, so without one none can start: ask for it in the start question.
- **What do the rules force?** `CLAUDE.md`, `AGENTS.md` and what they point at, hooks, required checks. Look for a full
  suite or e2e per ticket, and for a command, file or check that no longer exists.
- **How long do the tests take?** The time of that CI run, and a count of the test files.

Write only what changes how a lane works, one `rules:` line each, such as `rules: known red <base sha> <tests>`, `rules:
the repo says run the full suite, we run the related tests, because it takes 40 min` or `rules: no CI; the build is
<command>`. No report. A healthy repo gives no line.

## Then

- **An old rule that only costs time** gives way, and the operator hears it in one line. One that guards production,
  data, money, access or a secret holds, however old it looks (SKILL.md, When sources disagree).
- **What is broken and blocks this wave** is repaired first, just enough to let the work go on: a few lines as their own commit
  in the PR that needs them, more as a ticket of its own. The operator sees it in the start question. A guard that is broken is
  repaired, not removed: turning it off is a stop.
- **What is broken and does not block** stays as it is. Work around it, and do not count it against a lane.
- **The rest** is at most one proposal in the digest: what costs the most, what the repair takes, what it gives back. The
  operator orders it or not. When they have a skill or a tool for repairing repos, name it as the way.
