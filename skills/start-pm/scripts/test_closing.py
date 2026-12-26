#!/usr/bin/env python3
"""Self-check for closing.py with a stubbed orca and gh: python3 test_closing.py"""
import contextlib, io, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import closing

fails = 0


def check(label, ok, got=""):
    global fails
    print(("ok   " if ok else "FAIL ") + label + ("" if ok else f": {got!r}"))
    fails += not ok


def run(text, pr="MERGED", mail='{"result":{"messages":[]}}', left=(0, "left=0 kept=0 disk_free=30GB\n"), rc=0):
    seen = []

    def call(*cmd, cwd=None):
        seen.append(cmd)
        if cmd[0] == "gh":
            at = cmd[cmd.index("-R") + 1] if "-R" in cmd else "o/r"
            return rc, f"{pr} https://github.com/{at}/pull/{cmd[3]}\n"
        return left if cmd[1].endswith("leftovers.py") else (rc, mail)
    closing.call = call
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "brief.md")
        open(p, "w").write(text)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = closing.main([p])
    return code, buf.getvalue(), seen


CLEAN = "name: x\nrepo: /r\nrun: run_1\nticket: #1 show lane=a state=merged qa PR #7\nok: merge\nnote: n\n"
code, out, seen = run(CLEAN)
check("settled work, no mail and nothing left can close", code == 0 and out.endswith("close=yes\n"), out)
check("mail is peeked at, never consumed", any("--peek" in c for c in seen), seen)
code, out, _ = run(CLEAN + "ticket: #2 ask lane=b state=building\nticket: #3 ship state=merged, waiting for smoke\nopen: rotate the key - operator\n")
check("unsettled tickets, one that waits, and open lines are listed",
      code == 1 and "TICKET #2" in out and "TICKET #3" in out and "WAITS rotate the key" in out and "close=no open=3" in out, out)
code, out, _ = run(CLEAN, pr="OPEN")
check("a ticket written merged whose PR is open is caught", code == 1 and "CLAIM o/r#7 is OPEN" in out, out)
code, out, _ = run(CLEAN + "ticket: #2 ask PR7 state=PAUSED\nticket: #2 ask state=LIVE\n")
check("an open ticket stays open and shows its PR's state and a repeated id",
      "close=no open=2" in out and "state=PAUSED (id on 2 ticket lines: keep one) (o/r#7 is MERGED on GitHub)" in out, out)
code, out, _ = run(CLEAN, mail='{"result":{"messages":[{"id":"msg_1","type":"question","from":"t","subject":"RISK: x"}]}}')
check("unread mail keeps it open", code == 1 and "MAIL msg_1 question from=t RISK: x" in out, out)
code, out, _ = run(CLEAN, left=(1, "LEFT worktree /w -> x\nleft=1 kept=0 disk_free=30GB\n"))
check("a leftover keeps it open", code == 1 and "LEFT worktree" in out and "open=1" in out, out)
check("the last line counts by kind", out.endswith("close=no open=1 unknown=0 (LEFT 1)\n"), out)
code, out, _ = run(CLEAN, left=(1, "LEFT state /s/a.md 1KB -> x\nLEFT state /s/b.md 1KB -> x\nLEFT worktree /w -> x\nleft=3 kept=0 disk_free=30GB\n"))
check("files of the session's own folder are one line", "LEFT state 2 files" in out and "/s/a.md" not in out and "LEFT worktree /w" in out
      and "open=2" in out, out)
code, out, _ = run(CLEAN + "ticket: #2 ask PR #8 state=building\nticket: #3 ask state=building\n")
check("a ticket whose PR landed is one to settle, still open", "SETTLE #2" in out and "TICKET #3" in out and "open=2" in out, out)
code, out, _ = run(CLEAN + "ticket: #2 ask PR #8 state=building\n", pr="OPEN")
check("a ticket whose PR is open is not", "SETTLE" not in out and "TICKET #2" in out, out)
code, out, _ = run(CLEAN, rc=1)
check("a source that does not answer is unknown, never a yes", code == 1 and "unknown=2" in out, out)
code, out, _ = run(CLEAN, left=(2, "UNKNOWN run run_1\n"))
check("leftovers that cannot say is unknown", code == 1 and "unknown=1" in out, out)
code, out, seen = run(CLEAN + "ticket: #9 ask PR a-b/c.d#7 state=building\n", pr="OPEN")
check("a PR of another repo is asked for there, beside the same number here",
      "(a-b/c.d#7 is OPEN" in out and "CLAIM o/r#7 is OPEN" in out, out)
sys.exit(1 if fails else 0)
