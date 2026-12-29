#!/usr/bin/env python3
"""What the PM sessions of the last days cost and where they looped:
python3 look_back.py [--days 14] [--session <id>]

Reads the briefs and done.md files under ~/.local/state/start-pm/sessions, and those sessions' transcripts under
~/.claude/projects, and prints. Nothing is changed on its own: a NOTED line is what a PM wrote in `note: skill:`, a
SUGGEST line a pattern to look into, a WEEK line the counts of the sessions that ended in that week, and the operator
decides.
  --save                          keep one short line of counts and skill notes per session in ~/.local/state/start-pm/learn.jsonl, since
                                  the sweep clears idle sessions after 7 to 30 days (sweep_husks.py --finish runs it)
  --declined <key>                the operator said no: hide that SUGGEST for 30 days
The file holds counts and those notes, never a transcript, and drops its oldest lines at 100 KB. Delete it any time: only the older WEEK lines are lost."""
import argparse, collections, datetime, glob, json, os, re, statistics, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trim_brief  # noqa: E402  one rule for "settled"

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--days", type=float, default=14)
p.add_argument("--session", default="", help="only sessions whose id starts with this")
p.add_argument("--save", action="store_true")
p.add_argument("--declined", metavar="KEY", help="the key of a SUGGEST line")
p.add_argument("--home", default=os.path.expanduser("~"), help=argparse.SUPPRESS)
a = p.parse_args()
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CAUSES = ("edge", "fix-made", "docs", "test", "spec")  # SKILL.md § 4
LEDGER = os.path.join(a.home, ".local/state/start-pm/learn.jsonl")
MAX_LEDGER, MAX_NOTES = 100_000, 40  # bytes; declined lines
tickets, past, lanes, read, rows = {}, [], [], 0, {}
pm = collections.Counter()
day = lambda t: datetime.date.fromtimestamp(t).isoformat()  # noqa: E731


def transcript(path):
    """Counts of one PM transcript: requests, tokens read, tool messages, and wakes by a finished background command;
    and the day it began."""
    seen, calls, started, began, n = {}, collections.defaultdict(set), set(), None, collections.Counter()
    for l in open(path, encoding="utf-8", errors="replace"):
        try:
            d = json.loads(l)
        except ValueError:
            continue
        m = d.get("message") if isinstance(d, dict) else None
        began = began or (isinstance(d, dict) and str(d.get("timestamp") or "")[:10]) or None
        if isinstance(m, dict) and d.get("type") == "assistant":
            u = m.get("usage") or {}
            seen[m.get("id")] = sum(u.get(k) or 0 for k in
                                    ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
            for x in m.get("content") or []:
                if isinstance(x, dict) and x.get("type") == "tool_use":
                    calls[m.get("id")].add(x.get("id"))
                    if x.get("name") == "Bash" and (x.get("input") or {}).get("run_in_background"):
                        started.add(x.get("id"))
        elif "<task-notification>" in l:  # logged more than once: each command counts at its first notice
            done = started & set(re.findall(r"<tool-use-id>(\w+)</tool-use-id>", l))
            n["wakes"] += len(done)
            started -= done
    n.update(requests=len(seen), read=sum(seen.values()), calling=len(calls),
             single=sum(len(c) == 1 for c in calls.values()))
    return n, began


sha = lambda l: re.search(r"\bsha=(\S*)|$", l)[1]  # noqa: E731
folders = glob.glob(os.path.join(a.home, ".local/state/start-pm/sessions", a.session + "*"))
for folder in sorted(folders, key=os.path.getmtime):  # a ticket handed on is read in its last session last
    notes = [n for n in (os.path.join(folder, "done.md"), os.path.join(folder, "brief.md")) if os.path.isfile(n)]
    if not notes or time.time() - max(map(os.path.getmtime, notes)) > a.days * 86400:
        continue
    read += 1
    sid, spent, first = os.path.basename(folder), collections.Counter(), day(min(map(os.path.getmtime, notes)))
    for t in glob.glob(os.path.join(a.home, ".claude/projects/*", sid + ".jsonl")):
        n, began = transcript(t)
        spent.update(n)
        first = min(first, began or first)
    pm.update(spent)
    lines = [l.strip() for n in notes for l in open(n, encoding="utf-8", errors="replace")]
    repo = next((os.path.basename(l[5:].strip().rstrip("/\\")) for l in lines if l.startswith("repo:")), "?")
    rows[sid] = {"s": sid, "repo": repo, "from": first, "to": day(max(map(os.path.getmtime, notes))),
                 **{k: spent[k] for k in ("requests", "read")}}
    said = [m[1][:200] for l in lines if (m := re.match(r"note:\s*skill:\s*(.+)", l))]
    if said:
        rows[sid]["skill"] = list(dict.fromkeys(said))[-5:]
    for l in lines:
        if l.startswith("ticket:") and len(l.split()) > 1:
            k = repo, l.split()[1]
            if k in tickets and trim_brief.settled(tickets[k][0]) and sha(tickets[k][0]) != sha(l):
                past.append((k, tickets[k]))  # a later wave uses the id again
            tickets[k] = l, sid  # the brief is read last: its line is the newest
        elif m := re.match(r"lane: (tokens|tools) (\S+): (.*)", l):
            lanes.append(m.groups())

print(f"{read} sessions touched in {a.days:g} days, {len(tickets) + len(past)} tickets")
if pm["requests"]:
    print(f"PM: {pm['requests']} requests, {pm['read'] / 1e6:.0f}M read, {pm['read'] / pm['requests'] / 1e3:.0f}k each; "
          f"{pm['wakes']} finished background commands; {100 * pm['single'] / max(1, pm['calling']):.0f}% of "
          f"{pm['calling']} tool messages held one call")
repos = collections.defaultdict(lambda: [0, 0, 0, 0, 0, collections.Counter(), []])
found = collections.defaultdict(collections.Counter)  # what a SUGGEST line counts -> ticket -> how often
for (repo, tid), (l, sid) in [*past, *tickets.items()]:
    r = repos[repo]
    m = re.search(r"\bfixes=(\d+)(?:\(([^)]*)\))?", l)
    if not m:
        continue
    n = int(m.group(1))
    r[0] += 1
    r[1] += n > 0
    r[2] += n
    r[3] += "cut=1" in l
    said = [c.strip() for c in re.split("[,;]", m.group(2) or "") if c.strip()]
    out = sum(map(int, re.findall(r"\bescaped=(\d+)", l))) or said.count("escaped")  # some write it as a cause
    r[4] += out
    known = [c for c in said if c in CAUSES]
    r[5].update(known)
    r[6] += [f"{tid} {c[:40]}" for c in said if c not in CAUSES and c != "escaped"]
    for key, times in [("escaped", out), ("loops", n if n > 2 else 0), *((f"cause:{c}", k) for c, k in collections.Counter(known).items())]:
        if times:
            found[key][f"{repo} {tid}"] += times
    row = rows[sid]
    for key, v in (("tickets", 1), ("fixed", n > 0), ("rounds", n), ("escaped", out), *((c, 1) for c in known)):
        row[key] = row.get(key, 0) + int(v)
for repo, (n, fixed, rounds, cut, escaped, causes, free) in sorted(repos.items(), key=lambda kv: -kv[1][2]):
    if n:
        why = ", ".join(f"{c} {k}" for c, k in causes.most_common()) or ("" if free else "none written")
        why += ("; " if why and free else "") + "own words: " * bool(free) + ", ".join(free[-8:])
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


# What earlier sessions and the operator left in the ledger. A line that does not parse is dropped at the next save.
notes, kept = [], {}
try:
    with open(LEDGER, encoding="utf-8", errors="replace") as f:
        for l in f:
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if isinstance(d, dict) and "s" in d:
                kept[d["s"]] = d
            elif isinstance(d, dict) and "declined" in d and "on" in d:
                notes.append(d)
except FileNotFoundError:
    pass
kept.update(rows)
today = day(time.time())
if a.declined:
    notes.append({"declined": a.declined[:80], "on": today})

hidden = {d["declined"] for d in notes if d["on"] > day(time.time() - 30 * 86400)}
for lane in cost if len(cost) > 4 else ():
    if lane[0] > 3 * statistics.median(c[0] for c in cost):
        found["lane-cost"][lane[1]] += lane[0] // 10**6
SAY = {"escaped": "faults found after the merge", "loops": "rounds in tickets with three or more",
       "lane-cost": "M tokens in lanes above three times the median"}
for s, r in sorted(kept.items(), key=lambda kv: kv[1].get("to", "")):
    if s.startswith(a.session) and r.get("to", "") >= day(time.time() - a.days * 86400):
        for said in r.get("skill", ()):
            print(f"NOTED {r['to']} {r.get('repo', '?')} {s[:8]}: {said}")
for key, hits in sorted(found.items(), key=lambda kv: (kv[0] != "escaped", -sum(kv[1].values()))):
    if key == "escaped" or (sum(hits.values()) > 2 and len(hits) > 1):
        if key in hidden:
            print(f"HIDDEN {key}: declined in the last 30 days")
        else:
            print(f"SUGGEST {key}: {sum(hits.values())} {SAY.get(key, 'fix rounds with this cause')}, in {len(hits)}: "
                  + ", ".join(f"{k} ({n})" for k, n in hits.most_common(5)))


weeks = collections.defaultdict(collections.Counter)
for r in kept.values():
    if r.get("tickets") and r.get("to"):
        weeks["%d-W%02d" % datetime.date.fromisoformat(r["to"]).isocalendar()[:2]].update(
            {k: v for k, v in r.items() if isinstance(v, int)})
for week, w in sorted(weeks.items())[-6:]:
    print(f"WEEK {week}: {w['tickets']} tickets, {w['rounds'] / w['tickets']:.1f} rounds each (edge {w['edge']}, "
          f"fix-made {w['fix-made']}, spec {w['spec']}), escaped {w['escaped']}, "
          f"{w['read'] / max(1, w['requests']) / 1e3:.0f}k a request")

if a.save or a.declined:
    dump = lambda d: json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n"  # noqa: E731
    head = [dump(d) for d in notes[-MAX_NOTES:]]
    body = [dump(d) for d in sorted(kept.values(), key=lambda r: r["to"])]
    size = sum(len(l.encode()) for l in head + body)
    while body and size > MAX_LEDGER:
        size -= len(body.pop(0).encode())
    # shortcut: two sessions that save at once keep the last one's file; the next save reads both sessions again
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(f"{LEDGER}.{os.getpid()}", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(head + body)
    os.replace(f"{LEDGER}.{os.getpid()}", LEDGER)
    print(f"SAVED {len(body)} sessions, {len(head)} notes, {size / 1e3:.0f} KB of {MAX_LEDGER // 1000}: {LEDGER}")
