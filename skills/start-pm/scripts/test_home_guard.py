#!/usr/bin/env python3
"""Self-check: the suite's state-touching paths never write the real home: python3 test_home_guard.py

Snapshots every real root a run can write (the start-pm state folder, ~/.claude.json
and ~/.claude/projects) for this run's own paths only, runs the sweep's PM-state delete and lane_close's
destructive close against a throwaway repo and a temp HOME while a second thread writes the real projects
root, then proves no path carrying this run's identity reached a real root.
"""
import atexit, hashlib, json, os, pathlib, subprocess, sys, tempfile, threading, time

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
from fake_cli import fake_cli  # noqa: E402
HOME = os.path.expanduser("~")
fails = 0


def check(label, ok, got=""):
    global fails
    fails += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f": {got}"))


def snapshot(root, deep=True):
    """Every path under `root`; deep adds size, mtime and a content hash, else only the path set. '' when absent."""
    root = pathlib.Path(root)
    if not root.exists():
        return ""
    if root.is_file():
        if not deep:
            return "file"
        return f"{root.stat().st_size}\t{root.stat().st_mtime_ns}\t{hashlib.sha256(root.read_bytes()).hexdigest()}"
    out = []
    for p in sorted(root.rglob("*")):
        rel = str(p.relative_to(root))
        if p.is_file() and deep:
            out.append(f"{rel}\t{p.stat().st_size}\t{p.stat().st_mtime_ns}\t{hashlib.sha256(p.read_bytes()).hexdigest()}")
        else:
            out.append(rel + ("" if p.is_file() else "/"))
    return "\n".join(out)


def claude_json_view(path):
    """The keys a close could change (top level and every project entry), never the file's churn."""
    try:
        d = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    projects = d.get("projects") if isinstance(d.get("projects"), dict) else {}
    return "\n".join(sorted(d)) + "\n--projects--\n" + "\n".join(sorted(projects))


ROOTS = {
    "state": os.path.join(HOME, ".local/state/start-pm"),
    "projects": os.path.join(HOME, ".claude/projects"),
}


# This run's identity: its session ids, worktree name and run ids. A live session writing anything
# else into a real root mid-run is churn, not this lane's leak.
MARKERS = ("grd00000-0000-0000-0000-00000000000", "cur00000-0000-0000-0000-00000000000",
           "lane-guard", "run_1", "run_done")


def real_view():
    """The real-root entries carrying this run's identity. A live session churns the rest of a root
    mid-run (a new project dir) and must never read as a leak; state keeps content hashes,
    projects and ~/.claude.json only their path/key sets."""
    view = {"state": snapshot(ROOTS["state"]),
            "projects": snapshot(ROOTS["projects"], deep=False),
            "claude_json": claude_json_view(os.path.join(HOME, ".claude.json"))}
    return {k: "\n".join(line for line in v.splitlines() if any(m in line for m in MARKERS))
            for k, v in view.items()}


class ConcurrentWriter(threading.Thread):
    """A second thread writing the real projects root mid-run, as another live session would."""
    def __init__(self, root):
        super().__init__(daemon=True)
        self.root = root
        self.path = os.path.join(root, f"concurrent-writer-{os.getpid()}.jsonl")
        self.go, self.written = threading.Event(), threading.Event()

    def run(self):
        self.go.wait()
        try:
            if os.path.isdir(self.root):
                open(self.path, "w").write("another session\n")
        except OSError:
            pass
        self.written.set()

    def stop(self):
        try:
            os.unlink(self.path)
        except OSError:
            pass


before = real_view()
writer = ConcurrentWriter(ROOTS["projects"])
atexit.register(writer.stop)  # a failing run must not leave its file in the real root either
writer.start()

FAKE = r'''#!/bin/sh
if [ "$1" = orchestration ] && [ "$2" = worker-list ]; then
  echo '{"ok":true,"result":{"workers":[{"taskId":"task_grd","dispatchId":"ctx_grd","terminal":"term_grd","state":"succeeded","workspace":"repo0000::'"$GUARD_WT"'"}]}}'
  exit 0
fi
if [ "$1" = terminal ] && [ "$2" = list ]; then echo '{"ok":true,"result":{"terminals":[]}}'; exit 0; fi
if [ "$1" = worktree ] && [ "$2" = rm ]; then
  d=${4#path:}
  common=$(git -C "$d" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)
  git -C "$(dirname "$common")" worktree remove --force "$d" 2>/dev/null || rm -rf "$d"
fi
echo '{"ok":true,"result":{}}'
'''


def sh(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True,
                          env={k: v for k, v in os.environ.items()
                               if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}).stdout


with tempfile.TemporaryDirectory() as tmp:
    home = os.path.join(tmp, "home")
    os.makedirs(home)
    d = os.path.join(home, ".local/state/start-pm/sessions", "grd00000-0000-0000-0000-000000000000")
    os.makedirs(d)
    open(os.path.join(d, "brief.md"), "w").write("session: s\nrun: run_done\n")
    t = time.time() - 10 * 86400
    os.utime(os.path.join(d, "brief.md"), (t, t))
    fake = fake_cli(os.path.join(tmp, "orca"), FAKE)
    env = dict(os.environ, ORCA_CLI_COMMAND=fake, START_PM_HOME=home,
               CLAUDE_CODE_SESSION_ID="cur00000-0000-0000-0000-000000000000")
    writer.go.set()
    writer.written.wait(5)
    r = subprocess.run([sys.executable, str(HERE / "sweep_husks.py"), "--home", home,
                        "--delete-pm-state", "--days", "0"], capture_output=True, text=True, env=env)
    check("the sweep ran its PM-state path and moved the temp session",
          r.returncode == 0 and not os.path.isdir(d) and "deleted=1" in r.stdout, r.stdout + r.stderr)

    if sys.platform == "win32":
        print("skip lane_close part is POSIX-only (its fake orca removes a worktree in sh)")
    else:
        # lane_close's destructive path: a throwaway repo, its worktree and transcript, a temp HOME
        remote, repo = os.path.join(tmp, "remote.git"), os.path.join(tmp, "repo")
        sh("git", "init", "-q", "--bare", remote)
        sh("git", "init", "-q", "-b", "main", repo)
        sh("git", "-C", repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
        sh("git", "-C", repo, "remote", "add", "origin", remote)
        sh("git", "-C", repo, "push", "-q", "origin", "main")
        wt = os.path.join(tmp, "lane-guard")
        sh("git", "-C", repo, "worktree", "add", "-q", "-b", "lane-guard", wt, "main")
        open(os.path.join(wt, "work.txt"), "w").write("x\n")
        sh("git", "-C", wt, "add", "work.txt")
        sh("git", "-C", wt, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "work")
        sh("git", "-C", wt, "push", "-q", "origin", "lane-guard")
        sh("git", "-C", repo, "merge", "-q", "--ff-only", "lane-guard")
        sh("git", "-C", repo, "push", "-q", "origin", "main")
        slug = wt.replace("/", "-").replace(".", "-")
        proj = os.path.join(home, ".claude/projects", slug)
        os.makedirs(proj)
        tr = os.path.join(proj, "grd00000-0000-0000-0000-000000000001.jsonl")
        open(tr, "w").write('{"type":"user","cwd":"%s","entrypoint":"cli","message":{"content":"Your task ID is: task_grd\\n"}}\n'
                            '{"type":"assistant","message":{"id":"m","usage":{"input_tokens":1,"output_tokens":2}}}\n' % wt)
        os.utime(tr, (time.time() - 7200,) * 2)
        env.update(GUARD_WT=wt)
        r = subprocess.run([sys.executable, str(HERE / "lane_close.py"), "--run", "run_1", "--worktree", wt],
                           capture_output=True, text=True, env=env)
        check("lane_close ran its destructive close inside the temp HOME",
              r.returncode == 0 and not os.path.exists(wt) and not os.path.exists(tr)
              and f"CLOSED {wt}" in r.stdout, r.stdout + r.stderr)

after = real_view()
writer.stop()
for name, label in (("state", "start-pm state root"),
                    ("projects", "~/.claude/projects"), ("claude_json", "~/.claude.json")):
    check(f"this run left no path of its own in the real {label}", before[name] == after[name],
          f"before={len(before[name])}B after={len(after[name])}B")

sys.exit(1 if fails else 0)
