#!/usr/bin/env python3
"""Self-check for trim_brief.py: python3 test_trim_brief.py"""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
fails = 0


def check(label, ok, got=""):
    global fails
    print(("ok   " if ok else "FAIL ") + label + ("" if ok else f": {got!r}"))
    fails += not ok


BRIEF = """name: shop wave
ticket: #1 show lane=cart sha=a state=merged qa b1
ticket: #2 ask lane=pay sha=b state=building
ticket: #3 ship lane=docs state=MERGED; waiting for the smoke run
ticket: #12 show lane=old state=dropped
ok: merge cart 2026-12-22
ok: pay may use the live key 2026-12-22
ok: away 2026-12-22
goal: a customer can pay
next: read the pay plan
open: rotate the key - operator
agreed: A1 the cart keeps its items - same #1
agreed: A2 paying shows a receipt - same #2
note: route spec, tickets - two tickets
note: pay keeps the old rounding - the ledger needs it
note: cart uses the old icon - design said so
rules: run ./e2e too
"""


def run(brief, *args, sid=None, home=None):
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_SESSION_ID"}
    env.update({"CLAUDE_CODE_SESSION_ID": sid} if sid else {}, **({"HOME": home, "USERPROFILE": home} if home else {}))
    r = subprocess.run([sys.executable, os.path.join(HERE, "trim_brief.py"), *([brief] if brief else []), *args],
                       env=env, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


with tempfile.TemporaryDirectory() as tmp:
    d = os.path.join(tmp, ".local/state/start-pm/sessions/s1")
    os.makedirs(d)
    brief, done = os.path.join(d, "brief.md"), os.path.join(d, "done.md")
    read = lambda p: open(p).read() if os.path.exists(p) else ""  # noqa: E731
    open(brief, "w").write(BRIEF)
    rc, out = run(brief, "--wave", "--dry-run")
    check("a dry run writes nothing", rc == 0 and read(brief) == BRIEF and not os.path.exists(done), out)
    rc, out = run(None, sid="s1", home=tmp)
    check("mid-wave, only settled tickets move, from this session's brief",
          rc == 0 and read(done) == "ticket: #1 show lane=cart sha=a state=merged qa b1\n"
          "ticket: #12 show lane=old state=dropped\n", (out, read(done)))
    check("a merged ticket that still waits stays", "#3 ship" in read(brief), read(brief))
    check("A lines stay until the digest has answered them, a landed ticket's too", read(brief).count("agreed:") == 2, read(brief))
    check("notes and approvals stay until the wave ends", read(brief).count("note:") == 3 and read(brief).count("ok:") == 3, read(brief))
    rc, out = run(brief, "--wave")
    check("at the wave's end a landed ticket's A line moves, a live one's stays",
          "agreed: A1" in read(done) and "agreed: A2" in read(brief) and "agreed: A1" not in read(brief), read(brief))
    check("at the wave's end the notes move, the route with them", "note: route" in read(done)
          and "note: route" not in read(brief) and "note: cart" in read(done), read(brief))
    check("a note on a live lane stays", "note: pay keeps" in read(brief), read(brief))
    check("at the wave's end a spent ok: moves; one that names a live ticket, and away, stay", "ok: merge" in read(done)
          and "ok: merge" not in read(brief) and "ok: pay" in read(brief) and "ok: away" in read(brief), read(brief))
    check("goal, next, open and rules stay", all(k in read(brief) for k in ("goal:", "next:", "open: rotate", "rules: run")), read(brief))
    check("no line is lost", sorted((read(brief) + read(done)).splitlines()) == sorted(BRIEF.splitlines()))
    before = read(brief), read(done)
    run(brief, "--wave")
    check("a second run changes nothing", (read(brief), read(done)) == before)
    import trim_brief
    keep, moved = trim_brief.split("ticket: #1 show lane=docs state=merged\nticket: #2 show lane=pay state=building\n"
                                   "note: #1 kept the old icon\nnote: #1 and #2 share a helper\nnote: docs stay short\n", False)
    check("mid-wave a finished ticket's note goes with it, by id only, unless a live ticket shares it",
          [l[:8] for l in moved] == ["ticket: ", "note: #1"] and len(keep) == 3 and "docs stay" in keep[-1], (keep, moved))
    keep, moved = trim_brief.split("ticket: A show lane=closed state=merged\nticket: pay ask lane=- state=building\n"
                                   "note: overlap shop-cart meets shop-docs - own lines\n"
                                   "note: overlap shop-pay meets shop-docs - own lines\n", False)
    check("an overlap note goes once neither of its lanes is live", len(moved) == 2 and "shop-cart" in moved[1], moved)
    keep, moved = trim_brief.split(BRIEF, True, True)
    check("--handed-on moves the open lines", "open: rotate the key - operator\n" in moved, moved)
    check("a brief, folder and scratchpad under their ceilings warn nothing", trim_brief.ceilings("x\n" * 150, d, d) == [])
    check("the size warning names the largest kinds of line", "(note: 17.0KB, ok: 0.0KB)" in
          trim_brief.ceilings("note:" + "x" * 17000 + "\nok: y")[0], trim_brief.ceilings("note:" + "x" * 17000 + "\nok: y"))
    check("a brief past 150 lines or 16 KB warns", all("WARN size brief" in trim_brief.ceilings(t)[0] for t in ("x\n" * 151, "x" * 17000)))
    open(os.path.join(d, "shot.png"), "wb").write(b"0" * 1_100_000)
    w = trim_brief.ceilings("x", d)
    check("a session folder past 1 MB warns with its path", len(w) == 1 and d in w[0] and "1MB" in w[0], w)
    rc, out = run(None, "--dry-run", sid="s1", home=tmp)
    check("the script prints the warning and still exits 0", rc == 0 and "WARN size" in out, out)
    os.remove(os.path.join(d, "shot.png"))
    check("a line with no state= is settled once it says merged",
          trim_brief.settled("ticket: #3100 merged qa 133396e0 (PR #3103)") and not trim_brief.settled("ticket: #5 building"))
    check("done with a PR it never calls merged is not settled; done alone, or merged, is",
          [trim_brief.settled("ticket: T2 ask state=done" + t) for t in (", PR 74; merges after T1", "; page rewritten", " merged PR #7")]
          == [False, True, True])
    check("state= decides when it is there, whatever else the line says",
          not trim_brief.settled("ticket: G10 show state=PR open, base merged"))
    check("a state that opens with its PR settles once that PR is merged",
          [trim_brief.settled("ticket: #8 show state=PR " + t) for t in ("78 MERGED to qa, verdict merge", "#79 merged qa eaf68eb", "77 live on qa",
                                                                         "80 open, base merged")] == [True, True, False, False])
    keep, moved = trim_brief.split("".join(f"ticket: #{i} ask lane={w} state=building\n" for i, w in enumerate(("-", "none", "closed", "pay"), 1))
                                   + "note: the old icon - none asked, case closed\nnote: pay rounds down - ledger\n", True)
    check("a ticket with no lane yet keeps no unrelated note", moved == ["note: the old icon - none asked, case closed\n"], moved)
    check("a lane named after waiting still settles",
          trim_brief.settled("ticket: #6 show lane=waitlist-api sha=a state=merged")
          and trim_brief.settled("ticket: #7 show lane=until-date sha=a state=merged"))
    open(brief, "w").write("ticket: #8 ask lane=- sha=a fixes=2(edge) cut=1 escaped=0 state=merged\n"
                           "ticket: #9 show lane=- sha=b fixes=2(edge,fix-made) cut=1 escaped=1 state=merged\n"
                           "ticket: #10 show lane=- sha=c fixes=1 state=merged\nticket: #11 ship state=merged\n")
    rc, out = run(brief)
    check("a landed ticket with more rounds than causes warns, and still moves", rc == 0 and "trimmed 4 lines" in out
          and "WARN cause #8: fixes=2 names 1;" in out and "WARN cause #10: fixes=1 names 0;" in out
          and out.count("WARN cause") == 2, out)
    open(brief, "w").write(BRIEF)
    rc, out = run(None, "--help", sid="s1", home=tmp)
    check("--help prints the usage and moves nothing", rc == 0 and "usage" in out.lower() and read(brief) == BRIEF, out)
    rc, out = run(brief, "--wvae")
    check("an unknown flag is refused and moves nothing", rc != 0 and read(brief) == BRIEF, out)
    check("no session and no path fails loudly", run(None)[0] != 0)
sys.exit(1 if fails else 0)
