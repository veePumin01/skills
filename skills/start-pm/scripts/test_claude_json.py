#!/usr/bin/env python3
"""Self-check: ~/.claude.json loses only the entries of lane worktrees that are gone: python3 test_claude_json.py

A lane's Claude seeds a `projects[<worktree>]` trust entry for its worktree, and nothing removed them
(431 of 506 entries pointed at deleted worktrees on 2026-11-05).
"""
import json, os, pathlib, stat, subprocess, sys, tempfile

for _k in ("XDG_CONFIG_HOME", "APPDATA"):  # app_support() reads them before the fixture's home
    os.environ.pop(_k, None)
HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import sweep_husks  # noqa: E402  its app_support() is where Orca keeps the profile homes
fails = 0


def check(label, ok, got=""):
    global fails
    fails += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f": {got}"))


def run(home, *args):
    env = dict(os.environ, ORCA_CLI_COMMAND="/usr/bin/false")
    env.pop("CLAUDE_CONFIG_DIR", None)  # the sweep reads it first; this fixture means $HOME's file
    r = subprocess.run([sys.executable, str(HERE / "sweep_husks.py"), "--home", home,
                        "--temp-store", os.path.join(home, "tmp"), *args], capture_output=True, text=True, env=env)
    return r.returncode, r.stdout + r.stderr


with tempfile.TemporaryDirectory() as home:
    ws = os.path.join(home, "orca/workspaces")
    live = os.path.join(ws, "web-app/live-lane")
    os.makedirs(live)
    gone = os.path.join(ws, "web-app/gone-lane")
    outside_gone = os.path.join(home, "some/old/checkout")  # not a lane path: never touched
    cfg = os.path.join(home, ".claude.json")
    json.dump({"numStartups": 7, "projects": {live: {"hasTrustDialogAccepted": True},
                                              gone: {"hasTrustDialogAccepted": True},
                                              outside_gone: {"allowedTools": []}},
               "githubRepoPaths": {"o/web": [live, gone, outside_gone], "o/only-gone": [gone]}}, open(cfg, "w"))
    os.chmod(cfg, 0o644)

    _, projects, dead = sweep_husks.stale_projects(cfg, (os.path.join(home, "orca/workspaces"),), None)
    check("report names the gone lane entry only", gone in dead and live not in dead and outside_gone not in dead, dead)
    check("report leaves the file alone", gone in json.load(open(cfg))["projects"], dead)

    rc, out = run(home, "--delete-claude-json")
    d = json.load(open(cfg))
    check("gone lane entry removed", gone not in d["projects"], out)
    check("live lane, non-lane entry and other keys kept",
          live in d["projects"] and outside_gone in d["projects"] and d["numStartups"] == 7, out)
    check("gone lane paths leave githubRepoPaths, a repo left with none goes, the rest stay",
          d["githubRepoPaths"] == {"o/web": [live, outside_gone]} and "repo_paths_removed=2" in out, (d, out))
    check("the guard copy is gone after the write", not os.path.exists(cfg + ".sweep.bak")
          and not os.path.exists(os.path.join(home, ".local/state/start-pm/trash")), out)
    mode = stat.S_IMODE(os.stat(cfg).st_mode)
    check("a 0644 config keeps its mode through the write", sys.platform == "win32" or mode == 0o644, oct(mode))

with tempfile.TemporaryDirectory() as home:
    # every Claude profile seeds its own trust entries: each profile's .claude.json is cleaned, each under its lock
    ws = os.path.join(home, "orca/workspaces/web-app")
    cfgs = []
    for p in ("p1", "p2"):
        live = os.path.join(ws, f"live-{p}")
        os.makedirs(live)
        cfg = os.path.join(sweep_husks.app_support(home), "orca/claude-profiles", p, "home/.claude.json")
        os.makedirs(os.path.dirname(cfg))
        json.dump({"projects": {live: {"hasTrustDialogAccepted": True},
                                os.path.join(ws, f"gone-{p}"): {"hasTrustDialogAccepted": True}}}, open(cfg, "w"))
        cfgs.append((cfg, live, os.path.join(ws, f"gone-{p}")))
    rc, out = run(home, "--delete-claude-json")
    for cfg, live, gone in cfgs:
        d = json.load(open(cfg))["projects"]
        check(f"profile {cfg.split(os.sep)[-3]}: gone entry removed, live entry kept",
              rc == 0 and gone not in d and live in d, out)
        check(f"profile {cfg.split(os.sep)[-3]}: its lock is released", not os.path.exists(cfg + ".lock"), out)

sys.exit(1 if fails else 0)
