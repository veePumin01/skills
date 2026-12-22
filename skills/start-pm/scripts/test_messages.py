#!/usr/bin/env python3
"""Self-check for messages.py: python3 test_messages.py"""
import contextlib, io, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import messages

fails = 0


def check(label, ok, got=""):
    global fails
    print(("ok   " if ok else "FAIL ") + label + ("" if ok else f": {got!r}"))
    fails += not ok


def run(out):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        messages.show(messages.parse(out))
    return buf.getvalue()


doc = {"ok": True, "result": {"messages": [
    {"id": "msg_1", "type": "question", "from": "term_a", "body": "retro: route skips\nline two"},
    {"id": "msg_2", "type": "worker_done", "from": "term_b", "subject": "done", "body": "RESULT: ok"}]}}
got = run('{"_keepalive": true}\n' + json.dumps(doc) + "\n")
check("a keepalive line is skipped and both messages print", "msg_1 question" in got and "msg_2 worker_done" in got, got)
check("a message with no subject shows its first body line", "from=term_a retro: route skips" in got, got)
check("the body is printed indented", "  line two" in got, got)
check("a pretty-printed document parses", "msg_2" in run(json.dumps(doc, indent=2)))
check("no message prints none", run('{"ok": true, "result": {"messages": []}}').strip() == "none")
sys.exit(1 if fails else 0)
