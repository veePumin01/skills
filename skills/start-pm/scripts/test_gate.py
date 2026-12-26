"""gate.py: one slot runs one command at a time, exit codes pass through, a killed holder frees its slot."""
import os, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
fails = 0


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"\n{detail}"))


with tempfile.TemporaryDirectory() as tmp:
    env = {**os.environ, "START_PM_HOME": tmp}
    env.pop("START_PM_GATED", None)
    gate = [sys.executable, os.path.join(HERE, "gate.py"), "--slots", "1", "--"]
    py = [sys.executable, "-c"]

    def start(code):
        return subprocess.Popen(gate + py + [code], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    span = "import time; print(time.time(), flush=True); time.sleep(1); print(time.time())"
    runs = [start(span) for _ in range(2)]
    outs = [p.communicate(timeout=60) for p in runs]
    (a, b), (c, d) = sorted([float(x) for x in o.split()] for o, _ in outs)
    check("two commands on one slot never overlap", c >= b, outs)
    check("the one that waits says so", sum("waiting" in e for _, e in outs) == 1, outs)
    check("the exit code passes through", start("raise SystemExit(7)").wait(60) == 7)
    rc = subprocess.run(gate + ["no-such-command-x"], env=env, capture_output=True).returncode
    check("a command that does not exist exits 127", rc == 127, rc)
    nested = subprocess.run(gate + gate + py + ["raise SystemExit(5)"], env=env, timeout=60).returncode
    check("a gated script may call the gate again", nested == 5, nested)
    holder = start("import time; print('up', flush=True); time.sleep(5)")
    holder.stdout.readline()
    holder.kill()
    holder.wait()
    t = time.time()
    check("a killed holder frees its slot", start("pass").wait(60) == 0 and time.time() - t < 4, time.time() - t)
    if os.name != "nt":
        p = start("import time; print('up', flush=True); time.sleep(30)")
        p.stdout.readline()
        p.terminate()
        check("SIGTERM stops the command too, exit 143", p.wait(10) == 143, p.returncode)

sys.exit(1 if fails else 0)
