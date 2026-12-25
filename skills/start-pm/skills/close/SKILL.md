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

1. **Take the inventory**: steps 1 and 2 of `../open/SKILL.md`. Mark every item **finished**, **open** or
   **junk**. Work that exists only on this machine is open, never junk.
2. **Settle.** Collect the result of each running agent, or stop it. Finish what takes minutes and needs no
   approval. Commit local work to its own branch when the task commits there; else leave it and note its path.
   Give each open item a home a fresh session can find: an issue, an `open:` line or the handoff.
3. **Hand off** only when the work goes on in another session or the operator asks:
   `../../references/files.md` § Writing a handoff. Do it before the clean-up, which can delete its sources.
4. **Clean up**, looking at each target first:
   - lanes: `../../scripts/lane_close.py --run <run> --worktree <path>`; after a wave, the digest and clean-up
     of `../../SKILL.md` § 6
   - your background commands, schedules, servers and containers
   - the browser tabs you opened
   - worktrees and branches that are clean **and** merged
   - junk files, then what is in your scratchpad. The session's transcript stays.
5. **Check again** from live state: `../../scripts/closing.py` when there is a brief, `git status` and
   `git worktree list` in each repo you touched, the processes and tabs you closed.
6. **Report** in the operator's language, headings included, in the shape below. The rules under the shape in
   `../open/SKILL.md` hold here too.

```md
**<Closed: nothing open | Closed: <n> left open, all written down | Not closed: what blocks it>**

**Still open**
1. **<what, in plain words>**: <what happens next, and who does it>. <link>

**Cleaned**: <counts by kind, such as 2 lanes, 3 tabs>
**Kept**: <what>, <why>
**Not checked**: <source>, <why>
**Next session**: `<full path of the handoff>`, start it with `<one line>`
```

Done when every item of step 1 is in the report as finished, open, cleaned or kept, and step 5 agrees.
