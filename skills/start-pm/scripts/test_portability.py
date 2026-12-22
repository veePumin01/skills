#!/usr/bin/env python3
"""Self-check: the four start-pm scripts run on Windows, simulated here: python3 test_portability.py

Windows paths, cmd.exe quoting and a non-UTF-8 console are simulated with stdlib alone (ntpath,
subprocess list arguments, PYTHONIOENCODING=cp1252). Every script runs with a PATH that holds no
arpctl and an environment with no ARP_* variable, so the suite proves the core needs no ARP.
The path rules come from Claude Code's own binary (2026-11-05): a project slug is the path with every
non-alphanumeric character turned into "-", and the temp root is $CLAUDE_CODE_TMPDIR or /tmp, then
claude-<uid> (claude-0 where there is no uid, as on Windows).
"""
import importlib, json, os, pathlib, re, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
fails = 0


def check(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f": got {got!r}, want {want!r}"))


def ok(label, cond, detail=""):
    global fails
    fails += not cond
    print(f"{'ok  ' if cond else 'FAIL'} {label}" + ("" if cond else f": {detail}"))


def run(args, **kw):
    """Bytes from the child, decoded tolerantly: a cp1252 child and a UTF-8 parent must not crash."""
    r = subprocess.run(args, capture_output=True, timeout=120, **kw)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def no_arp_env(home, **extra):
    """A Windows-ish console and PATH: cp1252 output, an empty ARP surface, no arpctl folder on PATH."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("ARP" + "_")}
    env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep)
                                  if p and not os.path.exists(os.path.join(p, "arpctl")))
    env.update(HOME=home, USERPROFILE=home, PYTHONIOENCODING="cp1252")
    env.update(extra)
    return env


# ---------------------------------------------------------------- sweep_husks.py: Windows stores
sh = importlib.import_module("sweep_husks")
check("macOS slug", sh.slug_of("/Users/vee/.claude-mem/observer-sessions"), "-Users-vee--claude-mem-observer-sessions")
check("Windows slug", sh.slug_of("C:\\Users\\An Intern\\repo_x"), "C--Users-An-Intern-repo-x")
check("trailing separator dropped", sh.slug_of("C:\\work\\lane\\"), "C--work-lane")

# simulate Windows: no os.getuid, sys.platform win32, APPDATA set
real_platform, real_getuid = sys.platform, getattr(os, "getuid", None)
env = {k: os.environ.get(k) for k in ("CLAUDE_CODE_TMPDIR", "START_PM_TEMP_STORE", "APPDATA", "TEMP", "TMP")}
try:
    sys.platform = "win32"
    if real_getuid:
        del os.getuid
    os.environ.pop("START_PM_TEMP_STORE", None)
    os.environ["CLAUDE_CODE_TMPDIR"] = os.path.join("D:", "ct")
    check("Windows temp store: CLAUDE_CODE_TMPDIR then claude-0", sh.default_temp_store(), os.path.join("D:", "ct", "claude-0"))
    # without CLAUDE_CODE_TMPDIR the Windows root is unmeasured: take the first candidate that exists
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        os.environ.pop("CLAUDE_CODE_TMPDIR", None)
        os.environ["TEMP"] = t
        os.makedirs(os.path.join(t, "claude-0"))
        check("Windows temp store: an existing %TEMP%\\claude-0 is found", sh.default_temp_store(), os.path.join(t, "claude-0"))
        os.makedirs(os.path.join(t, "claude"))  # measured on the intern's Windows machine 2026-11-05
        check("Windows temp store: %TEMP%\\claude (no uid suffix) wins", sh.default_temp_store(), os.path.join(t, "claude"))
    os.environ["APPDATA"] = os.path.join("C:", "Users", "i", "AppData", "Roaming")
    check("Windows app data under %APPDATA%", sh.app_support("C:/Users/i"), os.environ["APPDATA"])
    os.environ.pop("APPDATA")
    check("Windows app data without %APPDATA%", sh.app_support("C:/Users/i"), os.path.join("C:/Users/i", "AppData", "Roaming"))
finally:
    sys.platform = real_platform
    if real_getuid:
        os.getuid = real_getuid
    for k, v in env.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v

# Orca's Windows terminal-history names (measured 2026-11-05): <repo>%3A%3A<url-encoded path>%40%40<hash>
import tempfile as _tf
with _tf.TemporaryDirectory() as h:
    root = sh.history_root(h)
    os.makedirs(os.path.join(root, "8b1d%3A%3AD%3A%5CJune%40%409e7125bd"))
    got = [w for _, w in sh.dead_history(h)]
    check("Windows history name decodes to its worktree path", got, ["D:\\June"])

# ---------------------------------------------------------------- verify.py: Windows SCOPE lines
v = importlib.import_module("verify")
task = "SCOPE: start-pm\\scripts\\\nstart-pm\\SKILL.md\n"
paths = v.scope_paths(task)
check("verify reads a Windows SCOPE block", paths, ["start-pm\\scripts\\", "start-pm\\SKILL.md"])
ok("verify matches a Windows folder entry to a forward-slash change",
   v.in_scope("start-pm/scripts/verify.py", paths))
ok("verify matches a Windows file entry to a forward-slash change",
   v.in_scope("start-pm/SKILL.md", paths))

# verify.py end to end on a cp1252 console: a changed path outside SCOPE must print, not crash
with tempfile.TemporaryDirectory() as t:
    d = os.path.join(t, "r")
    os.makedirs(d)

    def g(*a):
        subprocess.run(["git", "-C", d, *a], check=True, capture_output=True)

    g("init", "-q", "-b", "main")
    g("config", "core.quotepath", "false")  # git prints the raw non-ASCII path, not an escape
    open(os.path.join(d, "base.txt"), "w").write("x")
    g("add", "-A")
    g("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base")
    open(os.path.join(d, "ไฟล์.md"), "w").write("x")
    g("add", "-A")
    g("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "head")
    task_file = os.path.join(t, "task.md")
    open(task_file, "w").write("TICKET: t\nSCOPE: other/\n")
    rc, out = run([sys.executable, str(HERE / "verify.py"), d, "HEAD~1", "HEAD", "--task", task_file],
                  env=no_arp_env(t))
    ok("verify prints a non-ASCII changed path on a cp1252 console", rc == 0 and "OUTSCOPE" in out, out[-400:])

# ---------------------------------------------------------------- lane_close.py: one path, two spellings
if sys.platform == "win32":
    print("skip lane_close's fake-orca check is POSIX-only (a /bin/sh fake)")
else:
    with tempfile.TemporaryDirectory() as t:
        fake = os.path.join(t, "orca")
        with open(fake, "w") as f:
            f.write('#!/bin/sh\n'
                    'if [ "$1" = orchestration ] && [ "$2" = worker-list ]; then cat "$ORCA_WORKERS"; exit 0; fi\n'
                    'echo \'{"ok":true,"result":{}}\'\n')
        os.chmod(fake, 0o755)
        workers = os.path.join(t, "w.json")
        json.dump({"ok": True, "result": {"workers": [
            {"taskId": "t1", "dispatchId": "c1", "terminal": "h1", "state": "running",
             "workspace": "repo0000::C:\\Users\\An Intern\\lane"}], "nextCursor": ""}},
            open(workers, "w"))
        rc, out = run([sys.executable, str(HERE / "lane_close.py"), "--run", "r1",
                       "--worktree", "C:/Users/An Intern/lane"],
                      env=no_arp_env(t, ORCA_CLI_COMMAND=fake, ORCA_WORKERS=workers, START_PM_HOME=t))
        ok("lane_close matches one Windows path in both spellings", rc == 3 and "KEPT" in out, out[-400:])

# ---------------------------------------------------------------- session_name.py: CRLF brief, non-ASCII name
with tempfile.TemporaryDirectory() as t:
    d = pathlib.Path(t, ".local/state/start-pm/sessions/s1")
    d.mkdir(parents=True)
    (d / "brief.md").write_bytes("session: s1\r\nname: ไฟล์ งาน\r\n".encode("utf-8"))
    rc, out = run([sys.executable, str(HERE / "session_name.py")],
                  input=b'{"session_id":"s1","cwd":""}', env=no_arp_env(t))
    title = json.loads(out)["hookSpecificOutput"]["sessionTitle"] if rc == 0 and out.strip() else None
    ok("session_name reads a CRLF brief with a non-ASCII name", title == "ไฟล์ งาน", out[-300:])

# ---------------------------------------------------------------- Windows separators in path matching
gone = "C:\\no\\orca\\workspaces\\r\\gone"
ok("a gone lane written with backslashes is under its root", sh.gone_lane(gone, ("C:\\no\\orca/workspaces",), None))
ok("a gone folder outside the root is not", not sh.gone_lane("C:\\no\\other\\gone", ("C:\\no\\orca/workspaces",), None))
check("a lane's name from a Windows workspace", v.lane_of({"workspace": "id::C:\\ws\\repo\\lane-1"}), "lane-1")
check("a lane's name from a POSIX workspace", v.lane_of({"workspace": "id::/ws/repo/lane-1/"}), "lane-1")

# ---------------------------------------------------------------- each script starts with no ARP at all
with tempfile.TemporaryDirectory() as t:
    for name in ("verify", "sweep_husks", "lane_close"):
        rc, out = run([sys.executable, str(HERE / f"{name}.py"), "--help"], env=no_arp_env(t))
        ok(f"{name}.py starts on a cp1252 console with no ARP", rc == 0, out[-300:])
    rc, out = run([sys.executable, str(HERE / "session_name.py")], input=b'{"session_id":"s1"}', env=no_arp_env(t))
    ok("session_name.py starts on a cp1252 console with no ARP", rc == 0 and not out.strip(), out[-300:])

core = "\n".join((HERE / f"{n}.py").read_text(encoding="utf-8") for n in
                 ("verify", "lane_close", "sweep_husks", "session_name"))
arp = re.findall(r".*(?:arpctl|ARP_).*", core)
ok("no start-pm script names arpctl or an ARP_ variable", not arp, arp[:3])

# ---------------------------------------------------------------- launcher: cmd.exe quoting is documented
win = (HERE.parent / "references" / "windows.md").read_text(encoding="utf-8")
ok("windows.md holds the quoted Windows path selector", '--worktree "path:C:' in win)
skill = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
ok("SKILL.md Set up points Windows to its page",
   "`references/windows.md`" in skill.split("## 1. Set up", 1)[1].split("## 2. Plan", 1)[0])

sys.exit(1 if fails else 0)
