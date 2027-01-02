# The lane spec

A lane knows only its spec and the ticket it names. Write what it must deliver, what is already decided
and how it proves the result; leave the method to the lane and the skill named.

## Sending it

Write the spec with your file tool to `~/.local/state/start-pm/sessions/$CLAUDE_CODE_SESSION_ID/spec-<lane>.md`:

```
scripts/dispatch.py --name <lane> ...   # the whole line: SKILL.md § 3
scripts/dispatch.py --retry-of <dispatch> --task <task> --worktree <path> --job <job> --run <run>
```

Your file stays and can be the review's `--ticket`. What the lane got, its rules included, is in Orca:
`orca orchestration brief --dispatch <id>`.

## The template

Drop a line the ticket does not need. `dispatch.py` appends the lines every lane carries, `BAR:` to
`REPORT:`, from `lane-rules.md` beside `SKILL.md`. A spec that writes one of them itself replaces that one
only, and `STOPS:` always goes along.

```
TICKET: <path, issue link or the text itself>
GOAL: <one sentence: the rule that holds on every path when this lane is done, not the files that change>
AGREED: <this ticket's A lines word for word, and the source they come from, as a link or path. A lane that
must differ from one asks first: `CHANGES A3: <why>`>
START: <the files, docs or past PR to read first, so the lane does not search for them; for a library the
ticket leans on, the version whose docs count>
DECISIONS: <choices already made, each with its reason; they win over the ticket. One that changes what a user
sees or does is an A line first, so the operator has seen it. The operator's are copied word for word, not
shortened: the lane never saw your conversation>
NOT THIS: <work a reader may expect here that belongs to another ticket>
FIXES: <fix round only: each open finding with its command, the class of fault it is one case of, the cause of any that failed
before, and what must hold after the fix; the how is the lane's. Run the command first; if it does not fail, change nothing
for it and report the output. If it does, fix the other cases of the class in this round too, wherever they are, and send
the PM as a `RISK:` what TALK says to ask about. A rule for a class gets one table CHECK over every member and state>
CARE: full              <- an ask ticket, or code others call: `BAR:` then asks for the full search and the list of states
CHECKPOINT: plan        <- ask tickets only, with § Plan checkpoint copied in
TEST: <new|run|none>    <- optional advice, references/tests.md; on new, the CHECK lines are the agreed test seams
CASES: <optional, for a ticket with a rule and no plan checkpoint: each state you already know matters -> what
happens then. Settled here, a review does not find them one round at a time>
STEPS: Call the Skill tool: <the map's skill for this step, then any other this ticket gains from; one line each, in order;
one that the Skill tool refuses: references/companions.md, Starting one; or `STEPS: none - <why>`>
RULES: <the brief's rules: lines>
CHECK: <command> -> <the printed line that proves one criterion>    <- as many as the ticket is worth
SCOPE:
<where this lane's work starts, one path per line, better a directory than a list of files; a directory ends in /;
a name with a space, or a bare one such as `LICENSE`, goes in backticks>

FINISH: Commit on your branch, rebase onto the base once, push and open a ready PR with `--base <base>`
<with `Closes #<n>` or `Part of #<n>` in its body, when the ticket is an issue>
<and `--label <the labels references/tracker.md gives this PR>`>; the PM merges.
```

What you did not read in the code yourself goes into DECISIONS, FIXES or a ruling as a question for the lane to settle (`find
out which rows count in the total`), not as a fact: a lane builds on your fact even when the code beside it says otherwise.

Real customer data and secrets never go into a spec: invent the sample, and name where a secret lives.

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
asserts the old behaviour; for a removal, also the words people see for it> - <covered | needs the PM, and why>;
found with <the search you ran>
STATES: <each state the rule must hold in: another user, closed, zero, empty, late, repeated, failed; old rows, and
the old build beside this one or after a rollback; an answer lost, then a reload; another person changed it first; the
feature switched off; and those only this code has> - <what happens then>
RISKS: <what could break> - <the fact that makes it safe> - <how you checked that fact>
QUESTIONS: <what the ticket leaves open, or none>
```

Hold the plan against the A lines, PATHS and STATES yourself. When the change has no way back (data rewritten or
deleted, money sent, a published contract), have a fresh subagent try to break it first, with the ticket, the plan and
the lane's worktree as its folder:

```
Read only. Find what this plan gets wrong: a place PATHS leaves out or wrongly calls covered, a state
STATES leaves out, an assumption the code contradicts, a part the ticket does not need. For each risk, name the
smallest change that removes it. Check each against the code, not the plan's word.
Report each as <file:line> <what goes wrong, for whom>, or "nothing found" and what you checked.
```

Rule on each finding: one that holds goes back in `REVISE`, one you reject gets a `note:`. After a second `REVISE`, send
`APPROVE` with what is missing as an `ADD:`, or split the ticket; the operator settles a point that is theirs. The form of the answer:
`references/messages.md` § RULING.
