# The lane spec

A lane knows only its spec and the ticket it names. Write what it must deliver, what is already decided
and how it proves the result; leave the method to the lane and the skill named.

## Sending it

Write the spec with your file tool to `~/.local/state/start-pm/sessions/$CLAUDE_CODE_SESSION_ID/spec-<lane>.md`:

```
scripts/dispatch.py --name <lane> --repo <repo> --base <base> --job <build|review|review.risk> \
  --run <run> --title <title> --spec-file <the spec file> [--issue <n>] [--keep-open] \
  [--allow-overlap "<reason>"]
scripts/dispatch.py --retry-of <dispatch> --task <task> --worktree <path> --job <job> --run <run>
```

Orca then holds the one copy (`orca orchestration brief --dispatch <id>`).

## The template

Drop a line the ticket does not need. `dispatch.py` appends the lines every lane carries, `BAR:` to
`REPORT:`, from `lane-rules.md` beside `SKILL.md`. A spec that writes one of them itself replaces that one
only, and `STOPS:` always goes along.

```
TICKET: <path, issue link or the text itself>
GOAL: <one sentence: the rule that holds on every path when this lane is done, not the files that change>
AGREED: <this ticket's A lines word for word, and the source they come from, as a link or path. A lane that
must differ from one asks first: `CHANGES A3: <why>`>
START: <the files, docs or past PR to read first, so the lane does not search for them>
VERSIONS: <each library this ticket leans on, at its lockfile version, or the target version
when the ticket changes it; read the docs of that version>
DECISIONS: <choices already made, each with its reason; they win over the ticket. One that changes what a user
sees or does is an A line first, so the operator has seen it. The operator's are copied word for word, not
shortened: the lane never saw your conversation>
NOT THIS: <work a reader may expect here that belongs to another ticket>
FIXES: <fix round only: each open finding with its command, the class of fault it is one case of, the cause of any that failed
before, and what must hold after the fix; the how is the lane's. Run the command first; if it does not fail, change nothing
for it and report the output. If it does, fix the other cases of the class inside SCOPE in this round, and send
the PM the rest as a `RISK:`. A rule for a class gets one table CHECK over every member and state>
CHECKPOINT: plan        <- ask tickets only, with § Plan checkpoint copied in
TEST: <new|run|none>    <- optional, references/tests.md; on new, the CHECK lines are the agreed test seams
CASES: <optional, for a ticket with a rule and no plan checkpoint: each state you already know matters -> what
happens then. Settled here, a review does not find them one round at a time>
STEPS: Call the Skill tool: <a skill you chose for this ticket; one line each, in order; or `STEPS: none - <why>`>
RULES: <the brief's rules: lines>
CHECK: <command> -> <the printed line that proves one criterion>    <- as many as the ticket is worth
SCOPE:
<each file or directory this lane owns, one per line; a directory ends in /;
a name with a space, or a bare one such as `LICENSE`, goes in backticks>

FINISH: Commit on your branch, rebase onto the base once, push and open a ready PR with `--base <base>`
<with `Closes #<n>` or `Part of #<n>` in its body, when the ticket is an issue>
<and `--label <the labels references/tracker.md gives this PR>`>; the PM merges.
```

Real customer data and secrets never go into a spec: invent the sample, and name where a secret lives.

The PR template's danger part repeats the report's `DANGER:` line. A two-way door can be
undone by a revert; a one-way door cannot (data, a message sent, a published contract).

A `CHECK` is for a criterion whose failure would cost something; the lane answers the others in a sentence.
The cheapest one that would show the change wrong is enough (`references/tests.md`); when one run contains another, keep
one. A lockfile a lane
changes is always in its SCOPE. Replacing something removes the old one with its callers, tests and docs; a `CHECK` can prove it gone (`git grep '<old key>'` -> exit=1).

## Plan checkpoint

Copy this into an ask ticket's spec:

```
Read the ticket and the code it touches. Before any edit, send `orca orchestration ask --question` with
the lines below, then end your turn. Start on APPROVE. On REVISE, change the plan or argue your case
with evidence, and send it again. A point the PM has ruled on twice is settled.
PLAN: <the approach, at most five lines>
TOUCHES: <what you expect to touch>
PATHS: <each place that reads, writes, copies, logs or exports what this ticket governs, and each test that
asserts the old behaviour> - <covered | needs the PM, and why>; found with <the search you ran>
STATES: <each state the rule must hold in: another user, closed, zero, empty, late, repeated, failed, and
those only this code has> - <what happens then>
RISKS: <what could break> - <the fact that makes it safe> - <how you checked that fact>
QUESTIONS: <what the ticket leaves open, or none>
```

Try to break the plan before you approve it. By default a fresh subagent does that, with the ticket, the plan
and the lane's worktree as its folder:

```
Read only. Find what this plan gets wrong: a place PATHS leaves out or wrongly calls covered, a state
STATES leaves out, an assumption the code contradicts, a part the ticket does not need. For each risk, name the
smallest change that removes it. Check each against the code, not the plan's word.
Report each as <file:line> <what goes wrong, for whom>, or "nothing found" and what you checked.
```

Rule on each finding: one that holds goes back in `REVISE`, one you reject gets a `note:`. After a `REVISE`,
test only what changed. In place of a third `REVISE`, send `APPROVE` with what is missing as an `ADD:`, or split a
ticket that is too big; the operator settles a point that is theirs. When a plan touches a file or two, you may read the code behind PATHS and STATES
yourself instead. The `APPROVE` says what was checked. When you do
prescribe the how of a fix on an ask ticket, it is a plan too: try to break it before it goes out.
