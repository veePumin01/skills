#!/usr/bin/env python3
"""Self-check for verify.py, the mechanical diff facts: python3 test_verify.py

Each case builds a throwaway git repo with a base commit and a head commit, runs the real verify.py
against them, and reads the lines it printed. No network and no real repo are touched.
"""
import os, pathlib, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
from fake_cli import fake_cli  # noqa: E402
fails = 0


def check(name, ok, got=""):
    global fails
    fails += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f": {got}"))


def sh(*cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=True).stdout


def repo(tmp, name, base, head):
    """A repo whose base commit holds `base` ({path: text}) and head commit holds `head` on top of it."""
    d = os.path.join(tmp, name)
    os.makedirs(d)
    sh("git", "init", "-q", "-b", "main", d)
    def write(files, drop=()):
        for p, body in files.items():
            full = os.path.join(d, p)
            os.makedirs(os.path.dirname(full) or d, exist_ok=True)
            mode = "wb" if isinstance(body, bytes) else "w"
            with open(full, mode) as f:
                f.write(body)
        for p in drop:
            sh("git", "-C", d, "rm", "-q", p)
        sh("git", "-C", d, "add", "-A")
        sh("git", "-C", d, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "c")
    write(base)
    write(head.get("files", {}), head.get("drop", ()))
    return d


def verify(d, *args, stdin=None, env=None):
    r = subprocess.run([sys.executable, str(HERE / "verify.py"), d, "HEAD~1", "HEAD", *args],
                       capture_output=True, text=True, input=stdin, env={**os.environ, **(env or {})})
    return r.returncode, r.stdout + r.stderr


TASK = """TICKET: t
SCOPE: only these files
- src/
- package.json
- docs folder
"""


with tempfile.TemporaryDirectory() as tmp:
    d = repo(tmp, "deleted-test", {
        "pkg/test_a.py": "def test_gone():\n    assert 1\ndef test_keep():\n    assert 2\n"},
        {"files": {"pkg/test_a.py": "def test_keep():\n    assert 2\n"}})
    rc, out = verify(d)
    check("a removed test names its file and its name",
          rc == 0 and "DELETED-TEST pkg/test_a.py: test_gone" in out, out)

    d = repo(tmp, "deleted-test-file", {"pkg/test_a.py": "def test_gone():\n    assert 1\n"},
             {"drop": ["pkg/test_a.py"]})
    rc, out = verify(d)
    check("a whole deleted test file names the file",
          rc == 0 and "DELETED-TEST pkg/test_a.py: whole file" in out, out)

    d = repo(tmp, "loose-count", {"pkg/test_b.py": "def test_x():\n    assert 1\n    assert 2\n    assert 3\n"},
             {"files": {"pkg/test_b.py": "def test_x():\n    assert 1\n"}})
    rc, out = verify(d)
    check("a test file that lost assertions is a LOOSENED line with the counts",
          rc == 0 and "LOOSENED pkg/test_b.py: asserts 3->1" in out, out)

    d = repo(tmp, "loose-skip", {"web/a.test.js": "it('a', () => { expect(1).toBe(1) })\n"},
             {"files": {"web/a.test.js": "it.skip('a', () => { expect(1).toBe(1) })\n"}})
    rc, out = verify(d)
    check("an added skip is a LOOSENED line",
          rc == 0 and "LOOSENED web/a.test.js:" in out and "it.skip" in out, out)

    d = repo(tmp, "deleted-file", {"pkg/route.go": "package pkg\n"}, {"drop": ["pkg/route.go"]})
    rc, out = verify(d)
    check("a deleted non-test file is a DELETED line", rc == 0 and "DELETED pkg/route.go" in out, out)

    d = repo(tmp, "binary", {"a.txt": "x\n"}, {"files": {"web/sample.png": b"\x89PNG\r\n\x1a\n\x00\x00"}})
    rc, out = verify(d)
    check("an added binary is a BINARY line", rc == 0 and "BINARY web/sample.png" in out, out)

    d = repo(tmp, "config", {"a.txt": "x\n"}, {"files": {".claude/settings.json": "{}\n"}})
    rc, out = verify(d)
    check("a Claude config path is a CONFIG line", rc == 0 and "CONFIG .claude/settings.json" in out, out)

    d = repo(tmp, "scope", {"src/a.ts": "x\n", "package.json": "{}\n", "docs/b.md": "x\n"},
             {"files": {"src/a.ts": "y\n", "package.json": "{\"a\":1}\n", "docs/b.md": "y\n"}})
    task = os.path.join(tmp, "task.md")
    open(task, "w").write(TASK)
    rc, out = verify(d, "--task", task)
    check("a SCOPE path line covers its files, and prose covers nothing",
          rc == 0 and "OUTSCOPE docs/b.md" in out and "OUTSCOPE src/a.ts" not in out
          and "OUTSCOPE package.json" not in out, out)

    d = repo(tmp, "stray", {"a.txt": "x\n"}, {"files": {"a.txt": "y\n"}})
    open(os.path.join(d, ".r.diff"), "w").write("scratch\n")
    rc, out = verify(d)
    check("an untracked file in the worktree is a STRAY line", rc == 0 and "STRAY .r.diff" in out, out)

    d = os.path.join(tmp, "migration")
    os.makedirs(os.path.join(d, "migrations"))
    sh("git", "init", "-q", "-b", "main", d)
    open(os.path.join(d, "migrations", "0001_init.sql"), "w").write("-- one\n")
    sh("git", "-C", d, "add", "-A")
    sh("git", "-C", d, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "base")
    sh("git", "-C", d, "mv", "migrations/0001_init.sql", "migrations/0002_init.sql")
    sh("git", "-C", d, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "renumber")
    rc, out = verify(d)
    check("a migration renamed to another number names both numbers",
          rc == 0 and "MIGRATION migrations/0001_init.sql -> migrations/0002_init.sql: number 0001 -> 0002" in out, out)

    d = repo(tmp, "spec-stdin", {"a.txt": "x\n", "b.txt": "x\n"}, {"files": {"a.txt": "y\n", "b.txt": "y\n"}})
    rc, out = verify(d, "--task", "-", stdin="TICKET: inline\nSCOPE:\na.txt\n")
    check("a spec piped on stdin scopes the diff with --task -",
          rc == 0 and "OUTSCOPE b.txt" in out and "OUTSCOPE a.txt" not in out, out)
    # Orca's brief: the preamble, then the spec verbatim under `=== TASK ===` (measured 2026-12-08)
    fake = os.path.join(tmp, "orca")
    orca = fake_cli(fake, "#!/bin/sh\necho \"$@\" > \"$0.args\"\nprintf 'preamble SCOPE:\\nb.txt\\n\\n"
                          "=== TASK ===\\nTICKET: inline\\nSCOPE:\\na.txt\\n\\n===\\n'\n")
    rc, out = verify(d, "--dispatch", "ctx_1", env={"ORCA_CLI_COMMAND": orca})
    args = open(fake + ".args").read() if os.path.exists(fake + ".args") else ""
    check("--dispatch reads the spec from Orca's brief, the TASK block only",
          rc == 0 and "OUTSCOPE b.txt" in out and "OUTSCOPE a.txt" not in out
          and "brief --dispatch ctx_1" in args, (out, args))
    rc, out = verify(d, "--report", "-", stdin="EVIDENCE: ./x -> exit=0\n")
    check("--report is gone: the PM reads EVIDENCE from the report itself", rc != 0, out)

    d = repo(tmp, "verdict", {"a.txt": "x\n"}, {"files": {"a.txt": "y\n"}})
    rc, out = verify(d)
    check("no verdict line is printed", rc == 0
          and not any(l.strip().startswith(("CLEAN", "NOT-CLEAN")) for l in out.splitlines()), out)

sys.exit(1 if fails else 0)
