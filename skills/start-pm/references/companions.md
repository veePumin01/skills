# Companion skills

Each step's method belongs to a skill that start-pm neither ships nor restates. This page
says where to find today's.

## Choosing one

Matt Pocock keeps a map of his own skills: `~/.claude/skills/ask-matt/SKILL.md`. Open it with Read when
you plan, once a session. Its main flow, idea to ship, is your starting route; its on-ramps cover raw
issues, hard bugs and work too big for one plan. Then choose freely: any skill, at any step, in the order
this work needs. Skip what adds nothing; the brief's `note: route` line (SKILL.md § 2) names what you
took and skipped, so write it after reading the map.

- **The repo's own skill** for a step comes first.
- **Read a skill's SKILL.md before you rely on it.** What it says today beats the map, this kit and your
  memory.
- **The map is not the whole shelf.** It leaves out new and single-job skills. When the work is something the map has no step for, or its step fits poorly, print
  every skill with its description and read the one that matches:
  `npx -y skills add mattpocock/skills --list`. It installs nothing.
- **Named in the map or the list but not installed**: `npx -y skills add mattpocock/skills --skill <name> -g -y`.
- **No map, or no skill fits**: pick by the descriptions of the installed skills, or do the step yourself
  and name the gap in the digest. A review is the exception: install a review skill first.

## Starting one

The frontmatter of the chosen skill says who may start it.

| Frontmatter | You | A lane |
|---|---|---|
| neither flag | call the Skill tool | a `STEPS:` line calls the Skill tool |
| `user-invocable: false` | the same; the operator cannot type it | the same |
| `disable-model-invocation: true` | one of the two ways below | give the method in the spec |

The Skill tool refuses a skill with `disable-model-invocation: true`, so:

- **It needs the operator** (it interviews them, or its result is theirs to decide): say which skill and
  why in one line, and give the exact `/<name> <arguments>` to type. In away mode it waits on an `open:`
  line.
- **It does not** (it turns what is settled into a spec, tickets or lessons): open its SKILL.md with Read,
  follow it yourself, and write a `note:`. This kit's owner allows that.

## Fitting one into a wave

A skill owns its method; you keep the wave. When one would build, spawn builders, review its own work or
merge, take its method and let lanes do that part. Questions it would ask the operator about facts, you
look up. The six stops hold inside every skill.

Whatever skill does a step, the step must give you this:

| Step | What comes out |
|---|---|
| Plan | no open question; tickets that each have files, a check and what blocks them |
| Build | the failing test first where `TEST: new`, then EVIDENCE for each CHECK |
| Review | findings on the repo's standards and on the ticket, each with the run that shows it |
| Land | a PR body a reader can judge the change from |

## Stack skills in a lane

A stack skill (`companions.py --stack`, or one the repo names) holds knowledge about a library, not a step.

- When the ticket's risk sits in one library, name its skill on a `STEPS:` line after the step's own skill:
  two at most, picked by description. Otherwise name none: the lane sees the installed descriptions itself.
- The lane takes the knowledge only. Where the skill would spawn agents, install a tool, add a gate or
  interview someone, the lane skips that part.
- A decision the repo made against a skill's advice goes in `RULES:`, so the lane does not reopen it.

## Checking a page

Drive the page with the browser tool the repo or the operator names; with none named, BrowserOS neo when
its tools are connected. Playwright is for the e2e suite a repo already has, not for a one-off look.

Most of the time goes to waits and to one small step per call. For a lane that checks a page in BrowserOS neo,
put the lines that fit in its spec's `RULES:`:

- Put open, act and read in one `run` script; act on snapshot refs.
- The browser may be signed in already: read the URL first, wait for a login form only on the login page.
- Keep a wait short, longer only for a page known to be slow. `waitForSelector` returns `matched: false`
  when time runs out, so check it.
- `page.cdp` takes its params through `JSON.stringify`.

## Orca

Lanes, waits, messages and recovery: `orca skills get orchestration`, printed by the installed app, so it
always matches it. Read it fresh each session.

## Staying current

`scripts/skills_fresh.py` runs at every session's start and prints what upstream changed since the install.
On a `CHANGED` line with no lane live, rerun it with `--update`; with one live, that waits, because
running lanes keep the version they started with. Read each changed skill before this wave uses it, the
map first, and let your route follow what it says now. A `NEW` skill is the operator's to install: offer
it when this work needs it. `UNKNOWN` does not hold the wave: name it in the digest. A `GONE` skill still
works here but gets no more updates: look for the same name elsewhere in the source repo, then its README
and changelog, then the installed skills by description. Offer the swap in the digest, sooner only when
this wave needs it; until the operator answers, use it as it is.

## Once per machine

1. Run `python3 scripts/companions.py` (`--dry-run` prints the commands only). It installs Matt's skills,
   `orchestration` and `orca-cli`, and two Claude Code plugins, each from its own upstream:
   **caveman** (short replies) and **ponytail** (the smallest working change). The map's Precondition says
   what prepares a repo.
   `--stack` adds a short list for web projects on Nuxt and Go, with the MCP servers of Nuxt and Nuxt UI; offer it only when this machine builds on
   that stack. Where one of these skills and the repo's own rules disagree, the repo wins.
2. A new plugin loads in the next session: ask the operator to restart Claude Code once.
3. Ask the operator first, since this edits their user settings; then set `"attribution": {"commit": "", "pr": ""}` in the user settings, so no lane signs its commits.
4. Write `setup: <date>` in `~/.claude/start-pm.md`.

## What this kit owns

The `BAR:` line of `references/lane-spec.md`, `references/review.md`, `references/proof.md` and
`references/tests.md` hold ideas borrowed from
[addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) (the standing bar and the checklists)
and [cursor/plugins pstack](https://github.com/cursor/plugins/tree/main/pstack) (findings proved by a run,
the one fact a change is safe because of, honest benchmarks). They are short copies, so upstream changes do
not arrive here: the kit's owner edits them when a wave shows a gap. The full checklists are read live, by
the links in `references/proof.md`.
