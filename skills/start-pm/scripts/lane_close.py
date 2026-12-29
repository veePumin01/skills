#!/usr/bin/env python3
"""Close one settled lane, so a finished lane stops holding a resident `claude` and its traces.

usage: lane_close.py --run <run> --worktree <path> [--spec <file>] [--issue <n>] [--release-claim]
       [--temp-store DIR] [--sweep PATH] [--dry-run]
       lane_close.py --run <run> --worktree <path> --terminal <handle> [--spec <file>]   (a failed start: no worker row)
       lane_close.py --share [--session <id>]

Run it the turn a lane's result is checked (a reviewer or recon lane), or after a builder's PR merged.
A failed start has no worker row: `--terminal <handle>` (dispatch.py's refusal prints it) closes that one
handle only, then runs the same remaining steps. Network calls (gh, ls-remote, push --delete) are bounded by
$START_PM_TIMEOUT seconds (default 60) and skip with a note when they run out.
Orca's Run is the record: `orca orchestration worker-list --run <run> --json` names the lane's tasks,
Dispatches and terminals by its worktree. Then:
  0. keeps the lane untouched while any of its workers is not settled: Orca's state is the record;
  1. releases the workers and closes the terminals Orca ties to this lane, refusing when the worktree holds
     a terminal no worker of this lane names (a PM or user session);
  2. keeps the worktree and branch when it has uncommitted changes, a commit that no remote ref and no merged PR holds, or a branch
     `merged()` cannot prove merged (a fix round may still need it): exit 3, KEPT with the reason; a rerun
     after the merge closes both;
  3. otherwise copies the lane's own reports (.md files up to 200 KB in its scratch folder) to `reports/<lane>/` in this
     session's folder, then removes the worktree, then the local and origin branches;
  4. counts the lane's tokens before deleting its transcripts, and prints one digest line
     `tokens <lane>: in= out= cache_write= cache_read=`, then `tools <lane>: <tool>=<calls>/<seconds>s`, slowest first;
  5. deletes the lane's transcripts, husks, side stores and ~/.claude.json entry for good through
     sweep_husks.py, which refuses anything the usage sheet still counts; then prints the traces left.
  6. on CLOSED only, removes a `--spec` file a failed start kept (a started lane's spec stays, for the review), and
     the `in-lane` label dispatch.py put on the issue, named by its claim record or `--issue` (KEPT keeps
     the claim: a fix round still holds it; `--release-claim` frees it anyway, for a new lane taking over).
     The claim record names the lane's worktree and repo, so a rerun after the worktree went still frees it.
     When that issue is closed, its status labels (`ready-for-agent`, `ready-for-human`, `needs-triage`,
     `needs-info`) go too: a merge with `Closes` closes an issue and leaves them.
`--share` prints the PM session's own token line for the digest.
Every delete is a hard delete, nothing restorable (owner decision 2026-12-12). The worktree goes too,
so gitignored local files that look like data or secrets keep it; a branch it keeps for a fix round prints KEPT with the proof it lacks.
"""
import argparse, glob, json, os, re, shutil, subprocess, sys, time
from datetime import datetime
for _s in (sys.stdout, sys.stderr):  # a cp1252 console must not crash on a non-ASCII path
    try:
        _s.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--run", help="the Orca run that holds the lane's workers")
ap.add_argument("--worktree", help="the lane's worktree (required unless --share)")
ap.add_argument("--share", action="store_true", help="print the PM session's token line; writes nothing")
ap.add_argument("--session", help="with --share: the PM session id (default $CLAUDE_CODE_SESSION_ID)")
ap.add_argument("--spec", help="a spec file a failed start kept; removed when the lane closes")
ap.add_argument("--issue", help="the issue this lane claimed; default: the one dispatch.py recorded")
ap.add_argument("--release-claim", action="store_true",
                help="free the issue claim even when the lane is KEPT: a new lane takes the ticket over")
ap.add_argument("--terminal", help="a failed start's agent terminal; used only when no worker row names the lane")
ap.add_argument("--temp-store")
ap.add_argument("--sweep", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "sweep_husks.py"))
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()
if not a.share and not (a.run and a.worktree):
    ap.error("--run and --worktree are required unless --share")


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
HOME = os.environ.get("START_PM_HOME") or os.path.expanduser("~")
NET = int(os.environ.get("START_PM_TIMEOUT") or 60)  # seconds a gh, ls-remote or push may take
os.environ["GIT_TERMINAL_PROMPT"] = "0"  # a credential prompt fails the call instead of hanging it
TXT = dict(text=True, encoding="utf-8", errors="replace")  # the locale codec fails on Windows (cp874, cp1252)
LOCAL_DATA = re.compile(r"(^|/)\.env($|\.)|\.(sqlite3?|db|pem|key)$")
# regenerable caches are nobody's data: Nuxt Content's .data/content/contents.sqlite kept six merged lanes (~870 MB each) on 2026-11-11
VENDORED = re.compile(r"(^|/)(node_modules|vendor|\.venv|dist|\.nuxt|\.output|\.data/content)/|\.env\.(example|sample|template)$")
# Orca's teardown (2026-12-07): worker_done settles a lane, and stopReason `exited` proves the process gone.
# A terminal state alone is no proof: silence and a timeout never are. sweep_husks.ended() holds the rule.
# the orchestration guide (2026-12-04): every orca command names the server it acts on
ENV = ["--environment", "local"]

# ---- tokens (wave C, C6): what a lane cost, counted while its transcripts are still on disk.
sys.path.insert(0, HERE)
import sweep_husks as husks  # noqa: E402  its transcript discovery is the only path rule
settled = husks.ended
USAGE = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
TOKEN_KEYS = ("in", "out", "cache_write", "cache_read", "turns")


def token_value(sums):
    return " ".join(f"{k}={n}" for k, n in zip(TOKEN_KEYS, sums))


def tokens_of(paths):
    """The four usage sums and the turns over assistant messages, one count per message.id however many lines carry it.
    A line with no usage, no message or no JSON is skipped; a transcript with none counts 0."""
    seen, sums = set(), [0] * len(TOKEN_KEYS)
    for p in paths:
        try:
            f = open(p, encoding="utf-8", errors="replace")
        except OSError:
            continue
        with f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                m = r.get("message")
                if r.get("type") != "assistant" or not isinstance(m, dict) or not isinstance(m.get("usage"), dict):
                    continue
                mid = m.get("id")
                if mid and mid in seen:
                    continue
                seen.add(mid)
                sums[-1] += 1
                for k, field in enumerate(USAGE):
                    v = m["usage"].get(field)
                    sums[k] += v if isinstance(v, int) else 0
    return sums


def tool_times(paths, top=6):
    """`<tool>=<calls>/<seconds>s` for the slowest tools, an MCP server counted as one; calls that ran side by side
    each count in full. "" when no call has both its times."""
    sums = {}
    for p in paths:
        started = {}
        try:
            f = open(p, encoding="utf-8", errors="replace")
        except OSError:
            continue
        with f:
            for line in f:
                try:
                    r = json.loads(line)
                    at = datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).timestamp()
                    blocks = [b for b in r["message"]["content"] if isinstance(b, dict)]
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                for b in blocks:
                    if b.get("type") == "tool_use":
                        name = str(b.get("name"))
                        started[b.get("id")] = (name.split("__")[1] if name.startswith("mcp__") else name, at)
                    elif b.get("type") == "tool_result" and b.get("tool_use_id") in started:
                        name, since = started.pop(b["tool_use_id"])
                        calls, secs = sums.get(name, (0, 0))
                        sums[name] = (calls + 1, secs + at - since)
    slowest = sorted(sums.items(), key=lambda kv: -kv[1][1])[:top]
    return " ".join(f"{name}={calls}/{secs:.0f}s" for name, (calls, secs) in slowest)


def subagents(transcript, sid):
    return sorted(glob.glob(os.path.join(os.path.dirname(transcript), sid, "subagents", "*.jsonl")))


def session_transcripts(sid):
    """A session's transcript and its subagents, in the two stores profile homes symlink to."""
    paths = glob.glob(os.path.join(HOME, ".claude/projects/*", sid + ".jsonl"))
    paths += glob.glob(os.path.join(husks.app_support(HOME), "orca/claude-profiles/*/home/projects/*", sid + ".jsonl"))
    paths = list(dict.fromkeys(paths))
    return paths + [g for p in paths for g in subagents(p, sid)]


if a.share:
    sid = a.session or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if not sid:
        sys.exit("lane_close: --share needs --session <id> or CLAUDE_CODE_SESSION_ID")
    print(f"tokens pm: {token_value(tokens_of(session_transcripts(sid)))}")
    sys.exit(0)


wt = a.worktree.rstrip("/\\")


def run(*cmd, cwd=None, timeout=600):
    if a.dry_run:
        print("DRY", " ".join(cmd))
        return 0, ""
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout, **TXT)
    except subprocess.TimeoutExpired:
        print(f"note: `{' '.join(cmd[:6])}` timed out after {timeout} s; skipped")
        return 124, ""
    return r.returncode, (r.stdout + r.stderr).strip()


def git(*args):
    r = subprocess.run(["git", "-C", wt, *args], capture_output=True, **TXT)
    return r.returncode, r.stdout.strip()


# Windows: the caller and Orca may spell one path with other slashes or case; folding the backslash
# too makes the match hold when a test or a copied command carries the other platform's spelling
key = lambda s: os.path.normcase(os.path.normpath(s.replace("\\", os.sep)))  # noqa: E731


def ws_path(w):
    """A worker row's worktree: `workspace` is `<repo id>::<path>`; older builds name worktreePath."""
    s = w.get("workspace") or w.get("worktreePath") or ""
    if "::" in s:
        return s.split("::", 1)[1]
    return s[5:] if s.startswith("path:") else s


def worker_rows():
    """Every worker of the Run, read page by page (Orca answers at most 100 a page), or a refusal:
    Orca is the record, so an unreadable list closes nothing."""
    rows, cursor, seen = [], "", set()
    for _ in range(50):  # a cursor that cycles (A, B, A) or a run past 5000 workers must not loop forever
        cmd = [ORCA, "orchestration", "worker-list", "--run", a.run, "--limit", "100", "--json", *ENV]
        try:
            r = subprocess.run(cmd + (["--cursor", cursor] if cursor else []), capture_output=True, timeout=120, **TXT)
            j = json.loads(r.stdout or "{}")
        except (ValueError, subprocess.TimeoutExpired):
            r, j = subprocess.CompletedProcess(cmd, 124), {}
        res = j.get("result") if isinstance(j, dict) else None
        ws = res.get("workers") if isinstance(res, dict) else None
        if r.returncode or not isinstance(ws, list):
            sys.exit(f"lane_close: refusing to close {wt}: `{ORCA} orchestration worker-list --run {a.run} --json` "
                     f"exited {r.returncode} and named no workers list, so nothing is closed; read it by hand and rerun")
        rows += [w for w in ws if isinstance(w, dict)]
        nxt = (res.get("nextCursor") or "") if isinstance(res, dict) else ""
        if not nxt or nxt in seen:
            return rows
        seen.add(nxt)
        cursor = nxt
    sys.exit(f"lane_close: refusing to close {wt}: the worker list of run {a.run} ran past 50 pages; "
             "nothing is closed; read it by hand")


rows = [w for w in worker_rows() if key(ws_path(w)) == key(wt)]
if rows and a.terminal:
    # the `close it:` line dispatch printed carries --terminal; a later retry gave the lane a worker row
    print(f"lane_close: run {a.run} names {wt}: closing it as a started lane, --terminal ignored", file=sys.stderr)
    a.terminal = None
if not rows and not a.terminal:
    sys.exit(f"lane_close: no worker of run {a.run} names {wt}: Orca is the record, so this lane is not closed "
             "(check the worktree path and the run; a failed start closes with --terminal <handle>)")
tasks = {w.get("taskId") for w in rows if w.get("taskId")}
ctxs = list(dict.fromkeys(w.get("dispatchId") for w in rows if w.get("dispatchId")))
lane_terms = {w.get("terminal") for w in rows if w.get("terminal")} or {a.terminal}


def lane_sessions():
    """The lane's transcripts, matched by the task ids Orca's worker-list gave; a failed start has no task id
    and matches only a husk of its own slug."""
    slug = os.path.join(HOME, ".claude/projects", husks.slug_of(wt)) + os.sep
    return [r for r in husks.sessions(HOME, os.environ.get("CLAUDE_CODE_SESSION_ID"))
            if r.get("task") in tasks or (r.get("kind") == "husk" and r.get("path", "").startswith(slug))]


def tokens_line(found=None):
    """The lane's usage sums and turns, counted while its transcripts are still on disk, printed for the digest."""
    found = lane_sessions() if found is None else found
    tok = tokens_of([p for r in found for p in [r["path"]] + subagents(r["path"], r["id"])])
    why = "" if any(tok[:-1]) else " (no usage recorded in these transcripts)" if found else " (no lane transcript found)"
    line = f"tokens {os.path.basename(wt)}: {token_value(tok)}{why}"
    print(f"{'DRY ' if a.dry_run else ''}{line}")
    return line


def tools_line(found):
    times = tool_times([p for r in found for p in [r["path"]] + subagents(r["path"], r["id"])])
    line = f"tools {os.path.basename(wt)}: {times}" if times else ""
    if line:
        print(f"{'DRY ' if a.dry_run else ''}{line}")
    return line


def keep_line(line):
    """A tokens or tools line, in this session's done.md: a look-back needs it once the transcripts are gone."""
    folder = os.path.join(HOME, ".local/state/start-pm/sessions", os.environ.get("CLAUDE_CODE_SESSION_ID") or "-")
    if not a.dry_run and os.path.isdir(folder):
        with open(os.path.join(folder, "done.md"), "a", encoding="utf-8", newline="") as f:
            f.write(f"lane: {line}\n")


def keep_reports():
    """A reviewer's full report lives in the lane's scratch folder, which goes with the worktree; a fix round still needs it."""
    folder = os.path.join(HOME, ".local/state/start-pm/sessions", os.environ.get("CLAUDE_CODE_SESSION_ID") or "-")
    rc, src = git("rev-parse", "--path-format=absolute", "--git-path", "start-pm")
    if rc or not os.path.isdir(folder) or not os.path.isdir(src):
        return
    notes = [e for e in os.scandir(src) if e.is_file(follow_symlinks=False) and e.name.endswith(".md") and e.name != "spec.md"]
    files = [e.path for e in notes if e.stat().st_size <= 200_000]
    for e in notes:
        if e.path not in files:
            print(f"note: report {e.name} not kept: {e.stat().st_size // 1000} KB, over 200 KB")
    if files:
        base = to = os.path.join(folder, "reports", os.path.basename(wt))
        n = 1
        while os.path.exists(to):  # another repo's lane, or an earlier one, had this name
            n += 1
            to = f"{base}-{n}"
        print(f"{'DRY ' if a.dry_run else ''}reports kept: {len(files)} in {to}")
        if not a.dry_run:
            os.makedirs(to, exist_ok=True)
            for f in files:
                shutil.copy2(f, to)


def merged(branch, repo):
    """First proof wins: a PR reads MERGED, or origin's integration branch holds the tip.
    Anything weaker keeps the branch: a fix round relaunches from it. The third value is the merged PR's
    headRefOid when gh names it, "" otherwise."""
    url = subprocess.run(["git", "-C", repo, "remote", "get-url", "origin"], capture_output=True, **TXT).stdout
    if "github.com" in url:
        # a machine without gh proves nothing about the PR; that is "no proof", not a crash (2026-11-22 review)
        try:
            pr = subprocess.run(["gh", "pr", "view", branch, "--json", "state,headRefOid",
                                 "--jq", '.state + " " + .headRefOid'],
                                cwd=repo, capture_output=True, timeout=NET, **TXT).stdout.split()
        except subprocess.TimeoutExpired:
            print(f"note: `gh pr view {branch}` timed out after {NET} s; skipped")
            pr = []
        except OSError:
            pr = []
        if pr and pr[0] == "MERGED":
            return True, "PR MERGED", pr[1] if len(pr) > 1 else ""
    refs = [r for r in ("origin/HEAD", "origin/main", "origin/master")
            if subprocess.run(["git", "-C", repo, "rev-parse", "--verify", "-q", r],
                              capture_output=True).returncode == 0]
    for ref in refs:
        if subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor", branch, ref],
                          capture_output=True).returncode == 0:
            return True, f"merged into {ref}", ""
    return False, "no PR reads MERGED and " + (", ".join(refs) or "no origin base") + " holds its tip", ""


def in_merged_pr(repo, sha):
    """GitHub says a merged PR holds this commit: after a squash merge and a deleted branch no remote ref does.
    The PR's own commit list decides, since it stops at the merge: a commit pushed later is not in it."""
    def ask(*args):
        r = subprocess.run(["gh", "api", *args], cwd=repo, capture_output=True, timeout=NET, **TXT)
        return r.stdout.split() if r.returncode == 0 else []
    try:
        prs = ask(f"repos/{{owner}}/{{repo}}/commits/{sha}/pulls", "--jq", ".[] | select(.merged_at != null) | .number")
        return any(sha in ask(f"repos/{{owner}}/{{repo}}/pulls/{n}/commits", "--paginate", "--jq", ".[].sha") for n in prs)
    except (OSError, subprocess.TimeoutExpired):
        return False


def remote_free(branch, repo, head):
    """(ok, why): deleting a branch another open PR is stacked on closes that
    PR, so gh must first prove none is based on it, and origin's own tip must be the merge's (the PR's
    headRefOid, or a commit the base already holds). No gh: no proof, so the branch stays."""
    if not shutil.which("gh"):
        return False, "no gh to prove no open PR is based on it, so origin keeps it"
    try:
        kids = subprocess.run(["gh", "pr", "list", "--base", branch, "--state", "open", "--json", "number",
                               "--jq", "length"], cwd=repo, capture_output=True, timeout=NET, **TXT).stdout.strip()
    except subprocess.TimeoutExpired:
        print(f"note: `gh pr list --base {branch}` timed out after {NET} s; skipped")
        kids = ""
    except OSError:
        kids = ""
    if kids != "0":
        return False, f"gh could not prove no open PR is based on it (answered '{kids}')"
    tip = subprocess.run(["git", "-C", repo, "rev-parse", "--verify", "-q", f"origin/{branch}"],
                         capture_output=True, **TXT).stdout.strip()
    if head and tip == head:
        return True, ""
    for ref in ("origin/HEAD", "origin/main", "origin/master"):
        if subprocess.run(["git", "-C", repo, "rev-parse", "--verify", "-q", ref],
                          capture_output=True).returncode:
            continue
        if subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor", f"origin/{branch}", ref],
                          capture_output=True).returncode == 0:
            return True, ""
    return False, f"origin/{branch} is neither the merged PR's head nor in the base, so it stays"


# 0. a working lane is never closed: Orca's state is the record
open_ = sorted({(w.get("state") or w.get("dispatchStatus") or "unknown") for w in rows if not settled(w)})
if open_ and not a.dry_run:
    print(f"KEPT {wt} (Orca reports {', '.join(open_)}: read its terminal and settle it first; "
          "worker and terminal untouched)")
    print("  A lane that ended its turn without a report, and is not waiting for your answer: see that `git status` is clean "
          "and HEAD is pushed, then rerun after")
    for w in rows:
        if not settled(w):
            print(f"  orca orchestration worker-stop --dispatch {w.get('dispatchId')}; if it says stop_unknown because the "
                  f"terminal is external: orca terminal close --terminal {w.get('terminal') or '<handle from worker-show>'}")
    tokens_line()
    sys.exit(3)

# guard (2026-11-30): `terminal close --worktree --all` closes every terminal in the worktree, including a PM or
# user session that is not the lane. Only a handle a worker row of this lane names may close, and the list is read
# fail-closed: a failed or unparseable answer refuses too.
try:
    _r = subprocess.run([ORCA, "terminal", "list", "--json", *ENV], capture_output=True, timeout=120, **TXT)
except subprocess.TimeoutExpired:
    sys.exit(f"lane_close: refusing to close {wt}: `{ORCA} terminal list --json` did not answer in 120 s; nothing is closed")
if _r.returncode or not _r.stdout.strip():
    sys.exit(f"lane_close: refusing to close {wt}: `{ORCA} terminal list --json` exited {_r.returncode} with "
             f"{'no output' if not _r.stdout.strip() else 'an error'}; nothing is closed — read it by hand and rerun")
try:
    _reply = json.loads(_r.stdout)
except ValueError:
    sys.exit(f"lane_close: refusing to close {wt}: the terminal list could not be read as JSON; nothing is closed; "
             f"read `{ORCA} terminal list --json` by hand and rerun")
_res = _reply.get("result") if isinstance(_reply, dict) else None
_terms = _res.get("terminals") if isinstance(_res, dict) else None
if not (isinstance(_reply, dict) and _reply.get("ok") is True and isinstance(_terms, list)
        and all(isinstance(t, dict) for t in _terms)):
    sys.exit(f"lane_close: refusing to close {wt}: the terminal list did not answer ok true with a terminals list "
             "(or one entry was not an object); nothing is closed; "
             f"read `{ORCA} terminal list --json` by hand and rerun")
foreign = [t.get("handle") or "(no handle)" for t in _terms
           if key(t.get("worktreePath") or "") == key(wt) and t.get("handle") not in lane_terms]
if foreign:
    sys.exit(f"lane_close: refusing to close {wt}: it holds {', '.join(foreign)}, handles no worker of this lane names; "
             "often the worktree's own first terminal; dispatch.py uses it; "
             f"check `{ORCA} terminal list --json` and close that handle by hand only after confirming it is "
             "not your session or a user's, then rerun")

def claim_record(repo):
    """(issue, repo, record path) of this lane's claim, or (None, None, None). A record that names its
    worktree matches by that path; an older one by run, repo and lane name (Orca adds -2, -3)."""
    for p in glob.glob(os.path.join(HOME, ".local", "state", "start-pm", "claims", "*.json")):
        try:
            c = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if c.get("run") != a.run:
            continue
        if c.get("worktree"):
            hit = key(os.path.realpath(c["worktree"])) == key(os.path.realpath(wt))
        else:
            hit = bool(c.get("name")) and (not repo or key(os.path.realpath(c.get("repo") or "")) ==
                                           key(os.path.realpath(repo))) \
                and re.fullmatch(re.escape(c["name"]) + r"(-\d+)?", os.path.basename(wt))
        if hit:
            return str(c.get("issue")), c.get("repo"), p
    return None, None, None


STATUS = ("ready-for-agent", "ready-for-human", "needs-triage", "needs-info")


def drop_status(issue, repo):
    """A closed issue keeps no status label: a merge with `Closes` closes it but leaves its labels."""
    r = subprocess.run(["gh", "issue", "view", issue, "--json", "state,labels", "--jq",
                        '.state + " " + ([.labels[].name] | join(","))'],
                       cwd=repo, capture_output=True, timeout=NET, **TXT)
    state, _, names = r.stdout.strip().partition(" ")
    stale = [s for s in STATUS if s in names.split(",")]
    if r.returncode or state != "CLOSED" or not stale:
        return
    r = subprocess.run(["gh", "issue", "edit", issue, *[x for s in stale for x in ("--remove-label", s)]],
                       cwd=repo, capture_output=True, timeout=NET, **TXT)
    print(f"issue #{issue}: closed, {', '.join(stale)} removed" if r.returncode == 0 else
          f"note: issue #{issue} keeps {', '.join(stale)}: {(r.stdout + r.stderr).strip()[:200]}")


def drop_claim(repo):
    """Remove the `in-lane` label this lane holds, and its claim record."""
    issue, rec_repo, rec = claim_record(repo)
    issue, repo = a.issue or issue, repo or rec_repo
    if not issue:
        return
    drop = ["gh", "issue", "edit", issue, "--remove-label", "in-lane"]
    if a.dry_run:
        print("DRY", " ".join(drop))
    elif not repo or not os.path.isdir(repo):
        print(f"note: issue #{issue} keeps `in-lane`: no repo to run gh in; `{' '.join(drop)}` from the repo")
    else:
        try:
            r = subprocess.run(drop, cwd=repo, capture_output=True, timeout=NET, **TXT)
            if r.returncode == 0:  # dispatch.py's claim record for this issue goes with the label
                slug = "".join(c if c.isalnum() else "-" for c in os.path.realpath(repo)).strip("-")
                for f in {rec, os.path.join(HOME, ".local", "state", "start-pm", "claims", f"{slug}-{issue}.json")}:
                    if f and os.path.exists(f):
                        os.remove(f)
            print(f"issue #{issue}: `in-lane` removed" if r.returncode == 0 else
                  f"note: issue #{issue} keeps `in-lane`: {(r.stdout + r.stderr).strip()[:200]}")
            drop_status(issue, repo)
        except (OSError, subprocess.TimeoutExpired) as e:
            print(f"note: issue #{issue} keeps `in-lane`: {e}")


# 1. resources first: a resident claude is what a forgotten lane costs
for ctx in ctxs:
    out = run(ORCA, "orchestration", "worker-release", "--dispatch", ctx, "--json", *ENV)[1]
    # the orchestration guide: an uncertain release follows its receipt, and a terminal close never stands in for it
    if "release_pending" in out or "release_unknown" in out:
        print(f"KEPT {wt} (release of {ctx} is uncertain; follow its receipt, then rerun): {out[:300]}")
        tokens_line()
        sys.exit(3)
for h in sorted(lane_terms):
    run(ORCA, "terminal", "close", "--terminal", h, "--json", *ENV)

# 2. keep a worktree that still holds work no remote has, or a branch not merged yet
kept = repo = branch = None
head = ""
landed = False
if os.path.isdir(wt):
    remotes = [r.strip() for r in git("branch", "-r", "--contains", "HEAD")[1].splitlines() if "->" not in r]
    branch = git("rev-parse", "--abbrev-ref", "HEAD")[1]
    branch = None if branch in ("", "HEAD") else branch  # a detached review lane has no branch of its own
    repo = os.path.dirname(git("rev-parse", "--path-format=absolute", "--git-common-dir")[1])
    if git("status", "--porcelain")[1]:
        kept = "uncommitted changes"
    elif not remotes and not (landed := in_merged_pr(repo, git("rev-parse", "HEAD")[1])):
        # a --no-pr lane merged locally (`git merge --no-ff`) is still held by some local branch
        kept = "a commit no remote ref holds"
    else:
        local = [f for f in git("ls-files", "-o", "-i", "--exclude-standard")[1].splitlines()
                 if LOCAL_DATA.search(f) and not VENDORED.search(f)]
        if local:
            kept = "gitignored local data: " + ", ".join(local[:3])
    if not kept and branch:
        # merged() owns the proof; a pushed-but-unmerged branch is a fix round's start, so its worktree stays
        # with it (removing the worktree first left a branch no rerun could find). A tip another remote
        # branch holds (a failed start on origin/<base>) has nothing of its own to lose.
        ok, why, head = merged(branch, repo)
        if not ok and not landed and not [r for r in remotes if r != f"origin/{branch}"]:
            kept = f"branch {branch} not merged: {why}; rerun after the merge"
        # a tracking ref outlives origin's branch: a commit pushed after the merge would live nowhere else
        tip = git("rev-parse", "HEAD")[1]
        if ok and head and tip != head and remotes == [f"origin/{branch}"] and not in_merged_pr(repo, tip) and \
                run("git", "-C", repo, "ls-remote", "--exit-code", "--heads", "origin", branch, timeout=NET)[0]:
            kept = "a commit made after the merge, and origin no longer has the branch"
if kept:
    print(f"KEPT {wt} ({kept}); terminal closed and worker released")
    if a.release_claim:
        drop_claim(repo)
    tokens_line()
    sys.exit(3)

# 3. worktree, then branch: a worktree that stays keeps its branch (2026-11-28 review: deleting under it lost
# the fix round's start, and git's own refusal was swallowed with it)
wt_gone = False
rmrc = 0
if os.path.isdir(wt):
    keep_reports()
    rmrc = run(ORCA, "worktree", "rm", "--worktree", f"path:{wt}", "--force", "--json", *ENV)[0]
    # Orca can answer before the folder is gone; a cwd that still exists makes the sweep read the
    # lane's young transcript as live, so wait (bounded) for the removal to land
    for _ in range(60):
        if a.dry_run or not os.path.exists(wt):
            break
        time.sleep(0.5)
    else:
        print(f"note: {wt} still on disk after 30 s; its transcript may be left for the cleanup")
    wt_gone = a.dry_run or not os.path.exists(wt)


if repo and os.path.isdir(repo):
    run("git", "-C", repo, "worktree", "prune")
    if branch:
        held = any(key(p) == key(wt) for p in run("git", "-C", repo, "worktree", "list", "--porcelain")[1].splitlines()
                   if p.startswith("worktree "))
        if not wt_gone or held:
            print(f"KEPT branch {branch} (its worktree does not go: "
                  + (f"orca worktree rm exited {rmrc}" if rmrc else "still on disk") + ", so the branch stays with it)")
        else:
            # 2026-11-28: SKILL.md §3 no longer merges with --delete-branch (gh errors while an Orca worktree
            # holds the branch), so the close removes both ends: origin's copy when it has one, then the local
            if not run("git", "-C", repo, "ls-remote", "--exit-code", "--heads", "origin", branch, timeout=NET)[0]:
                free, why2 = remote_free(branch, repo, head)
                if not free:
                    print(f"KEPT origin/{branch} ({why2})")
                else:
                    rc, out = run("git", "-C", repo, "push", "origin", "--delete", branch, timeout=NET)
                    if rc:
                        print(f"note: `push --delete origin/{branch}` exited {rc}: {out.splitlines()[-1:] if out else ''}")
            run("git", "-C", repo, "branch", "-D", branch)


# 3b. a plugin marketplace registered from this worktree dies with it. The lane's own Claude
# registers the repo's marketplace at the lane path (measured 2026-11-05: a company plugin's marketplace ended up
# pointing at a deleted lane worktree, and every later session opened on a cache-miss), so
# re-point any registry entry that lived inside the removed worktree at the repo it came from.
def repair_marketplaces(gone, repo):
    p = os.path.join(HOME, ".claude/plugins/known_marketplaces.json")
    if not (gone and repo and os.path.exists(p)):
        return
    try:
        d = json.load(open(p))
    except ValueError:
        return
    moved = []
    for name, m in d.items():
        src = m.setdefault("source", {})
        # the path itself or a path below it: a bare prefix would also hit Orca's `<lane>-2` sibling
        hit = str(src.get("path", "")).rstrip("/\\") == gone or str(src.get("path", "")).startswith(gone + os.sep)
        loc = str(m.get("installLocation", "")).rstrip("/\\") == gone or str(m.get("installLocation", "")).startswith(gone + os.sep)
        if not (hit or loc):
            continue
        if a.dry_run:
            print(f"DRY marketplace {name} -> {repo}")
            continue
        if hit:
            src["path"] = repo
        if loc:
            m["installLocation"] = repo
        moved.append(name)
    if moved:
        # a running Claude Code also writes this file: write a temp file and swap it in, never truncate in place
        with open(p + ".lane.tmp", "w") as f:
            json.dump(d, f, indent=2)
        os.replace(p + ".lane.tmp", p)
        print("marketplace re-pointed at " + repo + ": " + ", ".join(moved)
              + " (run: claude plugin marketplace update " + moved[0] + ")")


if repo:
    repair_marketplaces(wt, repo)


# 4. transcripts and side traces, through the usage-safe sweep
ids, found = [], []
if os.path.exists(a.sweep):
    base = [sys.executable, a.sweep, "--home", HOME] + (["--temp-store", a.temp_store] if a.temp_store else [])
    found = lane_sessions()
    ids = [r["id"] for r in found]
    # 4a. the lane's tokens and tool times, counted before the sweep moves the transcripts, printed for the digest
    keep_line(tokens_line(found))
    if times := tools_line(found):
        keep_line(times)
    if ids:
        print(run(*base, "--delete-sessions", "--ids", ",".join(ids),
                  *(["--tasks", ",".join(sorted(t for t in tasks if t))] if tasks else []))[1].splitlines()[-1:])
    run(*base, "--delete", "--match", "^" + re.escape(husks.slug_of(wt)) + "$")
    if ids:  # with no id this would sweep every session's leftovers: that is sweep_husks.py's own run, not a lane close
        run(*base, "--delete-side-stores", "--ids", ",".join(ids))
    run(*base, "--delete-claude-json", "--match", "^" + re.escape(wt.replace(os.sep, "/")) + "$")
else:
    print(f"note: {a.sweep} not found; transcripts and side stores left for the cleanup")

if ids and os.path.exists(a.sweep):
    print(run(*base, "--verify-ids", ",".join(ids))[1].splitlines()[-1:])
if os.path.exists(wt) and not a.dry_run:
    print(f"KEPT {wt} (still on disk after the removal)")
    sys.exit(3)
if a.spec and os.path.exists(a.spec):
    if a.dry_run:
        print(f"DRY remove spec {a.spec}")
    else:
        os.remove(a.spec)
# dispatch.py recorded the claim: a forgotten --issue left 17 of 18 issues labelled after their lanes closed
# (2026-12-17), and a label left on an open issue refuses its next lane
drop_claim(repo)
print(f"CLOSED {wt}")
