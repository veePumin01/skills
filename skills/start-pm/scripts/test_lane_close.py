#!/usr/bin/env python3
"""Self-check for lane_close.py, the auto-clean of one settled lane: python3 test_lane_close.py

A fake `orca` records its calls and answers `worker-list` from $ORCA_WORKERS; a fixture repo, a bare
remote and a fixture home stand in for the machine, so no real lane, terminal or transcript is touched.
"""
import json, os, pathlib, shutil, subprocess, sys, tempfile, time

if sys.platform == "win32":
    print("skip this fixture is POSIX-only (a /bin/sh fake orca, symlinks); the scripts it checks run on Windows")
    sys.exit(0)

os.environ.update({f"GIT_{r}_{k}": v for r in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "t"), ("EMAIL", "t@t"))})
HERE = pathlib.Path(__file__).parent
# the installed sweep is lane_close.py's default; LANE_CLOSE_SWEEP points the fixtures at a staged one
SWEEP = os.environ.get("LANE_CLOSE_SWEEP")
fails = 0


def check(label, ok, got=""):
    global fails
    fails += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f": {got}"))


def sh(*cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=True).stdout


FAKE_ORCA = """#!/bin/sh
echo "$@" >> "$ORCA_LOG"
# `worktree rm --worktree path:<dir>` removes the folder, like Orca does
if [ "$1" = worktree ] && [ "$2" = rm ]; then d=${4#path:}; git -C "$d/.." worktree remove --force "$d" 2>/dev/null || rm -rf "$d"; fi
if [ "$1" = terminal ] && [ "$2" = list ]; then
  case "$ORCA_TERM_MODE" in
    empty) exit 0;;
    fail) exit 1;;
  esac
fi
if [ "$1" = terminal ] && [ "$2" = list ] && [ -n "$ORCA_TERM_LIST" ]; then echo "$ORCA_TERM_LIST"; exit 0; fi
# the default terminal list answers the shape Orca really prints: ok true with a terminals list
if [ "$1" = terminal ] && [ "$2" = list ]; then echo '{"ok":true,"result":{"terminals":[]}}'; exit 0; fi
# Orca's Run is the record: worker-list answers the rows the fixture wrote, page 2 when a cursor is given
if [ "$1" = orchestration ] && [ "$2" = worker-list ] && [ -n "$ORCA_WORKERS" ]; then
  case "$*" in *"--cursor"*)
    # ORCA_PAGES holds one reply per cursor, so a fixture can chain cursors (and cycle them)
    [ -n "$ORCA_PAGES" ] && { prev=""; for x in "$@"; do [ "$prev" = --cursor ] && c=$x; prev=$x; done; cat "$ORCA_PAGES/$c"; exit 0; }
    [ -n "$ORCA_WORKERS2" ] && { cat "$ORCA_WORKERS2"; exit 0; };; esac
  cat "$ORCA_WORKERS"; exit 0
fi
if [ "$1" = orchestration ] && [ "$2" = worker-release ] && [ -n "$ORCA_RELEASE_PENDING" ] && [ "$4" = "$ORCA_RELEASE_PENDING" ]; then
  echo '{"ok":false,"error":"release_pending"}'; exit 0
fi
echo '{"ok":true,"result":{}}'
"""


def workers(tmp, rows, state="succeeded", name="workers.json", nxt="", extra=None):
    """Write a worker-list reply: rows are (task, ctx, terminal, worktree) tuples; nxt is its nextCursor,
    extra fields ride on every row (a stopReason, say)."""
    out = os.path.join(tmp, name)
    json.dump({"ok": True, "result": {"workers": [
        dict({"taskId": t, "dispatchId": c, "terminal": h, "state": state, "workspace": "repo0000::" + w},
             **(extra or {}))
        for t, c, h, w in rows], "nextCursor": nxt}}, open(out, "w"))
    return out


def lane(tmp, name, dirty=False, pushed=True):
    """A repo with a lane worktree on its own branch; returns (repo, worktree, branch)."""
    remote, repo = os.path.join(tmp, "remote.git"), os.path.join(tmp, "repo")
    if not os.path.exists(repo):
        sh("git", "init", "-q", "--bare", remote)
        sh("git", "init", "-q", "-b", "main", repo)
        sh("git", "-C", repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
        sh("git", "-C", repo, "remote", "add", "origin", remote)
        sh("git", "-C", repo, "push", "-q", "origin", "main")
    wt, br = os.path.join(tmp, "workspaces", name), f"vee/dev/{name}"
    sh("git", "-C", repo, "worktree", "add", "-q", "-b", br, wt, "main")
    open(os.path.join(wt, f"work-{name}.txt"), "w").write("x")
    sh("git", "-C", wt, "add", f"work-{name}.txt")
    sh("git", "-C", wt, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", f"work on {name}")
    if pushed:
        sh("git", "-C", wt, "push", "-q", "origin", br)
    if dirty:
        open(os.path.join(wt, f"work-{name}.txt"), "a").write("uncommitted")
    return repo, wt, br


def merge(repo, br):
    """Merge the lane's branch into origin/main with a merge commit, as a PR merge does."""
    sh("git", "-C", repo, "fetch", "-q", "origin")
    tree = sh("git", "-C", repo, "merge-tree", "--write-tree", "origin/main", br).split()[0]
    c = sh("git", "-C", repo, "commit-tree", tree, "-p", "origin/main", "-p", br, "-m", f"merge {br}").strip()
    sh("git", "-C", repo, "push", "-q", "origin", f"{c}:refs/heads/main")
    sh("git", "-C", repo, "fetch", "-q", "origin")


def gh_answers(tmp, kids):
    """A `gh` that lists `kids` open PRs based on the branch and fails every other call."""
    d = os.path.join(tmp, "bin-gh-" + kids)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "gh")
    open(p, "w").write(f'#!/bin/sh\ncase "$*" in *"pr list"*) echo {kids};; *) exit 1;; esac\n')
    os.chmod(p, 0o755)
    return d


def assistant(mid, i, o, cw=0, cr=0):
    return {"type": "assistant", "message": {"id": mid, "usage": {
        "input_tokens": i, "output_tokens": o,
        "cache_creation_input_tokens": cw, "cache_read_input_tokens": cr}}}


def usage_transcript(home, wt, sid, task, lines):
    """A lane transcript: the task line, then the given lines (a str line is written verbatim)."""
    slug = wt.replace("/", "-").replace(".", "-")
    d = os.path.join(home, ".claude/projects", slug)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, sid + ".jsonl")
    with open(p, "w") as f:
        f.write(json.dumps({"type": "user", "cwd": wt, "entrypoint": "cli",
                            "message": {"content": f"Your task ID is: {task}\n"}}) + "\n")
        for line in lines:
            f.write((line if isinstance(line, str) else json.dumps(line)) + "\n")
    t = time.time() - 7200
    os.utime(p, (t, t))
    return p


def run(tmp, home, *extra, env_extra=None):
    env = dict(os.environ, ORCA_CLI_COMMAND=os.path.join(tmp, "orca"), ORCA_LOG=os.path.join(tmp, "orca.log"),
               START_PM_HOME=home, CLAUDE_CODE_SESSION_ID="cur00000-0000-0000-0000-000000000000",
               **(env_extra or {}))
    r = subprocess.run([sys.executable, str(HERE / "lane_close.py"), *extra,
                        "--temp-store", os.path.join(tmp, "tmpstore"), *(["--sweep", SWEEP] if SWEEP else [])],
                       capture_output=True, text=True, env=env, timeout=120)
    return r.returncode, r.stdout + r.stderr


def terms_json(wt, *handles):
    return json.dumps({"ok": True, "result": {"terminals": [{"handle": h, "worktreePath": wt} for h in handles]}})


with tempfile.TemporaryDirectory() as tmp:
    tmp = os.path.realpath(tmp)
    open(os.path.join(tmp, "orca"), "w").write(FAKE_ORCA)
    os.chmod(os.path.join(tmp, "orca"), 0o755)
    home = os.path.join(tmp, "home")
    os.makedirs(home)
    log = os.path.join(tmp, "orca.log")

    repo, wt, br = lane(tmp, "recon-a")
    merge(repo, br)
    sid = "aaa00000-0000-0000-0000-00000000000a"
    tr = usage_transcript(home, wt, sid, "task_aaa111", [assistant("msg_a", 1, 2, 3, 4)])
    young_side = os.path.join(home, ".claude/session-env", sid)
    os.makedirs(young_side)  # a young side store, like a lane closed just now
    w = workers(tmp, [("task_aaa111", "ctx_aaa", "term_aaa", wt)])
    spec = os.path.join(tmp, "spec-recon-a.md")
    open(spec, "w").write("TICKET: inline\n")
    scratch = sh("git", "-C", wt, "rev-parse", "--path-format=absolute", "--git-path", "start-pm").strip()
    os.makedirs(os.path.join(scratch, "node_modules"))
    for n, text in (("review-full.md", "F1 a finding"), ("spec.md", "the spec"), ("run.log", "x"), ("big.md", "x" * 300_000)):
        open(os.path.join(scratch, n), "w").write(text)
    pm = os.path.join(home, ".local/state/start-pm/sessions/cur00000-0000-0000-0000-000000000000")
    os.makedirs(os.path.join(pm, "reports", "recon-a"))  # a lane of the same name closed before
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt, "--spec", spec,
                  env_extra={"ORCA_WORKERS": w})
    saved = os.path.join(pm, "reports", "recon-a-2")
    check("the lane's reports outlive its worktree: small .md files, not the spec or a log",
          os.path.isdir(saved) and os.listdir(saved) == ["review-full.md"] and saved in out, out)
    check("an earlier lane's reports are not written over, and one too large is named",
          os.listdir(os.path.join(pm, "reports", "recon-a")) == [] and "big.md not kept" in out, out)
    calls = open(log).read() if os.path.exists(log) else ""
    check("clean lane: exit 0", rc == 0, out)
    check("worker released and only the lane's own terminal closed",
          "orchestration worker-release --dispatch ctx_aaa" in calls and "terminal close --terminal term_aaa" in calls
          and "--all" not in calls and f"worktree rm --worktree path:{wt}" in calls, calls)
    check("worktree folder gone", not os.path.exists(wt), out)
    check("a closed lane's --spec file is removed", not os.path.exists(spec), out)
    check("a merged lane's local branch is gone", br not in sh("git", "-C", repo, "branch", "--list", br), out)
    check("lane transcript deleted", not os.path.exists(tr), out)
    check("the closed lane's young side store goes too (traces=0)", not os.path.exists(young_side) and "traces=0" in out, out)
    check("the tokens line is printed for the digest",
          "tokens recon-a: in=1 out=2 cache_write=3 cache_read=4" in out, out)
    bad = [l for l in calls.strip().splitlines() if "--environment local" not in l]
    check("every orca command names --environment local", calls.strip() and not bad,
          "\n".join(bad) or calls)

    # Orca's `worktree rm` can return before the folder is gone (live pm-lite run, 2026-11-05):
    # a young transcript whose cwd still exists reads as `live`, so the sweep skipped it.
    open(os.path.join(tmp, "orca"), "w").write(FAKE_ORCA.replace(
        'git -C "$d/.." worktree remove --force "$d" 2>/dev/null || rm -rf "$d";',
        '( sleep 2; git -C "$d/.." worktree remove --force "$d" 2>/dev/null || rm -rf "$d" ) >/dev/null 2>&1 &'))
    repo, wt4, br4 = lane(tmp, "slow-d")
    merge(repo, br4)
    tr4 = usage_transcript(home, wt4, "ddd00000-0000-0000-0000-00000000000d", "task_ddd444",
                           [assistant("msg_d", 1, 1)])
    os.utime(tr4)  # young, like a lane closed minutes after it finished
    w = workers(tmp, [("task_ddd444", "ctx_ddd", "term_ddd", wt4)])
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt4, env_extra={"ORCA_WORKERS": w})
    check("slow worktree removal: the young lane transcript is still moved", not os.path.exists(tr4), out)
    open(os.path.join(tmp, "orca"), "w").write(FAKE_ORCA)

    # a builder after its PR merged: the branch is in origin/main and gone from origin (gh --delete-branch)
    repo, wt5, br5 = lane(tmp, "merged-e")
    merge(repo, br5)
    sh("git", "-C", repo, "push", "-q", "origin", "--delete", br5)
    sh("git", "-C", repo, "fetch", "-q", "--prune", "origin")
    w = workers(tmp, [("task_eee555", "ctx_eee", "term_eee", wt5)])
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt5, "--spec", os.path.join(tmp, "gone.md"),
                  env_extra={"ORCA_WORKERS": w})
    check("merged builder: closed, worktree and local branch gone", rc == 0 and not os.path.exists(wt5)
          and br5 not in sh("git", "-C", repo, "branch", "--list", br5), out)

    # 2026-11-28: a merged lane's branch can still be on origin when it closes: the close removes both copies.
    sh("git", "-C", repo, "fetch", "-q", "origin")
    sh("git", "-C", repo, "merge", "-q", "--ff-only", "origin/main")
    repo, wt5b, br5b = lane(tmp, "merged-f")
    sh("git", "-C", repo, "push", "-q", "origin", f"{br5b}:main")
    sh("git", "-C", repo, "fetch", "-q", "origin")
    saved_path = os.environ["PATH"]
    os.environ["PATH"] = gh_answers(tmp, "0") + os.pathsep + saved_path
    w = workers(tmp, [("task_fff557", "ctx_ff5", "term_ff5", wt5b)])
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt5b, env_extra={"ORCA_WORKERS": w})
    os.environ["PATH"] = saved_path
    heads = sh("git", "-C", repo, "ls-remote", "--heads", "origin")
    check("merged builder whose branch is still on origin: the local and origin branches are both gone",
          rc == 0 and not os.path.exists(wt5b) and br5b not in sh("git", "-C", repo, "branch", "--list", br5b)
          and br5b not in heads, out + heads)

    # 2026-11-28 review: origin keeps a branch any open PR is based on.
    sh("git", "-C", repo, "fetch", "-q", "origin")
    sh("git", "-C", repo, "merge", "-q", "--ff-only", "origin/main")
    repo, wtS, brS = lane(tmp, "stacked-m")
    sh("git", "-C", repo, "push", "-q", "origin", f"{brS}:main")
    sh("git", "-C", repo, "fetch", "-q", "origin")
    os.environ["PATH"] = gh_answers(tmp, "1") + os.pathsep + saved_path
    w = workers(tmp, [("task_sss111", "ctx_ss1", "term_ss1", wtS)])
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wtS, env_extra={"ORCA_WORKERS": w})
    os.environ["PATH"] = saved_path
    check("a branch an open PR is stacked on: the local branch goes, origin keeps it, and the close says why",
          rc == 0 and brS not in sh("git", "-C", repo, "branch", "--list", brS)
          and f"refs/heads/{brS}" in sh("git", "-C", repo, "ls-remote", "--heads", "origin")
          and f"KEPT origin/{brS}" in out and "open PR" in out, out)

    # 2026-11-28 review: a worktree that survives its removal keeps its branch.
    sh("git", "-C", repo, "fetch", "-q", "origin")
    sh("git", "-C", repo, "merge", "-q", "--ff-only", "origin/main")
    repo, wtW, brW = lane(tmp, "held-n")
    sh("git", "-C", repo, "push", "-q", "origin", f"{brW}:main")
    sh("git", "-C", repo, "fetch", "-q", "origin")
    open(os.path.join(tmp, "orca"), "w").write(FAKE_ORCA.replace("then d=${4#path:}", "then exit 1; d=${4#path:}"))
    w = workers(tmp, [("task_www222", "ctx_ww2", "term_ww2", wtW)])
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wtW, env_extra={"ORCA_WORKERS": w})
    open(os.path.join(tmp, "orca"), "w").write(FAKE_ORCA)
    check("a worktree that stays keeps its branch, and the close names the failed removal",
          rc == 3 and os.path.isdir(wtW) and brW in sh("git", "-C", repo, "branch", "--list", brW)
          and f"refs/heads/{brW}" in sh("git", "-C", repo, "ls-remote", "--heads", "origin")
          and "KEPT branch" in out and "worktree rm exited 1" in out, out)

    # a review lane: detached on the PR head, no branch of its own
    sh("git", "-C", repo, "fetch", "-q", "origin")
    wt6 = os.path.join(tmp, "workspaces", "review-9")
    sh("git", "-C", repo, "worktree", "add", "-q", "--detach", wt6, "origin/main")
    w = workers(tmp, [("task_fff666", "ctx_fff", "term_fff", wt6)])
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt6, env_extra={"ORCA_WORKERS": w})
    check("detached review lane: closed with no branch to delete", rc == 0 and not os.path.exists(wt6), out)

    # a failed start has no task: it must not match every session that is not a lane
    repo, wt8, br8 = lane(tmp, "failed-h")
    other = os.path.join(home, ".claude/projects/-gone-renamed-folder")
    os.makedirs(other, exist_ok=True)
    tr8 = os.path.join(other, "hhh00000-0000-0000-0000-000000000000.jsonl")
    open(tr8, "w").write(json.dumps({"type": "user", "cwd": "/gone/renamed-folder", "entrypoint": "cli",
                                     "message": {"content": "hello"}}) + "\n")
    os.utime(tr8, (time.time() - 7200, time.time() - 7200))
    w = workers(tmp, [(None, "ctx_hhh", "term_hhh", wt8)])
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt8, env_extra={"ORCA_WORKERS": w})
    check("failed start: another folder's session is not swept with it", os.path.exists(tr8), out)

    # a fix round: both dispatches of the lane are released
    repo, wt9, br9 = lane(tmp, "fixround-i")
    open(log, "w").close()
    w = workers(tmp, [("task_iii1", "ctx_first", "term_i1", wt9), ("task_iii2", "ctx_fixround", "term_i2", wt9)])
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt9, env_extra={"ORCA_WORKERS": w})
    released = open(log).read()
    check("fix round: every dispatch of the lane is released",
          "ctx_first" in released and "ctx_fixround" in released, released[-300:])

    # a Run past one page: the lane's row sits on page 2, so the close must follow nextCursor
    repo, wtP, brP = lane(tmp, "paged-p")
    merge(repo, brP)
    page1 = workers(tmp, [("task_bulk", "ctx_bulk", "term_bulk", os.path.join(tmp, "other-%03d" % i))
                          for i in range(100)], name="page1.json", nxt="cursor-2")
    page2 = workers(tmp, [("task_paged", "ctx_paged", "term_paged", wtP)], name="page2.json")
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wtP,
                  env_extra={"ORCA_WORKERS": page1, "ORCA_WORKERS2": page2})
    check("a worker on a later page is found, so the lane still closes",
          rc == 0 and not os.path.exists(wtP) and "worker-release --dispatch ctx_paged" in open(log).read(), out)

    # a release that comes back uncertain: the receipt is the next step, so nothing is closed on top of it
    repo, wt12, br12 = lane(tmp, "uncertain-l")
    w = workers(tmp, [("task_lll", "ctx_release_pending", "term_lll", wt12)])
    open(log, "w").close()
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt12,
                  env_extra={"ORCA_WORKERS": w, "ORCA_RELEASE_PENDING": "ctx_release_pending"})
    uncertain = open(log).read()
    check("release_pending: KEPT, exit 3, no terminal closed and no worktree removed",
          rc == 3 and "KEPT" in out and "release_pending" in out
          and "terminal close" not in uncertain and f"worktree rm --worktree path:{wt12}" not in uncertain, out)
    check("release_pending: the lane is left as it was",
          os.path.isdir(wt12) and br12 in sh("git", "-C", repo, "branch", "--list", br12), out)

    # gitignored local data is not on any remote: the worktree stays
    repo, wt10, br10 = lane(tmp, "envfile-j")
    open(os.path.join(wt10, ".gitignore"), "w").write(".env\n")
    sh("git", "-C", wt10, "add", ".gitignore"); sh("git", "-C", wt10, "commit", "-qm", "ignore"); sh("git", "-C", wt10, "push", "-q", "origin", br10)
    open(os.path.join(wt10, ".env"), "w").write("LOCAL=1\n")
    w = workers(tmp, [("task_jjj", "ctx_jjj", "term_jjj", wt10)])
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt10, env_extra={"ORCA_WORKERS": w})
    check("gitignored .env: kept, exit 3, named", rc == 3 and ".env" in out and os.path.exists(os.path.join(wt10, ".env")), out)

    # a vendored example file is nobody's local data
    repo, wt11, br11 = lane(tmp, "vendored-k")
    os.makedirs(os.path.join(wt11, "node_modules", "x"))
    open(os.path.join(wt11, ".gitignore"), "w").write("node_modules/\n")
    sh("git", "-C", wt11, "add", ".gitignore"); sh("git", "-C", wt11, "commit", "-qm", "ignore"); sh("git", "-C", wt11, "push", "-q", "origin", br11)
    open(os.path.join(wt11, "node_modules", "x", ".env.example"), "w").write("A=1\n")
    os.makedirs(os.path.join(wt11, "frontend", ".data", "content"))
    open(os.path.join(wt11, ".gitignore"), "a").write(".data/\n")
    sh("git", "-C", wt11, "commit", "-qam", "ignore data"); sh("git", "-C", wt11, "push", "-q", "origin", br11)
    open(os.path.join(wt11, "frontend", ".data", "content", "contents.sqlite"), "w").write("x")
    merge(repo, br11)
    w = workers(tmp, [("task_kkk", "ctx_kkk", "term_kkk", wt11)])
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt11, env_extra={"ORCA_WORKERS": w})
    check("a vendored .env.example and a Nuxt Content cache do not keep the lane", rc == 0 and not os.path.exists(wt11), out)

    # --dry-run changes nothing
    repo, wt7, br7 = lane(tmp, "dry-g")
    before = open(log).read()
    w = workers(tmp, [("task_ggg777", "ctx_ggg", "term_ggg", wt7)])
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt7, "--dry-run", env_extra={"ORCA_WORKERS": w})
    dry_calls = open(log).read()[len(before):]
    check("dry run: nothing removed, only the read-only calls ran",
          os.path.isdir(wt7) and "worktree rm" not in dry_calls and "worker-release" not in dry_calls
          and br7 in sh("git", "-C", repo, "branch", "--list", br7) and "DRY" in out, out + dry_calls)

    for name, kw, why in (("dirty-b", {"dirty": True}, "uncommitted"), ("local-c", {"pushed": False}, "no remote")):
        repo, wt2, br2 = lane(tmp, name, **kw)
        tr2 = usage_transcript(home, wt2, f"bbb00000-0000-0000-0000-0000000000{name[0]}0", f"task_{name[0]}22",
                               [assistant("msg_x", 1, 1)])
        os.utime(tr2)  # fresh, as when lane_close runs the turn the lane reports (2026-12-09: was missed)
        w = workers(tmp, [(f"task_{name[0]}22", f"ctx_{name[0]}", f"term_{name[0]}", wt2)])
        spec2 = os.path.join(tmp, f"spec-{name}.md")
        open(spec2, "w").write("TICKET: inline\n")
        rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt2, "--spec", spec2,
                      env_extra={"ORCA_WORKERS": w})
        calls = open(log).read()
        check(f"{name}: kept, exit 3, reason named", rc == 3 and "KEPT" in out and why in out, out)
        check(f"{name}: a KEPT lane keeps its --spec file", os.path.exists(spec2), out)
        check(f"{name}: the tokens line prints on the KEPT path",
              f"tokens {name}: in=1 out=1 cache_write=0 cache_read=0" in out, out)
        check(f"{name}: worktree, branch and transcript kept", os.path.isdir(wt2) and os.path.exists(tr2)
              and br2 in sh("git", "-C", repo, "branch", "--list", br2), out)
        check(f"{name}: terminal still closed and worker released",
              f"terminal close --terminal term_{name[0]}" in calls
              and f"worker-release --dispatch ctx_{name[0]}" in calls, calls)

with tempfile.TemporaryDirectory() as tmp:
    # Orca's worker-list is the record: a lane it does not name is never closed
    tmp = os.path.realpath(tmp)
    open(os.path.join(tmp, "orca"), "w").write(FAKE_ORCA)
    os.chmod(os.path.join(tmp, "orca"), 0o755)
    home = os.path.join(tmp, "home")
    os.makedirs(home)
    repo, wt, br = lane(tmp, "nowl-a")
    w = workers(tmp, [("task_other", "ctx_other", "term_other", os.path.join(tmp, "other-wt"))])
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt, env_extra={"ORCA_WORKERS": w})
    check("no worker row names the worktree: refused with a line, nothing closed",
          rc != 0 and "no worker of run run_1 names" in out and os.path.isdir(wt), out)
    bad = os.path.join(tmp, "bad.json")
    open(bad, "w").write("not json")
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt, env_extra={"ORCA_WORKERS": bad})
    check("an unreadable worker-list fails closed, closing nothing",
          rc != 0 and "named no workers list" in out and os.path.isdir(wt), out)
    # a working lane is never closed
    w = workers(tmp, [("task_run1", "ctx_run1", "term_run1", wt)], state="ready")
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt, env_extra={"ORCA_WORKERS": w})
    check("a lane Orca reports as still working is KEPT, exit 3, nothing closed",
          rc == 3 and "KEPT" in out and "ready" in out and os.path.isdir(wt), out)
    check("and it names the commands that settle one that will not report",
          "worker-stop --dispatch ctx_run1" in out and "terminal close --terminal term_run1" in out, out)

with tempfile.TemporaryDirectory() as tmp:
    # 2026-11-30 (review): the guard matches by terminal handle, not by title or the brief
    tmp = os.path.realpath(tmp)
    open(os.path.join(tmp, "orca"), "w").write(FAKE_ORCA)
    os.chmod(os.path.join(tmp, "orca"), 0o755)
    home = os.path.join(tmp, "home"); os.makedirs(home)
    repo, wt4, br4 = lane(tmp, "pm-a")
    merge(repo, br4)
    w = workers(tmp, [("task_ggg777", "ctx_ggg", "term_ggg", wt4)])
    log4 = os.path.join(tmp, "orca.log")
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt4,
                  env_extra={"ORCA_WORKERS": w, "ORCA_TERM_LIST": terms_json(wt4, "term_ggg", "term_pm")})
    calls = open(log4).read()
    check("refuses when a terminal no worker of this lane names sits in the worktree",
          rc != 0 and "refusing to close" in out and "term_pm" in out and os.path.isdir(wt4), out + calls)
    check("...and a refused close releases no worker and closes no terminal",
          "worker-release" not in calls and "terminal close" not in calls, calls)
    before = open(log4).read()
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt4, "--dry-run",
                  env_extra={"ORCA_WORKERS": w, "ORCA_TERM_LIST": terms_json(wt4, "term_ggg", "term_pm")})
    dry_calls = open(log4).read()[len(before):]
    check("the guard runs under --dry-run and reports the refusal it would make",
          rc != 0 and "refusing to close" in out and os.path.isdir(wt4)
          and "terminal close" not in dry_calls and "worker-release" not in dry_calls, out + dry_calls)
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt4,
                  env_extra={"ORCA_WORKERS": w, "ORCA_TERM_LIST": terms_json(wt4, "term_ggg")})
    calls = open(log4).read()
    check("closes when only the lane's own worker handle sits in the worktree",
          rc == 0 and not os.path.isdir(wt4) and "worker-release --dispatch ctx_ggg" in calls, out + calls)

with tempfile.TemporaryDirectory() as tmp:
    # 2026-11-30 (review): the guard FAILS CLOSED on an unreadable terminal list, never closing the lane
    tmp = os.path.realpath(tmp)
    open(os.path.join(tmp, "orca"), "w").write(FAKE_ORCA); os.chmod(os.path.join(tmp, "orca"), 0o755)
    home = os.path.join(tmp, "home"); os.makedirs(home)
    repo, wt6, br6 = lane(tmp, "pm-c")
    w = workers(tmp, [("task_iii999", "ctx_iii", "term_iii", wt6)])
    log6 = os.path.join(tmp, "orca.log")
    for mode, phrase in (("empty", "no output"), ("fail", "exited 1")):
        before = open(log6).read() if os.path.exists(log6) else ""
        rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt6,
                      env_extra={"ORCA_WORKERS": w, "ORCA_TERM_MODE": mode})
        calls = open(log6).read()[len(before):]
        check(f"a terminal list that answers {mode} fails closed, closing nothing",
              rc != 0 and phrase in out and os.path.isdir(wt6)
              and "worker-release" not in calls and "terminal close" not in calls, out + calls)
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt6,
                  env_extra={"ORCA_WORKERS": w, "ORCA_TERM_LIST": "not-json"})
    check("a non-JSON terminal list fails closed, closing nothing",
          rc != 0 and "could not be read as JSON" in out and os.path.isdir(wt6), out)
    for label, payload in (("ok false at rc 0", '{"ok":false,"error":{"message":"boom"}}'),
                           ("ok true with no terminals", '{"ok":true,"result":{}}'),
                           ("a terminal entry that is not an object", '{"ok":true,"result":{"terminals":["term_x"]}}')):
        rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt6,
                      env_extra={"ORCA_WORKERS": w, "ORCA_TERM_LIST": payload})
        calls = open(log6).read()
        check(f"a terminal list answering {label} fails closed, closing nothing",
              rc != 0 and "did not answer ok true with a terminals list" in out and os.path.isdir(wt6)
              and "worker-release" not in calls and "terminal close" not in calls, out + calls)


def tool(kind, tid, at, name=None):
    block = {"type": kind, "id": tid, "name": name} if name else {"type": kind, "tool_use_id": tid}
    return {"type": "assistant" if name else "user", "timestamp": f"2026-01-01T00:{at}.000Z",
            "message": {"content": [block]}}


with tempfile.TemporaryDirectory() as tmp:
    # wave C, C6: a lane's tokens are counted while its transcripts are still here and printed for the digest
    tmp = os.path.realpath(tmp)
    open(os.path.join(tmp, "orca"), "w").write(FAKE_ORCA)
    os.chmod(os.path.join(tmp, "orca"), 0o755)
    home = os.path.join(tmp, "home"); os.makedirs(home)
    repo, wt, br = lane(tmp, "tok-a")
    merge(repo, br)
    # the lane's logs and report live under `git rev-parse --git-path start-pm`: inside .git, never a reason to keep
    gp = os.path.join(wt, sh("git", "-C", wt, "rev-parse", "--git-path", "start-pm").strip())
    os.makedirs(gp)
    open(os.path.join(gp, "report.md"), "w").write("body\n")
    sid = "aaa00000-0000-0000-0000-0000000000aa"
    m1 = assistant("msg_a", 1, 2, 3, 4)
    tr = usage_transcript(home, wt, sid, "task_tok1", [
        m1, m1, m1,                                        # one message on three lines: counted once
        "this line is not json",                           # skipped
        {"type": "user", "message": {"content": "hello"}},  # no usage: skipped
        assistant("msg_b", 10, 20, 30, 40),
        tool("tool_use", "t1", "00:00", "mcp__browser-x__run"), tool("tool_result", "t1", "00:30"),
        tool("tool_use", "t2", "01:00", "mcp__browser-x__read"), tool("tool_result", "t2", "01:05"),
        tool("tool_use", "t3", "02:00", "Bash"), tool("tool_result", "t3", "02:07"),
        tool("tool_use", "t4", "03:00", "Read")])          # never answered: no time, not counted
    sub = os.path.join(os.path.dirname(tr), sid, "subagents")
    os.makedirs(sub)
    open(os.path.join(sub, "agent-1.jsonl"), "w").write(json.dumps(assistant("msg_c", 100, 200)) + "\n")
    w = workers(tmp, [("task_tok1", "ctx_tok", "term_tok", wt)])
    notes = os.path.join(home, ".local/state/start-pm/sessions/cur00000-0000-0000-0000-000000000000")
    os.makedirs(notes)
    run(tmp, home, "--run", "run_1", "--worktree", wt, "--dry-run", env_extra={"ORCA_WORKERS": w})
    check("a dry run writes no lane line", not os.listdir(notes), os.listdir(notes))
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt, env_extra={"ORCA_WORKERS": w})
    done = os.path.join(notes, "done.md")
    kept = open(done).read() if os.path.exists(done) else ""
    check("the tokens and turns stay in the PM's done.md after the transcripts go",
          kept == "lane: tokens tok-a: in=111 out=222 cache_write=33 cache_read=44 turns=3\n"
                  "lane: tools tok-a: browser-x=2/35s Bash=1/7s\n", kept)
    check("the tokens line is printed before the sweep moves the lane's transcripts",
          rc == 0 and not os.path.exists(tr)
          and "tokens tok-a: in=111 out=222 cache_write=33 cache_read=44" in out, out)
    check("a lane log under the worktree's git-path start-pm does not keep it", rc == 0 and "CLOSED" in out, out)
    check("usage sums: a message.id on three lines counts once, a bad and a usage-free line are skipped, "
          "a subagent file counts", "in=111 out=222" in out, out)

    # --share prints the PM session's own line
    psid = "cccc0000-0000-0000-0000-0000000000cc"
    pmd = os.path.join(home, ".claude/projects", "-pm")
    os.makedirs(pmd)
    open(os.path.join(pmd, psid + ".jsonl"), "w").write(json.dumps(assistant("msg_pm", 10, 0)) + "\n")
    env = dict(os.environ, START_PM_HOME=home)
    r = subprocess.run([sys.executable, str(HERE / "lane_close.py"), "--share", "--session", psid],
                       capture_output=True, text=True, env=env)
    check("--share prints the PM session's token line", r.returncode == 0
          and "tokens pm: in=10 out=0 cache_write=0 cache_read=0" in r.stdout, r.stdout + r.stderr)

with tempfile.TemporaryDirectory() as tmp:
    # Orca's teardown: a stopped terminal proves no exit; settled is worker_done or stopReason exited
    tmp = os.path.realpath(tmp)
    open(os.path.join(tmp, "orca"), "w").write(FAKE_ORCA)
    os.chmod(os.path.join(tmp, "orca"), 0o755)
    home = os.path.join(tmp, "home"); os.makedirs(home)
    repo, wt, br = lane(tmp, "settle-a")
    merge(repo, br)
    log = os.path.join(tmp, "orca.log")
    w = workers(tmp, [("task_set1", "ctx_set", "term_set", wt)], state="stopped", name="stopped.json")
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt, env_extra={"ORCA_WORKERS": w})
    calls = open(log).read()
    check("state stopped with no stopReason exited is not settled: KEPT, nothing closed",
          rc == 3 and "KEPT" in out and "stopped" in out and os.path.isdir(wt)
          and "worker-release" not in calls and "terminal close" not in calls, out + calls)
    before = open(log).read()
    w = workers(tmp, [("task_set1", "ctx_set", "term_set", wt)], state="stopped", name="exited.json",
                extra={"stopReason": "exited"})
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wt, env_extra={"ORCA_WORKERS": w})
    calls = open(log).read()[len(before):]
    repo, wt3, br3 = lane(tmp, "settle-c")
    merge(repo, br3)
    w = workers(tmp, [("task_set3", "ctx_set3", "term_set3", wt3)], state="stopped", name="gone.json", extra={"liveness": "exited"})
    rc3, out3 = run(tmp, home, "--run", "run_1", "--worktree", wt3, env_extra={"ORCA_WORKERS": w})
    check("state stopped with liveness exited settles the lane: closed", rc3 == 0 and not os.path.isdir(wt3), out3)
    # a review lane on a builder's branch: the PR merged as a squash and origin's branch is gone
    repo, wt4, br4 = lane(tmp, "settle-d", pushed=False)
    ghm = os.path.join(tmp, "bin-gh-merged"); os.makedirs(ghm)
    tip = subprocess.run(["git", "-C", wt4, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    def merged_pr(holds):
        with open(os.path.join(ghm, "gh"), "w") as g:
            g.write(f'#!/bin/sh\ncase "$*" in *"/commits/{tip}/pulls"*) echo 7;; *"/pulls/7/commits"*) echo {holds};; *) exit 1;; esac\n')
        os.chmod(os.path.join(ghm, "gh"), 0o755)
    merged_pr("0" * 40)
    w = workers(tmp, [("task_set4", "ctx_set4", "term_set4", wt4)], name="sq.json")
    late = {"ORCA_WORKERS": w, "PATH": ghm + os.pathsep + os.environ["PATH"]}
    rc4, out4 = run(tmp, home, "--run", "run_1", "--worktree", wt4, env_extra=late)
    check("a commit the merged PR's own list lacks is kept: it came after the merge", rc4 == 3 and os.path.isdir(wt4), out4)
    merged_pr(tip)
    rc4, out4 = run(tmp, home, "--run", "run_1", "--worktree", wt4, env_extra=late)
    check("a commit no remote holds, but a merged PR does, closes", rc4 == 0 and not os.path.isdir(wt4), out4)
    # the tracking ref outlives origin's branch: a commit pushed after the merge lives nowhere else
    repo, wt5, br5 = lane(tmp, "settle-e")
    first = sh("git", "-C", wt5, "rev-parse", "HEAD").strip()
    sh("git", "-C", wt5, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "after the merge")
    sh("git", "-C", wt5, "push", "-q", "origin", br5)
    sh("git", "-C", os.path.join(tmp, "remote.git"), "update-ref", "-d", f"refs/heads/{br5}")
    hub = os.path.join(tmp, "github.com.git")  # merged() asks gh only for a github.com remote
    os.symlink(os.path.join(tmp, "remote.git"), hub)
    sh("git", "-C", repo, "remote", "set-url", "origin", hub)
    ghx = os.path.join(tmp, "bin-gh-stale"); os.makedirs(ghx)
    def stale_gh(holds):
        with open(os.path.join(ghx, "gh"), "w") as g:
            g.write(f'#!/bin/sh\ncase "$*" in "pr view"*) echo MERGED {first};; *"/pulls/7/commits"*) echo {holds};; '
                    f'*/pulls*) echo 7;; *) exit 1;; esac\n')
        os.chmod(os.path.join(ghx, "gh"), 0o755)
    stale_gh(first)
    w = workers(tmp, [("task_set5", "ctx_set5", "term_set5", wt5)], name="stale.json")
    stale = {"ORCA_WORKERS": w, "PATH": ghx + os.pathsep + os.environ["PATH"]}
    rc5, out5 = run(tmp, home, "--run", "run_1", "--worktree", wt5, env_extra=stale)
    check("a commit pushed after the merge is kept when origin's branch is gone", rc5 == 3 and os.path.isdir(wt5), out5)
    stale_gh(f"{first} $(git -C {wt5} rev-parse HEAD)")
    rc5, out5 = run(tmp, home, "--run", "run_1", "--worktree", wt5, env_extra=stale)
    check("the same lane closes once a merged PR holds that commit", rc5 == 0 and not os.path.isdir(wt5), out5)
    sh("git", "-C", repo, "remote", "set-url", "origin", os.path.join(tmp, "remote.git"))
    check("stopReason exited settles the lane: closed",
          rc == 0 and not os.path.isdir(wt) and "worker-release --dispatch ctx_set" in calls, out + calls)

with tempfile.TemporaryDirectory() as tmp:
    tmp = os.path.realpath(tmp)
    open(os.path.join(tmp, "orca"), "w").write(FAKE_ORCA)
    os.chmod(os.path.join(tmp, "orca"), 0o755)
    home = os.path.join(tmp, "home"); os.makedirs(home)
    log = os.path.join(tmp, "orca.log")
    repo, _, _ = lane(tmp, "seed-z")  # the fixture repo and its remote

    # fix 1: a failed start has no worker row; --terminal names the agent terminal dispatch printed
    wtF, brF = os.path.join(tmp, "workspaces", "failstart-a"), "vee/dev/failstart-a"
    sh("git", "-C", repo, "worktree", "add", "-q", "-b", brF, wtF, "origin/main")
    specF = os.path.join(tmp, "spec-failstart.md")
    open(specF, "w").write("TICKET: inline\n")
    nobody = workers(tmp, [("task_o", "ctx_o", "term_o", os.path.join(tmp, "other"))], name="nobody.json")
    open(log, "w").close()
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wtF, "--terminal", "term_x", "--spec", specF,
                  env_extra={"ORCA_WORKERS": nobody, "ORCA_TERM_LIST": terms_json(wtF, "term_x")})
    calls = open(log).read()
    closes = [l for l in calls.splitlines() if l.startswith("terminal close")]
    check("failed start with --terminal: CLOSED, worktree, branch and spec gone",
          rc == 0 and "CLOSED" in out and not os.path.exists(wtF) and not os.path.exists(specF)
          and brF not in sh("git", "-C", repo, "branch", "--list", brF), out)
    check("failed start with --terminal: only that handle is closed, no worker released",
          len(closes) == 1 and "--terminal term_x " in closes[0] and "--all" not in calls
          and "worker-release" not in calls, calls)

    # a claimed issue: CLOSED removes the in-lane label dispatch.py put on it
    wtI, brI = os.path.join(tmp, "workspaces", "failstart-i"), "vee/dev/failstart-i"
    sh("git", "-C", repo, "worktree", "add", "-q", "-b", brI, wtI, "origin/main")
    ghd = os.path.join(tmp, "bin-gh-log"); os.makedirs(ghd)
    ghlog = os.path.join(tmp, "gh.log")
    open(os.path.join(ghd, "gh"), "w").write(f'#!/bin/sh\necho "$@" >> {ghlog}\nexit 0\n')
    os.chmod(os.path.join(ghd, "gh"), 0o755)
    cdir = os.path.join(home, ".local", "state", "start-pm", "claims"); os.makedirs(cdir, exist_ok=True)
    rec = os.path.join(cdir, "".join(c if c.isalnum() else "-" for c in os.path.realpath(repo)).strip("-") + "-7.json")
    open(rec, "w").write("{}")
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wtI, "--terminal", "term_i", "--issue", "7",
                  env_extra={"ORCA_WORKERS": nobody, "ORCA_TERM_LIST": terms_json(wtI, "term_i"),
                             "PATH": ghd + os.pathsep + os.environ["PATH"]})
    got = open(ghlog).read() if os.path.exists(ghlog) else ""
    check("--issue: CLOSED removes the issue's in-lane label",
          rc == 0 and "CLOSED" in out and "issue edit 7 --remove-label in-lane" in got
          and "`in-lane` removed" in out and not os.path.exists(rec), (out, got, os.path.exists(rec)))
    # 2026-12-21: closed issues kept ready-for-agent after a merge closed them
    wtS, brS = os.path.join(tmp, "workspaces", "failstart-s"), "vee/dev/failstart-s"
    sh("git", "-C", repo, "worktree", "add", "-q", "-b", brS, wtS, "origin/main")
    ghs = os.path.join(tmp, "bin-gh-closed"); os.makedirs(ghs)
    open(os.path.join(ghs, "gh"), "w").write(f'#!/bin/sh\necho "$@" >> {ghlog}\n'
        'case "$*" in *"issue view"*) echo "CLOSED bug,ready-for-agent,needs-triage";; esac\nexit 0\n')
    os.chmod(os.path.join(ghs, "gh"), 0o755)
    open(ghlog, "w").close()
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wtS, "--terminal", "term_s", "--issue", "8",
                  env_extra={"ORCA_WORKERS": nobody, "ORCA_TERM_LIST": terms_json(wtS, "term_s"),
                             "PATH": ghs + os.pathsep + os.environ["PATH"]})
    got = open(ghlog).read()
    check("a closed issue loses its status labels with the claim, and keeps the rest",
          rc == 0 and "issue edit 8 --remove-label ready-for-agent --remove-label needs-triage" in got
          and "bug" not in got.split("issue view")[-1].split("\n", 1)[-1], (out, got))
    # 2026-12-17: 17 of 18 claims outlived their lanes, each closed without --issue
    wtJ, brJ = os.path.join(tmp, "workspaces", "failstart-j-2"), "vee/dev/failstart-j"
    sh("git", "-C", repo, "worktree", "add", "-q", "-b", brJ, wtJ, "origin/main")
    json.dump({"issue": "9", "repo": repo, "run": "run_1", "name": "failstart-j"}, open(rec.replace("-7.json", "-9.json"), "w"))
    json.dump({"issue": "10", "repo": repo, "run": "run_2", "name": "failstart-j"}, open(rec.replace("-7.json", "-10.json"), "w"))
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wtJ, "--terminal", "term_j",
                  env_extra={"ORCA_WORKERS": nobody, "ORCA_TERM_LIST": terms_json(wtJ, "term_j"),
                             "PATH": ghd + os.pathsep + os.environ["PATH"]})
    got = open(ghlog).read()
    check("no --issue: the claim record names the issue, another run's claim stays",
          rc == 0 and "issue edit 9 --remove-label in-lane" in got and "issue edit 10" not in got
          and not os.path.exists(rec.replace("-7.json", "-9.json")) and os.path.exists(rec.replace("-7.json", "-10.json")),
          (out, got))
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wtF, "--terminal", "term_x",
                  env_extra={"ORCA_WORKERS": workers(tmp, [("t", "c", "term_w", wtF)], name="has.json")})
    # retro 2026-12-11: the printed `close it:` line carries --terminal after a retry gave the lane a row
    check("--terminal is ignored while a worker row names the lane",
          "--terminal ignored" in out and "rerun without" not in out, out)

    # fix 3: a pushed unmerged lane stays whole until it merges; a rerun after the merge closes it
    repo, wtU, brU = lane(tmp, "unmerged-b")
    w = workers(tmp, [("task_u", "ctx_u", "term_u", wtU)], name="unmerged.json")
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wtU, env_extra={"ORCA_WORKERS": w})
    check("pushed unmerged lane: exit 3, KEPT, worktree and branch kept",
          rc == 3 and "KEPT" in out and "not merged" in out and os.path.isdir(wtU)
          and brU in sh("git", "-C", repo, "branch", "--list", brU), out)
    # opus review 2026-12-18: a claim found by its worktree path, freed by --release-claim while KEPT
    recU = rec.replace("-7.json", "-11.json")
    json.dump({"issue": "11", "repo": repo, "run": "run_1", "name": "renamed", "worktree": wtU}, open(recU, "w"))
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wtU, "--release-claim",
                  env_extra={"ORCA_WORKERS": w, "PATH": ghd + os.pathsep + os.environ["PATH"]})
    got = open(ghlog).read()
    check("--release-claim on a KEPT lane frees the claim its worktree names",
          rc == 3 and os.path.isdir(wtU) and "issue edit 11 --remove-label in-lane" in got
          and not os.path.exists(recU), (out, got))
    merge(repo, brU)
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wtU, env_extra={"ORCA_WORKERS": w})
    check("after the merge a rerun prints CLOSED and the branch is gone",
          rc == 0 and "CLOSED" in out and not os.path.exists(wtU)
          and brU not in sh("git", "-C", repo, "branch", "--list", brU), out)

    # fix 5: a worker-list whose cursors cycle A -> B -> A ends, and the lane row on page A is still read
    repo, wtC, brC = lane(tmp, "cycle-c")
    merge(repo, brC)
    pages = os.path.join(tmp, "pages"); os.makedirs(pages)
    first = workers(tmp, [("t0", "c0", "h0", os.path.join(tmp, "o0"))], name="p0.json", nxt="A")
    shutil.copy(workers(tmp, [("task_c", "ctx_c", "term_c", wtC)], name="pa.json", nxt="B"), os.path.join(pages, "A"))
    shutil.copy(workers(tmp, [("t1", "c1", "h1", os.path.join(tmp, "o1"))], name="pb.json", nxt="A"),
                os.path.join(pages, "B"))
    try:
        rc, out = run(tmp, home, "--run", "run_1", "--worktree", wtC, env_extra={"ORCA_WORKERS": first, "ORCA_PAGES": pages})
    except subprocess.TimeoutExpired as e:
        rc, out = -1, f"hung: {e}"
    check("cycling cursors end and the lane closes", rc == 0 and not os.path.exists(wtC), out)

    # fix 5: a gh that hangs degrades to a skip with a message, never a hang
    repo, wtG, brG = lane(tmp, "hang-g")
    merge(repo, brG)
    hang = os.path.join(tmp, "bin-hang"); os.makedirs(hang)
    open(os.path.join(hang, "gh"), "w").write("#!/bin/sh\nsleep 8\n")
    os.chmod(os.path.join(hang, "gh"), 0o755)
    w = workers(tmp, [("task_g", "ctx_g", "term_g", wtG)], name="hang.json")
    t0 = time.time()
    rc, out = run(tmp, home, "--run", "run_1", "--worktree", wtG, env_extra={
        "ORCA_WORKERS": w, "START_PM_TIMEOUT": "2", "PATH": hang + os.pathsep + os.environ["PATH"]})
    check("a hanging gh is skipped with a message and the lane still closes",
          rc == 0 and "timed out" in out and not os.path.exists(wtG) and time.time() - t0 < 25, out)

sys.exit(1 if fails else 0)
