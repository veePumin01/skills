#!/usr/bin/env python3
"""Can this session close? Work still open, read from live state: python3 closing.py [brief.md]
Read-only. Without a path it reads this session's brief. It prints one line per open item:
  WAITS    an `open:` line: a decision, follow-up or key rotation, and on whom
  TICKET   a `ticket:` line not merged, done, closed or dropped, or one that still says it waits;
           it adds what GitHub says of its PR, and an id that several ticket lines share
  SETTLE   such a ticket whose every PR is merged or closed on GitHub: write it done, or what it still waits for
  CLAIM    a ticket written as settled whose PR GitHub does not show as merged or closed
  MAIL     messages of the run nobody has read (peeked at, so they stay unread)
  LEFT     what leftovers.py finds on this machine: lanes, worktrees, claims, processes, files;
           several files of this session's own folder are one line
  UNKNOWN  a source that did not answer: never read it as "nothing open"
The last line is `close=yes`, or `close=no open=<n> unknown=<n> (<n per kind>)` with exit 1. What no script can see is the
checklist in skills/open/SKILL.md.
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import messages, trim_brief  # noqa: E402  one reader for mail, one rule for "settled"

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass


def call(*cmd, cwd=None):
    """(exit code, stdout) of a read-only command; 127 when it could not run."""
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        return r.returncode, r.stdout
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""


def field(text, key):
    m = re.search(rf"(?m)^{key}:[ \t]*(\S+)", text)
    return m.group(1) if m else ""


def prs_in(line):
    return [n.lstrip("#") for n in trim_brief.PR.findall(line)]


def work(text):
    """[(kind, line)] the brief itself shows as open, and [(PR number, line)] of settled tickets to check on GitHub."""
    out, claims = [], []
    ids = [l.split()[1] for l in text.splitlines() if l.startswith("ticket:") and len(l.split()) > 1]
    for line in text.splitlines():
        kind, _, rest = line.partition(":")
        if kind == "open":
            out.append(("WAITS", rest.strip()))
        elif kind == "ticket":
            if trim_brief.settled(line):
                claims += [(n, rest.strip()) for n in prs_in(line)]
            else:
                n = ids.count((rest.split() or [""])[0])
                out.append(("TICKET", rest.strip() + (f" (id on {n} ticket lines: keep one)" if n > 1 else "")))
    return out, claims


def main(argv):
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if not argv and not sid:
        sys.exit("closing: no brief path, and no CLAUDE_CODE_SESSION_ID to find this session's")
    brief = argv[0] if argv else os.path.join(os.path.expanduser("~"), ".local/state/start-pm/sessions", sid, "brief.md")
    try:
        with open(brief, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError as e:
        sys.exit(f"closing: cannot read {brief}: {e.strerror}")
    items, claims = work(text)
    unknown = []
    repo, run = field(text, "repo"), field(text, "run")
    prs = {}  # number: (state, "owner/repo#n"), named in full because a ticket may mean a PR of another repo
    for n in dict.fromkeys([n for n, _ in claims] + [n for kind, l in items if kind == "TICKET" for n in prs_in(l)]):
        at, _, num = n.rpartition("#")  # `owner/repo#n` is asked in that repo, a bare number in the brief's own
        rc, out = call("gh", "pr", "view", num, *(("-R", at) if at else ()), "--json", "state,url", "--jq", '.state + " " + .url', cwd=repo or None)
        state, _, url = out.strip().partition(" ")
        prs[n] = ("", "") if rc else (state, "/".join(url.split("/")[-4:-2]) + f"#{num}")
        if rc:
            unknown.append(f"PR {n if at else '#' + n}: gh did not answer")
    # a merged PR does not settle its ticket: it may still wait for production
    landed = lambda l: (ns := prs_in(l)) and all(prs[n][0] in ("MERGED", "CLOSED") for n in ns)  # noqa: E731
    items = [("SETTLE" if landed(l) else kind, l + "".join(f" ({prs[n][1]} is {prs[n][0]} on GitHub)" for n in dict.fromkeys(prs_in(l)) if prs[n][0]))
             if kind == "TICKET" else (kind, l) for kind, l in items]
    for n, line in claims:
        if prs[n][0] and prs[n][0] not in ("MERGED", "CLOSED"):
            items.append(("CLAIM", f"{prs[n][1]} is {prs[n][0]} on GitHub: {line}"))
    if run:
        rc, out = call(messages.ORCA, "orchestration", "check", "--run", run, "--peek", "--json")
        got = messages.parse(out).get("result") if not rc else None
        if not isinstance(got, dict):
            unknown.append(f"mail of {run}: orca did not answer")
        for m in (got or {}).get("messages") or []:
            items.append(("MAIL", f"{m.get('id')} {m.get('type')} from={m.get('from')} {m.get('subject') or ''}".rstrip()))
    for kind, what in items:
        print(kind, what)
    left = 0
    if run:
        rc, out = call(sys.executable, os.path.join(HERE, "leftovers.py"), "--run", run)
        m = re.search(r"(?m)^left=(\d+)", out)
        left = int(m.group(1)) if m else 0
        own = [l for l in out.splitlines() if l.startswith("LEFT state ")]
        if len(own) > 1:
            out = "\n".join(l for l in out.splitlines() if l not in own)
            print(f"LEFT state {len(own)} files in this session's folder -> leftovers.py --run {run} names each")
            left -= len(own) - 1
        print(out.rstrip())
        if rc not in (0, 1) or not m:
            unknown.append("leftovers.py did not finish")
    for u in unknown:
        print("UNKNOWN", u)
    n = len(items) + left
    kinds = [k for k, _ in items] + ["LEFT"] * left
    by = ", ".join(f"{k} {kinds.count(k)}" for k in dict.fromkeys(kinds))
    print("close=yes" if not n and not unknown else f"close=no open={n} unknown={len(unknown)}" + (f" ({by})" if by else ""))
    return 1 if n or unknown else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
