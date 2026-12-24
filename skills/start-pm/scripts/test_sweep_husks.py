#!/usr/bin/env python3
"""Self-check for sweep_husks.py's session and delete paths: python3 test_sweep_husks.py"""
import json, os, pathlib, subprocess, sys, tempfile, time

if sys.platform == "win32":
    print("skip this fixture is POSIX-only (a /bin/sh fake orca, symlinks); the scripts it checks run on Windows")
    sys.exit(0)

for _k in ("XDG_CONFIG_HOME", "APPDATA"):  # app_support() reads them before the fixture's home
    os.environ.pop(_k, None)
HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import sweep_husks  # noqa: E402
fails = 0
CURRENT = "cur00000-0000-0000-0000-000000000000"


def list_sessions(home):
    """The session listing the CLI no longer has, in the same line format."""
    rows = sweep_husks.sessions(home, CURRENT)
    return 0, "\n".join(f"{r['kind']:5}  {r['id']}  {r['slug']}  -- {r['why']}" for r in rows)


def list_side_stores(home, temp):
    """The side-store listing the CLI no longer has, in the same line format."""
    found = list(sweep_husks.side_leftovers(home, (), temp))
    return 0, "\n".join(f"LEFTOVER {p}" for p in found) + f"\nleftovers={len(found)}\n"


def check(label, ok, got=""):
    global fails
    fails += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f": {got}"))


def run(home, temp, *args, env_extra=None):
    env = dict(os.environ, ORCA_CLI_COMMAND="/usr/bin/false", CLAUDE_CODE_SESSION_ID="cur00000-0000-0000-0000-000000000000")
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, str(HERE / "sweep_husks.py"), "--home", home, "--temp-store", temp, *args],
                       capture_output=True, text=True, env=env)
    return r.returncode, r.stdout + r.stderr


def session(proj, slug, sid, cwd, first, entry="cli", old=True):
    d = os.path.join(proj, slug)
    os.makedirs(os.path.join(d, sid), exist_ok=True)
    p = os.path.join(d, sid + ".jsonl")
    with open(p, "w") as f:
        f.write(json.dumps({"type": "user", "cwd": cwd, "entrypoint": entry, "message": {"content": first}}) + "\n")
    if old:
        t = time.time() - 7200
        os.utime(p, (t, t))
    return p


with tempfile.TemporaryDirectory() as h:
    home, temp = os.path.join(h, "home"), os.path.join(h, "tmp")
    proj = os.path.join(home, ".claude/projects")
    main = os.path.join(home, "repo")
    os.makedirs(main)
    slug = main.replace("/", "-").replace(".", "-")
    owner = session(proj, slug, "own00000-0000-0000-0000-000000000000", main, "/start-pm plan the wave")
    lane = session(proj, slug, "lan00000-0000-0000-0000-000000000000", main, "Please do this.\nYour task ID is: task_abc123\n")
    other = session(proj, slug, "oth00000-0000-0000-0000-000000000000", main, "Your task ID is: task_zzz999\n")
    evalr = session(proj, slug, "evl00000-0000-0000-0000-000000000000", main, "Dry run: read SKILL.md", entry="sdk-cli")
    husk = session(proj, slug, "hsk00000-0000-0000-0000-000000000000", os.path.join(home, ".claude", "skill-dev", "it", "gone-lane"), "fix it")
    live = session(proj, slug, "liv00000-0000-0000-0000-000000000000", main, "still typing", old=False)
    cur = session(proj, slug, "cur00000-0000-0000-0000-000000000000", main, "this session")
    os.makedirs(os.path.join(temp, slug, "lan00000-0000-0000-0000-000000000000"))

    rc, out = list_sessions(home)
    kinds = {l.split()[1][:3]: l.split()[0] for l in out.splitlines() if l and not l.startswith(("orphan", "note"))}
    check("kinds: owner/lane/eval/husk/live/current",
          kinds == {"own": "owner", "lan": "lane", "oth": "lane", "evl": "eval", "hsk": "husk", "liv": "live", "cur": "live"}, kinds)

    rc, out = run(home, temp, "--delete-sessions", "--ids",
                  ",".join(os.path.basename(p)[:-6] for p in (owner, lane, other, evalr, husk, live, cur)),
                  "--tasks", "task_abc123")
    check("owner session refused and kept", "REFUSED own" in out and os.path.exists(owner), out)
    check("live and current sessions refused and kept", os.path.exists(live) and os.path.exists(cur), out)
    check("lane whose task is not in --tasks refused and kept", "REFUSED oth" in out and os.path.exists(other), out)
    check("named lane, eval and husk moved out", not any(os.path.exists(p) for p in (lane, evalr, husk)), out)
    check("lane's folder and temp moved too",
          not os.path.exists(lane[:-6]) and not os.path.exists(os.path.join(temp, slug, "lan00000-0000-0000-0000-000000000000")), out)
    check("exit code flags the refusals", rc == 1, rc)
    check("a hard delete: no trash folder, no restore line",
          not os.path.exists(os.path.join(home, ".local/state/start-pm/trash")) and "--restore" not in out, out)
    # the fixtures come back for the checks below
    lane = session(proj, slug, "lan00000-0000-0000-0000-000000000000", main, "Please do this.\nYour task ID is: task_abc123\n")

    rc, out = run(home, temp, "--delete-sessions", "--ids", "lan00000-0000-0000-0000-000000000000",
                  "--tasks", "task_other")
    check("a lane whose task --tasks does not name is refused", rc == 1 and os.path.exists(lane), out)

    rc, out = run(home, temp, "--delete-sessions", "--ids", "own00000-0000-0000-0000-000000000000")
    check("owner session refused even when it is the only id", rc == 1 and os.path.exists(owner), out)

    # side stores: per-session leftovers whose transcript is gone
    dead, own = "ded00000-0000-0000-0000-000000000000", "own00000-0000-0000-0000-000000000000"
    cl = os.path.join(home, ".claude")
    prof = os.path.join(sweep_husks.app_support(home), "orca/claude-profiles/p1/home")
    os.makedirs(prof)
    def side(p, young=False):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        os.makedirs(p) if not p.endswith((".mode", ".json")) else open(p, "w").write("x")
        if not young:
            t = time.time() - 7200; os.utime(p, (t, t))
        return p
    fh_dead = side(os.path.join(cl, "file-history", dead))
    fh_own = side(os.path.join(cl, "file-history", own))
    env_young = side(os.path.join(cl, "session-env", "yng00000-0000-0000-0000-000000000000"), young=True)
    resumed = "aaa00000-0000-0000-0000-00000000abcd"
    os.makedirs(os.path.join(temp, "-some-live-cwd", resumed))
    env_resumed = side(os.path.join(cl, "session-env", resumed))
    cav_dead = side(os.path.join(cl, ".caveman-sessions", dead + ".mode"))
    prof_cav = side(os.path.join(prof, ".caveman-sessions", dead + ".mode"))
    record_dead = side(os.path.join(cl, "claude-usage-ledger", dead + ".json"))
    os.symlink(os.path.join(cl, "file-history"), os.path.join(prof, "file-history"))
    rc, out = list_side_stores(home, temp)
    check("side stores: 3 dead leftovers reported once each, symlinked profile store not doubled",
          out.count(dead) == 3 and own not in out and "yng00000" not in out and "usage-ledger" not in out, out)
    rc, out = run(home, temp, "--delete-side-stores")
    check("side stores: dead ones moved; live id, young id and usage record kept",
          not any(os.path.lexists(p) for p in (fh_dead, cav_dead, prof_cav))
          and all(os.path.exists(p) for p in (fh_own, env_young, record_dead)), out)
    check("side stores: the delete is counted", "deleted=3" in out, out)
    check("side stores: an id with a temp folder (a resumed live session) is kept", os.path.exists(env_resumed), out)

    # a renamed project: its folder is gone, but nothing says it was a lane
    ren = "-renamed-project"
    ren_tr = session(proj, ren, "ren00000-0000-0000-0000-000000000000", os.path.join(home, "Projects", "renamed-away"), "hello")
    os.makedirs(os.path.join(proj, ren, "memory"), exist_ok=True)
    ren2 = "-renamed-no-memory"
    ren2_tr = session(proj, ren2, "rn200000-0000-0000-0000-000000000000", os.path.join(home, "Projects", "other-gone"), "hello")
    rc, out = list_sessions(home)
    line = next((l for l in out.splitlines() if "ren00000" in l), "")
    check("renamed project: owner, not husk", line.startswith("owner"), line)
    rc, out = run(home, temp, "--delete", "--match", "renamed")
    check("renamed project: the slug sweep refuses it", os.path.exists(ren2_tr) and "REFUSED" in out, out)
    check("a slug holding memory/ is never swept, even with transcripts", os.path.exists(ren_tr), out)
    gone_lane = os.path.join(home, "orca", "workspaces", "repo", "gone-lane2")
    gl = session(proj, "-gone-lane2", "gl200000-0000-0000-0000-000000000000", gone_lane, "hello")
    rc, out = list_sessions(home)
    line = next((l for l in out.splitlines() if "gl200000" in l), "")
    check("a gone PM worktree with no task line stays the owner's", line.startswith("owner"), line)

    # a transcript in UTF-8 reads the same under any locale
    probe = subprocess.run([sys.executable, "-c",
        "import sys; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import sweep_husks as s; print(s.read_session(sys.argv[2])[0])",
        str(HERE), ren_tr], capture_output=True, text=True, env=dict(os.environ, PYTHONUTF8="0", LC_ALL="C", PYTHONCOERCECLOCALE="0"))
    check("read_session names its encoding", "encoding=\"utf-8\"" in open(HERE / "sweep_husks.py", encoding="utf-8").read() and probe.returncode == 0, probe.stderr)

    rc, out = run(home, temp, "--verify-ids", dead)
    check("verify-ids: removed id has no trace left (usage store excluded)", rc == 0, out)
    rc, out = run(home, temp, "--verify-ids", own)
    check("verify-ids: an id still on disk is named and fails", rc == 1 and "file-history" in out, out)

    # a lane closed minutes ago: young transcript, its worktree gone, task named by Orca's worker-list
    gone = os.path.join(home, "closed-lane")
    yl = session(proj, slug, "ynl00000-0000-0000-0000-000000000000", gone, "Your task ID is: task_abc123\n", old=False)
    yo = session(proj, slug, "ynk00000-0000-0000-0000-000000000000", main, "Your task ID is: task_abc123\n", old=False)
    rc, out = run(home, temp, "--delete-sessions", "--ids",
                  "ynl00000-0000-0000-0000-000000000000,ynk00000-0000-0000-0000-000000000000",
                  "--tasks", "task_abc123")
    check("young lane whose cwd is gone is moved", not os.path.exists(yl), out)
    check("young lane whose cwd still exists stays live", os.path.exists(yo) and "REFUSED ynk" in out, out)

with tempfile.TemporaryDirectory() as h:
    # the Orca profile home holds its own .claude.json; clean that one, not just $HOME's
    home, temp = os.path.join(h, "home"), os.path.join(h, "tmp")
    prof = os.path.join(h, "profile")
    os.makedirs(prof)
    ws = os.path.join(home, "orca", "workspaces")
    gone = os.path.join(ws, "repo", "gone-lane")
    live = os.path.join(ws, "repo", "live-lane")
    os.makedirs(live)
    pcfg = os.path.join(prof, ".claude.json")
    json.dump({"projects": {gone: {"hasTrustDialogAccepted": True},
                            live: {"hasTrustDialogAccepted": True}}}, open(pcfg, "w"))
    homecfg = os.path.join(home, ".claude.json")
    json.dump({"projects": {gone: {"hasTrustDialogAccepted": True}}}, open(homecfg, "w"))
    rc, out = run(home, temp, "--delete-claude-json", env_extra={"CLAUDE_CONFIG_DIR": prof})
    d = json.load(open(pcfg))
    check("--delete-claude-json cleans CLAUDE_CONFIG_DIR's .claude.json",
          rc == 0 and gone not in d["projects"] and live in d["projects"], (rc, out))
    check("HOME's .claude.json is cleaned too: every Claude config is swept",
          gone not in json.load(open(homecfg))["projects"], out)
    check("the config lock is released", not os.path.exists(pcfg + ".lock"), out)

with tempfile.TemporaryDirectory() as h:
    home, temp = os.path.join(h, "home"), os.path.join(h, "tmp")
    proj = os.path.join(home, ".claude/projects")
    pad = os.path.join(h, "claude-501", "repo", "sess", "scratchpad", "evals", "it-1")
    elsewhere = os.path.join(home, "orca", "workspaces", "r", "gone")
    os.makedirs(home)
    pe = session(proj, "s", "pde00000-0000-0000-0000-000000000000", pad, "Dry run", entry="sdk-cli")
    po = session(proj, "s", "pdo00000-0000-0000-0000-000000000000", pad, "typed by hand")
    ge = session(proj, "s", "gne00000-0000-0000-0000-000000000000", elsewhere, "Dry run", entry="sdk-cli")
    rc, out = list_sessions(home)
    kinds = {l.split()[1][:3]: l.split()[0] for l in out.splitlines() if l and not l.startswith(("orphan", "note"))}
    check("headless run in a gone scratchpad is an eval", kinds.get("pde") == "eval", out)
    check("an interactive session in a gone scratchpad stays owner", kinds.get("pdo") == "owner", out)
    check("a headless run in a gone workspace stays owner", kinds.get("gne") == "owner", out)
    mk = os.path.join(os.path.realpath(tempfile.gettempdir()), "skill-eval-gone-xyz")  # mkdtemp's spot, never created
    te = session(proj, "s", "tme00000-0000-0000-0000-000000000000", mk, "Dry run", entry="sdk-cli")
    tm = session(proj, "s", "tmo00000-0000-0000-0000-000000000000", mk, "typed by hand")
    rc, out = list_sessions(home)
    kinds = {l.split()[1][:3]: l.split()[0] for l in out.splitlines() if l and not l.startswith(("orphan", "note"))}
    check("a headless run in a gone mkdtemp folder is an eval; an interactive one stays owner",
          kinds.get("tme") == "eval" and kinds.get("tmo") == "owner", out)
    rc, out = run(home, temp, "--delete-sessions", "--ids", "pde00000-0000-0000-0000-000000000000")
    check("the scratchpad eval moves by id", not os.path.exists(pe) and os.path.exists(po) and os.path.exists(ge), out)

with tempfile.TemporaryDirectory() as h:
    home, temp = os.path.join(h, "home"), os.path.join(h, "tmp")
    proj = os.path.join(home, ".claude/projects")
    main = os.path.join(home, "repo")
    os.makedirs(main)
    gone, kept = "gon00000-0000-0000-0000-000000000000", "kep00000-0000-0000-0000-000000000000"
    other = "oth00000-0000-0000-0000-000000000000"
    session(proj, "s", gone, main, "Dry run: summary me", entry="sdk-cli")
    session(proj, "s", kept, main, "Dry run", entry="sdk-cli")
    envs = {i: os.path.join(home, ".claude/session-env", i) for i in (gone, kept, other)}
    for p in envs.values():
        os.makedirs(p)
    rc, out = run(home, temp, "--delete-sessions", "--ids", gone)
    check("--delete-sessions takes the named session's side store", not os.path.exists(envs[gone]), out)
    check("--delete-sessions leaves another session's side store",
          os.path.exists(envs[kept]) and os.path.exists(envs[other]), out)
    rc, out = run(home, temp, "--verify-ids", gone)
    check("verify-ids is clean after one move", rc == 0 and "traces=0" in out, out)

with tempfile.TemporaryDirectory() as h:
    # a headless run under an hour old whose skill-dev folder is gone is finished, not live (3041dd1)
    home, temp = os.path.join(h, "home"), os.path.join(h, "tmp")
    proj = os.path.join(home, ".claude/projects")
    os.makedirs(os.path.join(home, ".claude", "skill-dev", "it"))
    gone_cwd = os.path.join(home, ".claude", "skill-dev", "it", "gone-eval")
    session(proj, "s", "yhl00000-0000-0000-0000-000000000000", gone_cwd, "Dry run", entry="sdk-cli", old=False)
    rc, out = list_sessions(home)
    kinds = {l.split()[1][:3]: l.split()[0] for l in out.splitlines() if l and not l.startswith(("orphan", "note"))}
    check("a young headless run whose skill-dev folder is gone is not live",
          kinds.get("yhl") in ("eval", "husk"), out)

FAKE_ORCA = """#!/bin/sh
case "$*" in
  *"worker-list"*"run_paged"*"--cursor"*) echo '{"ok":true,"result":{"workers":[{"state":"running"}]}}';;
  *"worker-list"*"run_paged"*) echo '{"ok":true,"result":{"workers":[{"state":"succeeded"}],"nextCursor":"2"}}';;
  *"worker-list"*"run_live"*) echo '{"ok":true,"result":{"workers":[{"state":"ready"}]}}';;
  *"worker-list"*) echo '{"ok":true,"result":{"workers":[{"state":"succeeded"}]}}';;
  *) echo '{"ok":true,"result":{}}';;
esac
"""

with tempfile.TemporaryDirectory() as h:
    # PM state: a settled, idle session dir goes; one whose Orca run still holds a working lane, or that
    # changed lately, stays. Orca's worker-list is the record.
    home, temp = os.path.join(h, "home"), os.path.join(h, "tmp")
    st = os.path.join(home, ".local/state")
    old = time.time() - 10 * 86400
    fake = os.path.join(h, "orca")
    open(fake, "w").write(FAKE_ORCA)
    os.chmod(fake, 0o755)

    def pmdir(rel, run="run_done", age=old):
        d = os.path.join(st, rel)
        os.makedirs(os.path.join(d, "artifacts/x"))
        files = {"brief.md": f"session: s\nrun: {run}\n", "artifacts/x/report.md": "PASS\n"}
        for n, body in files.items():
            p = os.path.join(d, n)
            open(p, "w").write(body)
            os.utime(p, (age, age))
        return d

    settled = pmdir("start-pm/sessions/set11111-0000-0000-0000-000000000000", "run_done")
    running = pmdir("start-pm/sessions/run11111-0000-0000-0000-000000000000", "run_live")
    young = pmdir("start-pm/sessions/new11111-0000-0000-0000-000000000000", "run_done", age=time.time())
    paged = pmdir("start-pm/sessions/pag11111-0000-0000-0000-000000000000", "run_paged")
    # 2026-12-24: the brief is the only record of a lane once Orca forgets its run
    named = pmdir("start-pm/sessions/nam11111-0000-0000-0000-000000000000", "run_done")
    b = os.path.join(named, "brief.md")
    open(b, "a").write(f"repo: {h}/shop\nticket: T1 show lane=old-1 state=merged\n")
    os.utime(b, (old, old))
    wt = os.path.join(home, "orca/workspaces/shop/old-1")
    os.makedirs(wt)
    open(os.path.join(wt, ".git"), "w").write(f"gitdir: {h}/shop/.git/worktrees/old-1\n")
    sweep_husks.ORCA = fake
    found = sweep_husks.pm_state(home, 7, quiet=True)
    dirs = [d for d, _, _ in found]
    check("pm_state lists a settled idle session dir only",
          dirs == [settled], dirs)
    out = ""
    rc, out = run(home, temp, "--delete-pm-state", env_extra={"ORCA_CLI_COMMAND": fake})
    check("--delete-pm-state deletes them and keeps the others",
          not os.path.exists(settled) and os.path.exists(running)
          and os.path.exists(young) and os.path.exists(paged) and os.path.exists(named) and "deleted=1" in out, out)

sys.exit(1 if fails else 0)
