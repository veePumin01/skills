#!/usr/bin/env python3
"""look_back.py adds up fixes, causes, tokens and tool times, and writes only its small ledger, when told to. python3 test_look_back.py"""
import json, os, re, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
fails = 0


def check(label, ok, got=""):
    global fails
    fails += not ok
    print(("ok   " if ok else "FAIL ") + label + ("" if ok else f": {got}"))


def look(home, *args):
    r = subprocess.run([sys.executable, os.path.join(HERE, "look_back.py"), "--home", home, *args],
                       capture_output=True, text=True, encoding="utf-8")
    return r.stdout + r.stderr


def files(home):
    return sorted((os.path.join(d, f), os.path.getmtime(os.path.join(d, f))) for d, _, fs in os.walk(home) for f in fs)


with tempfile.TemporaryDirectory() as home:
    check("no sessions at all is an answer, not a crash", "0 sessions" in look(home), look(home))

    def note(sid, name, text, age=0):
        d = os.path.join(home, ".local/state/start-pm/sessions", sid)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, name), "w", encoding="utf-8") as f:
            f.write(text)
        os.utime(os.path.join(d, name), (time.time() - age * 86400,) * 2)

    note("aaa", "brief.md", "repo: /x/shop\nticket: #1 show lane=- fixes=2(edge,fix-made) cut=1 state=merged\n"
                            "ticket: #3 show lane=l3 state=building\n")
    note("aaa", "done.md", "ticket: #1 show lane=l1 fixes=0 state=review\nticket: #2 ask lane=- fixes=0 escaped=1\n"
                           "lane: tokens l1: in=1000000 out=5 cache_write=0 cache_read=4000000 turns=9\n"
                           "lane: tools l1: Bash=2/10s browser-x=1/30s\nlane: tools l2: browser-x=3/50s\n")
    note("bbb", "brief.md", "repo: /x/old\nticket: #9 show fixes=7\n", age=20)
    before = files(home)
    out = look(home)
    check("a ticket counts once, by the brief's newer line; one still building is left out of the fixes",
          "fixes shop: 1 of 2 tickets, 2 rounds (edge 1, fix-made 1), cut 1, escaped 1" in out, out)
    check("tokens per lane leave the output out of the read sum", "5M l1, 9 turns" in out, out)
    check("tool times add up over lanes, slowest first",
          out.index("tool browser-x: 4 calls, 80 s, 20.0 s each") < out.index("tool Bash: 2 calls, 10 s"), out)
    check("a session older than --days is left out", "old" not in out and "fixes old: 1 of 1" in look(home, "--days", "30"), out)
    check("--session picks one", "1 sessions" in look(home, "--days", "30", "--session", "bb"), out)
    check("it writes nothing", files(home) == before)
    check("without a transcript there is no PM line", "PM:" not in out, out)

    def said(mid, tokens, *uses):
        return json.dumps({"type": "assistant", "message": {"id": mid, "usage": {"cache_read_input_tokens": tokens}, "content": [
            {"type": "tool_use", "id": i, "name": "Bash", "input": {"run_in_background": bg}} for i, bg in uses]}})

    d = os.path.join(home, ".claude/projects/x")
    os.makedirs(d)
    notice = json.dumps({"type": "user", "message": {"content": "<task-notification><tool-use-id>t1</tool-use-id>"}})
    with open(os.path.join(d, "aaa.jsonl"), "w", encoding="utf-8") as f:
        f.write("\n".join([said("m1", 1000000, ("t1", True)), said("m2", 2000000, ("t2", False)),
                           said("m2", 2000000, ("t3", False)), notice, notice, "cut sho", said("m3", 3000000)]))
    check("the PM line counts a request, a call and a finish notice once each",
          "PM: 3 requests, 6M read, 2000k each; 1 finished background commands; 50% of 2 tool messages held one call"
          in look(home), look(home))
    note("ccc", "done.md", "repo: /x/two\nticket: T1 show sha=a fixes=1(race, state read twice) state=merged\n")
    note("ccc", "brief.md", "repo: /x/two\nticket: T1 show sha=b fixes=2(edge,edge) state=building\n")
    out = look(home, "--session", "ccc")
    check("an id a later wave uses again counts twice, and free text is shown as written",
          "fixes two: 2 of 2 tickets, 3 rounds (edge 2; own words: T1 race, T1 state read twice)" in out, out)

with tempfile.TemporaryDirectory() as home:
    state = os.path.join(home, ".local/state/start-pm")
    ledger = os.path.join(state, "learn.jsonl")
    day = lambda n: time.strftime("%Y-%m-%d", time.localtime(time.time() + n * 86400))  # noqa: E731

    def row(sid, at, tickets, rounds):
        return json.dumps({"s": sid, "repo": "shop", "from": day(at), "to": day(at), "tickets": tickets, "rounds": rounds,
                           "requests": 1, "read": 1000})

    d = os.path.join(state, "sessions/new")
    os.makedirs(d)
    with open(os.path.join(d, "brief.md"), "w", encoding="utf-8") as f:
        f.write("repo: /x/shop\nticket: #1 show fixes=3(edge,edge,docs) state=merged\nticket: #2 show fixes=1(edge) escaped=1 state=merged\n")
    out = look(home)
    check("a cause seen in two tickets is suggested with its tickets, one seen once is not",
          "SUGGEST cause:edge: 3 fix rounds with this cause, in 2: shop #1 (2), shop #2 (1)" in out and "cause:docs" not in out, out)
    note = os.path.join(d, "done.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("ticket: #3 ask fixes=2(edge,escaped) state=merged\n")
    check("`escaped` written as a cause counts too", "SUGGEST escaped: 2" in look(home), look(home))
    os.remove(note)
    check("one fault after a merge is enough", "SUGGEST escaped: 1" in out, out)
    check("a look alone leaves no ledger", not os.path.exists(ledger))
    with open(note, "w", encoding="utf-8") as f:
        f.write("note: skill: no step says when to look for another PM - #1\nnote: skill work goes to l3\n")
    out = look(home, "--save")
    check("what a PM noted about the skill is printed before the patterns, any other note is not",
          "shop new: no step says when to look for another PM - #1" in out and out.count("NOTED") == 1
          and out.index("NOTED") < out.index("SUGGEST"), out)
    os.rename(d, d + ".gone")
    out = look(home, "--session", "new")
    check("the note outlives its session folder", "NOTED" not in look(home, "--session", "other") and "NOTED" in out, out)
    os.rename(d + ".gone", d)
    os.remove(note)
    os.remove(ledger)
    look(home, "--declined", "cause:edge")
    out = look(home)
    check("a declined suggestion is hidden", "HIDDEN cause:edge" in out and "SUGGEST cause:edge" not in out, out)

    with open(ledger, "w", encoding="utf-8") as f:
        f.write("\n".join([json.dumps({"change": "lighter bar", "watch": "rounds", "on": day(-5)}), "cut sho",
                           json.dumps({"declined": "cause:edge", "on": day(-31)}),
                           row("a", -30, 20, 40), row("a2", -30, 30, 60), row("b", -5, 99, 0), row("c", -2, 40, 20)]) + "\n")
    out = look(home)
    week = lambda n: time.strftime("WEEK %G-W%V", time.localtime(time.time() + n * 86400))  # noqa: E731
    check("a week adds up the sessions that ended in it", week(-30) + ": 50 tickets, 2.0 rounds each" in out, out)
    check("a refusal ends after 30 days", "SUGGEST cause:edge" in out, out)
    look(home, "--save")
    check("a session saved twice is one line, and a broken line and an old change note are gone",
          sum('"s":"new"' in l for l in open(ledger, encoding="utf-8")) == 1 and not re.search("cut sho|lighter bar", open(ledger, encoding="utf-8").read()))
    with open(ledger, "a", encoding="utf-8") as f:
        f.writelines(row(f"old{i}", -400, 1, 1) + "\n" for i in range(2000))
    look(home, "--save")
    left = open(ledger, encoding="utf-8").read()
    check("the ledger stays under its ceiling: the oldest sessions go, the newest and the refusals stay",
          len(left.encode()) <= 100_000 and '"s":"new"' in left and "declined" in left, len(left.encode()))
    check("no temp file stays", sorted(os.listdir(state)) == ["learn.jsonl", "sessions"], os.listdir(state))

sys.exit(bool(fails))
