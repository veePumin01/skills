# Review

A review is fresh: it never reviews its own work and sees the ticket and the diff, not the builder's reasoning. The
class says who does it (SKILL.md § 2); when the diff shows more or less risk than planned, change the class first. Shared
code gets a review lane. A subagent of yours works in the lane's worktree, on the model the operator picked as
`launch.review`; when your Agent tool cannot give it that model, use a lane.

Start a review lane with `--job review`, or `--job review.risk` for an ask ticket, and the builder's
pushed branch as `--base`, so its worktree holds the code under review. The review skill owns the method: its
flow, its subagents included, is the default in a lane and in your own subagent alike. The default is the one that
closes the map's main flow (`references/companions.md`): it also checks the repo's own code standards, which a
prompt written by hand leaves out. On an ask ticket whose risk is access or exposed data, `security-audit` fits better. `references/proof.md` holds lines for some kinds of ticket.
A ticket built with a stack skill is reviewed with it too, on a second `STEPS:` line, when the risk sits there.
The reviewer must be able to open every source it judges against: give it a copy of one it cannot reach, or it
reports `not checked`.

## The spec

Fill it with one command, for a lane (`--spec-file`) and a subagent (its prompt) alike:
`scripts/review_spec.py --repo <worktree> --base <ref> --head <ref> --ticket <file> --skill <the review skill> --evidence <file>`.
The ticket file holds the ticket, its CHECK lines, and its A lines with the source they come from.

```
GOAL: review <base sha>..<head sha> against the ticket. Edit nothing on the branch; put back what you change for a try. The `BAR:` line below is what
the diff must meet, written for its builder; find the states yourself. Look past the ticket too: how you search is yours.
FIRST: in your own worktree, or as a subagent in <worktree>, `git rev-parse HEAD` prints <head sha> and `git status --short` prints nothing; otherwise stop and
report.
TICKET: also in <ticket file>
<the ticket>
STEPS: Call the Skill tool: <the review skill> (<base sha>, spec: <ticket file>)
Answer each A line of the ticket against its source, on the running app when it has a screen.
TABLE: <optional, the default for money, access or personal data: before reading case by case, generate a
table by script: each place that writes or shows the data x each state x each action, the expected result
from the ticket's rule and not from the code. Run it; a place that skips the rule is a finding>
EVIDENCE: <the builder's runs>
A run in EVIDENCE whose output fits the diff, with nothing it covers changed since its sha, is done: write it under CHECKS
as `PASS (builder)`, which counts like your own, and do not run it again, the whole suite, lint and typecheck included. Run what they leave out, and one whose doubt you can
name. A claim that a test fails with the guard taken out is worth one try of your own on money, access or stored data.
When the review skill's subagents read the diff, read only the lines behind a finding before you report it.
PROOF: <optional: the lines of references/proof.md this ticket needs, pasted in>
EARLIER: <re-review only: the findings to re-check; findings the PM rejected, with the reason>
REPORT: your worker_done body, or as a subagent your final message: every finding, each in a line or two. The levels
and verdicts are defined in <this page>, § What counts as a finding.
VERDICT: PASS|FIX|BLOCK|UNPROVEN critical=<n> required=<n> question=<n>
A1: <same|different|missing|not checked> - <what you saw, and where; one line per A line of the ticket>
CHECKS: <each CHECK> <PASS|PASS (builder)|FAIL|NOT RUN|FLAKY|BASE RED>
<CRITICAL|REQUIRED|QUESTION|SUGGESTION|NIT|PRE-EXISTING> [<Spec: missing|wrong|not asked for> or
<Standards: rule|judgement>] <file:line> <what goes wrong> | RAN <command> -> <output>, or the lines you read | WANT <output>
SAFE BECAUSE: <the one fact this change is safe because of> | RAN <command> -> <output>, or UNPROVEN
NOT CHECKED: <a criterion, path or platform you could not check> - <why>
WORRY: <what bothers you beyond the ticket or these levels, in your own words, proven or not>
LEFT: <each process, file or container outside the worktree that you made and could not remove, and where it is>
Put the review skill's full output in a `.md` file and give its path; in a lane, in the scratch folder, from where
`lane_close.py` keeps it.
```

An agent with no Skill tool opens the skill's SKILL.md under `~/.agents/skills/` and follows it.

## What counts as a finding

| Level | What | What you do | Holds the merge |
|---|---|---|---|
| **CRITICAL** | loses data, money or access, or breaks production | send it back | yes |
| **REQUIRED** | the ticket is not met, or a repo rule the spec did not set aside, or behaviour is wrong | send it back | yes |
| **QUESTION** | the reviewer cannot tell whether it is meant | answer it: closed, or raised to REQUIRED | until answered |
| **SUGGESTION** | works, and could be better | a ticket, or dropped | no |
| **NIT** | a name, a wording, tidiness | goes along with a fix round that runs anyway | no |
| **PRE-EXISTING** | the base already had it | its own ticket; a grave one goes to the operator at once | no |

- CRITICAL and REQUIRED need a run that shows them, or for a text the lines that contradict each other. SUGGESTION and NIT never start a round. At most five NITs,
  and none that a linter catches.
- The tag says which axis found it. **Spec**: `missing`, `wrong`, or `not asked for`. **Standards**: `rule`, a
  documented one, or `judgement`, which is at most a SUGGESTION.
- **Verdict**: `BLOCK` with a CRITICAL open, `FIX` with a REQUIRED. `UNPROVEN` with neither, while a CHECK is not
  `PASS`, an A line is `not checked` or a QUESTION is open: get the proof or the answer, no fix round.
  `PASS` otherwise.
- You answer the A lines of a ticket without a reviewer yourself, from its evidence. An A line that is `different` or `missing` is REQUIRED, unless the operator agreed to it.
- **Reach**: before an edge case sends a fix back, name who meets it and how. One that no real use reaches
  is a SUGGESTION. Exempt is a case that ends in a wrong amount, lost data,
  or someone seeing or doing what they have no right to.
- **A new refusal or confirm** as the fix is the PM's decision, a missing rights check aside: propose first
  how the user's action can simply work.
- **Proof that will not come**: a CHECK still `FLAKY` or `NOT RUN` at its second try is proven another way, or the gap is accepted as below.
- **NOT CHECKED** is a gap, never a pass: send it to a subagent, or name it in the digest. An UNPROVEN
  `SAFE BECAUSE:` on an ask ticket holds the merge.
- **WORRY** starts no round by itself. Read each one: look into it, make it a finding once a run shows it, or drop it.
- A missing test is a SUGGESTION, unless the spec asked for one. Style with no repo rule behind it is left out.
  "No findings" is a good review.

A script that runs once is proven by a run on throwaway or copied data, not by review rounds: read its output,
fix what failed, and review it once only where a mistake loses data or leaks a secret.

## Closing

- **A fix** closes on the lane's evidence for each finding and one read of the fix diff, yours, or a subagent's when it is
  long. No reviewer sees it again, with one exception.
- **A re-review**, once, on an ask ticket: when the finding was CRITICAL, or the fix touches money, access or stored
  data. It covers the fix diff only, on files read again at the new sha. A fault the fix itself brought is
  `fix-made`: cut it (§ Causes), and the cut gets no review. A show ticket that a fix turned into an ask ticket gets its first
  Risk review instead, on the whole diff.
- **A late finding**, in code an earlier review already passed and the fix did not touch, holds the merge only when
  it is CRITICAL or an A line is not met. Any other is a SUGGESTION with its own ticket, and the digest names it.
- **The rest**: a SUGGESTION or PRE-EXISTING worth keeping becomes an issue or an `open:` line.
- A builder may dispute a finding with a run; carry it to the reviewer, or to a new review lane
when that one closed, then rule.
- A finding you reject is a `note:` with the reason; the next reviewer gets it under `EARLIER:`.
- Only the operator dismisses a CRITICAL finding on money, access or personal data.

## Causes

`fixes=2(edge,fix-made)` on the ticket's line says why each round was needed: `edge` (a missed caller, state or
input), `fix-made`, `docs`, `test`, `spec` (your own spec, example or ruling caused it, also when a fix carried it
in). After a `fix-made` fault the default is to cut: that part goes back to how it was before the ticket, and gets its own ticket. The cut is
no round: the lane adds nothing new, and you read that diff.
Add `cut=1` when you cut, and `escaped=<n>` for faults found after the merge, in `done.md` too.

Done when no CRITICAL or REQUIRED finding and no QUESTION is open, and an `UNPROVEN` got its proof or a `note:`
that accepts the gap, which the digest repeats (on an ask ticket the operator accepts it); or you ended the loop (SKILL.md, § Three habits).
