#!/usr/bin/env python3
"""End-to-end proof of one start-pm lane, Orca's record to the close: python3 test_e2e.py

A throwaway repo, a temp HOME and a fake `orca` stand in for the machine, so no call reaches the
network, the user's home or a live lane: Orca's worker-list names the lane, a real worktree holds its
work, and lane_close releases the worker, removes the worktree, sweeps the transcript and prints tokens.
"""
import json, os, pathlib, subprocess, sys, tempfile, time

if sys.platform == "win32":
    print("FAIL this fixture is POSIX-only (fake orca script, git worktrees); the scripts it checks run on Windows")
    sys.exit(1)

HERE = pathlib.Path(__file__).parent
fails = 0


def check(name, ok, got=""):
    global fails
    fails += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f": {got}"))


FAKE = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
a = sys.argv[1:]
if a[:1] == ["--version"]:
    print("fake"); sys.exit(0)
if a[:2] == ["worktree", "rm"]:
    wt = next((x[5:] for x in a if x.startswith("path:")), "").rstrip("/")
    repo = os.path.dirname(subprocess.run(
        ["git", "-C", wt, "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True, text=True).stdout.strip())
    subprocess.run(["git", "-C", repo, "worktree", "remove", "--force", wt], capture_output=True)
    print('{"ok":true,"result":{}}'); sys.exit(0)
if a[:2] == ["orchestration", "worker-list"]:
    wt = os.environ["E2E_WORKTREE"]
    print(json.dumps({"ok": True, "result": {"workers": [
        {"taskId": "task_e2e", "dispatchId": "ctx_e2e", "terminal": "term_e2e",
         "state": "succeeded", "workspace": "repo0000::" + wt}]}})); sys.exit(0)
if a[:2] == ["terminal", "list"]:
    print('{"ok":true,"result":{"terminals":[]}}'); sys.exit(0)
print('{"ok":true,"result":{}}')
'''


def sh(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True,
                          env={k: v for k, v in os.environ.items()
                               if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}).stdout


def run(script, tmp, home, *args):
    env = dict(os.environ, HOME=home, START_PM_HOME=home, CLAUDE_CODE_SESSION_ID="e2e",
               ORCA_CLI_COMMAND=os.path.join(tmp, "orca"), E2E_WORKTREE=os.path.join(tmp, "lane-a"))
    r = subprocess.run([sys.executable, str(HERE / script), *args], capture_output=True, text=True,
                       env=env, cwd=tmp)
    return r.returncode, r.stdout + r.stderr


with tempfile.TemporaryDirectory() as tmp:
    tmp = os.path.realpath(tmp)
    remote, repo = os.path.join(tmp, "remote.git"), os.path.join(tmp, "repo")
    sh("git", "init", "-q", "--bare", remote)
    sh("git", "init", "-q", "-b", "main", repo)
    sh("git", "-C", repo, "remote", "add", "origin", remote)
    sh("git", "-C", repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
    sh("git", "-C", repo, "push", "-q", "origin", "main")
    wt = os.path.join(tmp, "lane-a")
    sh("git", "-C", repo, "worktree", "add", "-q", "-b", "lane-a", wt, "main")
    open(os.path.join(wt, "work.txt"), "w").write("lane work\n")
    sh("git", "-C", wt, "add", "work.txt")
    sh("git", "-C", wt, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "lane work")
    sh("git", "-C", wt, "push", "-q", "origin", "lane-a")
    home = os.path.join(tmp, "home")
    os.makedirs(os.path.join(home, ".claude"))
    os.makedirs(os.path.join(home, ".local/state/start-pm/sessions/e2e"))
    open(os.path.join(tmp, "orca"), "w").write(FAKE)
    os.chmod(os.path.join(tmp, "orca"), 0o755)
    # the lane's transcript: Orca's task line is what ties the session to the lane
    slug = wt.replace("/", "-").replace(".", "-")
    proj = os.path.join(home, ".claude/projects", slug)
    os.makedirs(proj)
    tr = os.path.join(proj, "e2e00000-0000-0000-0000-000000000000.jsonl")
    now = time.time()
    open(tr, "w").write(json.dumps({"type": "user", "cwd": wt, "entrypoint": "cli",
                                    "message": {"content": "Your task ID is: task_e2e\n"}}) + "\n"
                        + json.dumps({"type": "assistant", "message": {"id": "m1", "usage": {
                            "input_tokens": 5, "output_tokens": 6,
                            "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}}}) + "\n")
    os.utime(tr, (now - 7200, now - 7200))
    open(os.path.join(home, ".local/state/start-pm/sessions/e2e/brief.md"), "w").write(
        f"session: e2e\nname: demo\nrepo: {repo}\nbase: main\nrun: run_e2e\n")

    sh("git", "-C", repo, "merge", "-q", "--ff-only", "lane-a")
    sh("git", "-C", repo, "push", "-q", "origin", "main")
    rc, out = run("lane_close.py", tmp, home, "--run", "run_e2e", "--worktree", wt)
    check("lane_close closes the lane Orca's worker-list names: no worktree, no transcript",
          rc == 0 and f"CLOSED {wt}" in out and not os.path.exists(wt) and not os.path.exists(tr), out)
    check("the digest gets the lane's tokens line",
          "tokens lane-a: in=5 out=6 cache_write=0 cache_read=0" in out, out)
