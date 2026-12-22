#!/usr/bin/env python3
"""Run every skill's self-checks, four at a time: python3 scripts/test.py

Also checks that each skills/<name>/SKILL.md declares its own folder name. Exit 1 on any failure.
"""
import os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def run(test):
    try:
        r = subprocess.run([sys.executable, test.name], cwd=test.parent, env=ENV, timeout=400,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        return test, r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return test, "timeout", ""


tests = sorted(ROOT.glob("skills/*/scripts/test_*.py"))
failed = [] if tests else ["no test found"]
for skill in sorted((ROOT / "skills").iterdir()):
    page = skill / "SKILL.md"
    name = re.search(r"^name: (\S+)$", page.read_text(encoding="utf-8"), re.M) if page.is_file() else None
    if not name or name[1] != skill.name:
        failed.append(f"{skill.name}: SKILL.md is missing or its name is not the folder's")
with ThreadPoolExecutor(4) as pool:
    for test, code, out in pool.map(run, tests):
        # a test that crashes prints no FAIL line, and one that prints FAIL may still exit 0: read both
        bad = code != 0 or re.search(r"^FAIL", out, re.M)
        print(f"{'FAIL' if bad else 'ok  '} {test.relative_to(ROOT).as_posix()}", flush=True)
        for line in re.findall(r"^skip.*", out, re.M):
            print("     " + line)
        if bad:
            failed.append(test.name)
            lines = [l for l in out.splitlines() if l.startswith("FAIL")] + out.splitlines()[-25:]
            print("\n".join("     " + l for l in lines) or f"     {code}")
print(f"{len(tests)} test files, {len(failed)} failures" + "".join("\n  " + f for f in failed))
sys.exit(bool(failed))
