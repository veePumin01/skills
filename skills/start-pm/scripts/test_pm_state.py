#!/usr/bin/env python3
"""Self-check: --delete-pm-state never takes a running PM's state: python3 test_pm_state.py

2026-11-19 15:34: a sweep with a short --days moved three live PM sessions' state files to the trash.
A session dir now stays while it changed within a day, or while its transcript changed within 24 hours.
"""
import contextlib, re, io, os, pathlib, subprocess, sys, tempfile, time

for _k in ("XDG_CONFIG_HOME", "APPDATA"):  # app_support() reads them before the fixture's home
    os.environ.pop(_k, None)
HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import sweep_husks  # noqa: E402
from fake_cli import fake_cli  # noqa: E402

fails = 0


def check(label, ok, got=""):
    global fails
    fails += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f": {got}"))


def session(home, sid, age_days, skill="start-pm"):
    d = os.path.join(home, ".local/state", skill, "sessions", sid)
    os.makedirs(d)
    f = os.path.join(d, "brief.md")
    open(f, "w").write("session: s\nrun: run_done\n")
    t = time.time() - age_days * 86400
    os.utime(f, (t, t))
    return os.path.normpath(d)


with tempfile.TemporaryDirectory() as home:
    fresh = session(home, "fresh", 0.1)        # written today, no transcript found
    talking = session(home, "talking", 3)      # state idle 3 days, transcript live in an Orca profile
    old = session(home, "old", 3)              # idle and no transcript
    prof =os.path.join(sweep_husks.app_support(home), "orca/claude-profiles/p1/home/projects/-repo")
    os.makedirs(prof)
    open(os.path.join(prof, "talking.jsonl"), "w").write("{}\n")
    # Orca's worker-list is the record: the fixture answers every run as settled
    fake = fake_cli(os.path.join(home, "orca"), '#!/bin/sh\necho \'{"ok":true,"result":{"workers":[{"state":"succeeded"}]}}\'\n')
    sweep_husks.ORCA = fake  # read at import: the variable would come too late

    found = [d for d, _, _ in sweep_husks.pm_state(home, days=0)]
    check("--days 0 keeps a dir written today", fresh not in found, found)
    check("a session whose transcript moved within 24 h stays", talking not in found, found)
    check("an idle session with no live transcript is still swept", old in found, found)

    os.environ["CLAUDE_CODE_SESSION_ID"] = "old"
    found = [d for d, _, _ in sweep_husks.pm_state(home, days=0)]
    check("the current session's dir always stays", old not in found, found)
    env = dict(os.environ, ORCA_CLI_COMMAND=fake, CLAUDE_CODE_SESSION_ID="")
    os.environ["CLAUDE_CODE_SESSION_ID"] = ""
    r = subprocess.run([sys.executable, str(HERE / "sweep_husks.py"), "--home", home, "--temp-store",
                        os.path.join(home, "tmp"), "--delete-pm-state", "--days", "0"],
                       capture_output=True, text=True, env=env)
    check("the CLI moves only the idle ones", os.path.isdir(fresh) and os.path.isdir(talking)
          and not os.path.isdir(old), r.stdout + r.stderr)

with tempfile.TemporaryDirectory() as home:
    # an interrupted session is named, not skipped silently; a KEPT lane's worktree keeps its session dir
    live = session(home, "live", 3)
    open(os.path.join(live, "brief.md"), "w").write("run: run_live\n")
    kept_wt = os.path.join(home, "orca/workspaces/r/kept-lane")
    os.makedirs(kept_wt)
    kept, gone = session(home, "kept", 3), session(home, "gonekept", 3)
    open(os.path.join(kept, "brief.md"), "w").write(f"run: run_done\nkept: {kept_wt} not merged\n")
    open(os.path.join(gone, "brief.md"), "w").write(f"run: run_done\nkept: {home}/orca/workspaces/r/gone not merged\n")
    waiting = session(home, "waiting", 3)
    open(os.path.join(waiting, "brief.md"), "w").write("run: run_done\nopen: rotate the qa key - operator\n")
    for d in (live, kept, gone, waiting):
        t = time.time() - 3 * 86400
        os.utime(os.path.join(d, "brief.md"), (t, t))
    fake = fake_cli(os.path.join(home, "fake-orca"), '#!/bin/sh\ncase "$*" in *run_live*) echo \'{"ok":true,"result":{"workers":'
                          '[{"state":"running"},{"state":"ready"},{"state":"succeeded"}]}}\';; *) echo \'{"ok":true,'
                          '"result":{"workers":[{"state":"released"}]}}\';; esac\n')
    env = dict(os.environ, ORCA_CLI_COMMAND=fake, CLAUDE_CODE_SESSION_ID="")
    cli = lambda *a: subprocess.run([sys.executable, str(HERE / "sweep_husks.py"), "--home", home, "--temp-store",  # noqa: E731
                                     os.path.join(home, "tmp"), "--days", "1", *a], capture_output=True, text=True, env=env)
    sweep_husks.ORCA = fake
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        found = sweep_husks.pm_state(home, 1)
    dirs = [d for d, _, _ in found]
    check("an interrupted session prints SKIP with its run and live worker count",
          f"SKIP {live} (run run_live: 2 live workers)" in buf.getvalue(), buf.getvalue())
    check("a session whose kept: worktree still exists is not listed",
          kept not in dirs and gone in dirs, dirs)
    check("an idle session with an open: line is listed: its line is carried, not hidden for a month", waiting in dirs, dirs)
    r = cli("--delete-pm-state")
    check("--delete-pm-state moves the gone-kept dir and leaves the kept and live ones",
          os.path.isdir(kept) and os.path.isdir(live) and not os.path.isdir(gone), r.stdout + r.stderr)
    got = open(os.path.join(home, ".local/state/start-pm/open.md")).read()
    check("the idle session's open: line is in open.md", "waiting: rotate the qa key - operator" in got, got)

with tempfile.TemporaryDirectory() as home:
    # a brief no Orca run can vouch for stays a month, then goes: nothing else would ever remove it
    young, aged = session(home, "young", 20), session(home, "aged", 31)
    points = session(home, "points", 31)
    for n, body in (("brief.md", "open: the list is in backlog.md\n"), ("backlog.md", "x")):
        open(os.path.join(points, n), "a").write(body)
        os.utime(os.path.join(points, n), (time.time() - 31 * 86400,) * 2)
    over, early = session(home, "over", 8), session(home, "early", 6)
    for d, state in ((young, "building"), (aged, "building"), (over, "merged"), (early, "merged")):
        t = os.path.getmtime(os.path.join(d, "brief.md"))
        with open(os.path.join(d, "brief.md"), "a") as f:
            f.write(f"repo: /x/shop\nticket: #1 show lane=a state={state}\n" + ("open: rotate the key\n" if d == aged else ""))
        os.utime(os.path.join(d, "brief.md"), (t, t))
    sweep_husks.ORCA = "/usr/bin/false"
    dirs = [d for d, _, _ in sweep_husks.pm_state(home, quiet=True)]
    check("a run Orca cannot list: kept at 20 idle days, swept at 31", young not in dirs and aged in dirs, dirs)
    check("Orca forgot the run and every ticket is settled: swept at 8 idle days, kept at 6",
          over in dirs and early not in dirs, dirs)
    check("an open: line that names a file keeps its folder past 30 days", points not in dirs, dirs)
    sweep_husks.cmd_delete_pm_state(home, os.path.join(home, "tmp"), None)
    left = open(os.path.join(home, ".local/state/start-pm/open.md")).read()
    check("a swept session's open: line is carried to open.md with its repo", left == "shop aged: rotate the key\n"
          and not os.path.exists(aged), left)

with tempfile.TemporaryDirectory() as home:
    # a quiet session's folder keeps its notes; what is no note goes to the temp folder the system empties
    quiet, busy = session(home, "quietone", 8), session(home, "busyone", 2)
    for d, days in ((quiet, 8), (busy, 2)):
        for n in ("shot.png", "spec-a.md", "undo.tsv"):
            open(os.path.join(d, n), "w").write("x")
        open(os.path.join(d, "brief.md"), "w").write("open: undo with undo.tsv\n")
        for n in os.listdir(d):
            os.utime(os.path.join(d, n), (time.time() - days * 86400,) * 2)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        n = sweep_husks.shed_extras(home, os.path.join(home, "tmp"), 7)
    to = buf.getvalue().strip().rsplit(" to ", 1)[-1]
    check("an idle session sheds only the file its brief does not name", n == 1
          and sorted(os.listdir(quiet)) == ["brief.md", "spec-a.md", "undo.tsv"]
          and os.path.isfile(os.path.join(to, "shot.png")), buf.getvalue())
    check("a session active this week sheds nothing", "shot.png" in os.listdir(busy), os.listdir(busy))

with tempfile.TemporaryDirectory() as home:
    # scratch untouched for 3 days goes on every system, a clone's read-only files included
    store = os.path.join(home, "tmp")
    def pad(sid, days, state=True):
        if state:
            session(home, sid, days)
        d = os.path.join(store, "-repo", sid, "scratchpad")
        os.makedirs(os.path.join(d, "clone"))
        f = os.path.join(d, "clone", "obj")
        open(f, "w").write("x")
        os.chmod(f, 0o444)
        for p in (f, os.path.dirname(f), d):
            os.utime(p, (time.time() - days * 86400,) * 2)
        return d
    stale, recent, notpm, mine = pad("stale", 4), pad("recent", 2), pad("notpm", 9, state=False), pad("mine", 9)
    shed = os.path.join(store, "start-pm-abc-x1")
    os.makedirs(shed)
    os.utime(shed, (time.time() - 4 * 86400,) * 2)
    os.environ["CLAUDE_CODE_SESSION_ID"] = "mine"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        n = sweep_husks.clear_scratch(home, store)
    os.environ["CLAUDE_CODE_SESSION_ID"] = ""
    check("old PM scratch and shed folders are deleted", n == 2 and not os.path.exists(stale)
          and not os.path.exists(shed), buf.getvalue())
    check("recent scratch, another program's session and this session's own stay",
          all(map(os.path.isdir, (recent, notpm, mine))), buf.getvalue())

with tempfile.TemporaryDirectory() as home:
    # a headless trial whose temp folder is gone leaves its transcript; nothing else ever clears it
    proj, gone_dir = os.path.join(home, ".claude/projects/-trial"), os.path.join(home, "tmp", "x", "scratchpad", "trial")
    os.makedirs(proj)
    os.makedirs(os.path.join(home, "work"))
    os.makedirs(os.path.join(home, "tmp"))
    os.makedirs(os.path.join(home, ".claude/skill-dev"))
    def talk(n, cwd, days, entry="sdk-cli"):
        p = os.path.join(proj, f"{n}aaaaaa-0000-0000-0000-000000000000.jsonl")
        open(p, "w").write(sweep_husks.json.dumps({"type": "user", "cwd": cwd, "entrypoint": entry, "message": {"content": "hi"}}) + "\n")
        os.utime(p, (time.time() - days * 86400,) * 2)
        return p
    spent, young = talk("00", gone_dir, 2), talk("11", gone_dir, 0.5)
    alive, typed = talk("22", os.path.join(home, "work"), 9), talk("33", gone_dir, 9, entry="cli")
    renamed = talk("44", os.path.join(home, "renamed-repo"), 9)
    unmounted = talk("55", os.path.join(home, "disk", "scratchpad", "proj"), 9)
    dev = talk("66", os.path.join(home, ".claude/skill-dev/mine"), 9, entry="cli")
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        sweep_husks.cmd_delete_pm_state(home, os.path.join(home, "tmp"), None)
    check("a headless session of a gone scratch folder, a day idle, is deleted and counted",
          not os.path.exists(spent) and "trial sessions deleted: 1" in buf.getvalue(), buf.getvalue())
    check("a young one, a live folder's, the operator's own, a gone repo's and an unmounted disk's stay",
          all(map(os.path.exists, (young, alive, typed, renamed, unmounted, dev))), os.listdir(proj))

if sys.platform != "win32":  # a fake gh on PATH
    with tempfile.TemporaryDirectory() as home:
        git = lambda *a: subprocess.run(["git", "-C", repo, "-c", "user.email=t@t", "-c", "user.name=t", *a],  # noqa: E731
                                        capture_output=True, text=True, check=True).stdout.strip()
        repo, remote = os.path.join(home, "shop"), os.path.join(home, "remote.git")
        subprocess.run(["git", "init", "-q", "--bare", remote], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)
        git("commit", "-q", "--allow-empty", "-m", "base")
        git("remote", "add", "origin", remote)
        for b in ("landed", "later", "closed", "held", "pushed"):
            git("switch", "-q", "-c", b, "main" if b != "landed" else "HEAD")
            git("commit", "-q", "--allow-empty", "-m", b)
            git("push", "-q", "-u", "origin", b)
        tips = {b: git("rev-parse", b) for b in ("landed", "later", "held")}
        git("switch", "-q", "later")
        git("commit", "-q", "--allow-empty", "-m", "after the merge")
        git("switch", "-q", "main")
        git("switch", "-q", "-c", "local-only")
        git("switch", "-q", "main")
        git("worktree", "add", "-q", os.path.join(home, "wt"), "held")
        for b in ("landed", "later", "closed", "held"):
            git("push", "-q", "origin", "--delete", b)
        git("update-ref", "refs/remotes/origin/landed", tips["landed"])  # GitHub deleted it; nobody fetched since
        d = session(home, "s", 0.1)
        open(os.path.join(d, "brief.md"), "w").write(f"repo: {repo}\n")
        bindir = os.path.join(home, "bin")
        os.makedirs(bindir)
        open(os.path.join(bindir, "gh"), "w").write('#!/bin/sh\ncase "$*" in ' + " ".join(
            f'*"--head {b} "*) echo {t};;' for b, t in tips.items()) + " esac\n")
        os.chmod(os.path.join(bindir, "gh"), 0o755)
        path, os.environ["PATH"] = os.environ["PATH"], bindir + os.pathsep + os.environ["PATH"]
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            sweep_husks.cmd_delete_merged_branches(home)
        git("remote", "set-url", "origin", os.path.join(home, "nowhere"))
        with contextlib.redirect_stdout(io.StringIO()) as blind:
            sweep_husks.cmd_delete_merged_branches(home)
        os.environ["PATH"] = path
        check("a repo whose origin does not answer is skipped by name", f"SKIP {os.path.realpath(repo)}" in blind.getvalue(), blind.getvalue())
        left = set(git("branch", "--format=%(refname:short)").split())
        check("a branch gone at origin goes only when its tip is a merged PR's head", "landed" not in left
              and {"main", "later", "closed", "held", "pushed", "local-only"} <= left, (left, buf.getvalue()))
        check("the deleted branch's sha is printed, so it can come back", f"landed {tips['landed']}" in buf.getvalue()
              and "KEPT branch" in buf.getvalue(), buf.getvalue())

with tempfile.TemporaryDirectory() as home:
    # legacy state an older kit left: trash and retire folders, and its timestamped settings backups
    state = os.path.join(home, ".local/state/start-pm")
    for d in ("trash", "retire"):
        os.makedirs(os.path.join(state, d))
    settings = os.path.join(home, ".claude", "settings.json")
    os.makedirs(os.path.dirname(settings))
    open(settings, "w").write("{}")
    legacy = settings + ".bak-20261204T153000-123456"
    open(legacy, "w").write("{}")
    other = settings + ".bak-1-notes"
    open(other, "w").write("x")
    prof_settings = os.path.join(sweep_husks.app_support(home),
                                 "orca/claude-profiles/p1/home/.claude/settings.json")
    os.makedirs(os.path.dirname(prof_settings))
    open(prof_settings, "w").write("{}")
    prof_legacy = prof_settings + ".bak-20261204T153000-654321"
    open(prof_legacy, "w").write("{}")
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
    env.update(ORCA_CLI_COMMAND="/usr/bin/false", CLAUDE_CODE_SESSION_ID="")
    r = subprocess.run([sys.executable, str(HERE / "sweep_husks.py"), "--home", home, "--temp-store",
                        os.path.join(home, "tmp"), "--delete-pm-state"],
                       capture_output=True, text=True, env=env)
    check("--delete-pm-state also takes the old kit's trash, retire and settings backups",
          r.returncode == 0 and not os.path.exists(os.path.join(state, "trash"))
          and not os.path.exists(os.path.join(state, "retire"))
          and not os.path.exists(legacy) and os.path.exists(other)
          and os.path.exists(prof_settings), r.stdout + r.stderr)
    check("a profile's old backup goes, and deleted= counts every legacy path",
          not os.path.exists(prof_legacy) and "deleted=4 " in r.stdout, r.stdout + r.stderr)

with tempfile.TemporaryDirectory() as home:
    # --finish: the counts are saved, the three deletes, then what leftovers.py --all still finds, all under --home
    state = os.path.join(home, ".local/state/start-pm")
    os.makedirs(os.path.join(state, "trash"))
    os.makedirs(os.path.join(state, "sessions"))
    open(os.path.join(state, "stray.txt"), "w").write("x")
    gone = os.path.join(home, "orca/workspaces/shop/lane-gone")
    cfg = os.path.join(home, ".claude.json")
    open(cfg, "w").write('{"projects": {%s: {}}}' % sweep_husks.json.dumps(gone))
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
    env.update(ORCA_CLI_COMMAND="/usr/bin/false", CLAUDE_CODE_SESSION_ID="")
    r = subprocess.run([sys.executable, str(HERE / "sweep_husks.py"), "--home", home, "--temp-store",
                        os.path.join(home, "tmp"), "--finish"], capture_output=True, text=True, env=env)
    check("--finish clears the old state and the gone lane's config entry, then lists what is left",
          not os.path.exists(os.path.join(state, "trash")) and "lane-gone" not in open(cfg).read()
          and "stray.txt" in r.stdout and "SAVED 0 sessions" in r.stdout and re.search(r"(?m)^left=1 ", r.stdout) and r.returncode == 1, r.stdout + r.stderr)

sys.exit(1 if fails else 0)
