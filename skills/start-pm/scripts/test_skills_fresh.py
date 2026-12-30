#!/usr/bin/env python3
"""Self-check for skills_fresh.py, offline: python3 test_skills_fresh.py"""
import contextlib, io, os, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import skills_fresh as s

fails = 0


def check(label, ok, got=""):
    global fails
    print(("ok   " if ok else "FAIL ") + label + ("" if ok else f": {got!r}"))
    fails += not ok


def entry(path, sha):
    return {"skillPath": path + "/SKILL.md", "skillFolderHash": sha, "updatedAt": "2026-12-01T00:00:00Z"}


tree = []
for path, sha in (("skills/a/map", "1"), ("skills/a/map/skills/child", "9"), ("skills/a/spec", "22"), ("skills/b/fresh", "3"), ("skills/deprecated/old", "4")):
    tree += [{"path": path, "type": "tree", "sha": sha}, {"path": path + "/SKILL.md", "type": "blob", "sha": "x"}]
mine = {"map": entry("skills/a/map", "1"), "spec": entry("skills/a/spec", "2"), "lost": entry("skills/a/lost", "5")}
check("same hash is current, another is changed, a missing folder is gone, an unknown one is new",
      s.compare(mine, tree) == (["spec"], ["lost"], ["fresh"]), s.compare(mine, tree))

s.api = lambda p: {"tree": tree} if "trees" in p else [{"commit": {"message": "spec: ask first\n\nbody"}}]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    s.report("o/r", mine, False)
out = buf.getvalue()
check("a changed skill names what changed upstream", "CHANGED spec: spec: ask first\n" in out, out)
check("without --update it only says how to", "rerun with --update" in out and "UPDATED" not in out, out)
check("a source with a change is never called current", "CURRENT" not in out, out)

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    s.report(s.STACK[0], mine, False)
check("a stack source reports changes but lists no new skill", "CHANGED spec" in buf.getvalue()
      and "NEW" in out and "NEW" not in buf.getvalue(), buf.getvalue())
import companions
stack = {step[len(companions.SKILLS)] for step in companions.STACK}
more = {row.split("`")[1] for row in (Path(s.__file__).resolve().parent.parent / "references/more-skills.md")
        .read_text(encoding="utf-8").splitlines() if row.startswith("| `")} - {"https://ui.nuxt.com"}
check("every GitHub source of --stack and of more-skills.md is checked, in one of the two only",
      stack | more == set(s.STACK) and not stack & more, stack ^ more ^ set(s.STACK))

with tempfile.TemporaryDirectory() as home:
    r = subprocess.run([sys.executable, s.__file__], env={**os.environ, "HOME": home, "USERPROFILE": home},
                       capture_output=True, text=True)
    check("no lock file fails loudly", r.returncode != 0 and "UNKNOWN" in r.stderr, (r.returncode, r.stderr))
sys.exit(1 if fails else 0)
