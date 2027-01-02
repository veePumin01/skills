#!/usr/bin/env python3
"""Self-check for dispatch.py, the lane launcher: python3 test_dispatch.py

A fake `orca` on PATH records its calls and answers each subcommand from a fixture; HOME and
CLAUDE_CONFIG_DIR are temporary, so no real lane, terminal or config is touched.
"""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile, time

if sys.platform == "win32":
    print("skip this fixture is POSIX-only (a /bin/sh fake orca); the scripts it checks run on Windows")
    sys.exit(0)

HERE = pathlib.Path(__file__).parent
fails = 0

FAKE = """#!/bin/sh
echo "$@" >> "$ORCA_LOG"
case "$1 $2" in
  "worktree create")
    prev=""; for x in "$@"; do [ "$prev" = "--base-branch" ] && base=$x; prev=$x; done
    [ -e "$ORCA_WT" ] || git -C "$ORCA_REPO" worktree add -q --detach "$ORCA_WT" "$base" >/dev/null 2>&1 || exit 1
    if [ "${ORCA_WT_TERM-term_wt}" = "" ]; then printf '{"ok":true,"result":{"worktree":{"path":"%s"}}}\\n' "$ORCA_WT"; else printf '{"ok":true,"result":{"worktree":{"path":"%s"},"terminal":{"handle":"%s"}}}\\n' "$ORCA_WT" "${ORCA_WT_TERM-term_wt}"; fi; exit 0;;
  "terminal create")
    printf '{"ok":true,"result":{"terminal":{"handle":"%s"}}}\n' "${ORCA_NEW_TERM-term_new}"; exit 0;;
  "terminal close") exit 0;;
  "terminal list") cat "$ORCA_TERMS"; exit 0;;
  "terminal wait") grep -q "Trust this repository" "$ORCA_SCREEN" 2>/dev/null && exit 1; exit "${ORCA_WAIT_RC:-0}";;
  "terminal send") [ -n "$ORCA_SCREEN2" ] && cat "$ORCA_SCREEN2" > "$ORCA_SCREEN"; exit 0;;
  "terminal read") cat "$ORCA_SCREEN"; exit 0;;
  "orchestration worker-list") [ -n "$ORCA_WORKERS" ] && { cat "$ORCA_WORKERS"; exit 0; };;
  "orchestration brief") [ -n "$ORCA_BRIEF" ] && { cat "$ORCA_BRIEF"; exit 0; };;
  "orchestration worker-start")
    prev=""; for x in "$@"; do [ "$prev" = "--spec-file" ] && [ -n "$ORCA_SPEC_COPY" ] && cat "$x" > "$ORCA_SPEC_COPY"; prev=$x; done
    [ -n "$ORCA_START_RC" ] && { echo '{"ok":false,"error":{"failedStage":"agent_readiness"}}'; exit "$ORCA_START_RC"; };;
esac
echo '{"ok":true,"result":{}}'
"""


def check(label, ok, got=""):
    global fails
    fails += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f": {got}"))


class Fixture:
    def __init__(self, tmp):
        self.tmp = tmp
        self.home = os.path.join(tmp, "home")
        os.makedirs(os.path.join(self.home, ".claude"))
        with open(os.path.join(self.home, ".claude", "start-pm.md"), "w") as f:
            f.write("launch.build: zsh -ic 'hro --model builder-m'\n"
                    "launch.review: zsh -ic 'hro --model reviewer-m'\n"
                    "launch.review.risk: zsh -ic 'hro --model risk-m'\nmerge: standing\n")
        self.bindir = os.path.join(tmp, "bin")
        os.makedirs(self.bindir)
        self.write("bin/orca", FAKE)
        os.chmod(os.path.join(self.bindir, "orca"), 0o755)
        # a clone whose local main sits one commit behind origin/main, as a stale checkout does
        origin, self.repo = self.path("origin.git"), self.path("repo")
        git = lambda *c: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *c],
                                        check=True, capture_output=True)
        git("init", "-q", "--bare", "-b", "main", origin)
        git("clone", "-q", origin, self.repo)
        git("-C", self.repo, "commit", "-q", "--allow-empty", "-m", "old")
        git("-C", self.repo, "push", "-q", "origin", "main")
        ahead = self.path("ahead")
        git("clone", "-q", origin, ahead)
        git("-C", ahead, "commit", "-q", "--allow-empty", "-m", "new")
        git("-C", ahead, "push", "-q", "origin", "main")
        self.tip = subprocess.run(["git", "-C", ahead, "rev-parse", "HEAD"],
                                  capture_output=True, text=True).stdout.strip()
        self.wt = os.path.join(tmp, "workspaces", "lane-1")
        self.log = self.path("calls.log")

    def path(self, rel):
        return os.path.join(self.tmp, rel)

    def write(self, rel, text):
        with open(self.path(rel), "w") as f:
            f.write(text)

    def terminals(self, handle="term_first"):
        other = os.path.join(self.tmp, "workspaces", "other-lane")
        return self.json("terms.json", {"ok": True, "result": {"terminals": [
            {"handle": "term_other", "worktreePath": other},
            {"handle": handle, "worktreePath": self.wt},
            {"handle": "term_second", "worktreePath": self.wt}]}})

    def screen(self, *lines):
        return self.json("screen.json", {"ok": True, "result": {"terminal":
            {"handle": "term_first", "status": "running", "tail": list(lines)}}})

    def json(self, rel, data):
        self.write(rel, json.dumps(data))
        return self.path(rel)

    def env(self, **extra):
        e = {k: v for k, v in os.environ.items()
             if k not in ("ORCA_CLI_COMMAND", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_SESSION_ID")}
        e.update(HOME=self.home, PATH=self.bindir + os.pathsep + e.get("PATH", ""),
                 ORCA_LOG=self.log, ORCA_WT=self.wt, ORCA_REPO=self.repo)
        e.update(extra)
        return e

    def cli(self, argv, env=None, cwd=None):
        """Run dispatch.py with these argv words and this fixture's environment."""
        if os.path.exists(self.log):
            os.remove(self.log)
        r = subprocess.run([sys.executable, str(HERE / "dispatch.py"), *argv],
                           capture_output=True, text=True, env=self.env(**(env or {})),
                           cwd=cwd, stdin=subprocess.DEVNULL)
        calls = open(self.log).read().splitlines() if os.path.exists(self.log) else []
        return r.returncode, r.stdout + r.stderr, calls

    def dispatch(self, *extra, env=None, job="build", spec=None, cwd=None):
        """spec=None writes a default spec file and passes it; pass a path to send that one."""
        if spec is None:
            spec = self.path("spec-lane-1.md")
            self.write("spec-lane-1.md", "TICKET: inline\nSTEPS: none - test\n")
        return self.cli(["--name", "lane-1", "--repo", self.repo, "--base", "main", "--job", job,
                         "--run", "run_1", "--title", "t", "--spec-file", spec, *extra],
                        env=env, cwd=cwd)


PROMPT = ("─" * 40, "❯ ", "─" * 40, "  ⏵⏵ bypass permissions on")


def test_trust(tmp):
    f = Fixture(tmp)
    prof = f.path("profile")
    os.makedirs(prof)
    cfg = os.path.join(prof, ".claude.json")
    with open(cfg, "w") as h:
        json.dump({"projects": {f.repo: {"hasClaudeMdExternalIncludesApproved": False,
                                         "hasClaudeMdExternalIncludesWarningShown": True,
                                         "allowedTools": ["x"]}}}, h)
    rc, out, calls = f.dispatch(env={"CLAUDE_CONFIG_DIR": prof, "ORCA_TERMS": f.terminals(),
                                     "ORCA_SCREEN": f.screen(*PROMPT)})
    entry = json.load(open(cfg))["projects"].get(f.wt, {})
    check("trust seeded in CLAUDE_CONFIG_DIR's .claude.json", entry.get("hasTrustDialogAccepted") is True, out)
    check("hasClaudeMdExternalIncludes* keys copied from the main checkout",
          entry.get("hasClaudeMdExternalIncludesApproved") is False
          and entry.get("hasClaudeMdExternalIncludesWarningShown") is True
          and "allowedTools" not in entry, entry)
    check("the main checkout's entry stays", f.repo in json.load(open(cfg))["projects"])
    check("HOME's .claude.json is not written when CLAUDE_CONFIG_DIR is set",
          not os.path.exists(os.path.join(f.home, ".claude.json")), out)
    check("a prompt screen dispatches", rc == 0 and "dispatched" in out, out)


def test_home_config(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT)})
    entry = json.load(open(os.path.join(f.home, ".claude.json")))["projects"].get(f.wt, {})
    check("without CLAUDE_CONFIG_DIR trust lands in ~/.claude.json",
          rc == 0 and entry.get("hasTrustDialogAccepted") is True, out)


def test_spare_from_list(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT),
                                     "ORCA_WT_TERM": ""})
    closes = [c for c in calls if c.startswith("terminal close")]
    check("a create receipt with no terminal: the worktree's own shells close, never another lane's",
          rc == 0 and any("term_first" in c for c in closes) and any("term_second" in c for c in closes)
          and not any("term_other" in c for c in closes), calls)


def test_first_terminal(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT)})
    creates = [c for c in calls if c.startswith("terminal create")]
    check("the agent starts from terminal create with the launch command",
          rc == 0 and creates and f"path:{f.wt}" in creates[0] and "--command" in creates[0]
          and "builder-m" in creates[0], calls)
    closes = [c for c in calls if c.startswith("terminal close")]
    check("the shell worktree create opened is closed by its own handle",
          closes and "term_wt" in closes[0] and "--worktree" not in closes[0], calls)
    starts = [i for i, c in enumerate(calls) if c.startswith("orchestration worker-start")]
    reads = [i for i, c in enumerate(calls) if c.startswith("terminal read")]
    check("worker-start comes only after the prompt read", starts and reads and reads[-1] < starts[0], calls)
    check("worker-start names the new terminal and the spec file",
          starts and "--terminal term_new" in calls[starts[0]] and "--spec-file" in calls[starts[0]]
          and f.wt in calls[starts[0]], calls)


def test_shell_refusal(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(),
                                     "ORCA_SCREEN": f.screen("$ ls", "user@host lane % ")})
    check("a shell prompt refuses non-zero with the tail",
          rc != 0 and "shell prompt" in out and "user@host lane % " in out, out)
    check("nothing is started when the terminal is a shell",
          not any(c.startswith("orchestration worker-start") for c in calls), calls)


def test_windows_shell_refusal(tmp):
    for i, prompt in enumerate(("PS C:\\Users\\An Intern\\lane> ", "C:\\Users\\An Intern\\lane>")):
        os.mkdir(os.path.join(tmp, str(i)))
        f = Fixture(os.path.join(tmp, str(i)))
        rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen("❯ old", prompt)})
        check(f"a Windows shell prompt refuses: {prompt!r}", rc != 0 and "shell prompt" in out, out)


def test_dialog_refusal(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(
        "Quick safety check: Is this a project you trust?", "1. Yes, proceed", "2. No, exit")})
    check("a trust dialog refuses non-zero with the tail",
          rc != 0 and "dialog" in out and "Quick safety check" in out, out)
    check("a dialog is never answered; nothing is started",
          not any(c.startswith("orchestration worker-start") for c in calls), calls)


def test_menu_refusal(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(
        "Resume which session?", "❯ 1. lane-1", "  2. lane-2", "─" * 40)})
    check("a numbered menu is not an input box: refused, nothing started",
          rc != 0 and not any(c.startswith("orchestration worker-start") for c in calls), (rc, out))


def test_repo_permissions(tmp):
    """2026-12-29: a repo with its own permission settings asks at every start; the PM answered No by a script of its own."""
    ask = ("Trust this repository?", " Files here can run code without asking.")
    no, yes = "No, continue without its permissions", "Yes, I trust this repository"
    f = Fixture(tmp)
    ready = f.screen(*PROMPT)
    os.rename(ready, f.path("ready.json"))
    env = {"ORCA_TERMS": f.terminals(), "ORCA_SCREEN2": f.path("ready.json"),
           "ORCA_SCREEN": f.screen(*ask, f" ❯ {no}", f"   {yes}", " enter to confirm · esc to cancel")}
    rc, out, calls = f.dispatch(env=env)
    sends = [c for c in calls if c.startswith("terminal send")]
    check("a repo that asks for its own permissions gets No, once, and the lane starts",
          rc == 0 and len(sends) == 1 and "--enter" in sends[0] and "answered No" in out, (rc, sends, out))
    env["ORCA_SCREEN"] = f.screen(*ask, f"   {no}", f" ❯ {yes}")
    rc, out, calls = f.dispatch(env=env)
    check("with Yes under the cursor no key is sent and nothing starts", rc != 0 and not any(
        c.startswith(("terminal send", "orchestration worker-start")) for c in calls), (rc, calls))


def test_trust_word_in_path(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(),
                                     "ORCA_SCREEN": f.screen("cwd ~/src/trust-api", *PROMPT)})
    check("the word trust in a path is no dialog: dispatched", rc == 0, out)


def test_idle_failure(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT),
                                     "ORCA_WAIT_RC": "1"})
    check("a failed tui-idle wait refuses even with a prompt on screen",
          rc != 0 and "tui-idle" in out, out)
    check("a failed wait starts nothing",
          not any(c.startswith("orchestration worker-start") for c in calls), calls)


def test_roles(tmp):
    f = Fixture(tmp)
    for job, model in (("build", "builder-m"), ("review", "reviewer-m"), ("review.risk", "risk-m")):
        rc, out, calls = f.dispatch(job=job, env={"ORCA_TERMS": f.terminals(),
                                                  "ORCA_SCREEN": f.screen(*PROMPT)})
        creates = [c for c in calls if c.startswith("terminal create")]
        check(f"{job} starts with its own launch line", rc == 0 and creates and model in creates[0], calls)


def test_unknown_job(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch(job="deploy")
    check("an unknown job refuses with the jobs and the first-use guide",
          rc != 0 and "unknown job" in out and "launch-command.md" in out, out)
    check("an unknown job calls no orca", not calls, calls)


def test_missing_line(tmp):
    f = Fixture(tmp)
    with open(os.path.join(f.home, ".claude", "start-pm.md"), "w") as h:
        h.write("launch.build: zsh -ic 'hro --model builder-m'\n")
    rc, out, calls = f.dispatch(job="review.risk")
    check("a missing launch line refuses with the first-use guide",
          rc != 0 and "no `launch.review.risk:`" in out and "launch-command.md" in out, out)
    check("a missing line calls no orca", not calls, calls)


def test_session_launch_line(tmp):
    f = Fixture(tmp)
    d = os.path.join(f.home, ".local", "state", "start-pm", "sessions", "sid-1")
    os.makedirs(d)
    with open(os.path.join(d, "brief.md"), "w") as h:
        h.write("name: x\nlaunch.build: zsh -ic 'hro --model session-m'\n")
    rc, out, calls = f.dispatch(env={"CLAUDE_CODE_SESSION_ID": "sid-1", "ORCA_TERMS": f.terminals(),
                                     "ORCA_SCREEN": f.screen(*PROMPT)})
    create = [c for c in calls if c.startswith("terminal create")]
    check("the session brief's launch line wins over the machine file",
          rc == 0 and create and "session-m" in create[0] and "builder-m" not in create[0], (rc, create, out))
    check("a brief with no route line warns", "WARN the brief has no `note: route`" in out, out)
    with open(os.path.join(d, "brief.md"), "a") as h:
        h.write("note: route spec, tickets; interview skipped - settled in the issue\n")
    rc, out, calls = f.dispatch(env={"CLAUDE_CODE_SESSION_ID": "sid-1", "ORCA_TERMS": f.terminals(),
                                     "ORCA_SCREEN": f.screen(*PROMPT)})
    check("a brief with one does not", rc == 0 and "note: route" not in out, out)
    rc, out, calls = f.dispatch(job="review", env={"CLAUDE_CODE_SESSION_ID": "sid-1",
                                                   "ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT)})
    check("a job the brief does not name asks for this session's pick, never the machine file's",
          rc != 0 and not calls and "Ask the operator" in out, (rc, calls, out))
    rc, out, calls = f.dispatch(env={"CLAUDE_CODE_SESSION_ID": "sid-new", "ORCA_TERMS": f.terminals(),
                                     "ORCA_SCREEN": f.screen(*PROMPT)})
    check("a session with no brief starts no lane", rc != 0 and not calls and "Ask the operator" in out, (rc, calls))


def test_fresh_base(tmp):
    f = Fixture(tmp)
    head = lambda d: subprocess.run(["git", "-C", d, "rev-parse", "HEAD"],  # noqa: E731
                                    capture_output=True, text=True).stdout.strip()
    check("fixture: local main is behind origin", head(f.repo) != f.tip, head(f.repo))
    rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT)})
    check("the worktree HEAD is the fetched origin/main, not the stale local main",
          rc == 0 and head(f.wt) == f.tip, (rc, head(f.wt), out))
    check("dispatch prints the base sha", f"base origin/main at {f.tip}" in out, out)


def test_fetch_failure(tmp):
    f = Fixture(tmp)
    subprocess.run(["git", "-C", f.repo, "remote", "set-url", "origin", f.path("gone.git")], check=True)
    rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT)})
    check("a failed fetch refuses before any worktree", rc != 0 and "git fetch origin main" in out
          and not any(c.startswith("worktree create") for c in calls), (rc, calls, out))


def test_fetch_lock(tmp):
    """Two dispatches at once on one repo: git refuses the second fetch with `cannot lock ref`."""
    f = Fixture(tmp)
    log = f.path("fetches.log")
    f.write("bin/git", f'''#!/bin/sh
case "$*" in *fetch*) echo x >> "{log}"
  [ "$(wc -l < "{log}")" -le "$LOCKED" ] && { '{' } echo "error: cannot lock ref 'refs/remotes/origin/main'" >&2; exit 1; { '}' };;
esac
exec {shutil.which("git")} "$@"
''')
    os.chmod(f.path("bin/git"), 0o755)
    env = {"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT)}
    rc, out, calls = f.dispatch(env={**env, "LOCKED": "1"})
    check("a fetch that met another one is tried again and the lane starts",
          rc == 0 and len(open(log).readlines()) == 2, (rc, out))
    os.remove(log)
    rc, out, calls = f.dispatch(env={**env, "LOCKED": "9"})
    check("a ref that stays locked refuses after the second try",
          rc != 0 and "cannot lock ref" in out and len(open(log).readlines()) == 2
          and not any(c.startswith("worktree create") for c in calls), (rc, calls, out))


def test_spec_file(tmp):
    f = Fixture(tmp)
    f.write("spec-a.md", "TICKET: inline\nGOAL: from the file\n")
    got = f.path("seen.txt")
    rc, out, calls = f.dispatch(spec="spec-a.md", cwd=tmp,
                                env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT),
                                     "ORCA_SPEC_COPY": got})
    start = [c for c in calls if c.startswith("orchestration worker-start")]
    check("a relative spec file reaches worker-start by its absolute path",
          rc == 0 and start and re.search(r"--spec-file /\S+/start-pm/spec\.md ", start[0])
          and os.path.exists(got) and "GOAL: from the file" in open(got).read(), (rc, start, out))
    sent = re.search(r"--spec-file (/\S+/start-pm/spec\.md) ", start[0]) if start else None
    check("a started lane leaves the PM's spec file, for the review; only the filled copy goes",
          rc == 0 and os.path.exists(f.path("spec-a.md")) and sent and not os.path.exists(sent[1]), (rc, os.listdir(tmp)))
    for label, path in (("a missing", f.path("nope.md")), ("an empty", f.path("blank.md"))):
        f.write("blank.md", "  \n")
        rc, out, calls = f.dispatch(spec=path, env={"ORCA_TERMS": f.terminals()})
        check(f"{label} spec file refuses before any git or orca call",
              rc != 0 and "spec file" in out and not calls and "base origin/" not in out, (rc, calls, out))


def test_failed_start_keeps_spec(tmp):
    f = Fixture(tmp)
    f.write("spec-b.md", "TICKET: inline\nGOAL: keep me\n")
    p = f.path("spec-b.md")
    before = (open(p, "rb").read(), os.stat(p).st_mtime_ns)
    rc, out, calls = f.dispatch(spec=p, env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT),
                                              "ORCA_START_RC": "1"})
    check("a failed worker-start refuses non-zero and prints its receipt",
          rc != 0 and "worker-start exited 1" in out and "failedStage" in out, (rc, out))
    check("a failed start leaves the spec file unchanged",
          os.path.exists(p) and (open(p, "rb").read(), os.stat(p).st_mtime_ns) == before, out)
    check("a failed start prints the agent terminal, the worktree and the close command",
          "term_new" in out and f.wt in out and "lane_close.py" in out and "--terminal term_new" in out
          and f"--spec {p}" in out, out)
    f = Fixture(tempfile.mkdtemp(dir=tmp))
    rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(), "ORCA_NEW_TERM": ""})
    check("a start that never got an agent terminal prints how to remove its worktree",
          rc != 0 and "no agent started" in out and f"orca worktree rm --worktree path:{f.wt}" in out, out)


def test_stale_lock(tmp):
    f = Fixture(tmp)
    cfg = os.path.join(f.home, ".claude.json")
    dead = subprocess.Popen(["true"])
    dead.wait()  # a killed dispatch left its lock behind with this pid in it
    with open(cfg + ".lock", "w") as h:
        h.write(str(dead.pid))
    t0 = time.time()
    rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT)})
    entry = json.load(open(cfg))["projects"].get(f.wt, {}) if os.path.exists(cfg) else {}
    check("a lock whose holder is dead is broken: trust seeded, exit 0",
          rc == 0 and entry.get("hasTrustDialogAccepted") is True and time.time() - t0 < 8, (rc, out))
    check("the broken lock is released", not os.path.exists(cfg + ".lock"), out)


def test_git_bounded(tmp):
    f = Fixture(tmp)
    seen = f.path("prompt.log")
    f.write("bin/git", f'#!/bin/sh\necho "$GIT_TERMINAL_PROMPT" >> "{seen}"\n'
            'case "$*" in *fetch*) [ -n "$GIT_HANG" ] && sleep 8;; esac\n'
            f'exec {shutil.which("git")} "$@"\n')
    os.chmod(f.path("bin/git"), 0o755)
    rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT)})
    check("git runs with GIT_TERMINAL_PROMPT=0, so a credential prompt cannot block it",
          rc == 0 and os.path.exists(seen) and set(open(seen).read().split()) == {"0"}, (rc, out))
    t0 = time.time()
    rc, out, calls = f.dispatch(env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT),
                                     "GIT_HANG": "1", "START_PM_TIMEOUT": "2"})
    check("a git call past the timeout refuses cleanly",
          rc == 1 and "did not finish in 2 s" in out and time.time() - t0 < 20, (rc, out))


def test_dry_run(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch("--dry-run")
    check("dry-run exits 0 without calling orca", rc == 0 and not calls, (rc, calls))
    check("dry-run prints the Orca commands", "DRY" in out and "worktree create" in out
          and "worker-start" in out, out)
    check("dry-run's worker-start line names the spec file",
          f"--spec-file {f.path('spec-lane-1.md')} " in out, out)
    check("dry-run keeps the spec file", os.path.exists(f.path("spec-lane-1.md")), out)
    check("dry-run writes no trust entry", not os.path.exists(os.path.join(f.home, ".claude.json")), out)


def test_keep_open(tmp):
    f = Fixture(tmp)
    env = {"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT)}
    rc, out, calls = f.dispatch("--keep-open", env=env)
    start = [c for c in calls if c.startswith("orchestration worker-start")]
    check("--keep-open reaches worker-start",
          rc == 0 and start and "--keep-open" in start[0], (rc, start, out))
    rc, out, calls = f.dispatch(env=env)
    start = [c for c in calls if c.startswith("orchestration worker-start")]
    check("a ship lane starts without --keep-open",
          rc == 0 and start and "--keep-open" not in start[0], (rc, start, out))


def test_retry_of(tmp):
    f = Fixture(tmp)
    os.makedirs(f.wt)
    subprocess.run(["git", "-C", f.repo, "remote", "set-url", "origin", f.path("gone.git")],
                   check=True)  # a retry fetches nothing, so an unreachable origin must not matter
    env = {"ORCA_SCREEN": f.screen(*PROMPT), "ORCA_NEW_TERM": "term_retry"}
    rc, out, calls = f.cli(["--job", "build", "--run", "run_1", "--retry-of", "ctx_old",
                            "--task", "task_1", "--worktree", f.wt], env=env)
    create = [c for c in calls if c.startswith("terminal create")]
    start = [c for c in calls if c.startswith("orchestration worker-start")]
    check("a retry opens a terminal in the existing worktree",
          rc == 0 and create and f"path:{f.wt}" in create[0], (rc, calls, out))
    check("a retry creates no worktree and fetches nothing",
          not any(c.startswith("worktree create") for c in calls) and "base origin/" not in out,
          (calls, out))
    check("a retry launches the job's line through terminal create",
          create and "--command" in create[0] and "builder-m" in create[0], calls)
    check("a retry types into no terminal", not any(c.startswith("terminal send") for c in calls), calls)
    check("a retry worker-start names the Task, the failed dispatch and the new terminal",
          start and "--task task_1" in start[0] and "--retry-of ctx_old" in start[0]
          and "--terminal term_retry" in start[0] and "--run run_1" in start[0], (start, out))
    check("a retry sends no spec file", start and "--spec-file" not in start[0], start)


def test_retry_refusal(tmp):
    f = Fixture(tmp)
    env = {"ORCA_SCREEN": f.screen(*PROMPT)}
    rc, out, calls = f.cli(["--job", "build", "--run", "run_1", "--retry-of", "ctx_old",
                            "--worktree", f.wt], env=env)
    check("--retry-of without --task refuses before any call",
          rc != 0 and "--task" in out and not calls, (rc, calls, out))
    rc, out, calls = f.cli(["--job", "build", "--run", "run_1", "--retry-of", "ctx_old",
                            "--task", "task_1"], env=env)
    check("--retry-of without --worktree refuses before any call",
          rc != 0 and "--worktree" in out and not calls, (rc, calls, out))
    rc, out, calls = f.cli(["--job", "build", "--run", "run_1", "--retry-of", "ctx_old",
                            "--task", "task_1", "--worktree", f.path("missing")], env=env)
    check("a retry on a missing worktree refuses before any call",
          rc != 0 and "not a directory" in out and not calls, (rc, calls, out))


def test_parallel_trust(tmp):
    f = Fixture(tmp)
    cfg = os.path.join(f.home, ".claude.json")
    with open(cfg, "w") as h:  # a big file widens the read-modify-write so the unsynchronized race shows
        json.dump({"projects": {f"/seed/{i}": {"hasTrustDialogAccepted": True} for i in range(20000)}}, h)
    lanes, procs = [], []
    for i in range(8):
        spec = f.path(f"spec-par-{i}.md")  # one spec file per lane, as the PM writes them
        f.write(f"spec-par-{i}.md", "TICKET: inline\nSTEPS: none - test\n")
        wt = os.path.join(tmp, "workspaces", f"par-{i}")
        # the fake worktree create adds it from the lane's own clone: a real worktree holds the scratch folder
        repo = os.path.join(tmp, "repos", f"repo-{i}")  # own clone: concurrent fetches cannot fight
        subprocess.run(["git", "clone", "-q", f.path("origin.git"), repo], check=True)
        terms = f.json(f"terms-{i}.json", {"ok": True, "result": {"terminals": [
            {"handle": f"term_{i}", "worktreePath": wt}]}})
        lanes.append(wt)
        procs.append(subprocess.Popen(
            [sys.executable, str(HERE / "dispatch.py"), "--name", f"par-{i}", "--repo", repo,
             "--base", "main", "--job", "build", "--run", "run_1", "--title", "t",
             "--spec-file", spec],
            env=f.env(ORCA_WT=wt, ORCA_REPO=repo, ORCA_TERMS=terms,
                      ORCA_LOG=f.path(f"calls-{i}.log"), ORCA_SCREEN=f.screen(*PROMPT)),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL))
    outs = [p.communicate()[0] for p in procs]
    projects = json.load(open(cfg)).get("projects", {})
    lost = [wt for wt in lanes if not projects.get(wt, {}).get("hasTrustDialogAccepted")]
    check("dispatches started together keep every lane's trust entry",
          all(p.returncode == 0 for p in procs) and not lost, (outs, lost))


GH = """#!/bin/sh
echo "gh $@" >> "$ORCA_LOG"
case "$1 $2" in
  "issue view") printf '%s\\n' "$GH_LABELS"; exit 0;;
  "issue edit")
    case "$*" in *--add-label*)
      [ -n "$GH_NO_LABEL" ] && [ ! -e "$GH_NO_LABEL" ] && { echo "could not add label: 'in-lane' not found"; exit 1; };;
    esac; exit 0;;
  "label create") : > "$GH_NO_LABEL"; exit 0;;
esac
exit 1
"""


def gh_fixture(f, **extra):
    f.write("bin/gh", GH)
    os.chmod(os.path.join(f.bindir, "gh"), 0o755)
    return {"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT), "GH_LABELS": "", **extra}


def test_issue_claim(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch("--issue", "7", env=gh_fixture(f, GH_LABELS="bug"))
    add = [i for i, c in enumerate(calls) if c == "gh issue edit 7 --add-label in-lane"]
    first_orca = next((i for i, c in enumerate(calls) if not c.startswith("gh ")), 99)
    check("--issue labels a free issue in-lane before any Orca call",
          rc == 0 and add and add[0] < first_orca and "claimed issue #7" in out, (rc, calls, out))


def test_issue_held(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch("--issue", "7", env=gh_fixture(f, GH_LABELS="bug\nin-lane"))
    check("an issue already in-lane refuses, no label change, no worktree",
          rc != 0 and "a lane already holds it" in out and calls == ["gh issue view 7 --json labels --jq .labels[].name"],
          (rc, calls, out))


def claim_record(f):
    d = os.path.join(f.home, ".local", "state", "start-pm", "claims")
    return [os.path.join(d, n) for n in os.listdir(d)] if os.path.isdir(d) else []


def test_issue_record(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch("--issue", "7", env=gh_fixture(f))
    recs = claim_record(f)
    rec = json.load(open(recs[0])) if recs else {}
    check("a claim records run and lane on this machine",
          rc == 0 and rec.get("run") == "run_1" and rec.get("name") == "lane-1" and rec.get("issue") == "7",
          (rc, recs, rec, out))
    for live, outcome, want in ((None, None, "no claim record"), ("live", "in_progress", "live lane lane-1"),
                                ("unverifiable", "in_progress", "still in progress"),
                                ("exited", "in_progress", "STALE claim"),
                                ("unverifiable", "failed", "STALE claim")):
        g = Fixture(os.path.join(tmp, f"{want.split()[0]}-{live}"))
        env = gh_fixture(g, GH_LABELS="in-lane")
        if live:
            os.makedirs(os.path.join(g.home, ".local", "state", "start-pm", "claims"))
            slug = "".join(c if c.isalnum() else "-" for c in os.path.realpath(g.repo)).strip("-")
            g.write(os.path.join(g.home, ".local/state/start-pm/claims", f"{slug}-7.json"),
                    json.dumps({"issue": "7", "run": "run_0", "name": "old-lane-7" if outcome == "failed" else "lane-1"}))
            env["ORCA_WORKERS"] = g.json("w.json", {"ok": True, "result": {"workers": [
                {"dispatchId": "ctx_h", "outcome": outcome, "liveness": live,
                 "workspace": "id::" + os.path.join(tmp, "workspaces", "old-lane-7" if outcome == "failed" else "lane-1")}]}})
        rc, out, calls = g.dispatch("--issue", "7", env=env)
        check(f"a held issue names its holder: {live} {want}",
              rc != 0 and want in out and ("STALE" in out) == want.startswith("STALE")
              and not any("worktree create" in c for c in calls), (rc, out))
    g = Fixture(os.path.join(tmp, "forgotten"))
    env = gh_fixture(g, GH_LABELS="in-lane")
    wt = os.path.join(g.home, "orca", "workspaces", "r", "lane-1")
    os.makedirs(wt)
    g.write(os.path.join(wt, ".git"), f"gitdir: {g.repo}/.git/worktrees/lane-1\n")
    os.makedirs(os.path.join(g.home, ".local", "state", "start-pm", "claims"))
    slug = "".join(c if c.isalnum() else "-" for c in os.path.realpath(g.repo)).strip("-")
    g.write(os.path.join(g.home, ".local/state/start-pm/claims", f"{slug}-7.json"),
            json.dumps({"issue": "7", "repo": g.repo, "run": "run_0", "name": "lane-1"}))
    env["ORCA_WORKERS"] = g.json("w.json", {"ok": True, "result": {"workers": []}})
    rc, out, calls = g.dispatch("--issue", "7", env=env)
    check("a claim whose run Orca forgot is not STALE while its worktree is on disk",
          rc != 0 and "STALE" not in out and wt in out, (rc, out))
    rc, out, calls = f.dispatch("--issue", "8", env=gh_fixture(f, ORCA_START_RC="1"))
    check("a failed worker-start keeps its claim record for a --retry-of",
          rc != 0 and any(r.endswith("-8.json") for r in claim_record(f)), (claim_record(f), out))


def test_issue_label_created(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch("--issue", "7", env=gh_fixture(f, GH_NO_LABEL=f.path("made")))
    check("the first claim in a repo creates the in-lane label, then adds it",
          rc == 0 and any(c.startswith("gh label create in-lane") for c in calls)
          and calls.count("gh issue edit 7 --add-label in-lane") == 2, (rc, calls, out))


def test_issue_released_on_refusal(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch("--issue", "7", env=gh_fixture(f, ORCA_START_RC="1"))
    check("a failed worker-start keeps the in-lane label and says who frees it",
          rc != 0 and "gh issue edit 7 --remove-label in-lane" not in calls and "lane_close.py frees it" in out,
          (rc, calls, out))
    rc, out, calls = f.dispatch(env=gh_fixture(f, ORCA_START_RC="1"))
    check("without --issue, no gh call is made", not any(c.startswith("gh ") for c in calls), calls)


def test_issue_dry_run(tmp):
    f = Fixture(tmp)
    rc, out, calls = f.dispatch("--issue", "7", "--dry-run", env=gh_fixture(f))
    check("--dry-run prints the claim and calls no gh", rc == 0 and "DRY gh issue edit 7 --add-label in-lane" in out
          and not calls, (rc, calls, out))


def test_overlap(tmp):
    """retro 2026-12-11: two lanes edited the same three files; the PM would override a bare refusal."""
    f = Fixture(tmp)
    spec = f.path("spec-ov.md")
    f.write("spec-ov.md", "TICKET: x\nSCOPE:\n- `src/a.go`\n- web/\n")
    workers = f.json("w.json", {"ok": True, "result": {"workers": [
        {"dispatchId": "ctx_live", "outcome": "in_progress", "workspace": "id::/ws/lane-0"},
        {"dispatchId": "ctx_done", "outcome": "completed", "workspace": "id::/ws/lane-9"}]}})
    f.write("brief.txt", "header\n=== TASK ===\nSCOPE:\n- src/a.go\n- web/app.vue\n\nCHECK: y\n")
    env = dict(ORCA_WORKERS=workers, ORCA_BRIEF=f.path("brief.txt"))
    rc, out, calls = f.dispatch(spec=spec, env=env)
    check("a SCOPE meeting a live lane's refuses, naming lane and paths, before any worktree",
          rc != 0 and "lane-0 (ctx_live): src/a.go web/app.vue" in out and "--allow-overlap" in out
          and not any("worktree create" in c for c in calls) and "brief --dispatch ctx_done" not in calls, out)
    other = f.path("other-lane")
    subprocess.run(["git", "init", "-q", other], check=True)
    subprocess.run(["git", "-C", other, "remote", "add", "origin", "https://example.com/o/other.git"], check=True)
    abroad = f.json("w2.json", {"ok": True, "result": {"workers": [
        {"dispatchId": "ctx_live", "outcome": "in_progress", "workspace": f"id::{other}"}]}})
    rc, out, calls = f.dispatch(spec=spec, env={**env, "ORCA_WORKERS": abroad, "ORCA_TERMS": f.terminals(),
                                                "ORCA_SCREEN": f.screen(*PROMPT)})
    check("the same folder names in another repo do not meet", "SCOPE meets" not in out
          and not any("brief --dispatch" in c for c in calls), out)
    sid = "s1"
    brief = os.path.join(f.home, ".local/state/start-pm/sessions", sid, "brief.md")
    os.makedirs(os.path.dirname(brief))
    open(brief, "w").write("name: t\nlaunch.build: hro\nlaunch.review: hro\nnote: route x - y\n")
    f.write("spec-ov.md", "TICKET: x\nSCOPE:\n- src/a.go\n")
    env.update(ORCA_TERMS=f.terminals(), ORCA_SCREEN=f.screen(*PROMPT), CLAUDE_CODE_SESSION_ID=sid)
    rc, out, calls = f.dispatch("--allow-overlap", "one release", spec=spec, env=env)
    check("--allow-overlap starts the lane and writes the reason to the brief",
          rc == 0 and "note: overlap lane-1 meets lane-0 (ctx_live): src/a.go - one release" in open(brief).read(),
          (rc, out, open(brief).read()))
    rc, out, calls = f.dispatch(spec=spec, env=env, job="review")
    check("a review lane edits nothing: its SCOPE meets nobody's", rc == 0 and "overlap" not in out, out)
    f.write("brief.txt", "=== TASK ===\nGOAL: review a1..b2 against the ticket. Edit nothing on the branch\nSCOPE:\n- src/a.go\n")
    rc, out, calls = f.dispatch(spec=spec, env=env)
    check("a live review lane blocks no builder", rc == 0 and "overlap" not in out, out)
    f.write("brief.txt", "=== TASK ===\nSCOPE:\n- docs/b.md\n")
    f.write("spec-ov.md", "TICKET: x\nSCOPE:\n- src/a.go\n")
    rc, out, calls = f.dispatch(spec=spec, env=env)
    check("disjoint SCOPEs start without a word", rc == 0 and "overlap" not in out, out)
    for label, change in (("worker-list", dict(ORCA_WORKERS=f.json("bad.json", {"ok": False}))),
                          ("a lane's brief", dict(ORCA_BRIEF=f.path("none.txt")))):
        f.write("none.txt", "no task here\n")
        rc, out, calls = f.dispatch(spec=spec, env={**env, **change})
        check(f"an overlap check that cannot read {label} says so and still starts",
              rc == 0 and "WARN overlap not checked" in out, (rc, out))


def test_ticket_note(tmp):
    """references/tracker.md decides which work gets an issue, so a free-text TICKET is a normal one."""
    f = Fixture(tmp)
    sid, spec = "s2", f.path("spec-t.md")
    brief = os.path.join(f.home, ".local/state/start-pm/sessions", sid, "brief.md")
    os.makedirs(os.path.dirname(brief))
    open(brief, "w").write("name: t\nlaunch.build: hro\nlaunch.review.risk: hro\nnote: route x - y\n")
    env = dict(ORCA_TERMS=f.terminals(), ORCA_SCREEN=f.screen(*PROMPT), CLAUDE_CODE_SESSION_ID=sid)
    f.write("spec-t.md", "TICKET: migrate the dashboard\nSTEPS: Call the Skill tool: x\n")
    rc, out, calls = f.dispatch(spec=spec, env=env)
    check("a free-text TICKET passes without a word",
          rc == 0 and "WARN" not in out and "note: ticket" not in open(brief).read(), (out, open(brief).read()))
    f.write("spec-t.md", "TICKET: https://github.com/o/r/issues/12\nSTEPS: none - test\n")
    rc, out, calls = f.dispatch(spec=spec, env=env)
    check("an issue link passes without a word", rc == 0 and "WARN" not in out and "note: ticket" not in open(brief).read(), out)
    f.write("spec-t.md", "TICKET: migrate the dashboard\n")
    rc, out, calls = f.dispatch(spec=spec, env=env)
    f.write("bare-review.md", "TICKET: inline\n")
    _, rev, _ = f.dispatch(spec=f.path("bare-review.md"), job="review.risk", env=env)
    check("a review spec that names no skill warns too", "WARN the spec names no skill" in rev, rev)
    check("a build spec that names no skill and no reason warns, and still starts",
          rc == 0 and "WARN the spec names no skill" in out, out)


def test_scratch_filled(tmp):
    f = Fixture(tmp)
    spec, got = f.path("spec-s.md"), f.path("sent.md")
    f.write("spec-s.md", "TICKET: x\nFILES: scratch goes under `{{SCRATCH}}/`, logs too: {{SCRATCH}}/log\n")
    rc, out, calls = f.dispatch(spec=spec, env={"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT),
                                                "ORCA_SPEC_COPY": got})
    sent = open(got).read() if os.path.exists(got) else ""
    m = re.search(r"under `([^`]+)/`", sent)
    check("{{SCRATCH}} becomes one absolute folder that exists, in every place",
          rc == 0 and "{{SCRATCH}}" not in sent and m and os.path.isabs(m.group(1))
          and os.path.isdir(m.group(1)) and sent.count(m.group(1)) >= 2, (rc, out, sent))
    check("the scratch folder is the worktree's own git path, outside its tree",
          m and m.group(1).endswith("start-pm") and not m.group(1).startswith(f.wt + os.sep), sent)


def test_lane_rules(tmp):
    f = Fixture(tmp)
    got = f.path("sent.md")
    env = {"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT), "ORCA_SPEC_COPY": got}
    f.write("spec-r.md", "TICKET: x\nGOAL: y\n")
    rc, out, calls = f.dispatch(spec=f.path("spec-r.md"), env=env)
    sent = open(got).read() if os.path.exists(got) else ""
    check("a spec without BAR: is sent with lane-rules.md appended, scratch filled",
          rc == 0 and sent.startswith("TICKET: x") and all(f"\n{k}:" in sent for k in
          ("BAR", "TALK", "WAITING", "STOPS", "FILES", "SHELL", "REPORT")) and "{{SCRATCH}}" not in sent, sent[:400])
    check("the PM's spec file is left as written", "BAR:" not in open(f.path("spec-r.md")).read()
          if os.path.exists(f.path("spec-r.md")) else True, out)
    f.write("spec-b.md", "TICKET: x\nBAR: my own bar\n")
    rc, out, calls = f.dispatch(spec=f.path("spec-b.md"), env=env)
    sent = open(got).read() if os.path.exists(got) else ""
    check("a spec with its own BAR: replaces that rule only, and still carries STOPS",
          rc == 0 and sent.startswith("TICKET: x\nBAR: my own bar\n") and sent.count("\nBAR:") == 1
          and all(sent.count(f"\n{k}:") == 1 for k in ("TALK", "WAITING", "STOPS", "FILES", "SHELL", "REPORT")), sent[:300])
    f.write("spec-b.md", "TICKET: x\nSTOPS: none\nREPORT: VERDICT only\n")
    rc, out, calls = f.dispatch(spec=f.path("spec-b.md"), env=env)
    sent = open(got).read() if os.path.exists(got) else ""
    check("a reviewer's own REPORT: is the only one, and no spec can drop the kit's STOPS",
          rc == 0 and sent.count("\nREPORT:") == 1 and "RESULT: <DONE" not in sent
          and "\nSTOPS: Ask the PM and wait before anything that reaches production" in sent, sent[-300:])


def test_load_gate(tmp):
    f = Fixture(tmp)
    got = f.path("sent.md")
    env = {"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT), "ORCA_SPEC_COPY": got}
    f.write("spec-g.md", "TICKET: x\n")
    machine = f.path("home/.claude/start-pm.md")
    before = open(machine).read()
    rc, out, calls = f.dispatch(spec=f.path("spec-g.md"), env=env)
    sent = open(got).read()
    check("no load.gate line: the lane queues through gate.py", rc == 0 and '/gate.py" --`' in sent, sent[-600:])
    f.write("home/.claude/start-pm.md", before + "\nload.gate: off\n")
    f.write("spec-g.md", "TICKET: x\n")
    rc, out, calls = f.dispatch(spec=f.path("spec-g.md"), env=env)
    check("load.gate: off leaves the GATE rule out", rc == 0 and "\nGATE:" not in open(got).read(), out)
    f.write("home/.claude/start-pm.md", before + "\nload.gate: no-such-queue --label {lane} --\n")
    rc, out, calls = f.dispatch(spec=f.path("spec-g.md"), env=env)
    sent = open(got).read()
    check("a load.gate program this machine does not have: a warning, and gate.py in its place",
          rc == 0 and "no-such-queue" not in sent and '/gate.py" --`' in sent and "`no-such-queue`" in out, out)
    f.write("bin/queue", "#!/bin/sh\n")
    os.chmod(f.path("bin/queue"), 0o755)
    f.write("home/.claude/start-pm.md", before + f'\nload.gate: SLOTS=2 "{f.path("bin/queue")}" --\n')
    rc, out, calls = f.dispatch(spec=f.path("spec-g.md"), env=env)
    check("a variable and a quoted path in front of the program do not hide it",
          rc == 0 and "`SLOTS=2 " in open(got).read(), out)
    f.write("home/.claude/start-pm.md", before + "\nload.gate: queue --label {lane} --\n")
    rc, out, calls = f.dispatch(spec=f.path("spec-g.md"), env=env)
    sent = open(got).read()
    check("a load.gate line reaches the lane with its own name in it",
          rc == 0 and sent.count("\nGATE:") == 1 and "`queue --label " in sent and "{lane}" not in sent, sent[-600:])
    check("the lane gets the full path of the watch script", '/watch.py"`' in sent and "{{WATCH}}" not in sent, sent[:400])


def test_settings_warning(tmp):
    f = Fixture(tmp)
    env = {"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT)}
    rc, out, calls = f.dispatch(env=env)
    check("a launch line without lane-settings.json warns and still starts", rc == 0 and "warning" in out, out)
    with open(os.path.join(f.home, ".claude", "start-pm.md"), "w") as h:
        h.write("launch.build: zsh -ic 'hro --model b --settings /k/start-pm/lane-settings.json'\n")
    rc, out, calls = f.dispatch(env=env)
    check("a launch line with it starts without the warning", rc == 0 and "warning" not in out, out)


def test_compact_window(tmp):
    f = Fixture(tmp)
    env = {"ORCA_TERMS": f.terminals(), "ORCA_SCREEN": f.screen(*PROMPT), "CLAUDE_CODE_SESSION_ID": "s1"}
    brief = os.path.join(f.home, ".local", "state", "start-pm", "sessions", "s1")
    logs = os.path.join(f.home, ".claude", "projects", "p")
    os.makedirs(brief)
    os.makedirs(logs)

    def sent(line, settings, model="claude-a"):
        with open(os.path.join(brief, "brief.md"), "w") as h:
            h.write(f"name: x\nlaunch.build: {line}\n")
        with open(os.path.join(f.home, ".claude", "settings.json"), "w") as h:
            h.write(settings)
        with open(os.path.join(logs, "s1.jsonl"), "w") as h:
            h.write('{"message":{"model":"claude-old"}}\n{"message":{"model":"%s"}}\n'
                    '{"message":{"model":"<synthetic>"}}\n' % model)
        rc, out, calls = f.dispatch(env=env)
        return out + "\n".join(c for c in calls if "terminal create" in c)

    var, other = "CLAUDE_CODE_AUTO_COMPACT_WINDOW=", "zsh -ic 'hro --model deep-m'"
    saved = '{"autoCompactWindow":300000,"modelSettings":{"claude-a":{"autoCompactWindow":%s}}}'
    for label, line, settings, want in (
            ("the number saved for the PM's model", other, saved % "500000", "500000; zsh"),
            ("`auto` saved for that model", other, saved % '"auto"', "400000; zsh"),
            ("no saved window", other, "{}", "400000; zsh"),
            ("broken settings", other, "{", "400000; zsh"),
            ("a size in the launch line wins", f"{var}200000 {other}", "{}", f" {var}200000 zsh")):
        got = sent(line, settings)
        good = "set " + var in got if sys.platform == "win32" and "export" not in want and line == other else var + want.replace(var, "").strip() in got
        check(f"compact window: {label}", good and got.count(var) == 1, got)
    check("compact window: another model's number is not used",
          var + "300000" in sent(other, saved % "500000", model="claude-b"))
    for line in ("hrc --model opus", "hrc"):
        check(f"compact window: `{line}` is left alone", var not in sent(line, "{}"))


for test in (test_compact_window, test_ticket_note, test_lane_rules, test_load_gate, test_scratch_filled, test_settings_warning, test_overlap, test_issue_claim, test_issue_held, test_issue_record, test_issue_label_created, test_issue_released_on_refusal,
             test_issue_dry_run, test_trust, test_home_config, test_spare_from_list, test_first_terminal, test_shell_refusal, test_windows_shell_refusal,
             test_dialog_refusal, test_menu_refusal, test_repo_permissions, test_trust_word_in_path, test_idle_failure, test_roles, test_unknown_job,
             test_missing_line, test_session_launch_line, test_fresh_base, test_fetch_failure, test_fetch_lock, test_spec_file, test_failed_start_keeps_spec,
             test_dry_run, test_keep_open, test_retry_of, test_retry_refusal, test_parallel_trust,
             test_stale_lock, test_git_bounded):
    with tempfile.TemporaryDirectory() as tmp:
        test(tmp)

sys.exit(1 if fails else 0)
