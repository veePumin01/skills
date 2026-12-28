#!/usr/bin/env python3
"""Find what finished lanes left on disk, and delete it for good.

Two stores hold lane leftovers:
  * `~/.claude/projects/<slug>/`   transcripts (`<id>.jsonl` plus an `<id>/` folder)
  * `<temp store>/<slug>/<id>/`     the harness temp (`/private/tmp/claude-<uid>`)
Side stores hold per-session leftovers keyed by session id (`file-history`, `session-env`,
`.caveman-sessions`, in ~/.claude and each Orca profile home); the usage plugin's store is never one.
A slug is a path with every `/` and `.` turned into `-`. A **husk** is a slug whose path no
longer exists. A transcript is classified one by one, because one slug holds both the
owner's own sessions and the lanes'.

Modes (all read-only unless a --delete flag is given):
  sweep_husks.py                      husks in both stores (the default)
  sweep_husks.py --delete --match RE  delete the husks whose slug matches RE
  sweep_husks.py --delete-sessions --ids ID,ID --tasks ID,ID
                                      delete those sessions and their side stores; refuses
                                      owner and live ones, and a lane session whose task id is not in --tasks
  sweep_husks.py --delete-side-stores delete per-session leftovers (file-history, session-env, caveman
                                      modes) whose transcript is gone; the usage plugin's store is never one;
                                      --ids narrows it to those sessions
  sweep_husks.py --verify-ids ID,ID   every remaining path named by those ids; exit 1 when any is left
  sweep_husks.py --delete-claude-json remove project entries and repo paths of gone lane worktrees, in ~/.claude.json and every Orca profile,
                                      each file under its own lock (a copy guards the write, gone after it)
  sweep_husks.py --delete-pm-state    settled PM session dirs (their open: lines go to open.md first); in the idle ones that stay,
                                      files that are no note move to the temp store; PM scratch untouched
                                      for 3 days; plus the old kit's trash/, retire/ and
                                      settings.json.bak-<YYYYMMDD>T<HHMMSS>-<micro> backups beside every
                                      settings.json it read; and headless trial sessions whose temp folder is gone
  sweep_husks.py --delete-merged-branches
                                      in each repo a brief names: a local branch gone at origin whose tip is a merged PR's
                                      head; prints its sha, and KEPT with the reason for the rest
  sweep_husks.py --finish             the end of a session, in one call: look_back.py --save, --delete-merged-branches, --delete-pm-state,
                                      --delete-claude-json, then what `leftovers.py --all` still finds

Every delete is a hard delete (owner decision 2026-12-12): what it removes is gone for good.

Options: --home DIR (a test fixture; default $START_PM_HOME, else ~), --temp-store DIR, --json. The temp store defaults to
$START_PM_TEMP_STORE, else Claude Code's own temp root ($CLAUDE_CODE_TMPDIR or /tmp, then claude-<uid>).
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trim_brief  # noqa: E402  one rule for "settled"
for _s in (sys.stdout, sys.stderr):  # a cp1252 console must not crash on a non-ASCII path
    try:
        _s.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass

# The harness's own stores share the temp directory and are not leftovers: `bash-edit-diff` is the
# Edit tool's undo store, `cache-break-state-*.json` its sibling.
HARNESS_STORES = ("bash-edit-diff",)
HARNESS_PREFIXES = ("cache-break-state-",)
def orca_cli(bundle="/Applications/Orca.app/Contents/Resources/bin/orca"):
    """ORCA_CLI_COMMAND, else the first `orca` that answers `--version`: PATH, then the app bundle.
    The PATH one can be a symlink this user cannot follow (2026-11-24), so probe it, never trust it."""
    if os.environ.get("ORCA_CLI_COMMAND"):
        return os.environ["ORCA_CLI_COMMAND"]
    broken = []
    for p in dict.fromkeys(x for x in (shutil.which("orca"), bundle) if x):
        try:
            if subprocess.run([p, "--version"], capture_output=True, timeout=5).returncode == 0:
                if broken:
                    sys.stderr.write(f"orca: {broken[0]} does not run; using {p} (set ORCA_CLI_COMMAND to override)\n")
                return p
        except (OSError, subprocess.TimeoutExpired):
            pass
        broken.append(p)
    return shutil.which("orca") or bundle  # today's fallback; the call that uses it reports the failure


ORCA = orca_cli()
TASK_LINE = re.compile(r"Your task ID is: (task_[A-Za-z0-9]+)")
ID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f-]{27,}$|^[0-9a-z]{8}-[\w-]+$")
# a transcript written this recently may belong to a running session; the unattended nightly run widens it to a day
LIVE_SECONDS = int(os.environ.get("START_PM_LIVE_SECONDS") or 3600)


def slug_of(path):
    # Claude Code's own rule (its binary: path.replace(/[^a-zA-Z0-9]/g, "-")), so C:\\Users\\x\\repo is C--Users-x-repo.
    # shortcut: a slug past 200 chars gets a hash suffix we do not reproduce; such a long path is never matched.
    return re.sub(r"[^a-zA-Z0-9]", "-", path.rstrip("/\\"))


def default_temp_store():
    """Claude Code's temp root (from its binary): $CLAUDE_CODE_TMPDIR, else /tmp, then claude-<uid>; Windows
    has no uid, so claude-0, and /tmp there is the current drive's \\tmp."""
    if os.environ.get("START_PM_TEMP_STORE"):
        return os.environ["START_PM_TEMP_STORE"]
    name = f"claude-{os.getuid() if hasattr(os, 'getuid') else 0}"
    if os.environ.get("CLAUDE_CODE_TMPDIR"):
        return os.path.join(os.environ["CLAUDE_CODE_TMPDIR"], name)
    if sys.platform == "win32":
        # measured 2026-11-05 on a Windows machine (Claude Code 2.1.302): %TEMP%\claude, no uid suffix. The
        # other candidates cover other builds; a wrong guess finds nothing, so it can never move the wrong files.
        temps = [os.environ[v] for v in ("TEMP", "TMP") if os.environ.get(v)]
        cands = [os.path.join(t, "claude") for t in temps] + [os.path.join(t, name) for t in temps]
        cands += [os.path.join(os.path.abspath("/tmp"), name)]
        return next((c for c in cands if os.path.isdir(c)), cands[0])
    return os.path.join(os.path.realpath("/tmp"), name)


def app_support(home):
    """Where Electron apps keep their data: Orca's profiles and terminal history live under <this>/orca.
    macOS is measured; Windows (%APPDATA%) and Linux (~/.config) follow Electron's convention, unverified."""
    if sys.platform == "win32":
        return os.environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming")
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Application Support")
    return os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")


# ---------------------------------------------------------------- live paths and husks

def live_paths(home, repos, workspace_roots):
    """Every path that still exists and therefore is not a husk."""
    live = set()
    try:  # Orca's worktrees; the array is under result, not the top level
        r = subprocess.run([ORCA, "worktree", "list", "--json", "--environment", "local"],
                           capture_output=True, text=True, timeout=30)
        live.update(w["path"] for w in json.loads(r.stdout)["result"]["worktrees"])
    except Exception as e:
        print(f"note: could not read Orca's worktrees ({e}); using git and the workspace roots", file=sys.stderr)
    for repo in repos:  # each checkout and its plain git worktrees
        p = os.path.join(home, repo)
        if not os.path.isdir(p):
            continue
        live.add(p)
        out = subprocess.run(["git", "-C", p, "worktree", "list", "--porcelain"],
                             capture_output=True, text=True, timeout=20).stdout
        live.update(l[9:] for l in out.splitlines() if l.startswith("worktree "))
    for root in workspace_roots:  # lane directories Orca may never have recorded
        if os.path.isdir(root):
            for repo in os.listdir(root):
                d = os.path.join(root, repo)
                if os.path.isdir(d):
                    live.update(os.path.join(d, x) for x in os.listdir(d) if os.path.isdir(os.path.join(d, x)))
    return live


def stores(home, temp_store):
    return (temp_store, os.path.join(home, ".claude/projects"))


def is_harness_store(name):
    return name in HARNESS_STORES or name.startswith(HARNESS_PREFIXES)


def in_eval_root(cwd, home):
    """True when a gone cwd is a headless eval's folder. Anywhere else a gone folder proves nothing: a renamed
    project, a removed PM worktree or an owner's /tmp folder all look alike, so only a task line makes a lane."""
    root = os.path.normcase(os.path.normpath(os.path.join(home, ".claude", "skill-dev")))
    c = os.path.normcase(os.path.normpath(cwd))
    return c == root or c.startswith(root + os.sep)


def in_os_temp(cwd):
    """True when cwd sits directly in the OS temp dir, where mkdtemp puts a throwaway run folder: a skill-eval
    harness ran `claude -p` in mkdtemp(tmpdir, 'skill-eval-') and left its transcripts behind (2026-11-11)."""
    import tempfile
    tmp = os.path.normcase(os.path.realpath(tempfile.gettempdir()))
    return os.path.normcase(os.path.dirname(os.path.normpath(cwd))) == tmp


def trial_folder_gone(cwd, home, temp_store):
    """True when cwd is gone and the throwaway root it sat in is still there: an unmounted disk takes both."""
    if not cwd or os.path.exists(cwd):
        return False
    norm = lambda p: os.path.normcase(os.path.realpath(p))  # noqa: E731
    return (in_os_temp(cwd) or any(os.path.isdir(r) and norm(cwd).startswith(norm(r) + os.sep)
                                   for r in (temp_store, os.path.join(home, ".claude", "skill-dev"))))


def owner_transcripts(slug_dir, home):
    """Transcripts in a slug folder that no sweep may take: run in a gone folder outside the lane roots."""
    out = []
    for f in sorted(os.listdir(slug_dir)) if os.path.isdir(slug_dir) else ():
        if f.endswith(".jsonl"):
            p = os.path.join(slug_dir, f)
            cwd, first, entry = read_session(p)
            if not TASK_LINE.search(first) and not (cwd and (in_eval_root(cwd, home)
                                                              or (entry == "sdk-cli" and in_os_temp(cwd)))):
                out.append(p)
    return out


def cwd_alive(slug_dir):
    """True when any transcript in the slug ran in a directory that still exists. This catches every
    live checkout the repo list misses, because the transcript records its own cwd."""
    for f in os.listdir(slug_dir):
        if f.endswith(".jsonl"):
            cwd = read_session(os.path.join(slug_dir, f))[0]
            if cwd and os.path.exists(cwd):
                return True
    return False


def sweep(home, repos, roots, temp_store):
    """Yield (store, slug, entries) for every slug folder no live path produces."""
    live_slugs = {slug_of(p).lower() for p in live_paths(home, repos, roots)}
    proj = os.path.join(home, ".claude/projects")
    known_ids = {f[:-6] for d in (os.listdir(proj) if os.path.isdir(proj) else [])
                 if os.path.isdir(os.path.join(proj, d)) for f in os.listdir(os.path.join(proj, d)) if f.endswith(".jsonl")}
    for store in stores(home, temp_store):
        if not os.path.isdir(store):
            continue
        for name in sorted(os.listdir(store)):
            p = os.path.join(store, name)
            if name.lower() in live_slugs or is_harness_store(name) or not os.path.isdir(p):
                continue
            entries = os.listdir(p)
            twin = os.path.join(proj, name)
            if os.path.isdir(twin) and cwd_alive(twin):
                continue  # a checkout the repo list does not name, still on disk
            if store == proj:
                n = len([f for f in entries if f.endswith(".jsonl")])
                if "memory" in entries:
                    continue  # a project's memory lives here, with or without transcripts
                yield store, name, n
            elif not entries or all(e in known_ids for e in entries if ID_RE.match(e)) and \
                    any(ID_RE.match(e) for e in entries) or (os.path.isdir(twin) and not cwd_alive(twin)):
                # a temp slug holding a session id with no transcript may be a resumed live session:
                # that one shows up as an orphan folder, never swept here
                if not any(ID_RE.match(e) and e not in known_ids for e in entries):
                    yield store, name, len(entries)


# ---------------------------------------------------------------- sessions

def read_session(path):
    """(cwd, first user prompt, entrypoint) from a transcript, reading only what it needs."""
    cwd = first = entry = None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            cwd = cwd or r.get("cwd")
            entry = entry or r.get("entrypoint")
            if first is None and r.get("type") == "user":
                c = (r.get("message") or {}).get("content")
                first = c if isinstance(c, str) else " ".join(
                    x.get("text", "") for x in (c or []) if isinstance(x, dict))
            if cwd and first is not None and entry:
                break
    return cwd, first or "", entry


def classify(path, current_id, now=None, home=None):
    """kind, reason for one transcript.

    live  : this session, or written in the last hour            -> never deleted
    lane  : its FIRST prompt carries "Your task ID is: task_..."   -> a dispatched worker
    husk  : a headless eval's folder under ~/.claude/skill-dev is gone -> nothing left of it
    observer: cwd under ~/.claude-mem/observer-sessions             -> a claude-mem observer run
    eval  : a headless run (entrypoint sdk-cli)                    -> a skill-eval or -p run
    owner : anything else: a session the owner started            -> report only, never deleted
    """
    now = now or time.time()
    sid = os.path.basename(path)[:-6]
    if sid == current_id:
        return "live", "this session", None
    cwd, first, entry = read_session(path)
    m = TASK_LINE.search(first)
    if now - os.path.getmtime(path) < LIVE_SECONDS:
        # a lane whose worktree is gone was closed (step 4): its agent can no longer be writing
        # so has a headless run whose folder is gone: an eval's scratch is emptied once it ends
        if not ((m or entry == "sdk-cli") and cwd and not os.path.exists(cwd)):
            # the task id still rides along, so lane_close can count a fresh lane's tokens; live is never deleted
            return "live", "this session or written in the last hour", m.group(1) if m else None
    if m:
        return "lane", f"worker for {m.group(1)}", m.group(1)
    if cwd and "/.claude-mem/observer-sessions" in cwd.replace(os.sep, "/"):
        return "observer", "a claude-mem observer run (no usage store)", None
    if cwd and not os.path.exists(cwd):
        if in_eval_root(cwd, home or os.path.expanduser("~")):
            return "husk", f"ran in {cwd}, which is gone", None
        # a headless run has no owner at the keyboard, and a harness scratchpad is never a workspace
        if entry == "sdk-cli" and "/scratchpad/" in cwd.replace(os.sep, "/") + "/":
            return "eval", f"headless run in {cwd}, a scratchpad that is gone", None
        if entry == "sdk-cli" and in_os_temp(cwd):
            return "eval", f"headless run in {cwd}, a throwaway temp folder that is gone", None
        return "owner", f"ran in {cwd}, gone, but no task line proves it a lane: report only", None
    if entry == "sdk-cli":
        return "eval", f"headless run in {cwd}", None
    return "owner", f"started by the owner in {cwd}", None


def sessions(home, current_id):
    root = os.path.join(home, ".claude/projects")
    out = []
    if not os.path.isdir(root):
        return out
    for slug in sorted(os.listdir(root)):
        d = os.path.join(root, slug)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith(".jsonl"):
                p = os.path.join(d, f)
                kind, why, task = classify(p, current_id, home=home)
                out.append({"id": f[:-6], "slug": slug, "kind": kind, "why": why, "task": task, "path": p})
    return out


def orphan_folders(home, temp_store):
    """Session folders with no transcript anywhere: reported only, because a resumed session writes
    its scratch into its predecessor's id while the predecessor's transcript is gone."""
    known = {s["id"] for s in sessions(home, None)}
    out = []
    for store in stores(home, temp_store):
        if not os.path.isdir(store):
            continue
        for slug in os.listdir(store):
            d = os.path.join(store, slug)
            if os.path.isdir(d) and not is_harness_store(slug):
                out += [os.path.join(d, x) for x in os.listdir(d)
                        if os.path.isdir(os.path.join(d, x)) and ID_RE.match(x) and x not in known]
    return out


# ---------------------------------------------------------------- side stores

# Per-session leftovers keyed by session id. `claude-usage-ledger` is deliberately absent: it feeds
# the usage sheet, so an id there is data, not a leftover.
SIDE_STORES = (".claude/file-history", ".claude/session-env", ".claude/.caveman-sessions")
SESSION_ID = re.compile(r"[0-9a-z]{8}-[0-9a-z]{4}-[0-9a-z]{4}-[0-9a-z]{4}-[0-9a-z]{12}")


def side_stores(home):
    """Each side store once: ~/.claude plus every Orca profile home, deduped by realpath because the
    profiles symlink most stores back to ~/.claude (`.caveman-sessions` is each profile's own)."""
    profiles = sorted(glob.glob(os.path.join(app_support(home), "orca", "claude-profiles", "*", "home")))
    candidates = [os.path.join(home, s) for s in SIDE_STORES] + \
                 [os.path.join(h, s.replace(".claude/", "", 1)) for h in profiles for s in SIDE_STORES]
    seen, out = set(), []
    for p in candidates:
        if os.path.isdir(p) and os.path.realpath(p) not in seen:
            seen.add(os.path.realpath(p))
            out.append(p)
    return out


def side_leftovers(home, closed=(), temp_store=None):
    """Entries whose session id has no transcript and that are older than LIVE_SECONDS.

    `closed` names sessions the caller just closed (lane_close.py: worker released, worktree gone, transcript
    moved): their entries go at any age, since no running session can own them. An id that still has a temp
    folder is kept: a resumed or compacted session runs under an id with no transcript of its own (2026-11-06,
    this sweep moved a live session's session-env)."""
    known, now, closed = {s["id"] for s in sessions(home, None)}, time.time(), set(closed)
    known |= {os.path.basename(p) for p in orphan_folders(home, temp_store or default_temp_store())} - closed
    for store in side_stores(home):
        for e in sorted(os.listdir(store)):
            m, p = SESSION_ID.search(e), os.path.join(store, e)
            if m and m.group(0) not in known and (m.group(0) in closed or now - os.path.getmtime(p) >= LIVE_SECONDS):
                yield p


def traces(home, temp_store, ids):
    """Paths in the transcript, temp and side stores whose name carries one of the ids."""
    roots = side_stores(home) + [os.path.join(home, ".claude/projects"), temp_store]
    for r in roots:
        for d, ds, fs in os.walk(r) if os.path.isdir(r) else ():
            ds[:] = [x for x in ds if not is_harness_store(x)]
            for n in ds + fs:
                if any(i in n for i in ids) and not is_harness_store(n):
                    yield os.path.join(d, n)


# ---------------------------------------------------------------- terminal history
# Used by an owner-side cleanup script outside this pack; test_portability.py pins their Windows paths.

def history_root(home):
    return os.path.join(app_support(home), "orca", "terminal-history")


def dead_history(home):
    """Entries whose worktree path is gone: `<repo>%3A%3A<path>%40%40<hash>` names, and the legacy
    hash-only names whose meta.json carries `worktreeId: <repo>::<path>`. Orca's own dot-files stay."""
    root = history_root(home)
    out = []
    if not os.path.isdir(root):
        return out
    for e in sorted(os.listdir(root)):
        if e.startswith("."):
            continue
        path = None
        m = re.match(r".+?%3A%3A(.+?)(?:%40%40[0-9a-zA-Z]+)?$", e)
        if m:
            path = urllib.parse.unquote(m.group(1))
        elif os.path.isfile(os.path.join(root, e, "meta.json")):
            try:
                path = json.load(open(os.path.join(root, e, "meta.json"))).get("worktreeId", "").split("::", 1)[-1]
            except (ValueError, OSError):
                path = None
        if path and not os.path.exists(path):
            out.append((os.path.join(root, e), path))
    return out


# ---------------------------------------------------------------- deletes

def usage_safe(home, transcript, now=None):
    """True when moving this transcript cannot lower the usage sheet.

    The usage-sheet plugin recomputes today's totals from the transcripts on disk at each push and
    adds a record only for sessions whose hooks ran (a claude-mem observer has none). So a transcript
    may leave when the plugin is absent, when it has a record, or when it ended before today and
    before the last push.
    """
    cl = os.path.join(home, ".claude")
    last = os.path.join(cl, "claude-usage-last.json")
    if not os.path.exists(last):
        return True
    sid = os.path.basename(transcript)[:-6]
    if os.path.exists(os.path.join(cl, "claude-usage-ledger", sid + ".json")):
        return True
    now = now or time.time()
    midnight = time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))
    try:
        pushed = json.load(open(last)).get("at", 0) / 1000
    except (ValueError, OSError):
        return False
    m = os.path.getmtime(transcript)
    return m < midnight and m < pushed


def transcript_age(home, sid, now):
    """Seconds since session `sid`'s transcript last changed, in ~/.claude or any Orca profile; inf when none."""
    pats = (os.path.join(home, ".claude/projects/*", sid + ".jsonl"),
            os.path.join(app_support(home), "orca/claude-profiles/*/home/projects/*", sid + ".jsonl"))
    ts = [os.path.getmtime(p) for pat in pats for p in glob.glob(pat)]
    return now - max(ts) if ts else float("inf")


def pm_state(home, days=7, now=None, quiet=False):
    """PM state start-pm leaves behind (a brief, reports, artifacts): a session dir once nothing in it
    changed for `days` and every lane of its Orca run has ended. The current session's dir always stays,
    and so does one whose brief names a `kept: <worktree> <reason>` that is still on disk, or an `open:` line
    that names a file in the dir. When Orca forgot the run, a brief with no unsettled ticket
    goes at `days` too, and any other at 30."""
    now = now or time.time()
    root = os.path.join(home, ".local/state")
    current = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    dirs = glob.glob(os.path.join(root, "start-pm/sessions/*/"))
    out = []
    for d in sorted(os.path.normpath(p) for p in dirs):  # drops the last separator, a backslash on Windows
        if current and os.path.basename(d) == current:
            continue
        files = [os.path.join(dp, f) for dp, _, fs in os.walk(d) for f in fs] or [d]
        idle = (now - max(os.path.getmtime(f) for f in files)) / 86400
        # owner, 2026-11-19: a running PM is never swept; a short --days took three live sessions' briefs at 15:34
        if idle < max(days, 1) or transcript_age(home, os.path.basename(d), now) < 86400:
            continue
        kept = [p for p in kept_paths(d, home) if os.path.exists(p)]
        if kept:
            if not quiet:
                print(f"SKIP {d} (kept: {kept[0]} is still on disk)")
            continue
        trees = session_trees(home, d)
        if trees:  # this folder is the only record of whose worktree that is
            if not quiet:
                print(f"SKIP {d} (its lane {trees[0]} is still on disk)")
            continue
        held = trim_brief.named("\n".join(re.findall(r"(?m)^open:.*", read_brief(d))), d)
        if held:  # open.md would carry the line and lose the file it points at
            if not quiet:
                print(f"SKIP {d} (an open: line needs {', '.join(sorted(held))}; settle it, or move the file)")
            continue
        # a session dir is settled when Orca's worker-list says every lane of its run has ended
        run, live = open_workers(d)
        # Orca forgets old runs, and then only the brief can say the work ended; one that does not waits 30 days
        ended = not any(l.startswith("ticket:") and not trim_brief.settled(l) for l in read_brief(d).splitlines())
        if live or (live is None and idle < 30 and not ended):
            if not quiet:
                print(f"SKIP {d} (" + (f"run {run}: {live} live workers)" if live else
                                       f"run {run}: Orca named no settled worker list)" if run else
                                       "no run: line in brief.md)"))
            continue
        size = sum(os.path.getsize(f) for f in files if os.path.isfile(f))
        out.append((d, int(idle), size))
    return out


DONE_STATES = {"completed", "succeeded", "failed", "cancelled", "canceled", "released", "abandoned", "stopped"}


def read_brief(d):
    try:
        return open(os.path.join(d, "brief.md"), encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def ended(w):
    """True when Orca's row proves this worker over: it reported, or its process exited. `stopped` alone is a
    terminal state, not proof; with liveness `exited` it is (a real row, 2026-12-26)."""
    state = w.get("state") or w.get("dispatchStatus") or "unknown"
    return (state in DONE_STATES - {"stopped"} or w.get("stopReason") == "exited"
            or (state == "stopped" and w.get("liveness") == "exited"))


def kept_paths(d, home):
    """The first word of each `kept:` line, `~` read as home."""
    return [os.path.join(home, p[2:]) if p.startswith(("~/", "~\\")) else p
            for p in re.findall(r"(?m)^kept:\s*(\S+)", read_brief(d))]


def run_rows(run):
    """Every worker row of the run (None: of every run), all pages; None when Orca cannot answer."""
    rows, cursor, seen, env = [], "", set(), dict(os.environ)
    if not run:
        env.pop("ORCA_TERMINAL_HANDLE", None)  # without --run, Orca narrows the list to the calling terminal's run
    while cursor not in seen:
        seen.add(cursor)
        cmd = [ORCA, "orchestration", "worker-list", "--limit", "100", "--json", "--environment", "local"] + (
            ["--run", run] if run else []) + (["--cursor", cursor] if cursor else [])
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=60, env=env)
            j = json.loads(r.stdout or "{}")
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return None
        res = j.get("result") if isinstance(j, dict) and j.get("ok") is True else None
        if r.returncode or not isinstance(res, dict) or not isinstance(res.get("workers"), list):
            return None
        if not run and (res.get("scope") or {}).get("source", "all") != "all":
            return None
        rows += res["workers"]
        cursor = res.get("nextCursor") or ""
        if not cursor:
            break
    return rows


def lane_trees(home, repo, names):
    """The repo's linked worktrees on disk under Orca's workspaces that carry one of these lane names."""
    real = lambda p: os.path.normcase(os.path.realpath(p))  # noqa: E731

    def gitdir(path):
        try:
            link = open(os.path.join(path, ".git"), encoding="utf-8").read().split("gitdir:", 1)[-1].strip()
        except OSError:
            return ""
        return real(os.path.join(path, link))

    git = os.path.dirname(gitdir(repo)) if os.path.isfile(os.path.join(repo, ".git")) else \
        real(os.path.join(repo, ".git", "worktrees"))
    return [p for n in sorted(set(names)) for p in glob.glob(os.path.join(home, "orca/workspaces/*", glob.escape(n)))
            if git and os.path.dirname(gitdir(p)) == git]


def session_trees(home, folder):
    """Worktrees on disk that a session's ticket lines or its run's claims name. Orca forgets old runs, so its
    rows alone never prove a lane gone."""
    text = read_brief(folder)
    try:
        text += "\n" + open(os.path.join(folder, "done.md"), encoding="utf-8", errors="replace").read()
    except OSError:
        pass
    repo = re.search(r"(?m)^repo:\s*(.+?)\s*$", text)
    out = lane_trees(home, repo.group(1), re.findall(r"(?m)^ticket:.*?\blane=([\w.-]+)", text)) if repo else []
    runs = set(re.findall(r"(?m)^run:\s*(\S+)", text))
    for f in glob.glob(os.path.join(home, ".local/state/start-pm/claims/*.json")):
        try:
            c = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if c.get("run") in runs and c.get("worktree") and os.path.isdir(c["worktree"]):
            out.append(c["worktree"])  # Orca may have named it `<lane>-2`
    return sorted({os.path.realpath(p) for p in out})


def open_workers(d):
    """(run id, how many of its workers are not settled): Orca's worker-list is the record. The count is None
    when the brief names no `run:` line or Orca cannot answer, which closes nothing (fail closed)."""
    m = re.search(r"(?m)^run:\s*(\S+)", read_brief(d))
    if not m:
        return None, None
    ws = run_rows(m.group(1))
    # an empty list for a run the session used is "unknown", never "all closed"
    if not ws:
        return m.group(1), None
    return m.group(1), sum((w.get("state") or w.get("dispatchStatus")) not in DONE_STATES
                           for w in ws if isinstance(w, dict))


def config_path(home):
    """The file dispatch.py's seed_trust writes: CLAUDE_CONFIG_DIR first, then $HOME (an Orca profile)."""
    d = os.environ.get("CLAUDE_CONFIG_DIR")
    return os.path.join(d, ".claude.json") if d else os.path.join(home, ".claude.json")


def config_paths(home):
    """Every Claude config that holds trust entries: config_path(), $HOME's, and each Orca profile's."""
    paths = [config_path(home), os.path.join(home, ".claude.json")]
    paths += sorted(glob.glob(os.path.join(app_support(home), "orca", "claude-profiles", "*", "home", ".claude.json")))
    return list({os.path.realpath(p): p for p in paths if os.path.isfile(p)}.values())


def settings_paths(home):
    """Every settings.json the old kit left backups beside: $HOME's .claude, CLAUDE_CONFIG_DIR, each Orca profile's."""
    dirs = [os.path.join(home, ".claude")]
    if os.environ.get("CLAUDE_CONFIG_DIR"):
        dirs.append(os.environ["CLAUDE_CONFIG_DIR"])
    dirs += sorted(glob.glob(os.path.join(app_support(home), "orca", "claude-profiles", "*", "home", ".claude")))
    paths = [os.path.join(d, "settings.json") for d in dirs]
    return list({os.path.realpath(p): p for p in paths}.values())


def stale_lock(lock):
    """True when the lock's holder is gone: its pid is dead, or the lock is past 60 s (a seed holds it for ms)."""
    try:
        st = os.stat(lock)
        pid = open(lock).read().strip()
    except OSError:
        return False
    if time.time() - st.st_mtime > 60:
        return True
    if not pid.isdigit() or sys.platform == "win32":  # os.kill(pid, 0) is no probe on Windows; the age rule holds
        return False
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return True
    except OSError:
        pass
    return False


def config_lock(path):
    """dispatch.py holds this same `<path>.lock` while it seeds trust; neither write may drop the other.
    The lock holds its holder's pid, so a killed holder's lock is broken instead of blocking every later run."""
    lock = path + ".lock"
    for _ in range(200):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.write(fd, str(os.getpid()).encode())
            return fd, lock
        except FileExistsError:
            if stale_lock(lock):
                # shortcut: two breakers can race on the same stale lock; the window is one stat, fine for ms-long holds
                try:
                    os.remove(lock)
                    print(f"note: broke stale lock {lock}", file=sys.stderr)
                except OSError:
                    pass
                continue
            time.sleep(0.05)
    print(f"SKIP {path} ({lock} stayed held for 10s)")
    return None, lock


def stale_projects(cfg, roots, match):
    """The config, its projects, and the entries under a workspace root whose path is gone."""
    d = json.load(open(cfg, encoding="utf-8")) if os.path.exists(cfg) else {}
    projects = d.get("projects", {})
    dead = [k for k in projects if gone_lane(k, roots, match)]
    return d, projects, dead


def slashed(path):
    """One spelling for a prefix test: Windows mixes both separators and ignores case."""
    return os.path.normcase(path).replace("\\", "/")


def gone_lane(path, roots, match):
    return any(slashed(path).startswith(slashed(r).rstrip("/") + "/") for r in roots) and not os.path.isdir(path) \
        and (not match or re.search(match, path) is not None)


def drop_repo_paths(d, roots, match):
    """Take gone lane worktrees out of `githubRepoPaths` (repo -> every checkout Claude Code saw) and count them.
    2026-12-17: 1,900 of 2,100 paths there were deleted lanes, in a file every session start parses."""
    n, repos = 0, d.get("githubRepoPaths")
    for repo, paths in list(repos.items()) if isinstance(repos, dict) else ():
        if isinstance(paths, list):
            keep = [p for p in paths if not (isinstance(p, str) and gone_lane(p, roots, match))]
            n += len(paths) - len(keep)
            if keep:
                repos[repo] = keep
            else:
                del repos[repo]
    return n


def remove_tree(path):
    """rmtree that also takes the read-only files of a git clone, which Windows refuses to delete as they are."""
    def retry(call, p, _):
        os.chmod(p, 0o700)
        call(p)
    shutil.rmtree(path, **{"onexc" if sys.version_info >= (3, 12) else "onerror": retry})


class Deleted:
    """One delete run: removes each path for good and counts what went."""

    def __init__(self, quiet=False):
        self.quiet, self.items = quiet, []

    def put(self, path):
        if not os.path.lexists(path):
            return
        if os.path.isdir(path) and not os.path.islink(path):
            remove_tree(path)
        else:
            os.remove(path)
        self.items.append({"from": path})
        if not self.quiet:
            print(f"DELETED {path}")

    def close(self):
        if self.items:
            print(f"deleted: {len(self.items)}")


# ---------------------------------------------------------------- main

def cmd_delete_sessions(home, temp_store, ids, tasks, current):
    want, tasks, by_id = set(ids.split(",")), set((tasks or "").split(",")) - {""}, {r["id"]: r for r in sessions(home, current)}
    gone, refused, moved = Deleted(), 0, []
    for sid in sorted(want):
        r = by_id.get(sid)
        if r is None:
            print(f"NOT FOUND {sid}")
            continue
        ok = r["kind"] in ("husk", "eval", "observer") or (r["kind"] == "lane" and r["task"] in tasks)
        if not ok:
            refused += 1
            print(f"REFUSED {sid} ({r['kind']}: {r['why']}"
                  + ("; its task id is not in --tasks" if r["kind"] == "lane" else "") + ")")
            continue
        if not usage_safe(home, r["path"]):
            refused += 1
            print(f"REFUSED {sid} (no usage record and still counted in today's usage sheet; retry after midnight)")
            continue
        for p in (r["path"], r["path"][:-6], os.path.join(temp_store, r["slug"], sid)):
            gone.put(p)
        moved.append(sid)
    # the approval named these sessions, so their side stores leave in the same batch
    for p in side_leftovers(home, moved, temp_store) if moved else ():
        if any(i in os.path.basename(p) for i in moved):
            gone.put(p)
    gone.close()
    return 1 if refused else 0


def cmd_delete_side_stores(home, temp_store, closed):
    # --ids narrows the sweep to those sessions: a lane's close must not reach another session's traces
    keep = lambda ps: [p for p in ps if not closed or any(i in os.path.basename(p) for i in closed)]
    gone = Deleted(quiet=True)
    for p in keep(side_leftovers(home, closed, temp_store)):
        gone.put(p)
    gone.close()
    print(f"deleted={len(gone.items)} left={len(keep(side_leftovers(home, closed, temp_store)))}")
    return 0


def cmd_verify_ids(home, temp_store, ids):
    hits = list(traces(home, temp_store, ids))
    print("".join(f"TRACE {p}\n" for p in hits) + f"traces={len(hits)}")
    return 1 if hits else 0


def carry_open(home, d):
    """Copy a leaving session's `open:` lines to start-pm/open.md, so nothing still waiting goes with its folder."""
    text = read_brief(d)
    lines = re.findall(r"(?m)^open:\s*(.+?)\s*$", text)
    if lines:
        repo = re.search(r"(?m)^repo:\s*(.+?)\s*$", text)
        repo = re.split(r"[\\/]", repo.group(1).rstrip("\\/"))[-1] if repo else "?"
        with open(os.path.join(home, ".local/state/start-pm/open.md"), "a", encoding="utf-8") as f:
            f.writelines(f"{repo} {os.path.basename(d)[:8]}: {l}\n" for l in lines)
        print(f"CARRIED {len(lines)} open: lines of {d} to open.md")


def clear_scratch(home, temp_store, days=3, now=None):
    """Delete PM scratch untouched for `days`: what macOS does to /tmp by itself, done here for every system.
    Only scratchpads of sessions with a folder in start-pm's state, and the folders shed_extras made. A session
    that is running, spoke within `days` or has a live lane keeps its scratch."""
    now, gone = now or time.time(), 0
    old = lambda p: now - max([os.path.getmtime(p)] + [os.lstat(os.path.join(d, n)).st_mtime  # noqa: E731
                              for d, _, fs in os.walk(p) for n in fs]) > days * 86400
    paths = [p for p in glob.glob(os.path.join(glob.escape(temp_store), "start-pm-*"))
             if now - os.path.getmtime(p) > days * 86400]
    for d in glob.glob(os.path.join(home, ".local/state/start-pm/sessions/*/")):
        sid = os.path.basename(os.path.normpath(d))
        if sid == os.environ.get("CLAUDE_CODE_SESSION_ID") or transcript_age(home, sid, now) < days * 86400:
            continue
        pads = [p for p in glob.glob(os.path.join(glob.escape(temp_store), "*", sid, "scratchpad")) if old(p)]
        if pads and not open_workers(d)[1]:
            paths += pads
    for p in paths:
        try:
            remove_tree(p)
            gone += 1
            print(f"DELETED {p}")
        except OSError as e:  # on Windows a file another program holds open
            print(f"SKIP {p} ({e.strerror}: {e.filename})")
    return gone


def shed_extras(home, temp_store, days, now=None):
    """Move what is not a note out of quiet session folders into the temp store, where clear_scratch() takes it.
    A session with a live lane keeps all of it. Stays: brief.md, done.md, a spec, and a file the brief names. Returns how many entries moved."""
    now, moved = now or time.time(), 0
    for d in glob.glob(os.path.join(home, ".local/state/start-pm/sessions/*/")):
        d = os.path.normpath(d)
        sid, text = os.path.basename(d), read_brief(d)
        files = [os.path.join(dp, f) for dp, _, fs in os.walk(d) for f in fs]
        if (not files or sid == os.environ.get("CLAUDE_CODE_SESSION_ID")
                or now - max(map(os.path.getmtime, files)) < max(days, 1) * 86400
                or transcript_age(home, sid, now) < 86400 or open_workers(d)[1]):
            continue
        for n in os.listdir(d):
            if n in ("brief.md", "done.md") or n.startswith("spec") or n in text:
                continue
            os.makedirs(temp_store, exist_ok=True)
            to = tempfile.mkdtemp(prefix=f"start-pm-{sid[:8]}-", dir=temp_store)
            shutil.move(os.path.join(d, n), to)
            print(f"MOVED {os.path.join(d, n)} to {to}")
            moved += 1
    return moved


def clear_trials(home, temp_store, now=None):
    """Delete headless sessions idle for a day whose throwaway folder is gone, with their side stores."""
    now, ids = now or time.time(), []
    for s in sessions(home, os.environ.get("CLAUDE_CODE_SESSION_ID")):
        cwd, _, entry = read_session(s["path"])
        if (s["kind"] in ("eval", "husk") and entry == "sdk-cli" and trial_folder_gone(cwd, home, temp_store)
                and now - os.path.getmtime(s["path"]) > 86400 and usage_safe(home, s["path"])):
            for p in (s["path"], s["path"][:-6], os.path.join(temp_store, s["slug"], s["id"])):
                Deleted(quiet=True).put(p)
            ids.append(s["id"])
    for p in side_leftovers(home, ids, temp_store) if ids else ():
        if any(i in os.path.basename(p) for i in ids):
            Deleted(quiet=True).put(p)
    if ids:
        print(f"trial sessions deleted: {len(ids)}")


def cmd_delete_merged_branches(home):
    """A squash merge leaves the local branch behind; only a merged PR whose head is the branch's own tip proves it spent."""
    repos = set()
    for d in glob.glob(os.path.join(home, ".local/state/start-pm/sessions/*/")):
        repos |= {os.path.realpath(r) for r in re.findall(r"(?m)^repo:\s*(.+?)\s*$", read_brief(d)) if os.path.isdir(r)}

    def say(*c):
        """(exit code, output); a command that cannot run or hangs is a failure, not a crash"""
        try:
            r = subprocess.run(c, cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
            return r.returncode, r.stdout
        except (OSError, subprocess.TimeoutExpired):
            return 1, ""

    gone = kept = 0
    for repo in sorted(repos):
        rc, refs = say("git", "for-each-ref", "refs/heads", "--format=%(refname:short)|%(objectname)|%(upstream:short)|%(worktreepath)")
        rc2, heads = say("git", "ls-remote", "--heads", "origin")  # a tracking ref can outlive origin's branch
        if rc or rc2:
            print(f"SKIP {repo} (git could not read its branches or origin)")
            continue
        there = {l.split("refs/heads/", 1)[1] for l in heads.splitlines() if "refs/heads/" in l}
        for name, sha, upstream, tree in (l.split("|", 3) for l in refs.splitlines()):
            if not upstream.startswith("origin/") or upstream[len("origin/"):] in there or tree:
                continue
            rc, tips = say("gh", "pr", "list", "--state", "merged", "--head", name, "--json", "headRefOid", "--jq", ".[].headRefOid")
            why = "gh did not answer" if rc else "" if sha in tips.split() else "no merged PR has its tip as head"
            if not why and say("git", "branch", "-D", name)[0]:
                why = "git refused"
            gone, kept = gone + (not why), kept + bool(why)
            print(f"KEPT branch {repo} {name} ({why})" if why else f"DELETED branch {repo} {name} {sha}")
    print(f"branches deleted={gone} kept={kept}")
    return 0


def cmd_delete_pm_state(home, temp_store, days):
    clear_scratch(home, temp_store)  # first: a session's folder is what says the scratchpad is a PM's
    found = pm_state(home, 7 if days is None else days)
    gone = Deleted(quiet=True)
    for d, _, _ in found:
        carry_open(home, d)
        gone.put(d)
    shed_extras(home, temp_store, 7 if days is None else days)
    clear_trials(home, temp_store)
    # state the old kit left: trash and retire folders, and its settings.json.bak-<YYYYMMDD>T<HHMMSS>-<micro> copies
    legacy = [os.path.join(home, ".local/state/start-pm", n) for n in ("trash", "retire")]
    for s in settings_paths(home):
        legacy += [p for p in glob.glob(s + ".bak-*")
                   if re.fullmatch(r"\d{8}T\d{6}-\d+", p[len(s) + len(".bak-"):])]
    for p in legacy:
        gone.put(p)
    gone.close()
    print(f"deleted={len(gone.items)} left={len(pm_state(home, 7 if days is None else days, quiet=True))}")
    return 0


def rewrite_config(cfg, d, projects, dead):
    """Drop `dead` and write cfg: a copy guards the write, gone once cfg is written or restored."""
    backup = cfg + ".sweep.bak"
    shutil.copy2(cfg, backup)
    # a running Claude Code also writes this file: a same-dir temp file swapped in
    tmp, safe = None, False  # safe: cfg holds the new JSON, or the backup is back in place
    try:
        for k in dead:
            del projects[k]
        fd2, tmp = tempfile.mkstemp(dir=os.path.dirname(cfg), prefix=os.path.basename(cfg) + ".sweep.")
        with os.fdopen(fd2, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2)
        shutil.copymode(cfg, tmp)  # mkstemp's 0600 must not replace the config's own mode
        os.replace(tmp, cfg)
        json.load(open(cfg, encoding="utf-8"))
        safe = True
    except BaseException:
        try:
            if os.path.exists(backup):
                os.replace(backup, cfg)
                safe = True
        except OSError:
            pass  # the write failed and the restore did: the backup is the only copy, keep it
        raise
    finally:
        # a raised dump leaves no temp file; the backup goes once cfg is written or restored
        if tmp and os.path.exists(tmp):
            os.remove(tmp)
        if safe and os.path.exists(backup):
            os.remove(backup)


def cmd_delete_claude_json(home, roots, match):
    # a lane's Claude seeds a trust entry per worktree; drop the ones whose worktree is gone
    # every Claude profile seeds its own entries, so each config is read, and written under its own lock
    rc = 0
    for cfg in config_paths(home):
        d, projects, dead = stale_projects(cfg, roots, match)
        paths = drop_repo_paths(d, roots, match)
        if dead or paths:
            fd, lock = config_lock(cfg)
            if fd is None:
                rc = 1
                continue
            try:
                # dispatch.py may seed a lane while this runs: re-read under the same lock
                d, projects, dead = stale_projects(cfg, roots, match)
                paths = drop_repo_paths(d, roots, match)
                if dead or paths:
                    rewrite_config(cfg, d, projects, dead)
            finally:
                os.close(fd)
                os.remove(lock)
        print(f"{cfg}: removed={len(dead)} left={len(projects)} repo_paths_removed={paths}")
    return rc


def cmd_list(home, repos, roots, temp_store, as_json):
    found = list(sweep(home, repos, roots, temp_store))
    for store, name, n in found:
        print(json.dumps({"store": store, "slug": name, "entries": n}) if as_json else f"HUSK {store}/{name}  ({n} entries)")
    if not found and not as_json:
        print("no husks")
    return 0


def cmd_delete_husks(home, repos, roots, temp_store, match):
    pat, gone, kept = re.compile(match), Deleted(), set()
    for store, name, _ in sweep(home, repos, roots, temp_store):
        if pat.search(name):
            p = os.path.join(store, name)
            owned = owner_transcripts(os.path.join(home, ".claude/projects", name), home)
            if owned:
                kept.add(name)
                print(f"REFUSED {p} ({len(owned)} owner transcript(s): no task line proves a lane; report only)")
                continue
            unsafe = [f for f in glob.glob(os.path.join(p, "*.jsonl")) if not usage_safe(home, f)]
            if unsafe:
                kept.add(name)
                print(f"REFUSED {p} ({len(unsafe)} transcript(s) with no usage record still counted today)")
                continue
            gone.put(p)
    gone.close()
    left = [n for _, n, _ in sweep(home, repos, roots, temp_store) if pat.search(n) and n not in kept]
    print(f"left={len(left)} kept={len(kept)}")
    return 1 if left else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--home", default=os.environ.get("START_PM_HOME") or os.path.expanduser("~"))
    ap.add_argument("--repo", action="append", dest="repos")
    ap.add_argument("--workspace-root", action="append", dest="workspace_roots")
    ap.add_argument("--temp-store", default=default_temp_store())
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--delete", action="store_true")
    ap.add_argument("--match")
    ap.add_argument("--delete-sessions", action="store_true")
    ap.add_argument("--ids")
    ap.add_argument("--tasks", help="with --delete-sessions: the task ids Orca's worker-list names for the lane(s)")
    ap.add_argument("--delete-side-stores", action="store_true")
    ap.add_argument("--verify-ids")
    ap.add_argument("--delete-claude-json", action="store_true")
    ap.add_argument("--delete-pm-state", action="store_true")
    ap.add_argument("--delete-merged-branches", action="store_true")
    ap.add_argument("--finish", action="store_true", help="the last three deletes, then leftovers.py --all")
    ap.add_argument("--days", type=int, help="with --delete-pm-state: idle days before a session dir is settled (default 7)")
    a = ap.parse_args()
    home = a.home
    repos = tuple(a.repos or ())  # no built-in list: --repo names a checkout, Orca's own list names the live ones
    roots = tuple(a.workspace_roots) if a.workspace_roots else (os.path.join(home, "orca/workspaces"),)
    if a.finish:
        # first: the next step clears the notes it counts. A failed count stops no clean-up
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "look_back.py"),
                            "--save", "--home", home], capture_output=True, text=True, encoding="utf-8", errors="replace")
        print(((r.stdout if r.returncode == 0 else "WARN look_back.py --save: " + r.stderr).strip().splitlines() or ["WARN look_back.py --save said nothing"])[-1])
        codes = [cmd_delete_merged_branches(home), cmd_delete_pm_state(home, a.temp_store, a.days),
                 cmd_delete_claude_json(home, roots, None)]
        sys.stdout.flush()  # the child writes to the same stream
        codes.append(subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "leftovers.py"),
                                     "--all", "--temp-store", a.temp_store], env={**os.environ, "START_PM_HOME": home}).returncode)
        return max(c or 0 for c in codes)
    if a.delete_side_stores:
        return cmd_delete_side_stores(home, a.temp_store, [i for i in (a.ids or "").split(",") if i])
    if a.verify_ids:
        return cmd_verify_ids(home, a.temp_store, [i for i in a.verify_ids.split(",") if i])
    if a.delete_pm_state:
        return cmd_delete_pm_state(home, a.temp_store, a.days)
    if a.delete_merged_branches:
        return cmd_delete_merged_branches(home)
    if a.delete_claude_json:
        return cmd_delete_claude_json(home, roots, a.match)
    if a.delete_sessions:
        if not a.ids:
            ap.error("--delete-sessions needs --ids: name the sessions, never sweep a kind")
        return cmd_delete_sessions(home, a.temp_store, a.ids, a.tasks, os.environ.get("CLAUDE_CODE_SESSION_ID"))
    if a.delete:
        if not a.match:
            ap.error("--delete needs --match <regex>: name the lanes, never sweep every husk")
        return cmd_delete_husks(home, repos, roots, a.temp_store, a.match)
    return cmd_list(home, repos, roots, a.temp_store, a.json)


if __name__ == "__main__":
    sys.exit(main() or 0)
