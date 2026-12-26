#!/usr/bin/env python3
"""Self-check for review_spec.py against the real references/review.md: python3 test_review_spec.py"""
import os, pathlib, re, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).parent
fails = 0


def check(label, ok, got=""):
    global fails
    print(("ok   " if ok else "FAIL ") + label + ("" if ok else f": {got!r}"))
    fails += not ok


with tempfile.TemporaryDirectory() as tmp:
    git = lambda *c: subprocess.run(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@t", *c],  # noqa: E731
                                    check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-q", "-b", "main")
    for m in ("one", "two"):
        git("commit", "-q", "--allow-empty", "-m", m)
    base, head = git("rev-parse", "HEAD~1"), git("rev-parse", "HEAD")
    ticket = os.path.join(tmp, "ticket.md")
    with open(ticket, "w", encoding="utf-8") as f:
        f.write("TICKET: ปุ่มบันทึก \\1 <head sha>\nCHECK: make test -> ok\nA1 saving keeps the text - same\n")

    def run(*extra, base_ref="HEAD~1", file=ticket):
        r = subprocess.run([sys.executable, str(HERE / "review_spec.py"), "--repo", tmp, "--base", base_ref, "--head", "HEAD",
                            "--ticket", file, "--skill", "my-review", *extra], capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stdout, r.stderr

    rc, out, err = run()
    check("both shas, the skill, the ticket and its file are filled in", rc == 0 and f"{base}..{head}" in out
          and "Skill tool: my-review" in out and "A1 saving keeps the text" in out and os.path.abspath(ticket) in out, out + err)
    check("a ticket's own words stay as written", "ปุ่มบันทึก \\1 <head sha>" in out, out)
    check("optional blocks are left out", not re.search(r"(?m)^(TABLE|PROOF|EARLIER): ", out), out)
    check("the report form comes along", "VERDICT: " in out and "UNPROVEN" in out and "SAFE BECAUSE: " in out and "A1" in out, out)
    check("without evidence it says to run the checks", "none given: run each CHECK yourself" in out, out)
    ev = os.path.join(tmp, "ev.md")
    with open(ev, "w", encoding="utf-8") as f:
        f.write("make test PASS\n")
    rc, out, err = run("--evidence", ev, "--with", "table")
    check("evidence goes in, and --with keeps its block only", "make test PASS" in out and "\nTABLE: " in out and "\nPROOF: " not in out, out)
    rc, out, err = run()
    check("the BAR: line of lane-rules.md comes along, once and before the report",
          len(re.findall(r"(?m)^BAR: ", out)) == 1 and out.index("\nBAR: ") < out.index("\nREPORT: "), out)
    check("a subagent learns its folder and where the levels are defined", os.path.abspath(tmp) in out
          and os.path.join("references", "review.md") in out and "<worktree>" not in out and "<this page>" not in out, out)
    git("checkout", "-q", "-b", "moved", "HEAD~1")
    git("commit", "-q", "--allow-empty", "-m", "merged by others")
    git("checkout", "-q", "main")
    rc, out, err = run(base_ref="moved")
    check("a base that moved on is reviewed from the merge base", f"{base}..{head}" in out, out + err)
    rc, out, err = run("--with", "PROOFS")
    check("an unknown --with name stops it", rc != 0 and "--with takes" in err and not out, err)
    rc, out, err = run(base_ref="nope")
    check("a base that is no commit stops it", rc != 0 and "nope is no commit" in err and not out, err)
    rc, out, err = run(file=os.path.join(tmp, "none.md"))
    check("a missing ticket stops it", rc != 0 and "cannot read" in err and not out, err)
sys.exit(1 if fails else 0)
