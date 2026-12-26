---
name: create-verify-skill
description: Write or refresh a repo's own verify skill - how to start the app, use it as a user does, keep evidence and stop it.
disable-model-invocation: true
---

# Create a verify skill

Every ticket that touches the app needs someone to start it and use it. This writes that down once, as
`.claude/skills/verify-<app>/SKILL.md` in the repo, so the next agent spends its turns on the ticket.

Rewritten from cursor/plugins `pstack/skills/create-verification-skill`.

## 1. Read the repo first

Find these in the repo's own docs, scripts and e2e setup; ask the user only for what is not there.

- What a user touches: web page, command, API. Pick the main one; with a frontend and a backend, the lightest
  setup that shows a real screen, such as a mock mode. Name the skill after the repo.
- The command that starts it, its ports, and where its data and test login come from.
- The harness already there: e2e helpers, seed scripts, a mock mode.
- Whether two copies can run side by side, and what must differ: port, data folder, browser profile. The answer
  goes under Start.

An app that does not start as it stands is the first finding. Report it, or fix it when asked, before writing.

## 2. Write the skill

Real commands from this repo, about 80 lines, no placeholder. A step the repo already documents is a pointer.

- **Start**: from a clean state (no app data, cache or browser profile left; installed packages may stay) to a page a user can use, seed included, and the line or answer that
  says it is ready. Invented data only.
- **Check**: one read-only command that says this copy is the right build, on a port you own.
- **Use**: how to log in and act, by label, role or route. The three to five main features, one row each: how a
  user reaches it, what to do, what is seen when it works, what trips an agent up. Give dates and times relative to
  today: a fixed one goes stale.
- **Evidence**: the action and the state after it, plus the side effect: the row, the file, the message. Where
  the files go.
- **Stop**: ends only the process this run started, by its pid or port, and removes its data. Evidence stays.

Name logins and secrets by where they live, never by value.

## 3. Prove it

Follow the written skill from that clean state: start, check, use one feature, stop. Then confirm that the port is free,
the data is gone and the evidence is still there. Fix the text where you had to guess. A skill nobody ran is a draft: say so.

Refreshing an old one is the same run: follow it, and correct each line that no longer matches.

Done when one feature was shown working by following only the written steps, and the report names the features not run.
