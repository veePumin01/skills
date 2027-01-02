#!/usr/bin/env python3
"""Start one lane so its spec reaches a running agent, never a shell: python3 dispatch.py --name <lane>
--repo <repo> --base <ref> --job <build|review|review.risk> --run <run> --title <title>
--spec-file <path> [--issue <n>] [--keep-open] [--dry-run]

Retry a failed lane on the same Orca Task in its existing worktree: python3 dispatch.py --job <job>
--run <run> --retry-of <dispatch_id> --task <task_id> --worktree <path> [--keep-open] [--dry-run]
No fetch, no worktree create: it opens a new terminal there, starts the launch line, waits
for the agent prompt, and starts the Task with --retry-of. The Task carries the spec, so --spec-file is
not read. `--keep-open` leaves the worker open after it reports, so a review round can send fixes to it.

The spec is a file the PM wrote with its file tool (Orca's guide: no heredoc). A missing or empty file
refuses before any git or Orca call; worker-start reads it by its absolute path, and no refusal or
failure ever writes it, so the recovery the CLI prints reads the same spec.

It fetches `origin <base>` and creates the worktree from `origin/<base>`, so a stale local branch never
seeds a lane; it prints the base sha, and a failed fetch stops it. It seeds the lane's folder trust, then
starts the session brief's `launch.<job>` line (the machine file's only outside a session) with `orca terminal create --command` (Orca's low-level
topology) and starts the spec only after that terminal shows the agent prompt (`❯`). A shell prompt, a
dialog or a failed tui-idle wait stops it, non-zero, with the terminal tail; the lane is left open for the
PM to read. It types no first command, closes the spare shell `orca worktree create` opens, and answers one
dialog by key: a repo that asks for permissions of its own gets No, which grants nothing. A refusal after the agent terminal opened prints its handle and the `lane_close.py --terminal`
line that closes the failed start. Every git and orca call runs with GIT_TERMINAL_PROMPT=0 and refuses after
$START_PM_TIMEOUT seconds (default 600).

`--issue <n>` claims that GitHub issue before any git or Orca call: it adds the `in-lane` label (creating the
label once per repo), so a second PM, or this PM's old session, cannot start a lane on the same issue.
An issue already carrying the label refuses, nothing made. A refusal after the claim removes the label
again; `lane_close.py` removes it when the lane closes. A retry keeps the original claim.
Each claim is also recorded on this machine (~/.local/state/start-pm/claims/<repo>-<n>.json: run, lane),
so the refusal can say whether the holder is a lane still in progress here, a STALE claim whose lane is gone (with the
lane_close line that frees it), or a claim from another machine (ask the operator before removing the label).

Before the claim, the spec's SCOPE path lines are compared with every live lane's in the run (read back with
`orca orchestration brief`). A meeting path refuses, naming the lanes and paths; `--allow-overlap "<reason>"`
starts the lane anyway and writes `note: overlap <lane> <paths> - <reason>` to the session brief. A review
lane edits nothing, so it meets nobody.
A check that cannot read the live lanes, or one lane's spec, prints WARN and starts the lane.

Every `{{SCRATCH}}` in the spec becomes the lane's scratch folder as an absolute path, made before the
lane starts, so a lane never rebuilds it with `$(git rev-parse ...)` inside a compound command: Claude Code
cannot read such a line for certain, and asks for permission even in bypass mode. A launch line without
`--settings` and `lane-settings.json` gets a warning: that lane waits at such a prompt instead of being
refused at once. The spec sent is the PM's file plus every rule of `lane-rules.md` it does not
write itself; `STOPS:` always goes along. A `GATE:` rule has the lane start its heavy commands through gate.py, or
through the command of a `load.gate:` line in ~/.claude/start-pm.md; `load.gate: off` leaves the rule out.
"""
import argparse, glob, json, os, re, shutil, subprocess, sys, tempfile, time

for _s in (sys.stdout, sys.stderr):  # a cp1252 console must not crash on a non-ASCII path
    try:
        _s.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass

ENV = ["--environment", "local"]
TXT = dict(text=True, encoding="utf-8", errors="replace")
HOME = os.path.expanduser("~")
DIALOG = ("trust the files", "trust this folder", "Quick safety check", "Accessing workspace", "No, exit")
JOBS = ("build", "review", "review.risk")
GUIDE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                                      "references", "launch-command.md"))

ap = argparse.ArgumentParser()
for flag in ("--name", "--repo", "--base", "--title"):
    ap.add_argument(flag)
ap.add_argument("--run", required=True)
ap.add_argument("--job", required=True, help=" | ".join(JOBS))
ap.add_argument("--spec-file", help="the lane's spec, written by the PM's file tool")
ap.add_argument("--issue", help="the GitHub issue this lane builds: claimed with the in-lane label")
ap.add_argument("--allow-overlap", metavar="REASON",
                help="start even though a live lane's SCOPE meets this one's; the reason goes to the brief")
ap.add_argument("--keep-open", action="store_true",
                help="leave the worker open after it reports, for a later fix round")
ap.add_argument("--retry-of", help="retry this failed dispatch on its Task in its existing worktree")
ap.add_argument("--task", help="with --retry-of: the Task the failed dispatch belongs to")
ap.add_argument("--worktree", help="with --retry-of: the lane's existing worktree")
ap.add_argument("--dry-run", action="store_true", help="print the Orca commands and change nothing")
a = ap.parse_args()

ORCA = (os.environ.get("ORCA_CLI_COMMAND") or shutil.which("orca")
        or "/Applications/Orca.app/Contents/Resources/bin/orca")
HERE = os.path.dirname(os.path.abspath(__file__))
# every call is bounded: a git credential prompt or a stuck orca refuses instead of hanging the PM
TIMEOUT = int(os.environ.get("START_PM_TIMEOUT") or 600)
FENCED = "\nthis session is not bound to the run: `orca orchestration run-use --id <run>`, then retry"
wt = h = spec = sent = ""
CLAIM = "in-lane"
SCRATCH = "{{SCRATCH}}"
WATCH = " ".join(f'"{p}"' for p in (sys.executable, os.path.join(HERE, "watch.py"))).replace("\\", "/")
RULES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lane-rules.md")
claimed = False


def refuse(why, tail=""):
    global claimed
    sys.stderr.write(f"dispatch: refusing: {why}\n")
    if claimed:  # a failed start holds no lane: free the issue for the next dispatch
        claimed = False
        rc, out = run("gh", "issue", "edit", a.issue, "--remove-label", CLAIM, cwd=a.repo)
        if rc == 0 and os.path.exists(claim_file(a.repo, a.issue)):
            os.remove(claim_file(a.repo, a.issue))
        sys.stderr.write(f"issue #{a.issue}: `{CLAIM}` removed\n" if rc == 0 else
                         f"issue #{a.issue}: `{CLAIM}` NOT removed ({out[:200]}); remove it by hand\n")
    if tail:
        sys.stderr.write(f"terminal tail:\n{tail}\n")
    sys.stderr.write(f"the lane is left open at {wt} for the PM to read\n" if wt else
                     "no worktree was made: nothing to close; the spec file is kept\n")
    if wt and h:
        # no worker row exists for a failed start, so lane_close needs the agent terminal by its handle
        sys.stderr.write(f"agent terminal: {h}\nclose it: python3 {os.path.join(HERE, 'lane_close.py')} --run {a.run} "
                         f"--worktree {wt} --terminal {h}" + (f" --spec {spec}" if spec else "") + "\n")
    elif wt and not a.retry_of:  # no terminal and no worker row: lane_close has nothing to go by
        sys.stderr.write(f"no agent started. When `git -C {wt} status --short` prints nothing, remove it: "
                         f"orca worktree rm --worktree path:{wt} --force --environment local\n")
    sys.exit(1)


def run(*cmd, cwd=None):
    if a.dry_run:
        print("DRY", " ".join(cmd))
        return 0, ""
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=TIMEOUT, cwd=cwd,
                           env=dict(os.environ, GIT_TERMINAL_PROMPT="0"), **TXT)
    except subprocess.TimeoutExpired:
        refuse(f"`{' '.join(cmd[:4])}` did not finish in {TIMEOUT} s")
    return r.returncode, (r.stdout + r.stderr).strip()


def orca_json(*args):
    rc, out = run(ORCA, *args, "--json", *ENV)
    try:
        reply = json.loads(out)
        if rc == 0 and reply.get("ok") is True:
            return reply.get("result") or {}
    except (ValueError, AttributeError):
        pass
    refuse(f"`orca {' '.join(args)} --json` did not answer ok true: {out[:400]}")


def claim_file(repo, issue):
    slug = "".join(c if c.isalnum() else "-" for c in os.path.realpath(repo)).strip("-")
    return os.path.join(HOME, ".local", "state", "start-pm", "claims", f"{slug}-{issue}.json")


def holder(repo, issue):
    """Who holds the claim, as far as this machine knows: a sentence for the refusal."""
    try:
        with open(claim_file(repo, issue), encoding="utf-8") as f:
            rec = json.load(f)
    except (OSError, ValueError):
        return ("no claim record on this machine: another machine's PM, or a claim made by hand, holds it; "
                "ask the operator before removing the label")
    rc, out = run(ORCA, "orchestration", "worker-list", "--run", rec.get("run", ""), "--json", *ENV)
    try:
        rows = json.loads(out)["result"]["workers"] if rc == 0 else None
    except (ValueError, KeyError, TypeError):
        rows = None
    if rows is None:
        return f"lane {rec.get('name')} in run {rec.get('run')} (Orca did not answer: {out[:150]})"
    import verify
    mine = [w for w in rows if verify.lane_of(w) == rec.get("name", "?")]
    live = sorted((w for w in mine if w.get("outcome") == "in_progress" and w.get("liveness") != "exited"),
                  key=lambda w: w.get("liveness") != "live")
    if live and live[0].get("liveness") != "live":  # Orca cannot see its process, which is not proof it ended
        d = live[0].get("dispatchId")
        return (f"lane {rec.get('name')} in run {rec.get('run')} is still in progress (dispatch {d}, "
                f"{live[0].get('liveness')}): read it with `orca orchestration worker-read --dispatch {d}` before you free it")
    if live:
        return f"live lane {rec.get('name')} in run {rec.get('run')} (dispatch {live[0].get('dispatchId')}): leave it"
    import sweep_husks
    if mine:
        trees = []
    elif rec.get("worktree"):  # the lane's own path; its name could match another lane's tree
        trees = [rec["worktree"]] if os.path.isdir(rec["worktree"]) else []
    else:
        trees = sweep_husks.lane_trees(HOME, repo, [rec.get("name") or "?"])
    if trees:
        return (f"lane {rec.get('name')} in run {rec.get('run')}: Orca no longer lists it, but its worktree is still at "
                f"{trees[0]}. Read its PR, `git status` and unpushed commits before you free the claim")
    seen = ", ".join(f"{w.get('dispatchId')} {w.get('outcome')}" for w in mine) or "no worker row"
    return (f"STALE claim: lane {rec.get('name')} in run {rec.get('run')} is not live ({seen}). Free it with "
            f"`lane_close.py --run {rec.get('run')} --worktree <its worktree> --issue {issue}` (add --release-claim "
            "when that lane is KEPT and a new lane takes over), or when the "
            f"worktree is gone, `gh issue edit {issue} --remove-label {CLAIM}`; then dispatch again")


def brief_path():
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    return os.path.join(HOME, ".local", "state", "start-pm", "sessions", sid, "brief.md") if sid else ""


def origin(path):
    """`owner/repo` of a checkout's origin, or "" when git cannot say."""
    rc, out = run("git", "-C", path, "remote", "get-url", "origin")
    return "" if rc else "/".join(re.split(r"[/:\\]", re.sub(r"\.git/?$", "", out.strip()))[-2:]).lower()


def overlap():
    """Refuse a lane whose SCOPE meets a live lane's in this run, unless --allow-overlap names why.
    shortcut: compares SCOPE path lines only; a lane that writes outside its SCOPE shows up later as
    verify.py's OUTSCOPE, not here."""
    if a.job != "build":
        return
    sys.path.insert(0, HERE)
    import verify
    with open(spec, encoding="utf-8", errors="replace") as f:
        mine = verify.scope_paths(f.read())
    if not mine:
        return
    rc, out = run(ORCA, "orchestration", "worker-list", "--run", a.run, "--json", *ENV)
    try:
        rows = json.loads(out)["result"]["workers"] if rc == 0 else None
    except (ValueError, KeyError, TypeError):
        rows = None
    if rows is None and not a.dry_run:
        print(f"WARN overlap not checked: Orca did not list the run's lanes ({out[:150]}); compare SCOPE yourself")
    hits, here = [], origin(a.repo)
    for w in rows or []:
        d = w.get("dispatchId")
        if w.get("outcome") != "in_progress" or not d:
            continue
        theirs = origin(str(w.get("workspace", "")).split("::", 1)[-1])
        if theirs and here and theirs != here:
            continue  # the same folder names in another repo do not meet
        rc, body = run(ORCA, "orchestration", "brief", "--dispatch", d, *ENV)
        if rc or "=== TASK ===" not in body:
            print(f"WARN overlap not checked against {verify.lane_of(w)} ({d}): Orca gave no spec for it")
            continue
        task = body.split("=== TASK ===", 1)[1]
        if re.search(r"(?m)^GOAL: review .*Edit nothing on the branch", task):  # references/review.md, § The spec
            continue
        theirs = verify.scope_paths(task)
        both = [p for p in mine if verify.in_scope(p, theirs)] + [p for p in theirs if verify.in_scope(p, mine)]
        if both:
            lane = verify.lane_of(w)
            hits.append(f"{lane} ({d}): {' '.join(dict.fromkeys(both))}")
    if not hits:
        return
    if not a.allow_overlap:
        refuse("SCOPE meets live lanes: " + "; ".join(hits) + ". Wait for them, narrow this SCOPE, or "
               "rerun with --allow-overlap \"<reason>\" (the reason goes to the brief)")
    to_brief("".join(f"note: overlap {a.name} meets {h} - {a.allow_overlap}\n" for h in hits))


def to_brief(line):
    b = brief_path()
    if b and os.path.exists(b) and not a.dry_run:
        with open(b, "a", encoding="utf-8") as f:
            f.write(line)
    print(line.rstrip() + ("" if b and os.path.exists(b) else "\n(no session brief: write these lines to it)"))


def route_note():
    """Warn when the brief names no route: a skipped map is a choice, so it shows."""
    b = brief_path()
    if not b or not os.path.exists(b) or a.job != "build":
        return
    with open(b, encoding="utf-8", errors="replace") as f:
        if not re.search(r"(?m)^note: route\b", f.read()):
            print("WARN the brief has no `note: route` line: open the map (references/companions.md), then write "
                  "`note: route <map or skill read>: <steps taken; steps skipped> - <why>`")


def steps_note(text):
    """Warn when a spec names no skill and gives no reason: a skipped method is a choice, so it shows."""
    if not re.search(r"(?m)^STEPS:.*(?:\bSkill tool\b|\bnone - \S)", text):
        print("WARN the spec names no skill: write `STEPS: Call the Skill tool: <skill>` (references/companions.md) "
              "or `STEPS: none - <why>`")


def ticket_note(text):
    """Warn when --issue names an issue the spec does not. Whether work has one at all is references/tracker.md's."""
    m = re.search(r"(?m)^TICKET:[ \t]*(.*)$", text)
    t = m.group(1).strip() if m else ""
    if a.issue and a.issue not in t:
        print(f"WARN TICKET does not name issue #{a.issue}: write it as #{a.issue} in the spec")


def claim():
    """Label the issue `in-lane`, or refuse when a lane already holds it.
    shortcut: view-then-add is not atomic, so two PMs in the same second can both claim; GitHub has no
    compare-and-set on labels. Upgrade to a claim comment read back by creation time if that is seen."""
    global claimed
    if not a.dry_run and not shutil.which("gh"):
        refuse("--issue needs `gh` on PATH; without it, dispatch without --issue")
    rc, out = run("gh", "issue", "view", a.issue, "--json", "labels", "--jq", ".labels[].name", cwd=a.repo)
    if rc:
        refuse(f"`gh issue view {a.issue}` exited {rc}: {out[:300]}; a repo without GitHub issues "
               "dispatches without --issue")
    if CLAIM in out.split():
        refuse(f"issue #{a.issue} carries `{CLAIM}`: a lane already holds it. Holder: {holder(a.repo, a.issue)}")
    add = ("gh", "issue", "edit", a.issue, "--add-label", CLAIM)
    rc, out = run(*add, cwd=a.repo)
    if rc and "not found" in out.lower():  # first claim in this repo: the label does not exist yet
        run("gh", "label", "create", CLAIM, "--color", "FBCA04",
            "--description", "start-pm: a lane holds this issue", cwd=a.repo)
        rc, out = run(*add, cwd=a.repo)
    if rc:
        refuse(f"`gh issue edit {a.issue} --add-label {CLAIM}` exited {rc}: {out[:300]}")
    claimed = not a.dry_run
    if claimed:
        rec = claim_file(a.repo, a.issue)
        os.makedirs(os.path.dirname(rec), exist_ok=True)
        with open(rec, "w", encoding="utf-8") as f:
            json.dump({"issue": a.issue, "repo": a.repo, "run": a.run, "name": a.name}, f)
    print(f"claimed issue #{a.issue} ({CLAIM}); lane_close.py removes it with the lane")


def key(path):
    return os.path.normcase(os.path.normpath(path.replace("\\", os.sep)))


def terminal_handle(res):
    t = res.get("terminal") if isinstance(res.get("terminal"), dict) else {}
    w = res.get("worktree") if isinstance(res.get("worktree"), dict) else {}
    return t.get("handle") or w.get("terminalHandle") or res.get("terminalHandle") or res.get("handle") or ""


def worktree_path(res):
    w = res.get("worktree") if isinstance(res.get("worktree"), dict) else {}
    p = w.get("path") or res.get("worktreePath") or res.get("path")
    if not p and isinstance(w.get("id"), str) and "::" in w["id"]:
        p = w["id"].split("::", 1)[1]
    return (p or "").rstrip("/\\")


def launch_line(job):
    if job not in JOBS:
        sys.exit(f"dispatch: unknown job {job!r}; jobs are {', '.join(JOBS)}; "
                 f"first-use setup: {GUIDE}")
    # the operator picks the models per session, so a session never falls back to the machine file in silence
    src = brief_path() or os.path.join(HOME, ".claude", "start-pm.md")
    try:
        with open(src, encoding="utf-8", errors="replace") as f:
            for line in f:
                k, sep, v = line.partition(":")
                if sep and k.strip() == "launch." + job and v.strip():
                    return v.strip()
    except OSError:
        pass
    sys.exit(f"dispatch: no `launch.{job}:` line in {src}. Ask the operator for this session's three lane "
             f"models and write them there; away, write the machine file's: {GUIDE} (Per session)")


CLAUDE_MODEL = re.compile(r"claude|opus|sonnet|haiku|fable", re.I)
WINDOW = "CLAUDE_CODE_AUTO_COMPACT_WINDOW"
AUTO = 400_000  # what Claude Code's `auto` means on a 1M Claude model, its docs 2026-12; no file states it


def operator_window():
    """The auto-compact window the operator chose for the model this session runs on."""
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(HOME, ".claude")
    try:
        with open(os.path.join(base, "settings.json"), encoding="utf-8") as f:
            data = json.load(f)
        size = data.get("autoCompactWindow")
        sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
        for path in glob.glob(os.path.join(base, "projects", "*", sid + ".jsonl")) if sid else ():
            with open(path, encoding="utf-8", errors="replace") as f:
                models = re.findall(r'"model":"([^"<]+)"', f.read())
            entry = (data.get("modelSettings") or {}).get(models[-1] if models else "") or {}
            size = entry.get("autoCompactWindow", size)
        return int(size)
    except (OSError, ValueError, TypeError, AttributeError):
        return AUTO


def with_window(line):
    """A lane on another provider's model compacts where the operator's own sessions do. `ollama launch`
    gives such a model 1M unless the variable is already set, and every call rereads the whole context."""
    model = re.search(r"--model[= ]+['\"]?([^\s'\"]+)", line)
    if WINDOW in line or not model or CLAUDE_MODEL.search(model.group(1)):
        return line
    if sys.platform == "win32":  # the terminal may be PowerShell, cmd or bash: no one prefix fits
        sys.stderr.write(f"dispatch: note: set {WINDOW}={operator_window()} in the shortcut; "
                         "see references/windows.md\n")
        return line
    return f"export {WINDOW}={operator_window()}; {line}"


def warn_settings(line):
    if "--settings" not in line or "lane-settings.json" not in line:
        sys.stderr.write("dispatch: warning: the launch line has no `--settings <skill>/lane-settings.json`; "
                         f"the lane can wait at a permission prompt for minutes ({GUIDE})\n")


def with_rules(text, rules):
    """The spec plus each rule of lane-rules.md it does not write itself. STOPS always goes along: a spec that
    sets its own bar or report must not lose the lines that hold a lane back from production, money or access."""
    parts = re.split(r"(?m)^(?=(?:BAR|TALK|WAITING|STOPS|FILES|SHELL|REPORT):)", rules)
    own = lambda part: re.search(rf"(?m)^{part.split(':', 1)[0]}:", text)  # noqa: E731
    return text.rstrip("\n") + "\n\n" + "".join(p for p in parts if p.startswith("STOPS:") or not own(p))


def gate_rule():
    """The `GATE:` rule: the machine file's own queue command when it is installed, else gate.py; nothing when it says off."""
    try:
        with open(os.path.join(HOME, ".claude", "start-pm.md"), encoding="utf-8", errors="replace") as f:
            gate = next((v.strip() for k, sep, v in (line.partition(":") for line in f)
                         if k.strip() == "load.gate" and v.strip()), "")
    except OSError:
        gate = ""
    if gate == "off":
        return ""
    # the program: past any NAME=value in front of it, quoted when its path has a space
    program = re.match(r"""(?:\w+=\S*\s+)*(["']?)(.+?)\1(?:\s|$)""", gate)
    if program and not shutil.which(os.path.expanduser(os.path.expandvars(program[2]))):
        sys.stderr.write(f"dispatch: warning: `{program[2]}`, the program of `load.gate:` in ~/.claude/start-pm.md, is not "
                         f"installed here; the lane queues through gate.py ({GUIDE})\n")
        gate = ""
    if not gate:
        here = os.path.dirname(os.path.abspath(__file__))
        gate = " ".join(f'"{p}"' for p in (sys.executable, os.path.join(here, "gate.py"))).replace("\\", "/") + " --"
    return (f"\nGATE: Start each heavy command (a whole test suite, e2e, a typecheck, a build) with\n"
            f"`{gate.replace('{lane}', os.path.basename(wt))}`\n"
            "and run it as WAITING says: it waits for a free slot on this machine, however long that takes, so set\n"
            "no short timeout. It takes one command: put a line with `&&` or a pipe in a script file. A quick check\n"
            "of one file runs without it. Have one waiting or running at a time: every lane shares these slots, so join\n"
            "checks that belong together in one script, or start the next when the first ends.\n")


def fill_scratch():
    """Write the spec, with the rules of lane-rules.md it does not write itself, to a copy whose
    `{{SCRATCH}}` is the lane's scratch folder as an absolute path, and make the folder.
    The PM's file stays as written, so a refused start redispatches with a placeholder, not a dead path."""
    global sent
    with open(spec, encoding="utf-8") as f:
        text = f.read()
    try:
        with open(RULES, encoding="utf-8") as f:
            text = with_rules(text, f.read()) + gate_rule()
    except OSError as e:
        refuse(f"cannot read {RULES}: {e.strerror}")
    rc, out = run("git", "-C", wt, "rev-parse", "--path-format=absolute", "--git-path", "start-pm")
    if rc or not out:
        refuse(f"the lane's scratch folder does not resolve: {out[:300]}")
    os.makedirs(out, exist_ok=True)
    sent = os.path.join(out, "spec.md")
    with open(sent, "w", encoding="utf-8") as f:
        f.write(text.replace(SCRATCH, out).replace("{{WATCH}}", WATCH))
    print(f"scratch {out}")


def config_path():
    d = os.environ.get("CLAUDE_CONFIG_DIR")
    return os.path.join(d, ".claude.json") if d else os.path.join(HOME, ".claude.json")


def seed_trust(path):
    """The dialog is a trust question about the worktree; the keys ride along from the main checkout.
    Dispatches started together share this file: an exclusive lock stops one write from dropping another."""
    sys.path.insert(0, HERE)
    import sweep_husks  # its config_lock is the one lock both writers share, stale-lock breaking included
    lock_fd, lock = sweep_husks.config_lock(path)
    if lock_fd is None:
        refuse(f"{lock} stayed held for 10s by a live holder; another dispatch may be stuck on it")
    try:
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            data = {}
        except ValueError:
            refuse(f"{path} is not JSON; fix it before launching")
        projects = data.setdefault("projects", {})
        main = projects.get(a.repo) if isinstance(projects.get(a.repo), dict) else {}
        entry = projects.get(wt) if isinstance(projects.get(wt), dict) else {}
        entry["hasTrustDialogAccepted"] = True
        for k, v in main.items():
            if k.startswith("hasClaudeMdExternalIncludes"):
                entry[k] = v
        projects[wt] = entry
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".claude.json.")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp, path)
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
    finally:
        os.close(lock_fd)
        os.remove(lock)


def screen_of(handle):
    term = orca_json("terminal", "read", "--terminal", handle, "--screen").get("terminal") or {}
    return "\n".join(term.get("tail") or [])


def require_agent(screen):
    low = screen.lower()
    hit = next((w for w in DIALOG if w.lower() in low), None)
    if hit:
        refuse(f"the terminal shows a dialog ({hit!r}); read it, never answer by key", screen)
    last = next((l for l in reversed(screen.splitlines()) if l.strip()), "")
    if last.endswith(("% ", "$ ")) or re.match(r"(PS )?[A-Za-z]:\\[^>]*>\s*$", last):  # zsh, bash, cmd, PowerShell
        refuse("the terminal shows a shell prompt, not the agent", screen)
    # a Windows console without Unicode may draw the agent prompt as a leading `>` (not seen on a real one yet)
    if re.search(r"(?m)^[\s│|]*❯\s*\d+\.", screen):
        refuse("the terminal shows a menu (`❯ 1.`), not the agent's input box; read it, never answer by key", screen)
    plain = sys.platform == "win32" and re.search(r"(?m)^[\s│|]*>(\s|$)", screen)
    # a shell theme (starship, pure) also draws `❯`: the agent's input box has a border line under it
    box = re.search(r"(?m)^[\s│|]*❯[^\n]*\n[\s│|]*[─━]{20,}", screen)
    if not box and not plain:
        refuse("the terminal shows no agent input box (a `❯` line with a border under it)", screen)


def agent_ready():
    """Wait for the agent's input box, or refuse. A repo with permission settings of its own asks at each start
    (Claude Code 2.1.358): Enter goes out only while the cursor stands on No, so the key can grant nothing."""
    for first in (True, False):
        rc, out = run(ORCA, "terminal", "wait", "--terminal", h, "--for", "tui-idle",
                      "--timeout-ms", "180000", "--json", *ENV)
        screen = screen_of(h)
        if not (first and "Trust this repository?" in screen
                and re.search(r"(?m)^\s*❯ No, continue without its permissions\s*$", screen)):
            break
        rc, out = run(ORCA, "terminal", "send", "--terminal", h, "--enter", "--json", *ENV)
        if rc:
            refuse(f"the repo asks for permissions of its own, and the answer No was not sent: {out[:300]}", screen)
        print("the repo asks for permissions of its own: answered No, the lane runs without them")
    if rc:
        refuse(f"tui-idle wait exited {rc}; the lane is not idle: {out[:300]}", screen)
    require_agent(screen)


if a.retry_of:
    missing = [f for f, v in (("--task", a.task), ("--worktree", a.worktree)) if not v]
    if missing:
        sys.exit(f"dispatch: --retry-of needs {' and '.join(missing)}; a retry starts the same Task in "
                 "its existing worktree")
    wt = os.path.abspath(a.worktree)
    if not os.path.isdir(wt):
        sys.exit(f"dispatch: --retry-of worktree {wt} is not a directory; a retry opens a terminal there")
    launch = with_window(launch_line(a.job))
    warn_settings(launch)
    keep = ["--keep-open"] if a.keep_open else []
    if a.dry_run:
        run(ORCA, "terminal", "create", "--worktree", f"path:{wt}", "--command", launch, "--json", *ENV)
        run(ORCA, "terminal", "wait", "--terminal", "<new terminal>", "--for", "tui-idle",
            "--timeout-ms", "180000", "--json", *ENV)
        run(ORCA, "terminal", "read", "--terminal", "<new terminal>", "--screen", "--json", *ENV)
        run(ORCA, "orchestration", "worker-start", "--task", a.task, "--retry-of", a.retry_of,
            "--terminal", "<new terminal>", "--run", a.run, *keep, "--json", *ENV)
        sys.exit(0)
    h = terminal_handle(orca_json("terminal", "create", "--worktree", f"path:{wt}", "--command", launch))
    if not h:
        refuse(f"`orca terminal create --worktree path:{wt} --command <launch>` answered no terminal handle")
    agent_ready()
    rc, out = run(ORCA, "orchestration", "worker-start", "--task", a.task, "--retry-of", a.retry_of,
                  "--terminal", h, "--run", a.run, *keep, "--json", *ENV)
    if rc:
        refuse(f"worker-start exited {rc}: {out[:400]}" + FENCED * ("consumer_fenced" in out), screen_of(h))
    print(f"retried {wt} on {h} for task {a.task}")
    sys.exit(0)

missing = [f for f in ("--name", "--repo", "--base", "--title", "--spec-file")
           if not getattr(a, f[2:].replace("-", "_"))]
if missing:
    sys.exit(f"dispatch: {', '.join(missing)} is required to start a lane; a retry uses --retry-of")
launch = with_window(launch_line(a.job))
warn_settings(launch)
keep = ["--keep-open"] if a.keep_open else []
base = a.base.removeprefix("origin/")
remote_base = f"origin/{base}"
spec = os.path.abspath(a.spec_file)
try:
    with open(spec, encoding="utf-8", errors="replace") as f:
        empty = not f.read().strip()
except OSError as e:
    sys.exit(f"dispatch: cannot read the spec file {spec}: {e.strerror}")
if empty:
    sys.exit(f"dispatch: the spec file {spec} is empty; write the spec into it first")
overlap()
with open(spec, encoding="utf-8", errors="replace") as f:
    text = f.read()
ticket_note(text)
steps_note(text)
route_note()
if a.issue:
    claim()

if a.dry_run:
    wt, h = "<worktree>", "<agent terminal>"
    run("git", "-C", a.repo, "fetch", "origin", f"+refs/heads/{base}:refs/remotes/{remote_base}")
    run(ORCA, "worktree", "create", "--name", a.name, "--repo", f"path:{a.repo}",
        "--base-branch", remote_base, "--no-parent", "--json", *ENV)
    run(ORCA, "terminal", "close", "--terminal", "<worktree's spare shell>", "--json", *ENV)
    print(f"DRY seed trust: {config_path()} <- projects[{wt}]")
    run(ORCA, "terminal", "create", "--worktree", f"path:{wt}", "--command", launch, "--json", *ENV)
    run(ORCA, "terminal", "wait", "--terminal", h, "--for", "tui-idle",
        "--timeout-ms", "180000", "--json", *ENV)
    run(ORCA, "terminal", "read", "--terminal", h, "--screen", "--json", *ENV)
    run(ORCA, "orchestration", "worker-start", "--run", a.run, "--terminal", h,
        "--worktree", f"path:{wt}", "--task-title", a.title, "--spec-file", spec, *keep, "--json", *ENV)
    sys.exit(0)

# a local base branch can sit far behind origin; the lane must start from the fetched tip
for last in (False, True):
    rc, out = run("git", "-C", a.repo, "fetch", "origin", f"+refs/heads/{base}:refs/remotes/{remote_base}")
    if last or not rc or "cannot lock ref" not in out:
        break
    time.sleep(2)  # another dispatch on this repo moved the same ref at that moment
if rc:
    refuse(f"`git fetch origin {base}` exited {rc}; no lane starts from a stale base: {out[:300]}")
rc, sha = run("git", "-C", a.repo, "rev-parse", "--verify", f"{remote_base}^{{commit}}")
if rc:
    refuse(f"{remote_base} does not resolve after the fetch: {sha[:300]}")
print(f"base {remote_base} at {sha}")
created = orca_json("worktree", "create", "--name", a.name, "--repo", f"path:{a.repo}",
                    "--base-branch", remote_base, "--no-parent")
wt = worktree_path(created)
if not wt:
    refuse("`orca worktree create` answered no worktree path")
if claimed:  # lane_close matches the claim by this path; a name alone also matched Orca's `<name>-2` sibling
    with open(claim_file(a.repo, a.issue), "w", encoding="utf-8") as f:
        json.dump({"issue": a.issue, "repo": a.repo, "run": a.run, "name": a.name, "worktree": wt}, f)
# worktree create opens a spare shell in the worktree; close exactly that handle, never a broad close
# (measured 2026-12-07: the create receipt names no terminal, so the fresh worktree's own shells are listed)
spares = [terminal_handle(created)] if terminal_handle(created) else [
    t.get("handle") for t in (orca_json("terminal", "list").get("terminals") or [])
    if key(t.get("worktreePath") or "") == key(wt) and t.get("handle")]
for spare in spares:
    rc, out = run(ORCA, "terminal", "close", "--terminal", spare, "--json", *ENV)
    if rc:
        sys.stderr.write(f"dispatch: the spare shell {spare} did not close: {out[:200]}\n")
run("git", "-C", wt, "branch", "--unset-upstream")  # built from origin/<base>: a bare push must not land on <base>
seed_trust(config_path())
fill_scratch()

h = terminal_handle(orca_json("terminal", "create", "--worktree", f"path:{wt}", "--command", launch))
if not h:
    refuse(f"`orca terminal create --worktree path:{wt} --command <launch>` answered no terminal handle")
agent_ready()

rc, out = run(ORCA, "orchestration", "worker-start", "--run", a.run, "--terminal", h,
              "--worktree", f"path:{wt}", "--task-title", a.title,
              "--spec-file", sent or spec, *keep, "--json", *ENV)
if rc:
    if claimed:  # a Task may exist now: --retry-of reuses it, so the issue stays claimed for that retry
        claimed = False
        sys.stderr.write(f"issue #{a.issue}: `{CLAIM}` kept for a --retry-of; lane_close.py frees it\n")
    refuse(f"worker-start exited {rc}: {out[:400]}" + FENCED * ("consumer_fenced" in out), screen_of(h))
if sent:
    os.remove(sent)  # the filled copy; Orca's Task holds it: `orca orchestration brief --dispatch <id>`
print(f"dispatched {wt} on {h}; your spec file stays, for the review")
print(out)
