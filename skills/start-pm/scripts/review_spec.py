#!/usr/bin/env python3
"""Print the filled review spec, one text for a review lane and for your own subagent:
python3 review_spec.py --repo <worktree> --base <ref> --head <ref> --ticket <file> --skill <review skill>
[--evidence <file>] [--with TABLE,PROOF,EARLIER]

The words come from references/review.md, § The spec, so there is one copy of them. The ticket file holds the
ticket, its CHECK lines and the AGREED lines it carries. An optional block is left out unless --with names
it; its text is then yours to write. A lane takes the output as --spec-file, a subagent as its prompt.
"""
import argparse, os, re, subprocess, sys

for _s in (sys.stdout, sys.stderr):  # a cp1252 console must not crash on a non-ASCII ticket
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
PAGE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "references", "review.md")
OPTIONAL = ("TABLE", "PROOF", "EARLIER")


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read().strip()
    except OSError as e:
        sys.exit(f"review_spec: cannot read {path}: {e.strerror}")
    return text or sys.exit(f"review_spec: {path} is empty")


def sha(repo, ref):
    r = subprocess.run(["git", "-C", repo, "rev-parse", "--verify", f"{ref}^{{commit}}"], capture_output=True, text=True)
    return r.stdout.strip() or sys.exit(f"review_spec: {ref} is no commit in {repo}: {r.stderr.strip()[:200]}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for flag in ("--repo", "--base", "--head", "--ticket", "--skill"):
        ap.add_argument(flag, required=True)
    ap.add_argument("--evidence", help="a file with the builder's EVIDENCE lines")
    ap.add_argument("--with", dest="extra", default="", help="optional blocks to keep: " + ",".join(OPTIONAL))
    a = ap.parse_args(argv)
    ticket = os.path.abspath(a.ticket)
    form = re.search(r"(?ms)^## The spec$.*?^```\n(.*?)^```$", read(PAGE))
    if not form:
        sys.exit(f"review_spec: {PAGE} holds no fenced spec under `## The spec`")
    keep = {k.strip().upper() for k in a.extra.split(",") if k.strip()}
    blocks = re.split(r"(?m)^(?=[A-Z]{4,}: )", form[1])  # one block per KEY: line, its following lines included
    text = "".join(b for b in blocks if b.split(":", 1)[0] not in set(OPTIONAL) - keep)
    # values go in through functions and after the sha marks, so a ticket's own words are never read as a mark
    for mark, value in (("<base sha>", sha(a.repo, a.base)), ("<head sha>", sha(a.repo, a.head)),
                        ("<the review skill>", a.skill), ("<ticket file>", ticket),
                        ("<the builder's runs>", read(a.evidence) if a.evidence else "none given: run each CHECK yourself"),
                        ("<the ticket>", read(ticket))):
        if mark not in text:
            sys.exit(f"review_spec: {PAGE} lost the mark {mark}")
        text = text.replace(mark, value)
    print(text.rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
