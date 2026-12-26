#!/usr/bin/env python3
"""Self-check for leftovers.py on a throwaway home with a stubbed Orca: python3 test_leftovers.py"""
import json, os, re, pathlib, shutil, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
from fake_cli import fake_cli  # noqa: E402
fails = 0


def check(label, ok, got=""):
    global fails
    fails += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f": {got}"))


with tempfile.TemporaryDirectory() as tmp:
    tmp = os.path.realpath(tmp)
    home, temp = os.path.join(tmp, "home"), os.path.join(tmp, "temp")
    state = os.path.join(home, ".local/state/start-pm")
    root = os.path.join(home, "orca/workspaces/r")
    me = os.path.join(state, "sessions", "me")
    scratch = os.path.join(temp, "-repo", "me", "scratchpad")
    for d in (me, os.path.join(state, "claims"), root, scratch, os.path.join(home, ".claude/projects")):
        os.makedirs(d)
    brief = os.path.join(me, "brief.md")
    open(brief, "w").write("run: run_1\n")
    rows = os.path.join(tmp, "workers.json")
    fake = os.path.join(tmp, "orca")
    sh_rows = rows.replace("\\", "/")
    every = sh_rows + ".every"  # what Orca lists without --run; the run's own rows while the file is absent
    fake = fake_cli(fake, f'#!/bin/sh\n[ -f "{sh_rows}" ] || exit 1\ncase "$*" in *run_clean*) echo \'{{"ok":true,"result":{{"workers":[{{"state":"succeeded"}}]}}}}\'; exit 0;; *--run*) cat "{sh_rows}"; exit 0;; esac\n'
                          f'if [ -f "{every}" ]; then cat "{every}"; else cat "{sh_rows}"; fi\n')
    env = dict(os.environ, START_PM_HOME=home, ORCA_CLI_COMMAND=fake, CLAUDE_CODE_SESSION_ID="me")

    def orca(*ws):
        json.dump({"ok": True, "result": {"workers": [
            {"dispatchId": f"ctx_{n}", "taskId": f"task_{n}", "state": st, "workspace": f"rid::{p}"}
            for n, st, p in ws]}}, open(rows, "w"))

    def run(*args):
        r = subprocess.run([sys.executable, str(HERE / "leftovers.py"), "--temp-store", temp,
                            *(args or ("--run", "run_1"))], capture_output=True, text=True, env=env)
        return r.returncode, r.stdout + r.stderr

    def tree(name):
        p = os.path.join(root, name)
        os.makedirs(p)
        open(os.path.join(p, ".git"), "w").write("gitdir: x\n")
        return p

    gone = os.path.join(root, "gone")
    orca(("a", "succeeded", gone))
    rc, out = run()
    check("a run whose lanes are closed: left=0, exit 0", rc == 0 and "left=0 kept=0 disk_free=" in out, out)

    # 2026-12-17: an empty workspace read as the cwd, and HOME as a lane, so system processes looked left over
    orca(("a", "succeeded", ""), ("b", "succeeded", home), ("c", "succeeded", str(HERE)))
    rc, out = run()
    check("an empty path, HOME and a plain folder are never a leftover", rc == 0 and "left=0" in out, out)

    wt = tree("lane")
    orca(("a", "succeeded", wt))
    rc, out = run()
    check("a settled lane's worktree is LEFT with the line that closes it",
          rc == 1 and f"LEFT worktree {wt}" in out and f"lane_close.py --run run_1 --worktree {wt}" in out, out)
    open(brief, "a").write(f"kept: {wt} waits for the merge\n")
    rc, out = run()
    text = open(brief).read()
    open(brief, "w").write(text.replace(f"kept: {wt}", f"kept: ~/{os.path.relpath(wt, home)}") + "kept: lane-by-name waits\n")
    rc2, out2 = run()
    check("a kept: line may start with ~, and one that names nothing on disk warns",
          f"KEPT worktree {wt}" in out2 and "WARN kept: lane-by-name" in out2, out2)
    open(brief, "w").write(text)
    check("a kept: line makes it KEPT, exit 0", rc == 0 and f"KEPT worktree {wt}" in out and "kept=1" in out, out)

    if shutil.which("lsof"):
        p = subprocess.Popen(["sleep", "60"], cwd=wt)
        try:
            rc, out = run()
            check("a process inside a kept lane is LEFT", rc == 1 and f"LEFT process {p.pid} sleep" in out, out)
            orca(("a", "running", wt))
            rc, out = run()
            check("a working lane is LEFT once, its own processes are not", f"LEFT lane ctx_a {wt}" in out
                  and "LEFT process" not in out, out)
        finally:
            p.kill()
            p.wait()
    orca(("a", "succeeded", gone))

    claim = os.path.join(state, "claims", "r-7.json")
    json.dump({"issue": "7", "repo": "/r", "run": "run_1", "name": "gone"}, open(claim, "w"))
    json.dump({"issue": "8", "repo": "/r", "run": "run_other", "name": "x"},
              open(os.path.join(state, "claims", "r-8.json"), "w"))
    rc, out = run()
    check("a claim of a closed lane is LEFT, another run's claim is not",
          rc == 1 and "LEFT claim #7" in out and "#8" not in out, out)
    os.remove(claim)

    slug = os.path.join(home, ".claude/projects/-gone")
    os.makedirs(slug)
    open(os.path.join(slug, "s1.jsonl"), "w").write(json.dumps(
        {"type": "user", "cwd": gone, "message": {"content": "Your task ID is: task_a"}}) + "\n")
    rc, out = run()
    check("a closed lane's transcript is LEFT", rc == 1 and "LEFT transcript" in out and "task_a" in out, out)
    shutil.rmtree(slug)

    open(os.path.join(me, "old-spec.md"), "w").write("x")
    open(os.path.join(me, "done.md"), "w").write("ticket: #1 state=merged\n")  # the archive is not a leftover
    open(os.path.join(scratch, "log.txt"), "w").write("x")
    rc, out = run()
    check("a file beside the brief and a full scratchpad are LEFT",
          "LEFT state" in out and "LEFT scratch" in out and "left=2" in out, out)

    text = open(os.path.join(me, "brief.md")).read()
    open(os.path.join(me, "brief.md"), "a").write("open: keep nothing in the vault; follow-ups are in old-spec.md\n")
    os.makedirs(os.path.join(me, "vault"))
    rc, out = run()
    check("a file the brief names is KEPT, a folder whose name is only a word in it is LEFT",
          re.search(r"KEPT state \S*old-spec\.md ", out) and re.search(r"LEFT state \S*vault ", out), out)
    os.rmdir(os.path.join(me, "vault"))
    open(os.path.join(me, "brief.md"), "w").write(text)

    # --all: a quiet session's leftovers, never a busy one's
    os.makedirs(os.path.join(state, "sessions", "clean"))
    open(os.path.join(state, "sessions", "clean", "brief.md"), "w").write("run: run_clean\n")
    for sid, age in (("quiet", 2), ("busy", 0)):
        os.makedirs(os.path.join(state, "sessions", sid))
        open(os.path.join(state, "sessions", sid, "brief.md"), "w").write(f"run: run_{sid}\n")
        t = os.path.join(home, ".claude/projects/-repo")
        os.makedirs(t, exist_ok=True)
        f = os.path.join(t, sid + ".jsonl")
        open(f, "w").write("{}\n")
        os.utime(f, (time.time() - age * 86400,) * 2)
    orca(("a", "succeeded", wt))
    rc, out = run("--all")
    check("--all prints no header for a session with nothing left", "session clean" not in out, out)
    check("--all reads the quiet session only", "session quiet" in out and "session busy" not in out
          and "session me" not in out and f"LEFT worktree {wt}" in out, out)

    # --all: in-lane labels that outlived their lane (2026-12-18: two closed issues still carried it)
    repo = os.path.join(tmp, "shop")
    os.makedirs(repo)
    open(os.path.join(state, "sessions", "quiet", "brief.md"), "a").write(f"repo: {repo}\n")
    json.dump({"issue": "7", "repo": repo, "run": "run_x", "name": "lane-7"},
              open(os.path.join(state, "claims", "shop-7.json"), "w"))
    if sys.platform == "win32":
        print("skip the label checks are POSIX-only (a fake gh on PATH)")
    else:
        bindir = os.path.join(tmp, "bin")
        os.makedirs(bindir)
        open(os.path.join(bindir, "gh"), "w").write(
            "#!/bin/sh\ncase \"$*\" in *\"--state closed\"*) echo '[{\"number\":1},{\"number\":2}]'; exit 0;; esac\n"
            "echo '[{\"number\":5,\"state\":\"CLOSED\"},{\"number\":6,\"state\":\"OPEN\"},"
            "{\"number\":7,\"state\":\"OPEN\"}]'\n")
        os.chmod(os.path.join(bindir, "gh"), 0o755)
        env["PATH"] = bindir + os.pathsep + env.get("PATH", "")
        rc, out = run("--all")
        check("--all: a closed issue still labelled in-lane is LEFT, with the command that clears it",
              "LEFT label #5" in out and "--remove-label in-lane" in out, out)
        check("--all: an open label with no claim record is a CHECK line, not counted",
              "CHECK label #6" in out and "#7" not in out.split("LEFT label #5")[1].split("left=")[0].replace("CHECK label #6", ""), out)
        check("--all: closed issues that keep a status label are one LEFT status line, with the command",
              "LEFT status" in out and "2 closed issue(s)" in out and "--remove-label ready-for-agent" in out, out)
        os.remove(os.path.join(bindir, "gh"))
        open(os.path.join(bindir, "gh"), "w").write("#!/bin/sh\nexit 1\n")
        os.chmod(os.path.join(bindir, "gh"), 0o755)
        rc, out = run("--all")
        check("--all: gh failing is a SKIP line, never a crash", "SKIP label" in out and "left=" in out, out)
    os.remove(os.path.join(state, "claims", "shop-7.json"))

    # 2026-12-24: Orca had dropped two old runs, so their worktrees went unseen and a live claim read as LEFT
    old = os.path.realpath(os.path.join(root, "old-1"))  # one separator on Windows, as the report prints it
    os.makedirs(old)
    open(os.path.join(old, ".git"), "w").write(f"gitdir: {repo}/.git/worktrees/old-1\n")
    own = os.path.join(state, "sessions", "quiet", "brief.md")
    was = open(own).read()
    open(own, "a").write("ticket: T1 show lane=old-1 sha=1 fixes=0 state=PR open\n")
    held = os.path.join(state, "claims", "shop-9.json")
    json.dump({"issue": "9", "repo": repo, "run": "run_quiet", "name": "old-1"}, open(held, "w"))
    orca()
    rc, out = run("--all")
    check("a worktree the brief names is LEFT when Orca dropped its run", rc == 1 and f"LEFT worktree {old}" in out, out)
    check("its claim still holds: the worktree is on disk", "LEFT claim #9" not in out, out)
    open(own, "w").write(was)
    open(os.path.join(state, "sessions", "quiet", "done.md"), "w").write("ticket: T1 show lane=old-1 state=merged\n")
    rc, out = run("--all")
    check("a ticket line trimmed to done.md still names its worktree", f"LEFT worktree {old}" in out, out)
    json.dump({"ok": True, "result": {"workers": [{"dispatchId": "ctx_z", "taskId": "task_z", "state": "running",
                                                   "workspace": f"rid::{old}"}]}}, open(every, "w"))
    rc, out = run("--all")
    check("a worktree another run holds now is not this session's", old not in out, out)
    os.remove(every)
    open(os.path.join(old, ".git"), "w").write("gitdir: /elsewhere/.git/worktrees/old-1\n")
    rc, out = run("--all")
    check("a worktree of another repo with the same lane name is not named", old not in out, out)
    os.remove(held)
    open(os.path.join(old, ".git"), "w").write(f"gitdir: {repo}/.git/worktrees/old-1\n")
    open(every, "w").write("no answer")
    rc, out = run("--all")
    check("the lookup over every run unanswered: UNKNOWN, not LEFT", "unknown=1" in out and "LEFT worktree" not in out, out)
    json.dump({"ok": True, "result": {"workers": [], "scope": {"source": "terminal", "run": "run_z"}}}, open(every, "w"))
    rc, out = run("--all")
    check("a lookup Orca scoped to one run is UNKNOWN too", "unknown=1" in out and "LEFT worktree" not in out, out)
    os.remove(every)
    os.rename(old, old + "-2")
    json.dump({"issue": "9", "repo": repo, "run": "run_quiet", "name": "old-1", "worktree": old + "-2"}, open(held, "w"))
    rc, out = run("--all")
    check("a lane Orca renamed is found through its claim record", f"LEFT worktree {old}-2" in out, out)
    if shutil.which("lsof"):
        open(own, "a").write(f"kept: {old}-2 waits\n")
        p = subprocess.Popen(["sleep", "60"], cwd=old + "-2")
        try:
            rc, out = run("--all")
            check("a kept lane Orca forgot still shows its process", f"LEFT process {p.pid} sleep" in out, out)
        finally:
            p.kill()
            p.wait()
    os.remove(held)
    shutil.rmtree(old + "-2")

    os.remove(rows)
    rc, out = run()
    check("Orca silent: UNKNOWN and exit 2, never left=0 alone", rc == 2 and "UNKNOWN" in out and "unknown=1" in out, out)

sys.path.insert(0, str(HERE))
import leftovers  # noqa: E402

page = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
block = page.split("brief.md`", 1)[1].split("```", 2)[1]
keys = set(re.findall(r"(?m)^\s*([a-z.]+):", block))
check("the keys leftovers.py accepts are the ones SKILL.md defines", keys == leftovers.BRIEF_KEYS, keys ^ leftovers.BRIEF_KEYS)
check("SKILL.md gives an open: line's owner after the last dash", re.search(r"open: <[^>]+> - <operator\|", block), block)
good = "name: r fix\nrun: run_1\nlaunch.review.risk: x\nticket: T1 ship lane=a sha=1 fixes=0 state=merged\nok: go 2026-12-21\n"
check("brief: defined keys and a small brief warn nothing", leftovers.brief_warnings(good) == [], leftovers.brief_warnings(good))
w = leftovers.brief_warnings(good + "followup: ask Miw\njudgment: x\n")
check("brief: each undefined key warns once", [x.split()[3].rstrip(":") for x in w] == ["followup", "judgment"], w)
with tempfile.TemporaryDirectory() as home:
    leftovers.HOME, leftovers.STATE = home, os.path.join(home, ".local/state/start-pm")
    hand = os.path.join(home, ".claude/handoffs")
    for p in (os.path.join(leftovers.STATE, "sessions"), os.path.join(leftovers.STATE, "handoff-shots"), hand):
        os.makedirs(p)
    for n, days in (("old.md", 31), ("new.md", 3)):
        p = os.path.join(hand, n)
        open(p, "w").write("x")
        os.utime(p, (time.time() - days * 86400,) * 2)
    os.makedirs(os.path.join(leftovers.STATE, "gate"), exist_ok=True)
    open(os.path.join(leftovers.STATE, "open.md"), "w").write("r s1: x\n")
    got = [os.path.basename(p) for p, _ in leftovers.strays()]
    check("strays: a loose folder, never the state's own files nor another skill's handoffs", got == ["handoff-shots"], got)

with tempfile.TemporaryDirectory() as tmp:
    repo, root = os.path.join(tmp, "repo"), os.path.join(tmp, "t")
    for p in (repo, root):
        os.makedirs(p)
    open(os.path.join(repo, "theme.test.ts"), "w").write("mkdtempSync(join(tmpdir(), 'shop-fonts-'))\n")
    open(os.path.join(repo, "a.md"), "w").write("shop-fonts- folders and some-tool- are mentioned here\n")
    for cmd in (["init", "-q"], ["add", "."]):
        subprocess.run(["git", *cmd], cwd=repo, check=True)
    for i in range(20):
        os.makedirs(os.path.join(root, f"shop-fonts-aB{i:04}"))
        os.makedirs(os.path.join(root, f"some-tool-aB{i:04}"))
    got = leftovers.temp_makers({repo}, [root])
    check("temp: names the repo file that leaves folders, and no other tool's", got == [("shop-fonts-", 20, root, repo, "theme.test.ts")], got)
    shutil.rmtree(os.path.join(root, "shop-fonts-aB0000"))
    check("temp: under 20 is not a habit", leftovers.temp_makers({repo}, [root]) == [])

sys.exit(1 if fails else 0)
