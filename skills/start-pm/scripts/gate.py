#!/usr/bin/env python3
"""Run one heavy command when this machine has a free slot, so lanes do not run their suites all at once.

    gate.py [--slots N] -- <command> [args...]

Waits as long as it takes, then runs the command and passes on its exit code. Slots default to one per
four CPU cores, 1 to 4. A slot is a file lock, which the system frees when this process ends, killed included.
"""
import argparse, os, shutil, signal, subprocess, sys, time

DIR = os.path.join(os.environ.get("START_PM_HOME") or os.path.expanduser("~"), ".local", "state", "start-pm", "gate")


def lock(f):
    try:
        import fcntl
    except ImportError:  # Windows
        import msvcrt
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)


def take(slots):
    for n in range(slots):
        f = open(os.path.join(DIR, f"slot-{n}"), "a+")
        f.seek(0)  # Windows locks the byte at the file position
        try:
            lock(f)
            return f
        except OSError:
            f.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--slots", type=int, default=min(4, (os.cpu_count() or 4) // 4))
    ap.add_argument("command", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    cmd = a.command[1:] if a.command[:1] == ["--"] else a.command
    if not cmd:
        ap.error("no command given")
    held = None  # the open file is the slot
    if not os.environ.get("START_PM_GATED"):  # a gated script that calls the gate again would wait for itself
        os.makedirs(DIR, exist_ok=True)
        told = False
        while not (held := take(max(1, a.slots))):
            if not told:
                print("gate: waiting for a free slot", file=sys.stderr, flush=True)
                told = True
            time.sleep(1)
        if told:
            print("gate: running", file=sys.stderr, flush=True)
    try:
        p = subprocess.Popen([shutil.which(cmd[0]) or cmd[0], *cmd[1:]], env={**os.environ, "START_PM_GATED": "1"})
    except OSError as e:
        print(f"gate: cannot run {cmd[0]}: {e.strerror}", file=sys.stderr)
        return 127
    signal.signal(signal.SIGTERM, lambda *_: p.terminate())
    while True:
        try:
            code = p.wait()
            return 128 - code if code < 0 else code
        except KeyboardInterrupt:  # the command got the same Ctrl-C; its exit code follows
            pass


if __name__ == "__main__":
    sys.exit(main())
