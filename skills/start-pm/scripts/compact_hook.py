#!/usr/bin/env python3
"""After a compaction, point a PM session at its brief. Silent in every other session.

`hooks/hooks.json` runs it, not SKILL.md's frontmatter: Claude Code registers a skill's SessionStart hook and never
fires it on a compaction (anthropics/claude-code#103350, seen on 2.1.358).
"""
import json, os, re, sys

try:
    sid = json.loads(sys.stdin.buffer.read())["session_id"]
except (ValueError, KeyError, TypeError):
    sys.exit(0)
brief = os.path.join(os.path.expanduser("~"), ".local", "state", "start-pm", "sessions", str(sid), "brief.md")
if re.fullmatch(r"[\w-]+", str(sid)) and os.path.isfile(brief):
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"You are the PM of this session. Before anything else, read {brief}: it beats the summary above. "
          "Load the start-pm skill again when its text is not in your context.")
