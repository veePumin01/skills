#!/usr/bin/env python3
"""SKILL.md keeps its lines readable (length is judged by the writing-for-agents rules, not a number), every reference has a backticked pointer, every backticked
references/ or scripts/ path resolves from the skill root, and no page names one of Matt Pocock's skills
except his map. python3 test_skill_size.py"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).parent.parent
skill = ROOT / "SKILL.md"
refs = sorted((ROOT / "references").glob("*.md"))
children = sorted((ROOT / "skills").glob("*/SKILL.md"))
pages = [skill, *refs, *children]
texts = {p: p.read_text(encoding="utf-8") for p in pages}
ok = True

wide = max(len(l) for l in texts[skill].splitlines())
good = wide <= 105
print(f"{'ok  ' if good else 'FAIL'} SKILL.md longest line {wide}/105 chars")
ok = ok and good

SPAN = re.compile(r"`([^`\n]+)`")
PATH = re.compile(r"(?<![\w./~-])(?:references|scripts)/[^\s`)]*")


def paths_in(text):
    out = set()
    for span in SPAN.findall(text):
        for m in PATH.findall(span):
            out.add(m.rstrip(".,;:"))
    return out


pointed = {p.relative_to(ROOT).as_posix(): paths_in(t) for p, t in texts.items()}
orphans = [r.name for r in refs
           if not any(f"references/{r.name}" in ps for name, ps in pointed.items() if name != f"references/{r.name}")]
for name in orphans:
    print(f"FAIL orphan: references/{name} has no backticked pointer in SKILL.md or another reference")
ok = ok and not orphans
if not orphans:
    print(f"ok   every reference has a backticked pointer ({len(refs)})")

allpaths = set().union(*pointed.values())
missing = [path for path in sorted(allpaths)
           if not ((ROOT / path.rstrip("/")).is_dir() if path.endswith("/")
                   else (ROOT / path).is_file())]
for path in missing:
    print(f"FAIL missing path: `{path}` resolves to no file or folder")
ok = ok and not missing
if not missing:
    print(f"ok   every backticked references/ or scripts/ path resolves ({len(allpaths)})")

# A child skill works only when the manifest is there, its name is its folder's, and each `../` path it gives resolves.
manifest = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
bad = [] if manifest.get("name") == ROOT.name and children else ["plugin.json does not carry this skill's name"]
for c in children:
    if f"\nname: {c.parent.name}\n" not in texts[c]:
        bad.append(f"{c.parent.name}: its name is not the folder's")
    if f"`skills/{c.parent.name}/SKILL.md`" not in texts[skill]:
        bad.append(f"{c.parent.name}: SKILL.md does not point at it")
    bad += [f"{c.parent.name}: {p} is missing" for p in re.findall(r"\.\./[\w./-]+\.(?:md|py)", texts[c])
            if not (c.parent / p).is_file()]
for b in bad:
    print(f"FAIL child skill {b}")
ok = ok and not bad
if not bad:
    print(f"ok   every child skill is named, pointed at and its paths resolve ({len(children)})")

# A named skill is a copy of upstream that goes stale: pages point at the map, which Matt keeps current.
lock = pathlib.Path.home() / ".agents/.skill-lock.json"
if lock.is_file():
    skills = json.loads(lock.read_text(encoding="utf-8")).get("skills", {})
    matt = {n for n, v in skills.items() if v.get("source") == "mattpocock/skills"} - {"ask-matt"}
    wired = []
    for p, t in texts.items():
        for name in sorted(matt):
            # one-word names are also plain English, so those count only as `name` or /name
            word = rf"(?<![\w/.-])/{re.escape(name)}(?![\w/-])|`{re.escape(name)}`"
            if "-" in name:
                word += rf"|(?<![\w/.-]){re.escape(name)}(?![\w-])"
            if re.search(word, t) or re.search(rf"Skill tool: {re.escape(name)}\b", t):
                wired.append(f"{p.name}: {name}")
    for w in wired:
        print(f"FAIL hard-wired skill: {w} (point at the map instead)")
    ok = ok and not wired
    if not wired:
        print(f"ok   no page names one of Matt's {len(matt)} skills")
else:
    print("skip no ~/.agents/.skill-lock.json: hard-wired skill names not checked")

sys.exit(0 if ok else 1)
