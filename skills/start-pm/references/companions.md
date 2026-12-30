# Companion skills

Each step's method belongs to a skill that start-pm neither ships nor restates. This page
says where to find today's.

## Choosing one

Matt Pocock keeps a map of his own skills: `~/.claude/skills/ask-matt/SKILL.md`. Open it with Read when
you plan, once a session. Its main flow, idea to ship, is the main line of every wave; its on-ramps cover raw
issues, hard bugs and work too big for one plan. A small or settled piece of work joins it further along: it skips
steps, not the map. Where this work needs another skill, step or order, choose it freely and say why. The brief's
`note: route` line (SKILL.md § 2) names what you took and skipped, so write it after reading the map.

- **A repo's own skill** takes a step where it holds facts of that repo, such as its release or how to start the app.
- **Read a skill's SKILL.md before you rely on it.** What it says today beats the map, this kit and your
  memory.
- **The map is not the whole shelf.** When it has no step for the work, or its step fits poorly, print every
  skill with its description and read the one that matches:
  `npx -y skills add mattpocock/skills --list`. It installs nothing.
- **A skill whose body only calls other skills** (many interviews): call those yourself with the Skill tool.
- **The repo set-up the map asks for**: when a chosen skill writes to the tracker and the repo has no
  `docs/agents/issue-tracker.md`, ask the operator once whether to run that set-up.
- **Named in the map or the list but not installed**: offer it, and on a yes run `npx -y skills add mattpocock/skills --skill <name> -g -y`.
- **No map, or no skill fits**: pick by the descriptions of the installed skills, or do the step yourself
  and name the gap in the digest. A review is the exception: ask for a review skill to be installed first.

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
- **It does not** (it turns what is settled into a spec, tickets or lessons): the start question offers
  both ways, the operator types `/<name>` or you follow its SKILL.md, with your pick first. In away mode follow it
  yourself and write a `note:`; what they have not confirmed yet stays an unpublished draft. This kit's owner allows that.

When lanes keep working out how to start the app, suggest `/create-verify-skill` to the operator: it writes that
down once in the repo, and a lane then names that skill on its `STEPS:` line.

## Fitting one into a wave

A skill's flow is the default, the subagents it starts to read or judge included. Two parts stay with the wave:
the builders it would start are your lanes, and the merge is yours. When another step does not fit, take a
skill that does, or change or skip the step: write which, and why, in a `note:` and in the spec. For a review,
saving tokens is no reason on its own; a loop that stopped making progress is. Questions it would ask the operator about facts, you
look up; the decisions it would ask about go in the start question, except the check at the end of an interview that you both
mean the same (SKILL.md § 2). The six stops hold inside every skill.
A skill a lane must use is named on its `STEPS:` line: a lane does not find it by itself for certain.

## Stack skills in a lane

A stack skill (`companions.py --stack`, or one the repo names) holds knowledge about a library, not a step.

- **The operator attached one** (`/<name>` in the request): read its description, and put it on the `STEPS:` of each
  ticket it fits, after the step's own skill. When it fits none, say why in the start question.
- **Attach your own without asking** when its knowledge would change what the lane writes, as many as the ticket gains
  from. The lane loads each one whole, so a loose match costs more than it gives. A lane may load others itself.
- From a router skill, one that picks among its family, the lane loads only the members the ticket needs.
- One that fits and is not installed is offered to the operator, never installed unasked: `references/more-skills.md`
  lists some by source. Before a skill from outside goes in, read its SKILL.md and the scripts it brings, and name in
  the offer what prints a secret, deletes, installs, or sends data off the machine.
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

Skills are updated only when the operator orders it; until then the installed version is the truth, and you do not
announce newer ones. On that order, with no lane live: `scripts/skills_fresh.py` prints what changed, `--update`
takes it. Read each changed skill before a wave uses it, the map first. A `NEW` skill is offered, not installed;
`UNKNOWN` is named; for a `GONE` one, look for the same name elsewhere in the source repo, then for its successor
in the README and changelog, and offer the swap.

## Once per machine

1. Run `python3 scripts/companions.py` (`--dry-run` prints the commands only). It installs Matt's skills,
   `orchestration` and `orca-cli`, and two Claude Code plugins, each from its own upstream:
   **caveman** (short replies) and **ponytail** (the smallest working change). The map's Precondition says
   what prepares a repo.
   `--stack` adds a short list for web projects (Cloudflare, GSAP, tests, a security audit) and the MCP servers of Nuxt
   and Nuxt UI; offer it only when this machine builds such projects. Where one of these skills and the repo's own rules disagree, the repo wins.
2. A new plugin loads in the next session: ask the operator to restart Claude Code once.
3. Offer **RTK**, which shortens the output of common commands for you and the lanes, and install it only on a yes:
   `brew install rtk`, or `winget install rtk-ai.rtk` on Windows, then `rtk init -g --agent claude`. It renames a
   command before the permission check, so a launch line with `--allowedTools 'Bash(git:*)'` also needs
   `'Bash(rtk git:*)'`.
4. Ask the operator first, since this edits their user settings; then set `"attribution": {"commit": "", "pr": ""}` in the user settings, so no lane signs its commits.
5. Write `setup: <date>` in `~/.claude/start-pm.md`.
