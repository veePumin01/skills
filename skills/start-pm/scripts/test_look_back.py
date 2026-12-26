#!/usr/bin/env python3
"""look_back.py adds up fixes, causes, tokens and tool times, and writes nothing. python3 test_look_back.py"""
import json, os, subprocess, sys, tempfile, time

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
    check("an id a later wave uses again counts twice, and free text is one `other` cause",
          "fixes two: 2 of 2 tickets, 3 rounds (edge 2, other 1)" in out, out)

sys.exit(bool(fails))
