#!/usr/bin/env python3
"""Move a brief's settled lines to done.md beside it: python3 trim_brief.py [brief.md] [--wave] [--handed-on] [--dry-run]
A PM reads its whole brief after every compaction, so a settled line costs tokens for the rest of the session.
Without a path it trims this session's brief. Nothing is deleted: done.md keeps every moved line, in order.
  always   a `ticket:` line whose state is merged, done, closed or dropped (or, with no `state=`, that says
           merged), unless it still says it waits, or says done and names a PR but never says merged; and a `note:` that names such a ticket and no live one
  always   a `note: overlap` that dispatch.py wrote, once no live ticket line names either lane
  --wave   after the digest: the `agreed:`, `note:` and `ok:` lines too, `note: route` included, since the next wave picks its
           own; one that names a ticket or lane still in the brief stays, and so does `ok: away`
  --handed-on  the `open:` lines too, once the next session's brief or a handoff carries them
A line `WARN cause` names a landed ticket with more fix rounds than causes in `fixes=<n>(<causes>)`.
A line `WARN size` names what is past its ceiling: the brief, the session's folder or its scratchpad. It stops
nothing: clear what is spent, or say why it stays.
Every other key stays as written: `open:`, `rules:` and `kept:` still bind.
"""
import argparse, glob, os, re, sys

SETTLED = re.compile(r"(?:PR[\s=]*#?\d+\s+)?(merged|done|closed|dropped)\b", re.I)  # PMs also write `state=PR 78 MERGED to qa`
NO_LANE = {"-", "none", "closed"}  # ordinary words in a note, so they name no lane
PR = re.compile(r"\bPR[\s=]*((?:[\w.-]+/[\w.-]+#|#)?\d+)")  # `7`, `#7`, or `owner/repo#7` for a PR of another repo
MAX_LINES, MAX_BRIEF, MAX_FOLDER, MAX_SCRATCH = 150, 16 * 1024, 10**6, 500 * 10**6
WAITS = re.compile(r"\b(wait(?:s|ing)?|pending|until|unmerged|not yet)\b", re.I)


def settled(line):
    """True for a `ticket:` line whose work is over; closing.py asks the same question."""
    if not line.startswith("ticket:") or WAITS.search(re.sub(r"\blane=\S+", "", line)):
        return False
    if "state=" in line:
        state = SETTLED.match(line.split("state=", 1)[1])
        # a lane can be done while its PR still waits for another ticket
        return bool(state) and not (state[1].lower() == "done" and PR.search(line) and not re.search(r"\bmerged\b", line, re.I))
    return bool(re.search(r"\bmerged\b", line, re.I))  # PMs also write `#12 merged qa <sha>` with no state=


def names(ticket):
    """The ticket's id and its lane, the words a note would use for it."""
    lane = re.search(r"\blane=([^\s,;]+)", ticket)
    first = ticket.split(":", 1)[1].split()[:1]
    return first + ([lane.group(1)] if lane and lane.group(1).lower() not in NO_LANE else [])


def mentions(words):
    """A pattern for a note that uses one of these words, or None."""
    return re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, words)) + r")(?![\w-])") if words else None


def split(text, wave, handed_on=False):
    """(kept lines, moved lines)"""
    lines = text.splitlines(keepends=True)
    over = {i for i, l in enumerate(lines) if settled(l)}
    live = [n for i, l in enumerate(lines) if l.startswith("ticket:") and i not in over for n in names(l)]
    live += [n[1:] for n in live if re.fullmatch(r"#\d+", n)]  # an approval says `ticket 12` for `ticket: #12`
    named = mentions(live)
    # mid-wave by ticket id only: a lane called `docs` would match an unrelated note
    gone = mentions([n for i in sorted(over) for n in names(lines[i])[:1]])
    over |= {i for i, l in enumerate(lines) if l.startswith("note:") and not (named and named.search(l))
             and (wave or (gone and gone.search(l)))}
    if wave:  # not before: the digest answers every A line, and an approval binds until its wave is over
        over |= {i for i, l in enumerate(lines) if l.startswith(("agreed:", "ok:")) and not re.match(r"(?i)ok:\s*away\b", l)
                 and not (named and named.search(l))}
    # by substring: the note has the worktree's name, the ticket line often a shorter one
    over |= {i for i, l in enumerate(lines) if l.startswith("note: overlap ") and not any(n in l for n in live if len(n) > 1)}
    if handed_on:
        over |= {i for i, l in enumerate(lines) if l.startswith("open:")}
    return ([l for i, l in enumerate(lines) if i not in over], [l for i, l in enumerate(lines) if i in over])


def uncaused(moved):
    """WARN lines for tickets whose `fixes=` counts more rounds than it names causes."""
    out = []
    for line in moved:
        m = re.search(r"\bfixes=(\d+)(?:\(([^)]*)\))?", line) if line.startswith("ticket:") else None
        n = len([c for c in (m.group(2) or "").split(",") if c.strip()]) if m else 0
        if m and n < int(m.group(1)):
            out.append(f"WARN cause {names(line)[0]}: fixes={m.group(1)} names {n}; add the rest to its line in done.md")
    return out


def named(text, folder):
    """The entries of a session folder that a brief names as a path: `keep/`, `backlog.md` or the full path. A bare
    `keep` is an ordinary word and does not count."""
    out = set()
    for n in set(os.listdir(folder)) - {"brief.md", "done.md"} if os.path.isdir(folder) else ():
        path = os.path.join(folder, n)
        word = re.escape(n) + (r"[\\/]" if os.path.isdir(path) else r"(?![\w-])")
        if path in text or ((os.path.isdir(path) or "." in n) and re.search(r"(?<![\w.-])" + word, text)):
            out.add(n)
    return out


def on_disk(path):
    """Bytes under a file or folder; a file that goes away mid-read counts nothing."""
    total = 0
    for f in [path] if os.path.isfile(path) else (os.path.join(d, n) for d, _, fs in os.walk(path) for n in fs):
        try:
            total += os.lstat(f).st_size
        except OSError:
            pass
    return total


def ceilings(text, folder=None, scratch=None):
    """WARN lines for a brief, session folder or scratchpad past its ceiling."""
    out, lines, size = [], sum(bool(l.strip()) for l in text.splitlines()), len(text.encode())
    if lines > MAX_LINES or size > MAX_BRIEF:
        kinds = {}
        for l in text.splitlines():
            k = l.split(":", 1)[0]
            kinds[k] = kinds.get(k, 0) + len(l.encode()) + 1
        top = ", ".join(f"{k}: {n / 1e3:.1f}KB" for k, n in sorted(kinds.items(), key=lambda x: -x[1])[:3])
        out.append(f"WARN size brief {lines} lines {size} B ({top}): run trim_brief.py, then shorten those lines by hand; "
                   "still over, offer a fresh session (/start-pm continue <brief>)")
    for path, top, fix in ((folder, MAX_FOLDER, "delete specs and reports of landed tickets, move what else is no note to the scratchpad"),
                           (scratch, MAX_SCRATCH, "delete the clones, logs and shots you are done with")):
        n = on_disk(path) if path and os.path.isdir(path) else 0
        if n > top:
            out.append(f"WARN size {path} {n / 1e6:.0f}MB, ceiling {top / 1e6:.0f}MB: {fix}")
    return out


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("brief", nargs="?")
    ap.add_argument("--wave", action="store_true")
    ap.add_argument("--handed-on", action="store_true")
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
    keep, moved = split(text, a.wave, a.handed_on)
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
    for w in uncaused(moved):
        print(w)
    folder = os.path.dirname(os.path.abspath(brief))
    scratch = None
    if sid and os.path.basename(folder) == sid:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import sweep_husks  # here, because it reads this module too
        scratch = next(iter(glob.glob(os.path.join(glob.escape(sweep_husks.default_temp_store()), "*", sid, "scratchpad"))), None)
    for w in ceilings("".join(keep), folder, scratch):
        print(w)


if __name__ == "__main__":
    main(sys.argv[1:])
