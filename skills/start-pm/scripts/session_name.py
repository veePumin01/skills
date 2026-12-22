#!/usr/bin/env python3
"""UserPromptSubmit hook: title a PM session once, from its brief's `name:` line.

The PM picks the moment by writing `name:` when the work is clear. The harness records each title as a
`custom-title` line in the transcript; once any is there, this hook's or an operator's /rename, the title
stays. A name another session's brief already uses gets this session's short id, so `/resume` never lists
two alike. Prints nothing when there is nothing to set.
"""
import json, os, pathlib, re, sys
for _s in (sys.stdout, sys.stderr):  # a cp1252 console must not crash on a non-ASCII title
    try:
        _s.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass


def name_of(brief):
    try:
        m = re.search(r"(?m)^name: *(.*?)(?:  #.*)?$", brief.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return ""
    n = (m.group(1) if m else "").strip()
    return "" if n.startswith("<") else n


def title(session_id, home):
    sessions = pathlib.Path(home, ".local/state/start-pm/sessions")
    n = name_of(sessions / session_id / "brief.md")
    taken = n and any(name_of(b).casefold() == n.casefold() for b in sessions.glob("*/brief.md")
                      if b.parent.name != session_id)
    return f"{n} #{session_id[:4]}" if taken else n


def titled_before(transcript):
    try:
        with open(transcript, encoding="utf-8", errors="replace") as f:
            return any('"type":"custom-title"' in line.replace(" ", "") for line in f if '"custom-title"' in line)
    except OSError:
        return False


if __name__ == "__main__":
    try:
        e = json.load(sys.stdin)
        e = e if isinstance(e, dict) else {}
    except ValueError:
        e = {}
    sid = e.get("session_id") or ""
    t = title(sid, os.path.expanduser("~")) if re.fullmatch(r"[\w-]+", sid) else ""
    if t and not titled_before(e.get("transcript_path") or ""):
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "sessionTitle": t}}))
