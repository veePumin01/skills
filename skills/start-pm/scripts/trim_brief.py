#!/usr/bin/env python3
"""Move a brief's settled lines to done.md beside it: python3 trim_brief.py [brief.md] [--wave] [--dry-run]
A PM reads its whole brief after every compaction, so a settled line costs tokens for the rest of the session.
Without a path it trims this session's brief. Nothing is deleted: done.md keeps every moved line, in order.
  always   a `ticket:` line whose state is merged, done, closed or dropped (or, with no `state=`, that says
           merged), unless it still says it waits
  --wave   after the digest: the `note:` lines too, `note: route` included, since the next wave picks its own;
           a note that names a ticket or lane still in the brief stays
Every other key stays as written: `ok:` is the approval record, and `open:`, `rules:` and `kept:` still bind.
"""
import argparse, os, re, sys

SETTLED = re.compile(r"(merged|done|closed|dropped)\b", re.I)
WAITS = re.compile(r"\b(wait(?:s|ing)?|pending|until|unmerged|not yet)\b", re.I)


def settled(line):
    """True for a `ticket:` line whose work is over; closing.py asks the same question."""
    if not line.startswith("ticket:") or WAITS.search(re.sub(r"\blane=\S+", "", line)):
        return False
    if "state=" in line:
        return bool(SETTLED.match(line.split("state=", 1)[1]))
    return bool(re.search(r"\bmerged\b", line, re.I))  # PMs also write `#12 merged qa <sha>` with no state=


def names(ticket):
    """The ticket's id and its lane, the words a note would use for it."""
    lane = re.search(r"\blane=([^\s,;]+)", ticket)
    first = ticket.split(":", 1)[1].split()[:1]
    return first + ([lane.group(1)] if lane else [])


def split(text, wave):
    """(kept lines, moved lines)"""
    lines = text.splitlines(keepends=True)
    over = {i for i, l in enumerate(lines) if settled(l)}
    live = [n for i, l in enumerate(lines) if l.startswith("ticket:") and i not in over for n in names(l)]
    named = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, live)) + r")(?![\w-])") if live else None
    if wave:
        over |= {i for i, l in enumerate(lines) if l.startswith("note:") and not (named and named.search(l))}
    return ([l for i, l in enumerate(lines) if i not in over], [l for i, l in enumerate(lines) if i in over])


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("brief", nargs="?")
    ap.add_argument("--wave", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if not a.brief and not sid:
        sys.exit("trim_brief: no brief path, and no CLAUDE_CODE_SESSION_ID to find this session's")
    brief = a.brief or os.path.join(os.path.expanduser("~"), ".local/state/start-pm/sessions", sid, "brief.md")
    try:
        with open(brief, encoding="utf-8", newline="") as f:
            text = f.read()
    except OSError as e:
        sys.exit(f"trim_brief: cannot read {brief}: {e.strerror}")
    keep, moved = split(text, a.wave)
    if moved and not a.dry_run:
        moved[-1] = moved[-1].rstrip("\r\n") + "\n"
        with open(os.path.join(os.path.dirname(brief), "done.md"), "a", encoding="utf-8", newline="") as f:
            f.writelines(moved)  # first, so a crash between the two writes repeats a line and never loses one
        with open(brief + ".tmp", "w", encoding="utf-8", newline="") as f:
            f.writelines(keep)
        os.replace(brief + ".tmp", brief)
    size = lambda ls: len("".join(ls).encode())  # noqa: E731
    print(f"{'DRY ' if a.dry_run else ''}trimmed {len(moved)} lines to done.md: "
          f"{size(keep + moved)} -> {size(keep)} B, {len(keep)} lines left")


if __name__ == "__main__":
    main(sys.argv[1:])
