# Review

A review is fresh: it never reviews its own work and sees the ticket and the diff, not the builder's
reasoning. A small show ticket (one module, no shared code) gets a
fresh subagent of yours, the spec below as its prompt and the lane's worktree as its folder. Use a review
lane for an ask ticket, shared code, a large diff, or when a fix round adds logic.

Start a review lane with `--job review`, or `--job review.risk` for an ask ticket, and the builder's
pushed branch as `--base`, so its worktree holds the code under review. The review skill you chose
(`references/companions.md`) owns the method; `references/proof.md` adds what each
kind of ticket must prove.

## The spec

```
GOAL: review <base sha>..<head sha> against the ticket. Edit nothing on the branch.
FIRST: `git rev-parse HEAD` prints <head sha> and `git status --short` prints nothing; otherwise stop and
report.
TICKET: <the ticket and its CHECK lines, also written to <file>>
STEPS: Call the Skill tool: <the review skill> (<base sha>, spec: <file>)
TABLE: <optional, the default for money, access or personal data: before reading case by case, generate a
table by script: each place that writes or shows the data x each state x each action, the expected result
from the ticket's rule and not from the code. Run it; a place that skips the rule is a finding>
EVIDENCE: <the builder's runs: command, sha, printed lines>
Skip one of those runs only when its sha is <head sha> and its output names the tests and fits the diff.
Rerun any you doubt or a finding needs, then run what they leave out.
PROOF: <the sections of references/proof.md this ticket needs, pasted in>
EARLIER: <re-review only: the findings to re-check; findings the PM rejected, with the reason>
<a lane gets the lines of lane-rules.md from dispatch.py; a reviewer edits nothing and
checks that the diff meets the BAR: line, finding the states itself>
REPORT: your worker_done body, about 15 lines:
VERDICT: PASS|FIX|BLOCK critical=<n> required=<n>
<Critical|Required|NOTE> <file:line> <what goes wrong> | RAN <command> -> <output> | WANT <output>
SAFE BECAUSE: <the one fact this change is safe because of> | RAN <command> -> <output>, or UNPROVEN
NOT CHECKED: <a criterion, path or platform you could not check> - <why>
CLEAN: <as in the lane spec>
Put the review skill's full output in a file and give its path.
```

An agent with no Skill tool opens the skill's SKILL.md under `~/.agents/skills/` and follows it.

## What counts as a finding

- **Critical**: loses data, money or access, or breaks production. **Required**: the ticket is not met,
  or behaviour is wrong. Both need a run that shows it.
- **Reach**: before an edge case sends a fix back, name who meets it and how. One that no real use reaches
  is a NOTE, and an issue if it is worth keeping. Exempt is a case that ends in a wrong amount, lost data,
  or someone seeing or doing what they have no right to.
- **A new refusal or confirm** as the fix is the PM's decision, a missing rights check aside: propose first
  how the user's action can simply work.
- **NOTE**: anything else worth saying, at `file:line`. A defect the base already had is a NOTE marked
  `base`.
- **NOT CHECKED** is a gap, never a pass: send it to a subagent, or name it in the digest. An UNPROVEN
  `SAFE BECAUSE:` on an ask ticket holds the merge.
- A missing test is a NOTE, unless the spec asked for one. The wrong behaviour it would
  have caught is the finding.
- Style with no repo rule behind it is left out. "No findings" is a good review.

A script that runs once is proven by a run on throwaway or copied data, not by review rounds: read its output,
fix what failed, and review it once only where a mistake loses data or leaks a secret.

## Closing

- **Critical**, or a fix that adds logic: a re-review of the fix diff only. It marks a fault the fix
  itself brought `fix-made`, the sign to pause the loop (SKILL.md § 4).
- **Required**: closes on the lane's evidence for that finding.
- **NOTE**: never sends a fix back. It becomes an `open:` line or a line in the digest.
- A builder may dispute a finding with a run; carry it to the reviewer, or to a new review lane
when that one closed, then rule.
- A finding you reject is a `note:` with the reason; the next reviewer gets it under `EARLIER:`.
- Only the operator dismisses a Critical finding on money, access or personal data.

Done when no Critical or Required finding is open, or the loop stopped by cause (SKILL.md § 4).
