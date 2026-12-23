#!/usr/bin/env python3
"""Self-check for companions.py, offline: python3 test_companions.py"""
import contextlib, io, sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parent))
import companions as c

fails = 0


def check(label, ok, got=""):
    global fails
    print(("ok   " if ok else "FAIL ") + label + ("" if ok else f": {got!r}"))
    fails += not ok


def run(which, code, dry_run=False, stack=False):
    """(exit code, output, commands run) with no real command started"""
    ran, out = [], io.StringIO()
    c.shutil = SimpleNamespace(which=which)
    c.subprocess = SimpleNamespace(run=lambda a: ran.append(a) or SimpleNamespace(returncode=code(a)))
    with contextlib.redirect_stdout(out):
        rc = c.main(dry_run, stack)
    return rc, out.getvalue(), ran


found = lambda name: "/bin/" + name
rc, out, ran = run(found, lambda a: 0)
check("every step runs and exits 0", rc == 0 and len(ran) == len(c.STEPS), (rc, ran))
check("the stack list is left out unless asked for", not any("tiptap" in a for a in ran), ran)
rc, out, ran = run(found, lambda a: 0, stack=True)
check("--stack adds its sources after the companions", rc == 0 and len(ran) == len(c.STEPS) + len(c.STACK)
      and any("tiptap" in a for a in ran), ran)
rc, out, ran = run(found, lambda a: 0, dry_run=True)
check("--dry-run starts nothing", rc == 0 and not ran and "mattpocock/skills" in out, (rc, ran))
rc, out, ran = run(found, lambda a: int("stablyai/orca" in a))
check("one failure is named, the rest still run, exit 1",
      rc == 1 and len(ran) == len(c.STEPS) and out.count("FAILED") == 1, (rc, out))
rc, out, ran = run(lambda n: None if n == "claude" else "/bin/" + n, lambda a: 0)
check("a missing claude is named and skills still install", rc == 1 and len(ran) == 2 and "not on PATH" in out, out)
sys.exit(1 if fails else 0)
