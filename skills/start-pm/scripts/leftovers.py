#!/usr/bin/env python3
"""What a PM session would leave behind: one line per leftover, so "all clean" is a printed fact.

usage: leftovers.py --run <run>    this session: run it before the digest
       leftovers.py --all          every other session whose PM has been quiet for a day

Read-only. Each line names the leftover, its size and the command or step that clears it:
  LEFT lane        a worker of the run that has not settled
  LEFT worktree    a lane's worktree still on disk; a `kept:` line in the brief makes it KEPT, not LEFT.
                   Orca forgets old runs, so the brief's `lane=` names and the claims are looked up on disk
                   too; a forgotten run's transcripts and its review lanes (no `lane=`) stay unseen
  LEFT transcript  a closed lane's session transcript
  LEFT claim       an `in-lane` claim on an issue, which blocks the next lane on that issue
  LEFT process     a process still running inside a lane's worktree or this session's scratch
  LEFT state       a file beside brief.md in this session's folder; one the brief names as a path is KEPT
  LEFT scratch     this session's scratchpad is not empty
  WARN brief       (--run) a brief key SKILL.md does not define; not counted
  WARN size        (--run) the brief, this session's folder or its scratchpad is past its ceiling; not counted
  LEFT stray       (--all) a file or folder beside `sessions/` in start-pm's state, or a handoff nobody has
                   touched for 30 days
  LEFT label       (--all) a closed issue that still carries `in-lane`
  LEFT status      (--all) closed issues that still carry a status label (`ready-for-agent`,
                   `ready-for-human`, `needs-triage`, `needs-info`): one line per repo, counted once
  CHECK label      (--all) an open issue labelled `in-lane` with no claim record here: added by hand, or a
                   lane on another machine; not counted, ask its PM
  CHECK temp       temp folders by the dozen that a file of the session's repo makes and leaves; not counted
  CHECK home       (--run) an entry at the top of the home folder newer than this session, where the file system
                   records creation times; not counted
The last line is `left=<n> kept=<n> disk_free=<n>GB`. Exit 1 while anything is left, 2 when Orca could not say.
It does not see containers, volumes, test records or files a lane made elsewhere: the lane's CLEAN line does.
"""
import argparse, collections, glob, json, os, re, shutil, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trim_brief  # noqa: E402  the ceilings
import sweep_husks as husks  # noqa: E402  one reader for briefs, transcripts and the temp store
for _s in (sys.stdout, sys.stderr):  # a cp1252 console must not crash on a non-ASCII path
    try:
        _s.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass

HOME = os.environ.get("START_PM_HOME") or os.path.expanduser("~")
STATE = os.path.join(HOME, ".local", "state", "start-pm")
key = lambda p: os.path.normcase(os.path.realpath(p))  # noqa: E731
BRIEF_KEYS = {"name", "repo", "base", "run", "launch.build", "launch.review", "launch.review.risk", "merge",
              "ticket", "ok", "open", "note", "rules", "kept"}  # SKILL.md § 1 Set up, the brief block
OWN_STATE = {"sessions", "claims", "open.md", "trash", "retire"}  # sweep_husks.py clears the last two

def brief_warnings(text):
    """WARN lines for one brief: keys SKILL.md does not define."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    odd = sorted({ln.split(":", 1)[0] for ln in lines if ":" in ln} - BRIEF_KEYS)
    return [f"WARN brief key {k}: not a brief key; fold it into open:, note: or rules:" for k in odd]


def strays(now=None):
    """Entries nothing else clears: beside sessions/ in the state folder, and handoffs idle for 30 days."""
    now, out = now or time.time(), []
    for p in sorted(glob.glob(os.path.join(STATE, "*"))):
        if os.path.basename(p) not in OWN_STATE:
            out.append((p, "a handoff belongs in ~/.claude/handoffs; delete the rest once nobody reads it"))
    for p in sorted(glob.glob(os.path.join(HOME, ".claude", "handoffs", "*"))):
        files = [os.path.join(d, n) for d, _, fs in os.walk(p) for n in fs] or [p]
        if now - max(os.lstat(f).st_mtime for f in files) > 30 * 86400:
            out.append((p, "a handoff idle for 30 days: carry on what is still open, then delete it"))
    return out


def temp_roots():
    """The temp folders tools use here: the current one, /tmp, and macOS's per-user one."""
    roots = [tempfile.gettempdir(), "/tmp"]
    try:
        roots.append(subprocess.run(["getconf", "DARWIN_USER_TEMP_DIR"], capture_output=True, text=True).stdout.strip())
    except OSError:
        pass
    return sorted({os.path.realpath(r) for r in roots if r and os.path.isdir(r)})


MAKES_TEMP = ["-e", "mkdtemp", "--or", "-e", "mkdirtemp", "--or", "-e", "mktemp", "--or", "-e", "createtemp"]


def temp_makers(repos, roots, least=20):
    """[(name prefix, count, root, repo, file)]: temp entries by the dozen whose prefix stands on a line that makes a temp folder."""
    out = []
    for root in roots:
        try:
            tails = [re.match(r"(.{4,}[-_.])\w{6,12}$", n) for n in os.listdir(root)]
        except OSError:
            continue
        for prefix, n in sorted(collections.Counter(m.group(1) for m in tails if m).items()):
            for repo in sorted(repos) if n >= least else ():
                r = subprocess.run(["git", "grep", "-liF", "-e", prefix, "--and", "(", *MAKES_TEMP, ")"], cwd=repo, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace")
                if r.returncode == 0 and r.stdout.strip():
                    out.append((prefix, n, root, repo, r.stdout.splitlines()[0]))
                    break
    return out


def born(paths):
    """{path: creation time}, without the paths whose file system does not say."""
    out = {}
    for p in paths:
        try:
            s = os.lstat(p)
        except OSError:
            continue
        # macOS and BSD, and Windows from Python 3.12; an older Python on Windows keeps it in st_ctime
        out[p] = getattr(s, "st_birthtime", None) or (s.st_ctime if os.name == "nt" else 0)
    if sys.platform.startswith("linux") and out:  # Python does not read it there; GNU stat prints 0 for unknown
        try:
            r = subprocess.run(["stat", "-c", "%W", "--", *out], capture_output=True, text=True)
            out = dict(zip(out, map(int, r.stdout.split()))) if r.returncode == 0 else {}
        except (OSError, ValueError):
            out = {}
    return {p: t for p, t in out.items() if t > 0}


def new_in_home(since):
    """Visible entries at the top of the home folder created after `since`."""
    try:
        names = [e.path for e in os.scandir(HOME) if not e.name.startswith(".")]
    except OSError:
        return []
    return sorted(p for p, t in born(names).items() if t > since)


def size(path):
    """Megabytes on disk; a file that goes away mid-read counts nothing."""
    return f"{trim_brief.on_disk(path) / 1e6:.1f}MB"


def lane_tree(path):
    """True for a linked git worktree (its .git is a file), or a removed one under Orca's workspaces. A main
    checkout, HOME or an empty path must never be read as a lane: every process in it would look left over."""
    return os.path.isfile(os.path.join(path, ".git")) if os.path.isdir(path) else \
        bool(path) and key(path).startswith(key(os.path.join(HOME, "orca", "workspaces")) + os.sep)


_every = []


def dropped(folder, seen):
    """(worktrees of this session on disk that its run's rows do not name, True), or (some, False) when Orca could
    not say whether another run holds one now."""
    known = {key(p) for p in seen if p}
    out = [p for p in husks.session_trees(HOME, folder) if key(p) not in known]
    if not out:
        return [], True
    if not _every:
        _every.append(husks.run_rows(None))  # one read for all sessions
    if _every[0] is None:
        return out, False
    now = {key(w["workspace"].split("::", 1)[-1]) for w in _every[0] if w.get("workspace")}
    return [p for p in out if key(p) not in now], True


def processes(roots):
    """(pid, command, cwd) of each process whose cwd is inside a root. lsof still names a deleted folder.
    shortcut: no lsof (Windows) finds none; add a Windows reader when a PM there leaves servers running."""
    if not roots or not shutil.which("lsof"):
        return []
    try:
        out = subprocess.run(["lsof", "-a", "-d", "cwd", "-Fpcn"], capture_output=True, text=True, errors="replace",
                             timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    found, pid, cmd = [], "", ""
    for line in out.splitlines():
        tag, val = line[:1], line[1:]
        if tag == "p":
            pid = val
        elif tag == "c":
            cmd = val
        elif tag == "n" and any(key(val) == r or key(val).startswith(r + os.sep) for r in roots):
            found.append((pid, cmd, val))
    return found


def check(sid, run, transcripts, scratch, own):
    """(left, kept, unknown) counts of one session, each leftover printed. Another session's state folder is
    left to the weekly --delete-pm-state."""
    left = kept = 0

    def say(kind, what, fix):
        nonlocal left
        left += 1
        print(f"LEFT {kind} {what} -> {fix}")

    folder = os.path.join(STATE, "sessions", sid)
    rows = husks.run_rows(run)
    if rows is None:
        print(f"UNKNOWN run {run}: Orca did not list its workers")
        return 0, 0, 1
    keep = {key(p) for p in re.findall(r"(?m)^kept:\s*(\S+)", husks.read_brief(folder))}
    trees = {}
    for w in rows:
        path = (w.get("workspace") or w.get("worktreePath") or "").split("::", 1)[-1]
        path = path[5:] if path.startswith("path:") else path
        if not lane_tree(path):
            path = ""  # a worker in the main checkout or a plain folder: that place is never a leftover
        trees.setdefault(path, []).append(w)
    held, working = set(), set()
    for path, ws in trees.items():
        busy = [w for w in ws if (w.get("state") or w.get("dispatchStatus") or "unknown") not in husks.DONE_STATES
                and w.get("stopReason") != "exited"]
        if busy:
            working.add(path)
        for w in busy:
            say("lane", f"{w.get('dispatchId')} {path}", "answer it or settle it, then lane_close.py")
        if path and os.path.isdir(path):
            held |= {w.get("taskId") for w in ws}
            if key(path) in keep:
                kept += 1
                print(f"KEPT worktree {path} {size(path)}")
            elif not busy:
                working.add(path)  # closing the lane ends its own agent, so only what outlives that is reported
                say("worktree", f"{path} {size(path)}", f"lane_close.py --run {run} --worktree {path}")
    unknown = 0
    forgotten, sure = dropped(folder, trees)
    for path in forgotten:
        trees[path] = []
        if key(path) in keep:
            kept += 1
            print(f"KEPT worktree {path} {size(path)}")
            continue
        working.add(path)
        if not sure:
            unknown = 1
            print(f"UNKNOWN worktree {path}: Orca did not say whether another run holds it")
            continue
        say("worktree", f"{path} {size(path)}", "Orca no longer lists its run, and it may be yours: read its PR, "
            f"`git status` and unpushed commits, then lane_close.py --run {run} --worktree {path} --terminal <its handle>")
    tasks = {w.get("taskId") for w in rows} - held - {None}
    for t in transcripts:
        if t["task"] in tasks:
            say("transcript", f"{t['path']} {size(t['path'])}",
                f"sweep_husks.py --delete-sessions --ids {t['id']} --tasks {t['task']}")
    for f in sorted(glob.glob(os.path.join(STATE, "claims", "*.json"))):
        try:
            c = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if c.get("worktree"):  # dispatch.py records the lane's own path; a name also matches `<name>-2`
            live = [c["worktree"]] if os.path.isdir(c["worktree"]) else []
        else:
            live = [p for p in trees if os.path.isdir(p) and re.fullmatch(re.escape(c.get("name") or "") + r"(-\d+)?",
                                                                           os.path.basename(p))]
        if c.get("run") == run and not live:
            say("claim", f"#{c.get('issue')} {c.get('repo')}",
                f"gh issue edit {c.get('issue')} --remove-label in-lane (in that repo), then remove {f}")
    mine = [scratch] if scratch else []
    # a kept lane is stopped work: nothing should still run in it
    for pid, cmd, cwd in processes([key(p) for p in [*trees, *mine] if p and p not in working]):
        say("process", f"{pid} {cmd} {cwd}", "stop it, if this session or its lane started it")
    text = husks.read_brief(folder)
    for w in brief_warnings(text) + trim_brief.ceilings(text, folder, scratch) if own else ():
        print(w)
    named = trim_brief.named(text, folder) if own else set()
    for n in sorted(os.listdir(folder)) if own and os.path.isdir(folder) else ():
        if n in named:
            kept += 1
            print(f"KEPT state {os.path.join(folder, n)} (the brief names it)")
        elif n not in ("brief.md", "done.md"):  # trim_brief.py's archive goes with the folder
            say("state", f"{os.path.join(folder, n)} {size(os.path.join(folder, n))}", "delete it once sent or read")
    if scratch and os.path.isdir(scratch) and os.listdir(scratch):
        say("scratch", f"{scratch} {size(scratch)}", "empty it")
    return left, kept, unknown


STATUS = ("ready-for-agent", "ready-for-human", "needs-triage", "needs-info")


def status_left(repo):
    """One line for the closed issues of this repo that still carry a status label."""
    q = "label:" + ",".join(STATUS)
    try:
        r = subprocess.run(["gh", "issue", "list", "--state", "closed", "--search", q, "--limit", "1000",
                            "--json", "number"], cwd=repo, capture_output=True, text=True, timeout=60)
        n = len(json.loads(r.stdout)) if r.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        n = None
    if not n:
        return 0
    print(f"LEFT status {repo}: {n} closed issue(s) keep a status label -> gh issue list --state closed "
          f"--search '{q}' --limit 1000 --json number --jq '.[].number' | xargs -I{{}} gh issue edit {{}} "
          + " ".join(f"--remove-label {s}" for s in STATUS) + " (in that repo)")
    return 1


def labels(repos):
    """Count closed issues still labelled `in-lane`; name open ones no claim record here explains."""
    recs = set()
    for f in glob.glob(os.path.join(STATE, "claims", "*.json")):
        try:
            c = json.load(open(f, encoding="utf-8"))
            recs.add((key(c["repo"]), str(c["issue"])))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    left = 0
    for repo in sorted(repos):
        try:
            r = subprocess.run(["gh", "issue", "list", "--label", "in-lane", "--state", "all", "--limit", "100",
                                "--json", "number,state"], cwd=repo, capture_output=True, text=True, timeout=30)
            issues = json.loads(r.stdout) if r.returncode == 0 else None
        except (OSError, ValueError, subprocess.TimeoutExpired):
            issues = None
        if issues is None:
            print(f"SKIP label {repo}: gh gave no list")
            continue
        left += status_left(repo)
        for i in issues:
            n = str(i.get("number"))
            mine = (key(repo), n) in recs
            if i.get("state") == "CLOSED":
                left += 1
                print(f"LEFT label #{n} {repo} closed -> gh issue edit {n} --remove-label in-lane (in that repo)"
                      + (", then remove its claim record" if mine else ""))
            elif not mine:
                print(f"CHECK label #{n} {repo}: no claim record here (added by hand, or another machine's lane); "
                      "ask its PM")
    return left


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", help="this session's Orca run")
    ap.add_argument("--all", action="store_true", help="every other session that has been quiet for a day")
    ap.add_argument("--temp-store", default=husks.default_temp_store())
    a = ap.parse_args()
    if bool(a.run) == a.all:
        ap.error("give --run <run> or --all")
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID") or ""
    transcripts = [s for s in husks.sessions(HOME, sid) if s["task"]]
    jobs = []
    if a.run:
        hits = glob.glob(os.path.join(glob.escape(a.temp_store), "*", sid, "scratchpad")) if sid else []
        jobs.append((sid, a.run, hits[0] if hits else None))
    else:
        for d in sorted(glob.glob(os.path.join(STATE, "sessions", "*", ""))):
            other = os.path.basename(d.rstrip("/\\"))
            run = re.search(r"(?m)^run:\s*(\S+)", husks.read_brief(d))
            # a PM that wrote in the last day may be at work: its lanes are not leftovers
            if other != sid and run and husks.transcript_age(HOME, other, time.time()) >= 86400:
                jobs.append((other, run.group(1), None))
    left = kept = unknown = 0
    if a.all:
        repos = set()
        for d in glob.glob(os.path.join(STATE, "sessions", "*", "")):
            m = re.search(r"(?m)^repo:\s*(.+?)\s*$", husks.read_brief(d))
            if m:
                repos.add(m.group(1))
        for f in glob.glob(os.path.join(STATE, "claims", "*.json")):
            try:
                repos.add(json.load(open(f, encoding="utf-8"))["repo"])
            except (OSError, ValueError, KeyError, TypeError):
                pass
        left += labels({key(r) for r in repos if os.path.isdir(r)})
        for path, fix in strays():
            print(f"LEFT stray {path} {size(path)} -> {fix}")
            left += 1
    for s, run, scratch in jobs:
        if a.all:
            print(f"-- session {s} {run}")
        n = check(s, run, transcripts, scratch, not a.all)
        left, kept, unknown = left + n[0], kept + n[1], unknown + n[2]
    if a.run:
        folder = os.path.join(STATE, "sessions", sid)
        m = re.search(r"(?m)^repo:\s*(.+?)\s*$", husks.read_brief(folder)) if sid else None
        repos = {m.group(1)} if m else set()
        began = born([folder]).get(folder) if sid else None
        for p in new_in_home(began) if began else ():
            print(f"CHECK home {p}: new since this session began; yours or a lane's goes to its own home")
    for prefix, n, root, repo, f in temp_makers({r for r in repos if os.path.isdir(r)}, temp_roots()):
        print(f"CHECK temp {n} x {prefix}* in {root}: {os.path.join(repo, f)} leaves them; propose a ticket")
    free = shutil.disk_usage(HOME).free / 1e9
    print(f"left={left} kept={kept}" + (f" unknown={unknown}" if unknown else "") + f" disk_free={free:.0f}GB")
    return 1 if left else 2 if unknown else 0


if __name__ == "__main__":
    sys.exit(main())
