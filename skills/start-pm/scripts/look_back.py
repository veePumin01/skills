#!/usr/bin/env python3
"""What the PM sessions of the last days cost and where they looped: python3 look_back.py [--days 14] [--session <id>]

Reads the briefs and done.md files under ~/.local/state/start-pm/sessions and prints; it writes nothing. The sweep
clears idle sessions after 7 to 30 days, so older work is not in the numbers."""
import argparse, collections, glob, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trim_brief  # noqa: E402  one rule for "settled"

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--days", type=float, default=14)
p.add_argument("--session", default="", help="only sessions whose id starts with this")
p.add_argument("--home", default=os.path.expanduser("~"), help=argparse.SUPPRESS)
a = p.parse_args()
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CAUSES = ("edge", "fix-made", "docs", "test", "spec")  # SKILL.md § 4
tickets, past, lanes, read = {}, [], [], 0
sha = lambda l: re.search(r"\bsha=(\S*)|$", l)[1]  # noqa: E731
folders = glob.glob(os.path.join(a.home, ".local/state/start-pm/sessions", a.session + "*"))
for folder in sorted(folders, key=os.path.getmtime):  # a ticket handed on is read in its last session last
    notes = [n for n in (os.path.join(folder, "done.md"), os.path.join(folder, "brief.md")) if os.path.isfile(n)]
    if not notes or time.time() - max(map(os.path.getmtime, notes)) > a.days * 86400:
        continue
    read += 1
    lines = [l.strip() for n in notes for l in open(n, encoding="utf-8", errors="replace")]
    repo = next((os.path.basename(l[5:].strip().rstrip("/\\")) for l in lines if l.startswith("repo:")), "?")
    for l in lines:
        if l.startswith("ticket:") and len(l.split()) > 1:
            k = repo, l.split()[1]
            if k in tickets and trim_brief.settled(tickets[k]) and sha(tickets[k]) != sha(l):
                past.append((k, tickets[k]))  # a later wave uses the id again
            tickets[k] = l  # the brief is read last: its line is the newest
        elif m := re.match(r"lane: (tokens|tools) (\S+): (.*)", l):
            lanes.append(m.groups())

print(f"{read} sessions touched in {a.days:g} days, {len(tickets) + len(past)} tickets")
repos = collections.defaultdict(lambda: [0, 0, 0, 0, 0, collections.Counter()])
for (repo, _), l in [*past, *tickets.items()]:
    r = repos[repo]
    m = re.search(r"\bfixes=(\d+)(?:\(([^)]*)\))?", l)
    if not m:
        continue
    n = int(m.group(1))
    r[0] += 1
    r[1] += n > 0
    r[2] += n
    r[3] += "cut=1" in l
    r[4] += sum(map(int, re.findall(r"\bescaped=(\d+)", l)))
    said = [c.strip() for c in (m.group(2) or "").split(",") if c.strip()]
    known = [c for c in said if c in CAUSES]
    r[5].update(known + ["other"] * min(len(said) - len(known), max(0, n - len(known))))
for repo, (n, fixed, rounds, cut, escaped, causes) in sorted(repos.items(), key=lambda kv: -kv[1][2]):
    if n:
        why = ", ".join(f"{c} {k}" for c, k in causes.most_common()) or "none written"
        print(f"fixes {repo}: {fixed} of {n} tickets, {rounds} rounds ({why}), cut {cut}, escaped {escaped}")

cost = [(sum(int(x) for x in re.findall(r"\b(?:in|cache_write|cache_read)=(\d+)", v)), name, v)
        for kind, name, v in lanes if kind == "tokens"]
print(f"{len(cost)} closed lanes with tokens, {sum(c[0] for c in cost) / 1e6:.0f}M read")
for total, name, v in sorted(cost, reverse=True)[:5]:
    turns = re.search(r"\bturns=(\d+)", v)
    print(f"  {total / 1e6:.0f}M {name}" + (f", {turns.group(1)} turns" if turns else ""))
tools = collections.defaultdict(lambda: [0, 0])
for kind, _, v in lanes:
    for name, calls, secs in re.findall(r"(\S+)=(\d+)/(\d+)s", v) if kind == "tools" else ():
        tools[name][0] += int(calls)
        tools[name][1] += int(secs)
for name, (calls, secs) in sorted(tools.items(), key=lambda kv: -kv[1][1])[:6]:
    print(f"tool {name}: {calls} calls, {secs} s, {secs / calls:.1f} s each")
