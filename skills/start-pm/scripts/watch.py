#!/usr/bin/env python3
"""Wake the agent when a long background run looks stuck. It never stops the run.

    watch.py [pid ...]

Start it in the background, in the same message as the run: without a pid it watches what the same agent
started within a minute of it. Subagents share one process, so there it may also see another's run.
It ends, which wakes the agent, when a run
  - used next to no CPU and started no process for 5 minutes (--idle)
  - waited 20 minutes for a slot in the queue (--queue)
  - ran for 30 minutes, the wait in the queue not counted (--long)
or when every run has ended. A wake is a question, not a verdict: the line says what it saw.
Windows has no `ps`, so there it only wakes after --long.
"""
import argparse, os, re, subprocess, sys, time

# shortcut: a queue command without the word "gate" counts as idle, so it wakes after --idle; add its name here
GATE = re.compile(r"\bgate\b.* -- ")
SHELL = re.compile(r"\S*\b(ba|z|da)?sh\s")
BUSY = 0.02  # CPU seconds per second: a waiter in the queue uses 0.01, the least busy real run seen 0.09


def seconds(t):
    """ps time, [[dd-]hh:]mm:ss[.cc], in seconds."""
    days, _, rest = t.rpartition("-")
    n = 0.0
    for part in rest.split(":"):
        n = n * 60 + float(part)
    return n + int(days or 0) * 86400


def snap():
    """{pid: (parent, age, cpu, command)}"""
    out = subprocess.run(["ps", "-axww", "-o", "pid=,ppid=,etime=,time=,command="], capture_output=True, text=True,
                         encoding="utf-8", errors="replace").stdout
    rows = (line.split(None, 4) for line in out.splitlines())
    return {int(r[0]): (int(r[1]), seconds(r[2]), seconds(r[3]), r[4]) for r in rows if len(r) == 5}


def tree(ps, root):
    ids = [root]
    for i in ids:
        ids += [p for p, r in ps.items() if r[0] == i]
    return ids


def watcher(ps, root):
    """Another watch, not a run whose shell line only mentions one."""
    return any("/watch.py" in ps[i][3] and not SHELL.match(ps[i][3]) for i in tree(ps, root))


def beside(ps, young):
    """What this agent started with us: young children of our parent, or of its parent when a shell runs us."""
    me = os.getpid()
    for _ in range(2):
        parent = ps[me][0] if me in ps else 0
        found = [p for p, r in ps.items() if r[0] == parent > 1 and p != me and r[1] <= young and not watcher(ps, p)]
        if found:
            return found
        me = parent
    return []


def waits(ps, ids):
    """The queue command has no child yet, or only a short probe of its own."""
    gate = next((i for i in ids if GATE.search(ps[i][3]) and not SHELL.match(ps[i][3])), None)
    return gate is not None and all(r[1] < 10 for r in ps.values() if r[0] == gate)


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pid", type=int, nargs="*")
    ap.add_argument("--idle", type=float, default=300)
    ap.add_argument("--queue", type=float, default=1200)
    ap.add_argument("--long", type=float, default=1800)
    ap.add_argument("--tick", type=float, default=30, help="seconds between two looks")
    a = ap.parse_args()
    if os.name == "nt":
        time.sleep(a.long)
        print(f"{a.long / 60:.0f} minutes have passed: if the run is still going, look at its output once")
        return
    roots = a.pid
    if not roots:
        time.sleep(min(a.tick, 10))  # a run from the same message may start after us; a quick one is gone by now
        roots = beside(snap(), 60 + min(a.tick, 10))
    state, last = {}, time.monotonic()
    while roots := [p for p in roots if alive(p)]:
        ps, now = snap(), time.monotonic()
        step, last = now - last, now
        for root in roots:
            if root not in ps:
                continue
            ids = tree(ps, root)
            cpu = sum(ps[i][2] for i in ids)
            s = state.setdefault(root, {"queue": 0, "run": 0, "ids": ids, "cpu": cpu, "at": now})
            queued = waits(ps, ids)
            s["queue" if queued else "run"] += step
            if queued or ids != s["ids"] or cpu - s["cpu"] >= BUSY * a.idle:
                s.update(ids=ids, cpu=cpu, at=now)
            why = (f"waited {s['queue'] / 60:.0f} min for a slot in the queue" if s["queue"] >= a.queue else
                   f"next to no CPU for {(now - s['at']) / 60:.0f} min" if now - s["at"] >= a.idle else
                   f"has run {s['run'] / 60:.0f} min since this watch began" if s["run"] >= a.long else "")
            if why:
                print(f"LOOK: pid {root} is still running: {why}. Nothing was stopped.")
                for i in ids[-5:]:
                    print(f"  {i} age {ps[i][1] / 60:.0f} min, cpu {ps[i][2]:.0f} s: {ps[i][3][:160]}")
                print(f"To go on watching it: watch.py {root}. Another agent's run: leave it, and watch yours by its pid.")
                return
        end = now + a.tick
        while time.monotonic() < end and any(map(alive, roots)):
            time.sleep(min(1, a.tick))
    print(f"every watched run has ended: pid {', '.join(map(str, state))}" if state else "no run to watch: it ended already, or give its pid")


if __name__ == "__main__":
    sys.exit(main())
