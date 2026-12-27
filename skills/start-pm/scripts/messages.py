#!/usr/bin/env python3
"""Read Orca orchestration messages in one shape: python3 messages.py [orca orchestration check args...]
Runs `orca orchestration check <args> --json` and prints, per message:
  <id> <type> from=<sender> <subject, or the body's first line when there is none>
  then the body, indented. Keepalive lines (`--wait`) and other non-JSON output are skipped.
A read hands out one batch, so it reads on until the mail is empty: one call shows all that waits. `--peek` and
`--all` mark nothing read, so they read once. Prints `none` when no message came. When orca fails, or its answer holds no message list, exits non-zero:
a read that failed is never `none`.
"""
import json, os, subprocess, sys

ORCA = os.environ.get("ORCA_CLI_COMMAND", "orca")


def parse(out):
    """The last JSON object on stdout holding a result; keepalive and text lines are not it."""
    for line in reversed(out.strip().splitlines() or [""]):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict) and "result" in d:
            return d
    try:
        return json.loads(out)  # one pretty-printed document
    except ValueError:
        return {}


def show(d, first=True):
    """Print the batch; how many messages it held."""
    msgs = (d.get("result") or {}).get("messages")
    if d.get("ok") is False or not isinstance(msgs, list):
        sys.exit(f"messages: orca answered without a message list: {json.dumps(d)[:300]}")
    if not msgs and first:
        print("none")
    for m in msgs:
        body = (m.get("body") or "").strip()
        subject = m.get("subject") or (body.splitlines() or [""])[0][:100]
        print(f"{m.get('id')} {m.get('type')} from={m.get('from')} {subject}")
        for line in body.splitlines():
            print("  " + line)
    sys.stdout.flush()  # a read message is not handed out again: show it before the next read can fail
    return len(msgs)


def later(args):
    """The arguments of every read after the first: what waits, or names one batch, belongs to the first alone."""
    out, skip = [], False
    for x in args:
        if skip:
            skip = False
        elif x in ("--timeout-ms", "--ack", "--retry-request"):
            skip = True
        elif x != "--wait" and not x.startswith(("--timeout-ms=", "--ack=", "--retry-request=")):
            out.append(x)
    return out


def read(args, first=True):
    r = subprocess.run([ORCA, "orchestration", "check", *args, "--json"], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"messages: orca exited {r.returncode}: {(r.stdout + r.stderr).strip()[:300]}")
    return show(parse(r.stdout), first)


if __name__ == "__main__":
    args = [x for x in sys.argv[1:] if x != "--json"]
    got = read(args)
    if not {"--peek", "--all"} & set(args):
        while got:
            got = read(later(args), first=False)
