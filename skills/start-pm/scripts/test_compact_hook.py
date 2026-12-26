#!/usr/bin/env python3
"""compact_hook.py speaks only in a session that has a brief, and hooks.json runs it on a compaction alone."""
import json, os, pathlib, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
bad = 0


def check(name, good, got=""):
    global bad
    bad += not good
    print(f"{'ok  ' if good else 'FAIL'} {name}{'' if good else f': {got!r}'}")


with tempfile.TemporaryDirectory() as home:
    folder = pathlib.Path(home, ".local/state/start-pm/sessions/abc-1")
    folder.mkdir(parents=True)
    (folder / "brief.md").write_text("name: x\n", encoding="utf-8")

    def hook(stdin):
        env = dict(os.environ, HOME=home, USERPROFILE=home)
        r = subprocess.run([sys.executable, str(HERE / "compact_hook.py")], input=stdin.encode(), capture_output=True, env=env)
        return r.returncode, r.stdout.decode("utf-8")

    rc, out = hook(json.dumps({"session_id": "abc-1", "source": "compact"}))
    check("a PM session gets its brief's path", rc == 0 and str(folder / "brief.md") in out, out)
    for name, stdin in (("a session with no brief", '{"session_id": "other"}'), ("a path as the id", '{"session_id": "../sessions/abc-1"}'),
                        ("input that is not JSON", "x"), ("input with no id", "[]")):
        check(f"{name}: silent, exit 0", hook(stdin) == (0, ""), hook(stdin))

groups = json.loads((HERE.parent / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]
check("it runs on a compaction only", list(groups) == ["SessionStart"] and [g["matcher"] for g in groups["SessionStart"]] == ["compact"], groups)
check("the command names the script", "/scripts/compact_hook.py" in groups["SessionStart"][0]["hooks"][0]["command"])
sys.exit(bool(bad))
