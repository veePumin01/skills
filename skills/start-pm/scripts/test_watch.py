"""watch.py: wakes on a silent run, a long wait in the queue and a long run; stays quiet on a busy one; stops nothing."""
import os, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
WATCH = [sys.executable, os.path.join(HERE, "watch.py")]
fails = 0


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"\n{detail}"))


def watch(*args):
    return subprocess.run([*WATCH, "--tick", "0.5", *map(str, args)], capture_output=True, text=True, timeout=60).stdout


if os.name == "nt":
    check("Windows: wakes after --long", "minutes have passed" in watch("--long", 1))
    sys.exit(1 if fails else 0)

py = [sys.executable, "-c"]
BUSY = "import time\nend = time.time() + {}\nwhile time.time() < end: pass"
runs = []


def start(cmd, **kw):
    runs.append(subprocess.Popen(cmd, **kw))
    return runs[-1]


try:
    silent = start(py + ["import time; time.sleep(60)"])
    time.sleep(1)
    out = watch(silent.pid, "--idle", 3)
    check("a silent run wakes the agent", "next to no CPU" in out and f"watch.py {silent.pid}" in out, out)
    check("the silent run still runs", silent.poll() is None)
    out = watch(silent.pid, "--long", 2)
    check("a long run wakes the agent once", "has run" in out, out)

    # a shell around it, as an agent's own command has: the CPU of a child counts
    busy = start(["sh", "-c", '"$0" -c "$1"; true', sys.executable, BUSY.format(9)])
    # the test must reap it, or it stays a zombie that still answers a signal; an agent reaps its own runs
    seen = start([*WATCH, "--tick", "0.5", "--idle", "3", str(busy.pid)], stdout=subprocess.PIPE, text=True)
    busy.wait(60)
    out = seen.communicate(timeout=60)[0]
    check("a busy run never wakes it, its end does", out.strip() == f"every watched run has ended: pid {busy.pid}", out)

    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "START_PM_HOME": tmp}
        env.pop("START_PM_GATED", None)
        gate = [sys.executable, os.path.join(HERE, "gate.py"), "--slots", "1", "--"]
        first = start(gate + py + ["print('up', flush=True); import time; time.sleep(60)"], env=env,
                      stdout=subprocess.PIPE, text=True)
        first.stdout.readline()
        second = start(gate + py + ["pass"], env=env, stderr=subprocess.DEVNULL)
        time.sleep(1)
        out = watch(second.pid, "--idle", 1, "--queue", 4)
        check("a wait in the queue is not a silent run, and has its own limit", "slot in the queue" in out, out)
        first.terminate()
        first.wait(10)
        second.wait(10)

        # a queue that starts short probes of its own still waits, though its processes change
        probe = os.path.join(tmp, "gate")
        with open(probe, "w") as f:
            f.write("import subprocess, time\nwhile True:\n    subprocess.run(['sleep', '0.7'])\n    time.sleep(0.2)\n")
        third = start([sys.executable, probe, "--", "make"])
        time.sleep(1)
        out = watch(third.pid, "--queue", 3)
        check("a queue that probes the machine still counts as a wait", "slot in the queue" in out, out)

    def agent(beside):
        """An agent that starts `beside` and a watch from one message, each in its own shell; its pid comes first."""
        line = f"sh -c '{beside}; true' \"$1\" \"$2\" & echo $!; sh -c '\"$0\" \"$1\" --tick 0.5 --idle 2; true' \"$1\" \"$2\""
        return subprocess.run(["sh", "-c", line, "agent", sys.executable, WATCH[1]], stdout=subprocess.PIPE, text=True,
                              timeout=60).stdout

    out = agent(': edits /watch.py; "$0" -c "import time; time.sleep(8)"')
    check("without a pid it finds what the agent started beside it", f"LOOK: pid {out.split()[0]} " in out, out)
    out = agent(f'"$0" "$1" --tick 0.5 --idle 5 {silent.pid} >/dev/null')
    check("another watch is not a run to watch", "no run to watch" in out, out)
    out = watch(silent.pid + 10 ** 7)
    check("a pid that is gone is said", "no run to watch" in out, out)
finally:
    for p in runs:
        if p.poll() is None:
            p.kill()
            p.wait()

sys.exit(1 if fails else 0)
