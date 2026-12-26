# When this skill is the problem

For a report such as "lanes are slow", "it asked twice" or "it cleaned the wrong thing", and for a look-back the
operator asks for. The steps are defaults: a clear one-line fault needs few of them.

1. **Say the fault in one sentence**: what happened, what was expected, in which session or ticket. Ask the
   operator only for what the notes do not show.
2. **Look at real use before a theory.** `scripts/look_back.py` prints the PM's requests and tokens, the fix rounds and their causes, the
   costliest lanes and the slowest tools of the last 14 days; `--session <id>` narrows it. Then read the brief,
   `done.md` or transcript of the one case. A closed lane's transcript is gone, so study a lane before you close
   it. Get one number that would change if the fault were fixed.
3. **Find where it lives.** Check that the machine runs the newest version and that `CHANGELOG.md` in the
   skill's repo has not settled it. Then name one place: a line here that misleads, a line that is missing, a
   bug in a script, the launcher or Orca, the model, or one repo's own habit. Only the first three are changed
   here. A repo's habit is a `rules:` line there, and another tool's fault is reported to that tool.
4. **Make the smallest change.** Remove or sharpen a line before you add one. Write a default the PM may skip,
   and keep machine settings as the operator set them. One case is an example; two or more make a pattern.
5. **Prove it.** A script gets a test that fails before the fix. Wording is tried on a case like the one that
   failed; when that is not possible, call it a trial in the changelog, with the number to watch and when to
   judge it.
6. **Ship it** as a PR to the skill's repo, never as an edit of the installed copy, which the next update
   overwrites. The repo may be public: leave out project, company and customer names and any real data. The
   operator decides on the merge.
7. **Judge the trials** that are due while you are here. What did not move its number goes out again.

**Leave nothing behind.** Clones, logs and probe scripts go in your scratchpad, and you delete the clone once
the PR is merged. The finding lives in the PR and the changelog, so it needs no report file. The notes
`look_back.py` reads are cleared by the usual sweep; do not copy them to keep a history.
