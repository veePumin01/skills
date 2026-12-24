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
open: rotate the key - operator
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
    check("notes stay until the wave ends", read(brief).count("note:") == 3, read(brief))
    rc, out = run(brief, "--wave")
    check("at the wave's end the notes move, the route with them", "note: route" in read(done)
          and "note: route" not in read(brief) and "note: cart" in read(done), read(brief))
    check("a note on a live lane stays", "note: pay keeps" in read(brief), read(brief))
    check("ok, open and rules stay", all(k in read(brief) for k in ("ok: merge", "open: rotate", "rules: run")), read(brief))
    check("no line is lost", sorted((read(brief) + read(done)).splitlines()) == sorted(BRIEF.splitlines()))
    before = read(brief), read(done)
    run(brief, "--wave")
    check("a second run changes nothing", (read(brief), read(done)) == before)
    import trim_brief
    check("a line with no state= is settled once it says merged",
          trim_brief.settled("ticket: #3100 merged qa 133396e0 (PR #3103)") and not trim_brief.settled("ticket: #5 building"))
    check("state= decides when it is there, whatever else the line says",
          not trim_brief.settled("ticket: G10 show state=PR open, base merged"))
    check("a lane named after waiting still settles",
          trim_brief.settled("ticket: #6 show lane=waitlist-api sha=a state=merged")
          and trim_brief.settled("ticket: #7 show lane=until-date sha=a state=merged"))
    open(brief, "w").write(BRIEF)
    rc, out = run(None, "--help", sid="s1", home=tmp)
    check("--help prints the usage and moves nothing", rc == 0 and "usage" in out.lower() and read(brief) == BRIEF, out)
    rc, out = run(brief, "--wvae")
    check("an unknown flag is refused and moves nothing", rc != 0 and read(brief) == BRIEF, out)
    check("no session and no path fails loudly", run(None)[0] != 0)
sys.exit(1 if fails else 0)
