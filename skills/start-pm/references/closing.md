# Can this session close?

Answer from live state: a brief can say merged while the PR is open. The operator's own closing procedure, in
their CLAUDE.md or the repo's rules, wins where it differs.

1. **Run `scripts/closing.py`.** Each line it prints is open work; `UNKNOWN` is a source to ask again, not a
   pass.
2. **Check what it cannot see.** Reread the session, compacted parts included:
   - every request the operator made: done, partly done or never started
   - every question you asked that they have not answered
   - your own background commands, subagents, servers and browser tabs
   - uncommitted files and unpushed commits you made outside a lane
   - containers, test records and cloud resources a lane's `CLEAN:` line named
   - a secret seen in a chat, log or file, still to rotate
   - work promised for later, with a date or a trigger: it needs an issue, because no session will remember
3. **Finish now** what takes minutes and needs no approval. Write the rest as `open:` lines or issues, so each
   has an owner.
4. **Answer** in this order, leaving out an empty part:
   - **Waiting on you**: each decision, with your recommendation
   - **Still running**: what, and what ends it
   - **Left for later**: the issue, or the `open:` line a fresh session continues from
   - **Can this session close?** Yes; or no, and the one thing that must happen first. Work that only waits on
     the operator or on a date does not hold a session open once it is written down.

When they say close, do § 6's digest and clean-up, then run `closing.py` once more and show its last line.

Done when every item above is finished, or written down with its owner, and the last line was shown.
