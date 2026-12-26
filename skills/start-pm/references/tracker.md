# Issues, labels, milestone and board

For a repo that tracks work on GitHub. The repo's own pages win (`docs/agents/`, its issue forms and PR
template), then the team's own SOP where it has one. Read what exists before you write
(`gh label list`, `gh issue list --search`, the open milestones), and use those names.

## How much tracking a job gets

Issues are optional, and you pick by scope. Work planned, built and merged in this session needs none,
however many tickets it has: each PR body says what and why, and is the work's record. The map's spec and
ticket steps are what open issues, so run both or skip both. Open issues when the work needs to outlive
the session:

| When | Tracker |
|---|---|
| someone looks for it later, it reports a defect, or another session works on this repo | one issue |
| one job cut into tickets that will not all merge this session | a parent, a sub-issue per ticket |
| many issues handed over together (a release, a phase) | those, under one milestone |

An issue that already covers the work is the ticket: use it, and open no second one. Fill every field of
the repo's issue form, with no open question left for the lane to guess, and no customer data or
credential. A milestone's body says Goal, Scope and Exit criteria. Add issues to the project board when
the repo has one; a new board is the operator's choice. Show issue and milestone in the plan table, and
open them before you dispatch.

## Labels

Every issue carries one status and one type, at most one priority, and the risk label on an ask ticket.
Keep them true as the work moves:

| When | Label |
|---|---|
| the ticket has its files and `CHECK` lines | `ready-for-agent` |
| it waits on an answer, or on a person to do it | `needs-info`, `ready-for-human` |
| a lane works on it | also `in-lane`, set only by `dispatch.py --issue <n>` and removed by `lane_close.py` |

Planned and complete need no label of their own: a planned ticket is `ready-for-agent`, a finished one
is a closed issue, closed when its PR merges into the default branch (`qa` in most repos). Reaching
production is the release PR's record, not the issue's. Add no label that repeats a state GitHub shows.

Add what a lane's report or a review shows, and take each off when its cause is gone:

| When | Issue label |
|---|---|
| it worked before, and a change broke it | `regression` |
| a test is red, on the base or in a lane, and its cause is not fixed yet | `test-failing` |
| a shortcut left on purpose, or debt found outside the ticket | `tech-debt`, on its own issue |
| it waits on another issue, or on someone outside the team | `blocked`, with a line naming which |
| the operator parks it | `hold` |

Closing an issue removes its status labels: a merge with `Closes` leaves them, so `lane_close.py` drops them
from its lane's closed issue and `leftovers.py --all` counts the rest. An issue closed without the work gets one label and a
comment saying why:

| When | Closing label |
|---|---|
| another issue already covers it | `duplicate`, with its link |
| the operator decides it will not be done | `wontfix` |
| it is not a real problem, or not this repo's | `invalid` |
| it asked something, and the answer is in the comment | `question` |

A PR carries the labels that change how someone handles it. The lane sets them when it opens the PR:

| When | PR label |
|---|---|
| the ticket is an ask ticket on money, or on access or personal data | `risk/money`, `risk/access` |
| it migrates, rewrites or deletes stored data | `risk/data` |
| it changes a contract others use, so they must be told | `breaking-change` |
| it fixes something broken in production now | `hotfix` |
| the PM: a stop, an open CRITICAL or REQUIRED finding, an unanswered QUESTION, or an `open:` line holds it | `do-not-merge` |

The PM takes `do-not-merge` off when the cause is gone, and merges no PR that carries it. Create a label the
SOP names and the repo lacks; the repo's owner decides on any other.

## The PR

The lane's `FINISH:` gives the line for the PR template's linked-issue part: `Closes #<n>` when this PR
finishes the issue, `Part of #<n>` when more is to come or someone else verifies it first, as BQA does with
its defects. Without an issue, say none. `Closes` fires only on a merge into the default branch; on another
base, close the issue yourself with the PR's link. A parent closes when its last sub-issue has.

Done when every issue of the wave is closed, or open with true labels and a line saying what is left.
