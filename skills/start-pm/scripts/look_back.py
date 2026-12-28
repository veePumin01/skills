#!/usr/bin/env python3
"""What the PM sessions of the last days cost, where they looped, and whether past changes helped:
python3 look_back.py [--days 14] [--session <id>]

Reads the briefs and done.md files under ~/.local/state/start-pm/sessions, and those sessions' transcripts under
~/.claude/projects, and prints. Nothing is changed on its own: a SUGGEST line is a pattern to look into, a TRIAL
line sets the sessions before a change against those after it, and the operator decides on both.
  --save                          keep one short line of counts per session in ~/.local/state/start-pm/learn.jsonl, since
                                  the sweep clears idle sessions after 7 to 30 days (sweep_husks.py --finish runs it)
  --changed "<what>" --watch <n>  note a change the operator ordered and the number it should move
  --declined <key>                the operator said no: hide that SUGGEST for 30 days
The file holds counts, never a transcript, and drops its oldest lines at 100 KB. Delete it any time: only trials are lost."""
import argparse, collections, datetime, glob, json, os, re, statistics, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trim_brief  # noqa: E402  one rule for "settled"

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--days", type=float, default=14)
p.add_argument("--session", default="", help="only sessions whose id starts with this")
p.add_argument("--save", action="store_true")
p.add_argument("--changed", metavar="WHAT", help="the change, in a few words")
p.add_argument("--watch", help="with --changed: fixed, rounds, escaped, questions, tokens, or a cause such as edge")
p.add_argument("--declined", metavar="KEY", help="the key of a SUGGEST line")
p.add_argument("--home", default=os.path.expanduser("~"), help=argparse.SUPPRESS)
a = p.parse_args()
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CAUSES = ("edge", "fix-made", "docs", "test", "spec")  # SKILL.md § 4
WATCH = ("fixed", "rounds", "escaped", "questions", "tokens", *CAUSES)
if bool(a.changed) != bool(a.watch) or (a.watch and a.watch not in WATCH):
    p.error("--changed and --watch go together; --watch takes " + ", ".join(WATCH))
LEDGER = os.path.join(a.home, ".local/state/start-pm/learn.jsonl")
MAX_LEDGER, MAX_NOTES, ENOUGH = 100_000, 40, 40  # bytes; change and declined lines; tickets on each side of a trial
tickets, past, lanes, read, rows = {}, [], [], 0, {}
pm = collections.Counter()
day = lambda t: datetime.date.fromtimestamp(t).isoformat()  # noqa: E731


def transcript(path):
    """Counts of one PM transcript: requests, tokens read, tool messages, questions to the operator, and wakes by a
    finished background command; and the day it began."""
    seen, calls, started, asked, began, n = {}, collections.defaultdict(set), set(), {}, None, collections.Counter()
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
                    if x.get("name") == "AskUserQuestion":
                        asked[x.get("id")] = len((x.get("input") or {}).get("questions") or [])
        elif "<task-notification>" in l:  # logged more than once: each command counts at its first notice
            done = started & set(re.findall(r"<tool-use-id>(\w+)</tool-use-id>", l))
            n["wakes"] += len(done)
            started -= done
    n.update(requests=len(seen), read=sum(seen.values()), calling=len(calls), questions=sum(asked.values()),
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
                 **{k: spent[k] for k in ("requests", "read", "questions")}}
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
repos = collections.defaultdict(lambda: [0, 0, 0, 0, 0, collections.Counter()])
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
    out = sum(map(int, re.findall(r"\bescaped=(\d+)", l)))
    r[4] += out
    said = [c.strip() for c in (m.group(2) or "").split(",") if c.strip()]
    known = [c for c in said if c in CAUSES]
    r[5].update(known + ["other"] * min(len(said) - len(known), max(0, n - len(known))))
    for key, times in [("escaped", out), ("loops", n if n > 2 else 0), *((f"cause:{c}", k) for c, k in collections.Counter(known).items())]:
        if times:
            found[key][f"{repo} {tid}"] += times
    row = rows[sid]
    for key, v in (("tickets", 1), ("fixed", n > 0), ("rounds", n), ("escaped", out), *((c, 1) for c in known)):
        row[key] = row.get(key, 0) + int(v)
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
            elif isinstance(d, dict) and "on" in d:
                notes.append(d)
except FileNotFoundError:
    pass
kept.update(rows)
today = day(time.time())
if a.changed:
    notes.append({"change": a.changed[:200], "watch": a.watch, "on": today})
if a.declined:
    notes.append({"declined": a.declined[:80], "on": today})

hidden = {d["declined"] for d in notes if "declined" in d and d["on"] > day(time.time() - 30 * 86400)}
for lane in cost if len(cost) > 4 else ():
    if lane[0] > 3 * statistics.median(c[0] for c in cost):
        found["lane-cost"][lane[1]] += lane[0] // 10**6
if read > 2 and pm["questions"] >= 10 * read:
    found["questions"].update({s[:8]: r["questions"] for s, r in rows.items() if r["questions"]})
SAY = {"escaped": "faults found after the merge", "loops": "rounds in tickets with three or more",
       "lane-cost": "M tokens in lanes above three times the median", "questions": "questions to the operator"}
for key, hits in sorted(found.items(), key=lambda kv: (kv[0] != "escaped", -sum(kv[1].values()))):
    if key == "escaped" or (sum(hits.values()) > 2 and len(hits) > 1):
        if key in hidden:
            print(f"HIDDEN {key}: declined in the last 30 days")
        else:
            print(f"SUGGEST {key}: {sum(hits.values())} {SAY.get(key, 'fix rounds with this cause')}, in {len(hits)}: "
                  + ", ".join(f"{k} ({n})" for k, n in hits.most_common(5)))


def rate(side, watch):
    """The watched number over these sessions: thousand tokens a request, or a count per ticket."""
    total = lambda k: sum(r.get(k, 0) for r in side)  # noqa: E731
    return total("read") / max(1, total("requests")) / 1e3 if watch == "tokens" else total(watch) / max(1, total("tickets"))


for d in [d for d in notes if "change" in d][-10:]:
    # a session open on the day of the change ran on both texts, so it is on neither side
    sides = [r for r in kept.values() if r["to"] < d["on"]], [r for r in kept.values() if r["from"] > d["on"]]
    n = [sum(r.get("tickets", 0) for r in s) for s in sides]
    said = (f"{rate(sides[0], d['watch']):.2f} -> {rate(sides[1], d['watch']):.2f} " + ("k a request" if d["watch"] == "tokens" else "a ticket")
            if min(n) >= ENOUGH else f"too early, needs {ENOUGH} tickets on each side")
    print(f"TRIAL {d['on']} \"{d['change']}\" {d['watch']}: {said} ({n[0]} tickets before, {n[1]} after)")

if a.save or a.changed or a.declined:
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
