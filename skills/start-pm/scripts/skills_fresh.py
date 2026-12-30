#!/usr/bin/env python3
"""Compare the installed kit and companion skills with their upstream: python3 skills_fresh.py [--update]
Reads ~/.agents/.skill-lock.json (written by `npx skills`), whose folder hash is GitHub's tree hash, so the
check downloads no skill. Per source it prints:
  CURRENT <source>: <n> skills match upstream
  CHANGED <skill>: <the upstream commits since it was installed, newest first>
  NEW <source>: <skills upstream has and this machine does not>   never installed here: the operator picks
  GONE <skill>: upstream dropped or moved it
--update refreshes a source that has a CHANGED line and then prints which SKILL.md to read. Use it only
while no lane is live: a running lane keeps the version it started with. An upstream that cannot be read
prints UNKNOWN and exits 3, so a failed check never looks like a current one.
"""
import json, os, shutil, subprocess, sys, urllib.request

HOME = os.path.expanduser("~")
SOURCES = ("veePumin01/skills", "mattpocock/skills", "stablyai/orca")
# companions.py --stack and references/more-skills.md: checked when installed, with no NEW line, since the list is short on purpose.
# ui.nuxt.com is missing: the lock keeps no GitHub hash for a skill served by a website.
STACK = ("harlan-zw/nuxt-seo", "vuejs-ai/skills", "coreyhaines31/marketingskills", "amElnagdy/guard-skills",
         "cloudflare/security-audit-skill", "cursor/plugins", "trailofbits/skills", "supabase/agent-skills",
         "cloudflare/skills", "antfu/skills",
         "Illyism/seo-skills", "samber/cc-skills-golang", "docker/skills", "ueberdosis/tiptap",
         "greensock/gsap-skills", "microsoft/playwright-cli", "phuryn/product-engineering")


def api(path):
    """GitHub's answer, through `gh` when it is there (its login has the higher rate limit)."""
    if shutil.which("gh"):
        r = subprocess.run(["gh", "api", path], capture_output=True, text=True, encoding="utf-8", timeout=60)
        if r.returncode == 0:
            return json.loads(r.stdout)
    with urllib.request.urlopen("https://api.github.com/" + path, timeout=60) as r:
        return json.load(r)


def compare(mine, tree):
    """(changed, gone, new) from {name: lock entry} and GitHub's recursive tree."""
    dirs = {t["path"]: t["sha"] for t in tree if t["type"] == "tree"}
    changed, gone = [], []
    for name, e in sorted(mine.items()):
        sha = dirs.get(e["skillPath"].rsplit("/", 1)[0])
        if sha is None:
            gone.append(name)
        elif sha != e["skillFolderHash"]:
            changed.append(name)
    have = {e["skillPath"] for e in mine.values()}
    pages = {t["path"][:-len("SKILL.md")] for t in tree if t["path"].endswith("/SKILL.md")}  # a child skill ships inside its parent
    new = [t["path"].split("/")[-2] for t in tree if t["path"].startswith("skills/")
           and t["path"].endswith("/SKILL.md") and t["path"] not in have and "/deprecated/" not in t["path"]
           and not any(t["path"].startswith(p) and t["path"] != p + "SKILL.md" for p in pages)]
    return changed, gone, sorted(set(new) - set(mine))


def report(source, mine, update):
    changed, gone, new = compare(mine, api(f"repos/{source}/git/trees/HEAD?recursive=1")["tree"])
    for name in changed:
        e = mine[name]
        log = api(f"repos/{source}/commits?path={e['skillPath'].rsplit('/', 1)[0]}&since={e['updatedAt']}&per_page=5")
        print(f"CHANGED {name}: " + ("; ".join(c["commit"]["message"].splitlines()[0] for c in log)
                                     or "no commit named since the install"))
    for name in gone:
        print(f"GONE {name}: not at {mine[name]['skillPath']} any more")
    if new and source not in STACK:
        print(f"NEW {source}: {', '.join(new)}")
    if not changed:
        print(f"CURRENT {source}: {len(mine) - len(gone)} skills match upstream")
    elif update:
        r = subprocess.run([shutil.which("npx") or "npx", "-y", "skills", "update", "-g", "-y", "--source", source],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            raise OSError(f"skills update exited {r.returncode}: {(r.stdout + r.stderr).strip()[-300:]}")
        for name in changed:
            print(f"UPDATED {name}: read {HOME}/.claude/skills/{name}/SKILL.md before you rely on it")
    else:
        print("rerun with --update when no lane is live")


if __name__ == "__main__":
    rc = 0
    try:
        with open(os.path.join(HOME, ".agents", ".skill-lock.json"), encoding="utf-8") as f:
            lock = json.load(f)["skills"]
    except (OSError, ValueError, KeyError) as e:
        sys.exit(f"UNKNOWN: no readable skill lock ({e}); install as references/companions.md says")
    for source in SOURCES + STACK:
        mine = {k: v for k, v in lock.items() if v.get("source") == source}
        if source in STACK and not mine:
            continue
        try:
            report(source, mine, "--update" in sys.argv[1:])
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
            print(f"UNKNOWN {source}: {e}")
            rc = 3
    sys.exit(rc)
