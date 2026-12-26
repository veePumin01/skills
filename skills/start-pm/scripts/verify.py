#!/usr/bin/env python3
"""Mechanical diff facts about one lane's work: python3 verify.py <repo> <base> [head] [--dispatch ID | --task FILE|-]
--dispatch reads the lane's spec (its SCOPE block) from Orca's brief, where dispatch.py left its one copy;
--task takes a spec file instead, and `-` reads it from stdin.
The lane's EVIDENCE lines are read by the PM from its worker_done report, not here.

Prints one line per fact and judges nothing. The PM reads the lines and decides; there is no verdict.
  DELETED-TEST <file>: <name>   a test this diff removes (a whole deleted test file names the file)
  LOOSENED <file>: <why>        a test file gained a skip/only, or holds fewer assertions than at base
  DELETED <file>                a non-test file this diff removes
  BINARY <file>                 a binary file this diff adds or changes
  CONFIG <file>                 a Claude, agent or CI config path in the diff
  OUTSCOPE <file>               a changed file no SCOPE path line names
  STRAY <file>                  an untracked file in the worktree
  IDENTITY <name> <email>       who authored and committed the lane's commits, with a count of each
  MIGRATION <old> -> <new>      a migration renamed to a different number
A SCOPE line is a path when it is one word holding a /, a backslash or a dot, or named like Makefile. In backticks,
any one word is a path, and so is a name with spaces that starts with a folder or ends in / or a file extension.
A directory entry ends in /.
"""
import argparse, os, re, shutil, subprocess, sys

TXT = dict(text=True, encoding="utf-8", errors="replace")
for _s in (sys.stdout, sys.stderr):  # a cp1252 console must not crash on a non-ASCII path
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
TESTISH = re.compile(r"(_test\.go|\.(?:test|spec)\.[cm]?[jt]sx?|(^|/)test_[^/]+\.py|_test\.py)$")
GO_TEST = re.compile(r"^func (Test\w+)\(")
JS_TEST = re.compile(r"^\s*(?:it|test)(?:\.each\([^)]*\))?\(\s*(['\"`])(.+?)\1")
PY_TEST = re.compile(r"^\s*(?:async\s+)?def (test\w+)\(")
LOOSE = re.compile(r"\b(?:it|test|describe)\.(?:skip|only|todo)\b|\bt\.Skip\(|\bxit\(|\bxdescribe\("
                   r"|@(?:pytest\.mark\.skip|unittest\.skip)|pytest\.skip\(")
GO_ASSERT = re.compile(r"\b(?:t|tb|tt|b)\.(?:Error|Errorf|Fatal|Fatalf|Fail|FailNow)\b|\.Require\(\)\.\w+\("
                       r"|\b(?:require|assert)\.\w+\(")
JS_ASSERT = re.compile(r"\bexpect(?:\.(?:soft|poll))?\(")
PY_ASSERT = re.compile(r"\bassert\b|self\.assert\w+\(")
CONFIG = re.compile(r"(^|/)\.claude(/|$)|^\.mcp\.json$|(^|/)(CLAUDE|AGENTS)\.md$|^\.github/workflows/", re.I)
MIGRATION = re.compile(r"(^|/)migrations?/")
NUM_IN_NAME = re.compile(r"(?:^|/)(\d+)[_-]")


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo, "-c", "core.quotePath=false", *args], capture_output=True, **TXT)
    if r.returncode:
        sys.exit(f"verify.py: git {' '.join(args)} failed: {r.stderr.strip()[:300]}")
    return r.stdout


# ---- the task's SCOPE block: path lines are facts, prose is the PM's to read
LIST_MARKER = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
SCOPE_KEY = re.compile(r"^(?:Parallel lanes:|[A-Z]{3,}[A-Z0-9 ().,/#-]*(?::| \())")


def scope_paths(text):
    """The PATH LINES of the task's `SCOPE:` block: the header's own tail and the lines under it up to the
    next KEY: header or a blank line, each after its list marker and backticks. Prose lines are skipped,
    and Thai prose is often one word: a bare word needs backticks unless it looks like a path."""
    head, lines, on = "", [], False
    for line in (text or "").splitlines():
        if not on:
            if line.startswith("SCOPE:"):
                on, head = True, line[6:].strip()
            continue
        if not line.strip() or SCOPE_KEY.match(line):
            break
        lines.append(line)
    paths = []
    for line in [head] + lines:
        t = LIST_MARKER.sub("", line).strip()
        quoted = re.fullmatch(r"`(\S+|[^\s`]*[/\\][^`]*|[^`]*(?:[/\\]|\.\w+))`(?: \(new\))?", t, re.I)
        m = quoted or re.fullmatch(r"(\S+?)(?: \(new\))?", t.replace("`", ""), re.I)
        if m and (quoted or re.search(r"[/\\.]|^[A-Za-z]+file$", m.group(1))):
            paths.append(m.group(1))
    return list(dict.fromkeys(paths))


def in_scope(path, allowed):
    """The exact path, a directory entry ending in /, or a bare entry by the path's last component.
    A SCOPE line typed on Windows carries backslashes; git's changed paths carry forward slashes."""
    path = path.replace("\\", "/")
    allowed = [a.replace("\\", "/") for a in allowed]
    return any(path == a or (a.endswith("/") and path.startswith(a))
               or ("/" not in a and path.rsplit("/", 1)[-1] == a) for a in allowed)


def name_status(z):
    """[(status, old, new)] from `git diff --name-status -z`; a rename carries both paths."""
    fields, out, i = z.split("\0"), [], 0
    while i < len(fields) and fields[i]:
        if fields[i][:1] in ("R", "C"):
            out.append((fields[i], fields[i + 1], fields[i + 2]))
            i += 3
        else:
            out.append((fields[i], fields[i + 1], fields[i + 1]))
            i += 2
    return out


def test_name(line):
    for pat in (GO_TEST, JS_TEST, PY_TEST):
        m = pat.match(line)
        if m:
            return m.group(m.lastindex)
    return None


def asserts(repo, ref, path):
    """Assertion count of one test file at `ref`; a full-line // comment holds none."""
    src = re.sub(r"(?m)^\s*//.*$", "", git(repo, "show", f"{ref}:{path}"))
    pat = GO_ASSERT if path.endswith("_test.go") else PY_ASSERT if path.endswith(".py") else JS_ASSERT
    return len(pat.findall(src))


def scan(diff):
    """Walk a unified diff: (kind, file, text) for a removed test name, or an added loosening marker."""
    path = None
    for raw in diff.splitlines():
        if raw.startswith("diff --git "):
            path = raw.split(" b/", 1)[-1]
            continue
        if raw.startswith(("+++", "---", "@@")) or not path or not TESTISH.search(path):
            continue
        if raw[:1] not in ("+", "-"):
            continue
        sign, body = raw[0], raw[1:]
        name = test_name(body)
        if name and sign == "-":
            yield "DELETED-TEST", path, name
        elif sign == "+" and LOOSE.search(body):
            yield "LOOSENED", path, body.strip()[:120]


def read_input(path):
    return sys.stdin.buffer.read().decode("utf-8", "replace") if path == "-" else open(path, encoding="utf-8", errors="replace").read()


def lane_of(worker):
    """The lane's folder name, from a workspace path in either separator (Windows writes backslashes)."""
    return str(worker.get("workspace", "")).replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]


def orca_brief(dispatch):
    """The spec Orca holds for a Dispatch: the text under its brief's `=== TASK ===` line (measured 2026-12-08)."""
    orca = os.environ.get("ORCA_CLI_COMMAND") or shutil.which("orca") or "orca"
    r = subprocess.run([orca, "orchestration", "brief", "--dispatch", dispatch, "--environment", "local"],
                       capture_output=True, **TXT)
    if r.returncode or "=== TASK ===" not in r.stdout:
        sys.exit(f"verify.py: no TASK block in `orca orchestration brief --dispatch {dispatch}`: "
                 f"{(r.stdout + r.stderr).strip()[:300]}")
    return r.stdout.split("=== TASK ===", 1)[1]


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo")
    ap.add_argument("base")
    ap.add_argument("head", nargs="?", default="HEAD")
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--dispatch", help="the lane's Dispatch id: its spec is read from Orca's brief")
    src.add_argument("--task", help="a spec file carrying the SCOPE block, or - for stdin")
    a = ap.parse_args(argv[1:])
    repo = os.path.abspath(a.repo)
    head = a.head
    mb = git(repo, "merge-base", a.base, head).strip()
    if not mb:
        sys.exit(f"verify.py: {a.base} and {head} share no history")
    rng = f"{mb}..{head}"

    status = name_status(git(repo, "diff", "--name-status", "-M", "-z", mb, head))
    changed = git(repo, "diff", "--name-only", "--no-renames", "-z", rng).split("\0")[:-1]
    diff = git(repo, "diff", "--unified=0", rng)
    numstat = git(repo, "diff", "--numstat", "--no-renames", rng).splitlines()

    seen = set()

    def say(line):
        if line not in seen:
            seen.add(line)
            print(line)

    for kind, path, text in scan(diff):
        say(f"{kind} {path}: {text}")
    for st, old, new in status:
        if st == "D" and TESTISH.search(old):
            say(f"DELETED-TEST {old}: whole file")
        elif st == "D":
            say(f"DELETED {new}")
        if st[:1] == "R" and MIGRATION.search(old) and MIGRATION.search(new):
            o, n = NUM_IN_NAME.search(old), NUM_IN_NAME.search(new)
            if o and n and o.group(1) != n.group(1):
                say(f"MIGRATION {old} -> {new}: number {o.group(1)} -> {n.group(1)}")
    for st, old, new in status:
        if not (TESTISH.search(old) or TESTISH.search(new)):
            continue
        n = 0 if st == "A" else asserts(repo, mb, old)
        m = 0 if st == "D" else asserts(repo, head, new)
        if m < n:
            say(f"LOOSENED {new}: asserts {n}->{m}")
    for line in numstat:
        parts = line.split("\t")
        if len(parts) == 3 and parts[0] == "-":
            say(f"BINARY {parts[2]}")
    for p in changed:
        if CONFIG.search(p):
            say(f"CONFIG {p}")
    if a.task or a.dispatch:
        try:
            text = orca_brief(a.dispatch) if a.dispatch else read_input(a.task)
        except OSError:
            sys.exit(f"verify.py: cannot read --task {a.task}")
        paths = scope_paths(text)
        if not paths:
            say("SCOPE none: no path line in this spec; a fix or review spec often has none, so pass the build's --dispatch")
        for p in changed:
            if paths and not in_scope(p, paths):
                say(f"OUTSCOPE {p}")
    who = {}
    for line in git(repo, "log", "--format=%an <%ae>%x00%cn <%ce>", rng).splitlines():
        for i, name in enumerate(line.split("\0")):
            who.setdefault(name, [0, 0])[i] += 1
    for name, (wrote, committed) in who.items():
        say(f"IDENTITY {name}: author of {wrote}, committer of {committed}")
    for line in git(repo, "status", "--porcelain", "-z", "--untracked-files=all").split("\0"):
        if line.startswith("?? "):
            say(f"STRAY {line[3:]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
