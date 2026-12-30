#!/usr/bin/env python3
"""Self-check for companions.py, offline: python3 test_companions.py"""
import contextlib, io, os, subprocess, sys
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
    c.subprocess = SimpleNamespace(run=lambda a, **k: ran.append(a) or SimpleNamespace(returncode=code(a)))
    with contextlib.redirect_stdout(out):
        rc = c.main(dry_run, stack)
    return rc, out.getvalue(), ran


found = lambda name: "/bin/" + name
rc, out, ran = run(found, lambda a: 0)
check("every step runs and exits 0", rc == 0 and len(ran) == len(c.STEPS), (rc, ran))
check("the stack list is left out unless asked for", not any("gsap-core" in a for a in ran), ran)
rc, out, ran = run(found, lambda a: int("get" in a), stack=True)
added = [a for a in ran if a[1:3] == ["mcp", "add"]]
check("--stack adds its sources and MCP servers after the companions",
      rc == 0 and any("gsap-core" in a for a in ran) and len(added) == len(c.MCP) == 2
      and len(ran) == len(c.STEPS) + len(c.STACK) + 2 * len(c.MCP), (rc, ran))
rc, out, ran = run(found, lambda a: 0, stack=True)
check("an MCP server already there is left alone", rc == 0 and not any("add" in a and "mcp" in a for a in ran)
      and out.count("already") == 2, (rc, out))
rc, out, ran = run(found, lambda a: int("mcp" in a), stack=True)
check("an MCP server that cannot be added is named", rc == 1 and out.count("FAILED") == 2, (rc, out))
rc, out, ran = run(found, lambda a: 0, dry_run=True, stack=True)
check("--dry-run --stack prints the MCP servers and starts nothing", rc == 0 and not ran and "nuxt.com/mcp" in out, out)
rc, out, ran = run(found, lambda a: 0, dry_run=True)
check("--dry-run starts nothing", rc == 0 and not ran and "mattpocock/skills" in out, (rc, ran))
rc, out, ran = run(found, lambda a: int("stablyai/orca" in a))
check("one failure is named, the rest still run, exit 1",
      rc == 1 and len(ran) == len(c.STEPS) and out.count("FAILED") == 1, (rc, out))
rc, out, ran = run(lambda n: None if n == "claude" else "/bin/" + n, lambda a: 0)
check("a missing claude is named and skills still install", rc == 1 and len(ran) == 2 and "not on PATH" in out, out)
r = subprocess.run([sys.executable, c.__file__, "--help"], capture_output=True, text=True, env={**os.environ, "PATH": ""})
check("--help prints the usage and installs nothing", r.returncode == 0 and "usage" in r.stdout.lower() and "$ npx" not in r.stdout, r.stdout)
sys.exit(1 if fails else 0)
