# Improving this skill

For a report such as "lanes are slow", "it asked twice" or "it cleaned the wrong thing", and for a look back the
operator asks for. You find and propose; **the operator orders each change**. Until they do, nothing moves: not this
skill, a repo's docs, a memory or a setting. The steps are defaults: a clear one-line fault needs few of them.

1. **Look at real use before a theory.** `scripts/look_back.py` prints requests and tokens, fix rounds and their
   causes, the costliest lanes and the slowest tools of the last 14 days; `--session <id>` narrows it. Two kinds of
   line steer the round:
   - `SUGGEST <key>`: a pattern, with the tickets that show it. It says where to look, not what is wrong. Read two or
     three of those cases (the brief, `done.md`, the PR, a transcript that is still there) and say the cause in one
     sentence. A closed lane's transcript is gone, so study a lane before you close it.
   - `WEEK`: rounds, causes and tokens of the sessions that ended in that week. It shows a trend and proves nothing:
     repos differ more than a change here moves them, and a model may have changed in the same week. Whether a past
     change helped, you say from cases like the one it was made for.
2. **Find where it lives.** Check that the machine runs the newest version and that `CHANGELOG.md` in the skill's repo
   has not settled it. Then name one place: a line here that misleads or is missing, a script, the launcher or Orca,
   the model, or one repo's own habit. A repo's habit is a `rules:` line or that repo's docs; another tool's fault is
   reported to that tool; only the rest is changed here.
3. **Propose, and wait.** At most five, numbered, the most costly first, each in three lines: what happens (the number
   and a case), the smallest change, what it should move and what it could break. Look for what to remove before what
   to add: a rule that no case supports is a proposal too. One case is an example; two or more make a pattern. A no is
   noted with `scripts/look_back.py --declined <key>`, which hides it for 30 days.
4. **Make what they ordered**, nothing beside it. Write a default the PM may skip, and keep machine settings as the
   operator set them.
5. **Prove it.** A script gets a test that fails before the fix. Wording is tried on a case like the one that failed,
   old text against new.
6. **Ship it** as a PR to the skill's repo, never as an edit of the installed copy, which the next update overwrites.
   The repo may be public: leave out project, company and customer names and any real data. The operator decides on
   the merge.

**Disk stays small.** The history is one file, `~/.local/state/start-pm/learn.jsonl`: a line of counts per session,
saved by the sweep, its oldest lines dropped at 100 KB. Write no report file and copy no notes or transcripts. Clones,
logs and probe scripts go in your scratchpad, and you delete the clone once the PR is merged. The finding lives in the
PR and the changelog.
