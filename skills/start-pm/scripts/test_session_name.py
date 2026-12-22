#!/usr/bin/env python3
"""Self-check for session_name.py: python3 test_session_name.py

The hook is driven from its command line on a temporary HOME: a brief names the session once, a title
already in the transcript stands, and two sessions never share a name.
"""
import json, os, pathlib, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).parent
fails = 0
serial = 0


def check(label, ok, got=""):
    global fails
    fails += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f": {got}"))


def run(home, sid, transcript, cwd):
    env = dict(os.environ, HOME=home, USERPROFILE=home)
    r = subprocess.run([sys.executable, str(HERE / "session_name.py")],
                       input=json.dumps({"session_id": sid, "transcript_path": transcript, "cwd": cwd}),
                       capture_output=True, text=True, env=env)
    return r.stdout.strip()


def title_of(out):
    return json.loads(out or "{}").get("hookSpecificOutput", {}).get("sessionTitle")


def titled(path, *names):
    with open(path, "a", encoding="utf-8") as f:
        for n in names:
            f.write(json.dumps({"type": "custom-title", "customTitle": n}) + "\n")


with tempfile.TemporaryDirectory() as root:
    home = os.path.join(root, "home")
    work = os.path.join(root, "work")
    os.makedirs(home)
    os.makedirs(work)

    def transcript():
        global serial
        serial += 1
        p = os.path.join(root, f"t{serial}.jsonl")
        open(p, "w").close()
        return p

    def brief(sid, text):
        d = pathlib.Path(home, ".local/state/start-pm/sessions", sid)
        d.mkdir(parents=True, exist_ok=True)
        (d / "brief.md").write_text(text, encoding="utf-8")

    check("no source: nothing printed", run(home, "s1", transcript(), work) == "")

    brief("s1", "session: s1\nname: <repo> <the work in 3-5 words>\n")
    check("a template placeholder is not a name", run(home, "s1", transcript(), work) == "")
    brief("s1", "session: s1\nname: shop slip wave  # the /rename name\n")
    check("the brief names the session, comment stripped",
          title_of(run(home, "s1", transcript(), work)) == "shop slip wave")

    tr = transcript()
    titled(tr, "shop slip wave")
    check("a name already titled is not set twice", run(home, "s1", tr, work) == "")
    titled(tr, "operator picked this")
    check("an operator rename stands while the brief name is unchanged", run(home, "s1", tr, work) == "")

    brief("s1", "session: s1\nname: shop go-live\n")
    check("a title is set once: a changed brief name leaves it", run(home, "s1", tr, work) == "")
    quoted = transcript()
    with open(quoted, "a", encoding="utf-8") as f:
        f.write(json.dumps({"type": "user", "message": {"content": 'the "custom-title" line'}}) + "\n")
    check("a message that only mentions custom-title is not a title",
          title_of(run(home, "s1", quoted, work)) == "shop go-live")
    brief("abcd1234", "name: Shop go-live\n")
    check("a name another session uses gets the short id",
          title_of(run(home, "abcd1234", transcript(), work)) == "Shop go-live #abcd")
    state = pathlib.Path(home, ".local/state/start-pm/sessions/s1")
    check("the hook writes nothing into the state folder", sorted(p.name for p in state.iterdir()) == ["brief.md"])
    open(os.path.join(work, "HANDOFF.md"), "w").write("# Handoff\n\nname: handoff shop work\n")
    check("a HANDOFF.md shared by a folder names no session", run(home, "s3", transcript(), work) == "")

    check("an odd session id is ignored", run(home, "../s1", transcript(), work) == "")

sys.exit(1 if fails else 0)
