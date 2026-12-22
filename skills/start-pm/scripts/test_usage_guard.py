#!/usr/bin/env python3
"""Self-check: cleanup never lowers the usage sheet: python3 test_usage_guard.py

The usage-sheet plugin recomputes today's totals from the transcripts on disk at every push, and
adds a record (~/.claude/claude-usage-ledger/<id>.json) only for sessions whose hooks ran. A
transcript with no record that is still part of today, or newer than the last push, must stay.
"""
import json, os, pathlib, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import sweep_husks  # noqa: E402
fails = 0


def check(label, ok, got=""):
    global fails
    fails += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f": {got}"))


def run(home, temp, *args):
    env = dict(os.environ, ORCA_CLI_COMMAND="/usr/bin/false", CLAUDE_CODE_SESSION_ID="cur00000-0000-0000-0000-000000000000")
    r = subprocess.run([sys.executable, str(HERE / "sweep_husks.py"), "--home", home, "--temp-store", temp, *args],
                       capture_output=True, text=True, env=env)
    return r.returncode, r.stdout + r.stderr


def session(proj, slug, sid, cwd, mtime, entry="sdk-cli"):
    d = os.path.join(proj, slug)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, sid + ".jsonl")
    with open(p, "w") as f:
        f.write(json.dumps({"type": "user", "cwd": cwd, "entrypoint": entry, "message": {"content": "observe"}}) + "\n")
    os.utime(p, (mtime, mtime))
    return p


now = time.time()
midnight = time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))
if now - midnight < 3700:
    # a "today" transcript must also be over an hour old, or the sweep reads it as live (failed at 00:04, 2026-11-08)
    print("skip test_usage_guard: within the first hour after midnight no transcript is both today's and an hour old")
    sys.exit(0)
with tempfile.TemporaryDirectory() as h:
    home, temp = os.path.join(h, "home"), os.path.join(h, "tmp")
    cl = os.path.join(home, ".claude")
    proj = os.path.join(cl, "projects")
    os.makedirs(os.path.join(cl, "claude-usage-ledger"))
    gone = os.path.join(home, ".claude", "skill-dev", "it", "gone-cwd")
    # the usage monitor is installed and last pushed one minute ago
    json.dump({"at": int((now - 60) * 1000)}, open(os.path.join(cl, "claude-usage-last.json"), "w"))
    slug = "-gone-slug"
    today_no_record = session(proj, slug, "aaa00000-0000-0000-0000-000000000001", gone, max(midnight + 60, now - 7200))
    today_record = session(proj, slug, "aaa00000-0000-0000-0000-000000000002", gone, max(midnight + 60, now - 7200))
    open(os.path.join(cl, "claude-usage-ledger", "aaa00000-0000-0000-0000-000000000002.json"), "w").write("{}")
    old_no_record = session(proj, slug, "aaa00000-0000-0000-0000-000000000003", gone, midnight - 7200)

    ids = "aaa00000-0000-0000-0000-000000000001,aaa00000-0000-0000-0000-000000000002,aaa00000-0000-0000-0000-000000000003"
    rc, out = run(home, temp, "--delete-sessions", "--ids", ids)
    check("today's transcript with no usage record is refused", os.path.exists(today_no_record)
          and "REFUSED aaa00000-0000-0000-0000-000000000001" in out and "usage" in out, out)
    check("a transcript with a usage record is moved", not os.path.exists(today_record), out)
    check("yesterday's transcript the last push already counted is moved", not os.path.exists(old_no_record), out)

    # a husk slug (its folder is gone) that still holds today's record-less transcript
    husk = session(proj, "-gone-husk", "bbb00000-0000-0000-0000-000000000001", gone, max(midnight + 60, now - 7200))
    rc, out = run(home, temp, "--delete", "--match", "gone-husk")
    check("husk sweep keeps a slug that today's usage still reads", os.path.exists(husk) and "REFUSED" in out, out)

    # claude-mem's observer runs `claude` in ~/.claude-mem/observer-sessions/<n>: its own kind, never "owner"
    obs_cwd = os.path.join(home, ".claude-mem", "observer-sessions")  # the real cwd (2026-11-05)
    os.makedirs(obs_cwd)
    oslug = "-home--claude-mem-observer-sessions"
    obs_old = session(proj, oslug, "ccc00000-0000-0000-0000-000000000001", obs_cwd, midnight - 7200, entry="sdk-ts")
    obs_today = session(proj, oslug, "ccc00000-0000-0000-0000-000000000002", obs_cwd, max(midnight + 60, now - 7200), entry="sdk-ts")
    out = "\n".join(f"{r['kind']}  {r['id']}" for r in sweep_husks.sessions(home, "cur00000-0000-0000-0000-000000000000"))
    kinds = [l.split()[0] for l in out.splitlines() if "ccc00000" in l]
    check("observer transcripts are their own kind", kinds == ["observer", "observer"], out)
    rc, out = run(home, temp, "--delete-sessions", "--ids",
                  "ccc00000-0000-0000-0000-000000000001,ccc00000-0000-0000-0000-000000000002")
    check("an old observer transcript is moved", not os.path.exists(obs_old), out)
    check("today's observer transcript stays for the usage sheet", os.path.exists(obs_today), out)

sys.exit(1 if fails else 0)
