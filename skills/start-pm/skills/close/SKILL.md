---
name: close
description: >-
  End this session: settle, clean up, report. Use when the operator says ยืนยันปิด session. Not for closing
  one ticket or PR.
---
# Close the session

The order to close approves settling and cleaning what **this session** opened. A merge, a deploy, a cloud
write, an access change or a deletion of data still needs its own yes: report it as open work. What belongs
to another session, or to nobody you can name, stays as found and is listed. Paths start at this folder.

1. **Take the inventory**: steps 1 and 2 of `../open/SKILL.md`; one taken earlier in this turn needs only what
   changed since. Mark every item **finished**, **open** or
   **junk**. Finished needs what shows it; without that it is open. Work that exists only on this machine is open,
   never junk.
2. **Settle.** Collect the result of each running agent, or stop it. Finish what takes minutes and needs no
   approval. Commit local work to its own branch when the task commits there; else leave it and note its path.
   Give each open item a home a fresh session can find: an issue or an `open:` line; a handoff only points at it, since the system may clear it.
3. **Ask once, only when work is left open**, and before the clean-up, which can delete what a handoff points at. A
   close usually means "clean up, and confirm the work is done", so the question (`AskUserQuestion`) names up to three
   open items and where each is written down, then asks whether they want a handoff file too:
   - **No, clean up and close**: your recommendation
   - **Yes, write a handoff**: recommend this one when the work moves to another tool, folder or person, or they named a
     next session. `../../references/files.md` § Writing a handoff
   - **Do not close yet**: you go on with the first open item

   Skip it when their message already answers it, as one that asks for a handoff does, and in away mode, where the
   `open:` lines carry the work. After a wave that went slowly or in rounds, offer a look back
   (`../../references/tune.md`) as a second question of the same call, or alone when nothing is open: it needs the
   lanes' transcripts, which the clean-up deletes. Otherwise a close with nothing open asks nothing.
4. **The way back**, before anything is deleted: for each production change of this session, where does it live, and does
   it still work once the worktrees, branches and scratchpad are gone? If not, move it somewhere that stays, or keep its
   source.
5. **Clean up**, looking at each target first:
   - lanes: `../../scripts/lane_close.py --run <run> --worktree <path>`; after a wave, the digest
     of `../../SKILL.md` § 6
   - your background commands, schedules, servers and containers
   - the browser tabs you opened
   - worktrees and branches that are clean **and** merged
   - junk files, then what is in your scratchpad. The session's transcript stays
   - the brief, when there is one: `../../scripts/trim_brief.py --wave`. On a `WARN size` line, move to `done.md` by hand what binds nothing
     any more, until only open work, live rules and live approvals are left
   - last, `../../scripts/sweep_husks.py --finish`, unless it ran after the last wave; the operator decides on what it lists
6. **Check again** from live state: `../../scripts/closing.py` when there is a brief, `git status` and
   `git worktree list` in each repo you touched, the processes and tabs you closed.
7. **Report** in the operator's language, headings included, in the shape below. The rules under the shape in
   `../open/SKILL.md` hold here too.

```md
**<Closed: nothing open | Closed: <n> left open, all written down | Not closed: what blocks it>**

**Done**: <what they asked for>, shown by <merged sha, run or page seen>

**Still open**
1. **<what, in plain words>**: <what happens next, and who does it>. <link>

**Cleaned**: <counts by kind, such as 2 lanes, 3 tabs>
**Kept**: <what>, <why>
**Not checked**: <source>, <why>
**Next session**: starts from <the issue, the brief, or the handoff when one was written>, with `<one line to type>`
```

Done when every item of step 1 is in the report as finished, open, cleaned or kept, and step 6 agrees.
