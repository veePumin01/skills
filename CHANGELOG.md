# Changelog

Newest first, one line per PR. Each version is a [release](https://github.com/veePumin01/skills/releases).

## 1.24.2 - 2027-01-02

- **The proof page is ideas, not a fixed list.** It now says so at the top: whoever does the work may prove it another way or look further. It gains one
  idea, to do what a user comes for to its end: a form whose every save failed had passed 75 tests and a first review, since all had looked and nobody
  saved. Tried on the lane model, three runs each: with the new page all three briefs saved and reloaded, with the old one none did both.
  Check: no screen fault after a merge that one save would have shown, and no brief that pastes the whole page.
- **What the PM did not read in the code goes to the lane as a question.** Specs and rulings of the PM had a part in 38 fix rounds of 34 tickets, and a lane builds
  on a wrong fact even beside code that contradicts it: none of three runs noticed one, one of three when it was marked as unread, all three when
  it was asked as a question. Check: `spec` rounds whose cause is a wrong fact go down.
- **A lane that Orca reopened gets its flags back.** It can return as a plain `claude --resume`, with another model and without `--disallowedTools`, so a
  tool kept from lanes is open again. The page says how to see it, and how to keep the conversation or start fresh. Three runs each: the
  new text named the lost flag and the right commands every time, the old text never. Check: a reopened lane that gets work only with its flags on.
- **Two lanes started at once on one repo no longer collide.** `dispatch.py` fetches once more when git says `cannot lock ref`. Check: no start refused for it.

## 1.24.1 - 2026-12-31

- **A change to shared code runs every test that reaches it, once, before the report.** One such change broke 279 tests and the first review had run two
  files; two others reached the base with a stale test. When that is most of the suite, the lane does one whole run instead and prints failures only.
  Other tickets stay the lane's own choice. Check: no red on the base from a test outside the ticket after a change to shared code.
- **`trim_brief.py` clears what it should.** A ticket with `lane=-` made every note holding a dash look live, and `state=PR 78 MERGED to qa` was not seen as
  merged, so a brief stayed at 175 lines after the digest. Check: a brief under its ceiling after `--wave`, with no trimming by hand.
- **A review no longer stops on an untracked file.** Two stopped for a lockfile and a build folder. It stops on a wrong commit or a changed tracked file,
  and names the rest.
- **A question to put off a production fix says what a rollback or an emergency deploy does meanwhile.** Without it the same fix was decided twice.
  Check: no such question asked a second time.

## 1.24.0 - 2026-12-30

- **`--stack` installs 12 skills, not 61.** On one machine only a few of the 61 were used in two weeks, while their descriptions sat in every session. It
  keeps `cloudflare`, the seven for GSAP, `security-audit`, `vitest`, `test-guard`, `playwright-cli` and the two MCP servers; those of Nuxt UI stand in for its
  skill. When a ticket needs another one the PM offers it, after reading its page and scripts, and installs it on your yes. `skills_fresh.py` checks the
  12 only. `companions.py` removes nothing. To take the other 49 off a machine, leaving out any you use:
  ```sh
  npx -y skills remove nuxt-ui nuxtjs-seo vue-best-practices blast-radius variant-analysis supabase-postgres-best-practices seo-audit schema ai-seo domain-migration docker-destructive-guardrails docker-build-strategies docker-compose-patterns tiptap saas-authorization transactional-email \
    golang-how-to golang-benchmark golang-cli golang-code-style golang-concurrency golang-context golang-data-structures golang-database golang-dependency-injection golang-design-patterns golang-documentation golang-error-handling golang-gopls golang-grpc golang-lint golang-modernize golang-naming golang-observability golang-performance golang-refactoring golang-safety golang-samber-hot golang-samber-lo golang-samber-oops golang-samber-slog golang-security golang-spf13-cobra golang-spf13-viper golang-stretchr-testify golang-structs-interfaces golang-swagger golang-testing golang-troubleshooting -g -y
  ```
  Check: no ticket that lost a round for a skill it no longer had, and offers that were worth a yes.
- **No remark of yours gets lost.** Remarks on a plan, a page or a PR become A lines in your words, each with a weight you can correct (`must`, `wish`,
  `question`) and an answer you see (`fixed`, `not done` and why, `waiting`). The work is not done while a `must` is open; after two rounds only the contested
  ones come back to you. The idea is from `human-gate` in alirezarezvani/claude-skills (MIT).
  Tried on one case of ten remarks, three runs each: no run lost a remark with either text. With the new one the brief kept your words and
  every answer showed the weight or what became of each remark; the old one reworded them and counted your remarks as a fix round.
  Check: a wave where nobody has to say the same thing twice.
- **A `load.gate:` program that is not installed no longer stops a lane.** `dispatch.py` warns and gives the lane `gate.py`. Check: a machine file copied to
  another machine whose lanes still start their tests.
- **A page is looked at where it breaks**: at 320 px, empty, failed and with very long content, each control tried; what nobody looked at is reported as
  not checked. Check: screen faults found by the operator after a merge go down.
- **What a past run did is answered from its output or transcript**, not from memory. Check: no claim about a run that its record contradicts.
- **A new model is a reason to look the rules over.** A rule written for a weaker model can hold a stronger one back, so the look back then proposes what to
  remove. Matt's skills are not part of it. Wording trials take about three runs each. Check: the next look back after a new model.

## 1.23.0 - 2026-12-29

- **Closing confirms the work and asks about a handoff.** `/start-pm:close` was typed about 17 times in 6 days, mostly to clean up and hear that the work
  is done, and the PM decided on a handoff by itself. It now says what shows each finished item, and asks once whether you want a handoff, only when
  work is left open. Matt's skill writes the handoff as it stands; our own template is gone. The close also trims a brief that grew past its ceiling.
  Check: a close with nothing open that asks nothing, and one with open work that asks once.
- **Matt's flow is named as the main line.** The page only said that his map tells which skill fits a step, lanes never heard of it, and some waves were
  planned without it. A small piece of work now skips steps, not the map, and a repo's own skill takes a step only where it holds facts of that repo.
  Check: `note: route` lines that start from the map.
- **The PM pauses after an interview.** Matt's interview ends with a check that both sides mean the same, but the page moved every question to the
  start of the lanes, so a PM went from the last answer straight to "start?" and the operator had to cancel to ask for the spec or add a point. The PM now
  judges where a pause costs less than a wrong guess, usually right after the interview, and folds it into the start question for one ticket or a clear go.
  Check: fewer cancelled start questions, and no PM that asks the same thing twice.
- **Lanes look for the misses that keep coming back.** Six reworked tickets with detailed specs missed the same four things: old rows or the old build
  around a deploy, a lost answer or another person's change, the feature switched off, and leftovers of a removal under other words. The rules and the
  plan now name them. Tried on the lane model, three runs each: old rows were missed in one of three with the old text, in none with the new; a removal came out
  clean with both. Check: `edge` rounds of the next two weeks, read by case, and no lane that adds locks or guards nobody asked for.
- **Less work beside the scripts.** `dispatch.py` answers No when a repo asks for permissions of its own, so the lane starts; it leaves your spec file in place
  for the review, and a review lane no longer counts as an overlap. `lane_close.py` keeps a lane's `.md` reports before it removes the worktree.
  Check: no PM with a start script of its own.
- **Reviewers report every finding.** The report had a usual length of 15 lines, which can drop one. Check: no finding that turns up only in the full output.
- **Less text for the same rules.** Rules that stood in two places are in one, and `SKILL.md` is about 400 characters shorter. A second agent compared
  every page with 1.22.0 for lost or changed rules. Check: no rule of 1.22.0 that a PM or lane misses.
- **A `rules:` line says when it applies and why**, and goes when that reason does. Check: a brief whose rules still hold.

## 1.22.0 - 2026-12-29

- **A shorter main page.** `SKILL.md` had grown past what Claude Code keeps after a compaction, so its end could be cut. Repeats and what a reference page
  already says are gone, no rule is. Away mode now says what a waiting `CHANGES` and an ok given in advance mean. Check: a PM that still sends
  the digest and cleans up after a compaction.
- **Lanes, reviewers and the PM think wider and choose more.** The most common cause of a fix round was a place or a state nobody looked at (91 rounds in
  14 days), while the rules told a lane to search once, stay in its files and ask before shared code. A lane now fixes the cause, refactors what that
  takes, starts from SCOPE instead of staying in it, takes `TEST:` as advice and loads further skills itself; it still asks before a contract, another
  lane's files and the six stops. A reviewer gets a `WORRY` line for what fits no level. The PM may make a fix of a few lines, and attaches as many
  skills as the ticket gains from. A skill's own flow is the default everywhere, changed with a reason.
  Check: `edge` rounds a ticket go down, with no rise in lanes that collide or in PRs sent back as too large.
- **An old or broken repo no longer needs repair first.** The PM looks once before the first lane, reading only: is the base red, what do the rules force,
  how long do the tests take. It writes `rules:` lines, repairs only what blocks the wave, as its own ticket, and proposes at most one repair at the end.
  Check: a wave on an old repo with no lane lost to a red that was there before.
- **One wide run for lanes that merge one after another.** Two lanes ran nearly the same full suite side by side. Each now runs what its change can break,
  and one run on the merged base covers them. Check: no two lanes of a wave with a wide run of the same suite.
- **A long Go run sets its own limit.** `go test` stops a package after 10 minutes; under load that failed a healthy run, and the rerun took 47 minutes.
  Check: no `panic: test timed out after 10m0s` in a wave.

## 1.21.0 - 2026-12-29

- **A go reaches the PMs that a stop reached.** After a stop for the whole machine, others were told to go on and one PM stayed paused for hours, since
  nobody told it. A PM now passes both on, and the paused one asks you in one line. Check: a machine-wide stop after which every PM is running or has asked.
- **Lanes quote search patterns.** zsh refuses an open `*` that matches nothing: 12 lost commands in 6 sessions in one day. Check: `no matches found` in
  a day of transcripts.
- **This skill stands above a repo's rules, softly.** A repo rule on the way of working, such as "run the full suite", used to hold until you answered,
  so old rules kept slowing waves. The PM now goes by the skill, tells you in one line, and you can turn it round at any time. A repo rule that guards
  production, data, money, access or a secret still holds until you say otherwise, and the repo keeps its build, names, style and branches.
  Check: a repo that demands a full suite, where the wave goes on and you see the line.

## 1.20.0 - 2026-12-29

- **A long run is watched, not cut off.** An agent that ended its turn wakes only when its command ends, so a stuck run went unseen, and a time limit
  would cut healthy ones. `watch.py`, started beside a run, wakes the agent after 5 minutes without CPU, 20 minutes in the queue or 30 minutes of
  running. It stops nothing. It replaces the end at 20 minutes in `tests.md`. Windows has only the 30-minute wake. Check: a stuck run in a real wave that an agent stops, and no healthy one stopped.
- **One heavy run at a time for each lane.** The rule stood in a page lanes never get, and one lane held two of three slots with a third run waiting. Check: a busy queue where no lane has two.
- **PMs look for each other before they act.** The form for telling another PM existed, but no step said when to look. A PM now checks for others on its
  repo at the start, before a dispatch and before a release, and asks the owner at once when something shared looks stuck. No overlap, no message. Check: a HOLD sent before work that meets.
- **A look back starts from what PMs ran into.** Counts missed every fault of the last two days: a stuck queue, runs outside it, PMs that did not talk.
  A PM now writes `note: skill: <what happened>` when the skill gets in its way, and `look_back.py` prints those lines first and keeps them.
  Each change also names the case to check later, and `tune.md` says what a proposal keeps: Matt's flow, the PM's judgement, the question to you.
  The `questions` suggestion is gone: asking you is wanted. Check: a look back whose proposals come from `NOTED` lines.

## 1.19.0 - 2026-12-29

- **The PM's own heavy runs wait in the queue.** Only lanes were told to use it, and PMs started suites beside it on a machine that was already full.
  `launch-command.md` also says when one slot beats two, and that every caller uses the same number. Check: a wave where the PM's own suites queue.
- **A lane may delete a test that is not needed**: a repeat, a test of a mock, or one that pins how code is written. By case, listed in the PR with its
  reason, and never the only guard of money, access or data. An unlisted deletion still blocks the merge. Check: a PR that lists a deleted case.
- **`look_back.py` is shorter and reads what PMs write.** `TRIAL`, `--changed` and `--watch` are gone: repos differ more than a change here moves them, so
  the comparison could not judge one. `WEEK` lines show the trend, causes appear in the PM's own words instead of `other`, and `escaped` written as a
  cause counts.

## 1.18.0 - 2026-12-28

- **The PM and the lanes decide more on their own.** The skill now names what the PM does without asking (cut, join or drop tickets, change a spec or
  a lane, choose skills, proof and reviews), and the rest of the page is defaults with reasons. A lane chooses the how inside its ticket and asks only
  when the answer is not its own: a result you agreed on, two readings that lead to different work, shared code, a stop. The six stops, the start
  question, the evidence and "what was not checked" are unchanged.
- **Checks follow the real risk.** A lane searches every place and state twice only for a real risk or shared code (`CARE: full` in its spec); any other
  ticket gets one search. A fresh subagent attacks a plan only when the change has no way back. Trial: watch `edge` in `look_back.py`.
- **One rule ends every loop**: two rounds without progress, then the PM decides. It replaces the separate counts for plans, fixes, reviews and checks.
- **A look back that proposes, and you order.** Ask for one, and `look_back.py` prints `SUGGEST` lines (patterns with their tickets) and `TRIAL` lines (the
  numbers before and after an earlier change). The PM reads the cases and proposes at most five changes; none is made without your order.
  The history is one file of counts, `~/.local/state/start-pm/learn.jsonl`, never over 100 KB; the end-of-session sweep fills it.

## 1.17.0 - 2026-12-27

- **The review skill is no longer skipped by accident.** In one wave, five reviews ran on prompts the PM wrote by hand: no reviewer was told to use
  the review skill, so nobody checked the code against the repo's standards. The PM now briefs reviewers with `review_spec.py`, which
  always names a skill. The default is the review skill of Matt's flow.
- **The PM decides in every workflow, and no loop runs on.** It may take, change, skip or stop any step of any skill and writes down why; the six
  stops, the start question and the evidence stay fixed. A plan, review, check, CI run or skill loop that made no progress twice ends there, and
  the PM decides. Before, only fix rounds had such an end: 19 of 197 tickets went to three rounds or more.

## 1.16.0 - 2026-12-27

- **Less repeated work for the PM and the lanes.** Counted in 20 PM sessions of two weeks. One call of `messages.py` now shows all the mail; before, the
  PM had to call it until it said `none` (about 1,100 calls). The command that starts a lane stands in the skill itself, since a quarter of all
  `dispatch.py` calls carried `--help`. The clean-up of the whole machine runs once a session with one command, `sweep_husks.py --finish`,
  where the rule asked for five commands after every wave. The brief is trimmed at a wave's end, not at every merge.
- **A shorter lane report.** `STATES:` is gone, since untested states already stand under `NOT DONE:`. `DANGER:` is only for what a revert
  does not undo, and `LEFT:` replaces `CLEAN:` and is only for what the lane could not remove. A spec's `VERSIONS:` is part of `START:`. A plan that a
  subagent will try to break is not attacked once more before the lane starts.

## 1.15.0 - 2026-12-27

- **A fix is no longer reviewed twice.** It closes on the lane's evidence and the PM's read of the fix diff. Only a real risk (money, access, stored
  data, or a CRITICAL finding on such a ticket) gets one re-review, and a fault that one finds is cut, not reviewed again. Trial: in 199 tickets,
  17 had a fault the fix itself made; watch `escaped=` in `look_back.py`, and write it for every fault found after a merge.
- **One run counts for everyone.** From a trace of five tickets: the reviewer ran the builder's passed suite again in three and found nothing new, and
  the same diff was read by up to three agents in all five. A reviewer now takes over the builder's passed runs and leaves the full read to its
  subagents. A lane no longer looks in on a running command, and a run that was cut off is narrowed before it runs again.
- **A passed check stays passed** until a change can touch what it covers. Before, every fix made all earlier evidence stale. An approved plan's list
  of places and states is not searched for a second time.

## 1.14.0 - 2026-12-27

- **You see what the PM left out, and what it made up.** The start question shows each step it skips with the reason, and each result with its
  mark. A result the PM proposed stays marked `my guess, ok` after your yes, one that reverses an earlier decision or has two reasonable answers
  is asked on its own, and a choice a user would notice is shown to you before it enters a lane's spec.

## 1.13.0 - 2026-12-27

- **A kept lane takes more work, with a limit.** The PM sends a fix or a related ticket back to the lane that knows the code, and takes a fresh
  one when the old one was compacted, failed for the same cause or gets unrelated work. It reads Orca's receipt: `started_fresh` means the
  lane remembers nothing. A lane's report says when it was compacted.
- **Loops end.** After a second failed fix round the PM lands what is proven or asks you, and a new lane does not restart the count. A late finding in
  code already reviewed no longer holds a merge, unless it is CRITICAL or breaks what you agreed on. A plan stops at a third `REVISE`, and a check
  that is cut off or flaky twice is not run a third time. Trial: in 197 tickets, 19 took three rounds or more; count again with `look_back.py`
  after about 40 new ones.
- **Short reads no longer wake the PM.** A command that only reads runs in front for 10 seconds at most, then moves to the background by itself;
  everything else still starts in the background, so a new order waits about 10 seconds at most. Lanes follow the same rule, and both send all the
  calls they need in one message. `look_back.py` prints the PM's requests, its finished background commands and the share of tool messages with one
  call (60% before this change).

## 1.12.0 - 2026-12-27

- **Fewer fixed rules.** Four things stay fixed: the six stops, the start question, evidence that the work works, and saying what was not
  checked. The rest are goals with their reasons, and the PM picks the way. When a rule here is old, the PM follows the source and proposes a PR.
- **Tests are the PM's choice**, none included: a small suite and fast shipping are the goal. A lane no longer runs the whole fast suite unasked.
- **Skills for lanes.** A skill you attach to your request goes to the lanes it fits, and the PM attaches its own without asking, two at most
  a ticket. The start question shows each skill and who attached it, how many lanes run and which reviews.
- Companion skills are updated only when you say so; the PM no longer checks them at the start of a session.
- The brief has `goal:` and `next:`; an `open:` line ends with who it waits on; a spent `ok:` line leaves at the wave's end.
- Lanes write, subagents read and judge. After a crash, the PM takes new terminal handles before it writes to a lane.
- Fewer issue labels: `regression`, `test-failing`, `tech-debt` and `blocked` are gone. A handoff goes to the system's temp folder.
- RTK, which shortens command output, is an optional companion; the PM asks before it installs it.
- After a compaction, a plugin hook gives the PM the path of its brief. It is silent in every other session. A hook in the skill's own
  frontmatter does not fire then, a known Claude Code fault (anthropics/claude-code#103350).
- Clean-up: `sweep_husks.py --delete-merged-branches` removes local branches whose merged PR holds their tip, and `--delete-pm-state` removes headless
  trial sessions whose folder is gone and carries `open:` lines after 7 idle days. `leftovers.py --all` names only sessions with something left.
- Before the PM deletes a workspace or chat it did not start, it shows you whose home it is, which brief holds it and what exists only there.
- Fixed: `lane_close.py` keeps a commit pushed after the merge when origin's branch is gone; before, it was deleted with the lane.

## 1.11.0 - 2026-12-26

- **What you agreed on is what gets checked.** The PM lists each result as `A1`, `A2`, taken from the source itself, and shows the list
  with the start question and in the brief (`agreed:`). Specs carry the lines word for word, a lane that must differ asks you through the PM, the reviewer answers each
  line (same, different, missing, not checked), and the digest lists them. You see the first ticket's real page before the rest is built.
- **Review findings have six levels**: CRITICAL and REQUIRED send work back, QUESTION waits for the PM's answer, and SUGGESTION, NIT and
  PRE-EXISTING never start a fix round. They replace `NOTE`. Each finding is tagged with its axis and kind, and the verdict can be `UNPROVEN`.
- **A check can read** `PASS`, `FAIL`, `NOT RUN`, `FLAKY` or `BASE RED`. Only `PASS` counts, and CI counts only for a check one of its jobs runs.
- A skill's own flow runs as written: a brief adds facts, scope and checks. Changing a step is allowed, with the reason written down.
- The class `ask`, with its plan check and Risk reviewer, follows the real risk: what a mistake would do and to whom, not the topic.
- New page `references/messages.md`: the form of a hold, a ruling, a fix and a resume. New script `scripts/review_spec.py` prints the filled
  review spec, the same for a lane and a subagent.
- The PM runs every Bash command in the background, so a new order always reaches it. The three lane models are one question.
- The brief's new first line, `start:`, tells the PM to load the skill again when a compaction dropped its text.
- Real customer data and secrets never go into a spec.
- Fixed: `lane_close.py` closes a lane Orca reports as stopped and exited, and one whose commit a merged PR holds. `kept:` lines may start
  with `~`, and one that names nothing on disk warns. `closing.py` asks about a PR in the repo the line names. `dispatch.py` warns when a
  review spec names no skill, and says how to remove the worktree of a failed start. `skills_fresh.py` no longer calls a child skill new.
  `verify.py` prints who authored and committed the work.

## 1.10.0 - 2026-12-26

- New skill `/create-verify-skill`: writes a repo's own guide to start the app, use it, keep evidence and stop it. In one trial an
  agent that read only that guide was signed in within a minute.
- From a look-back over a long hotfix session (6,288 requests, about 200k tokens read by each):
  - A hotfix takes the same flow, shorter. A step only the operator can type is offered in the start question, and `dispatch.py`
    warns when a build spec names no skill and gives no reason.
  - One review and one fix round is the default; a second round is a choice with a reason. The spec may settle its states in `CASES:`.
  - Independent reads go in one message, and the PM runs anything over about 10 seconds in the background.
- `start-pm:close`, from its first real use: before it deletes anything it checks that the way back of each production change
  survives, and offers the look back while the transcripts exist. `closing.py` counts by kind, and marks a landed ticket `SETTLE`.
- The plan check also asks what the ticket does not need. Lanes never loosen a check to go green.
- Lanes start heavy commands through the new `scripts/gate.py`, so they do not all run their test suites at the same moment.
  It needs no setup; `load.gate:` in `~/.claude/start-pm.md` names your own queue command instead, or `off`.
- A machine with no `merge:` line asks before each merge; the page did not say so.
- Lanes remove a test container together with its volume.
- Lanes: exit 130 or 143, or no exit code, means a check did not run, never that it passed; one dev server at most, stopped
  right after use.
- `references/proof.md` is under half its size and keeps the lines closest to what our own tickets ran into. The link to the agent-skills checklists
  is gone, and so are the sections on dependencies, running services and AI models.
- New there: count a copy at both ends with rows on the edge of a batch, and paste a printed command into an interactive shell.
- `references/review.md`: the `PROOF:` line is optional, and a few lines are shorter.

## 1.9.2 - 2026-12-25

- Less text for the PM to carry, after a count over 17 PM sessions and 7,456 turns. The skill's text is about 2% of what a
  turn reads, so the saving is small: most of the cost is the number of turns and the length of the session.
- Removed: `CHECK home` in `leftovers.py`, which never reported anything; what each system does with its temp folder; and
  the table of what each step must return.
- A fix round says what must hold and the check that proves it, and leaves the how to the lane. A fix the PM prescribes on
  an ask ticket is tested like a plan. A round the PM's own text caused is counted as `spec`.
- `references/proof.md`: what an approval showed still holds at the write, and a printed command never reaches its write
  after a failed step.

## 1.9.1 - 2026-12-25

- `look_back.py` counts a ticket id that a later wave used again as its own ticket, and a cause in free words as one `other`.
  Earlier counts were too low: in one test 464 tickets became 485.
- A ticket written `done` stays in the brief while it names a PR that it does not call merged.
- `dispatch.py` no longer reports an overlap between lanes of different repos.
- `closing.py` names the repo of each PR it asked about, because a ticket may mean a PR of another repo.
- Lanes also check what changes between an approval or a dry run and the write. A fix stated as a rule for a class is
  checked with one table over the whole class.

## 1.9.0 - 2026-12-25

- When work follows a design or a page you showed, the start question says what it takes from it and what it leaves out,
  the look included, and the real page is compared with it before the merge.
- A way to pause a lane that also lets it close: one `wip:` commit, a push, and a report that says it is unfinished. A later
  message continues the same conversation. Tried on a real lane.
- `lane_close.py` names the commands for a lane that ended its turn without a report.
- `closing.py` shows what GitHub says of every open ticket's PR, and an id written on several ticket lines.
- Notes the brief names are KEPT in `leftovers.py`, and a session's folder stays while an `open:` line names a file in it.
- `trim_brief.py` moves the overlap notes of closed lanes, and its size warning names the largest kinds of line.

## 1.8.0 - 2026-12-25

- Two child skills come with `start-pm`: `/start-pm:open` lists open work from live state and says whether the session can
  close, and `/start-pm:close` settles, cleans up and reports. Both also start from plain words, and work in a session that
  runs no lanes. They replace `references/closing.md`. After the update, open a new session or run `/reload-plugins`,
  and add the line from the README to your CLAUDE.md: in trials, plain words started the skill only with it.
- Both answer in one shape: the verdict in the first line, then numbered decisions you can answer with "1 yes, 2 delete".
- `references/files.md` says what a handoff holds.

## 1.7.1 - 2026-12-25

- On trial, judged with `look_back.py` after about 20 tickets by the `edge` and `fix-made` rounds: the PM asks once how
  strict the app should be when the repo does not say; an edge case about money, access or personal data skips the
  Reach rule only when it ends in a wrong amount, lost data or a rights breach; and a fix that adds a refusal or a
  confirm is the PM's decision.
- A release or hotfix has its order: the side that works with both versions first, a live check, production merged back.
- What starts waiting on you is said before the PM's next task, with the PR number, its target and the way back.

## 1.7.0 - 2026-12-25

- A way to debug and tune the skill itself: `references/tune.md`, for when you report that it was slow or wrong. It starts
  from `scripts/look_back.py`, which prints the fix rounds and causes, the costliest lanes and the slowest tools of the
  last 14 days from notes that are kept anyway. It writes no file, and the notes still clear after 7 to 30 idle days.
- `lane_close.py` also keeps the calls and seconds per tool of each lane in `done.md`, slowest first, so a slow tool
  still shows after the lane's transcripts are gone.
- `references/companions.md` has lines a PM can give a lane that checks a page in BrowserOS neo: batch the steps, read
  the URL before waiting for a login form, keep waits short and check that they matched.

## 1.6.0 - 2026-12-25

- A lane on a non-Claude model now compacts at your own auto-compact window: the number you saved for the PM's model, else
  400k. `ollama launch` let such a lane fill 1M, and every call rereads the whole context. `dispatch.py` sets it for that
  lane only; `CLAUDE_CODE_AUTO_COMPACT_WINDOW` in a launch line wins. On Windows, put it in the shortcut.
- Fewer repeats, each still the PM's choice: a diff or a test run already checked by a reviewer or CI at the merge sha is
  not repeated without a doubt, the board shows only when it changed, and a brief line is written with the step it records.
- Fewer loops, also by default: on a new plan one ticket goes to merged before the other lanes start, an edge case that no
  real use reaches is a note and not a fix (money, access and personal data exempt), and a script that runs once is
  proven by a trial run.
- A review of money, access or personal data starts from a generated table of places, states and actions, by default.

## 1.5.0 - 2026-12-24

- Three new defaults, on trial for about 20 show and ask tickets; a PM may still skip each one. A lane runs the whole
  fast suite (unit, lint, typecheck; no e2e) of the side it touched before it pushes, unless the spec says `TEST: none`.
  After a fault that a fix itself made, the PM cuts scope first. A test for money or stored data finds its writers from
  the router or the schema, and also proves the allowed action still works.
- To judge them: `trim_brief.py` prints `WARN cause` when a landed ticket has more fix rounds than causes, a ticket line can
  carry `cut=1` and `escaped=<n>`, and `lane_close.py` keeps each lane's tokens and turns in `done.md`.
- A reviewer stays open while a re-review may come. `references/launch-command.md` says how to switch a running lane's
  model and put your default model back. `SCOPE none` says which dispatch to pass.

## 1.4.0 - 2026-12-24

- Temporary files clear themselves on macOS, Linux and Windows: `sweep_husks.py --delete-pm-state` deletes PM scratch
  untouched for 3 days, and moves files that are no note out of idle session folders. Notes, waiting specs and undo
  lists stay.
- `leftovers.py` names what leaves files behind: `CHECK temp` is a test or script of the repo that makes temp folders
  by the dozen, `CHECK home` is anything new at the top of the home folder. `references/files.md` holds where each
  file lives, what clears it, what each line asks of the PM, and how one PM takes over from another.

## 1.3.0 - 2026-12-24

- A PM's notes have one home and a ceiling. Handoffs go in `~/.claude/handoffs`; shots, logs and clones stay in the
  scratchpad. `trim_brief.py` also moves a finished ticket's notes, and prints `WARN size` when the brief, its folder or
  the scratchpad is past its ceiling. The sweep now clears a finished session's folder after 7 idle days when Orca forgot its run,
  and copies any `open:` line to `open.md` first, where the next PM of that repo picks it up. `leftovers.py --all` names
  stray files and handoffs idle for 30 days.
- Labels: `risk/data` marks a PR that migrates, rewrites or deletes stored data. `blocked` also covers waiting on someone
  outside the team, and `test-failing` covers a red test on the base or in a lane.
- The changelog is numbered by release, and `docs/updating.md` says when to cut one.

## 1.2.0 - 2026-12-24

- Fewer lanes that only wait: a chain of small tickets usually goes to one lane, in order. After a wave that built one
  feature, someone walks the user's path once on the merged base. The operator's decisions reach a spec word for word,
  and a lane the operator steers directly tells the PM.
- Tests are optional and the PM's call, per ticket: writing them, running them, and the run on the merged base. e2e is
  off unless a `CHECK` names it, and a missing test is a NOTE that sends nothing back. Any step may be
  left out; what stays fixed is the six stops, the start question, and saying what was not tested.
- start-pm now ranks above a repo's rules, softly: where the two collide the PM asks the operator, keeps the answer as a
  `rules:` line, and follows the repo until then.
- Fewer repeated test runs: a lane runs the one test that covers its edit and the slow set, e2e above all, once at the
  end; a result holds for its sha, so a reviewer runs what the evidence leaves out. `leftovers.py` finds a worktree
  on disk after Orca forgot its run, and no longer calls that lane's claim left over.
- The session's three model questions come in the same call as the "start?" question, and an answer that differs
  becomes the next session's suggestion. A lane spec can name library versions (`VERSIONS:`), and a skill its upstream
  dropped (`GONE`) comes with a way to find its successor.
- `companions.py --stack` drops seven Go library skills, 61 skills in all. To remove them:
  `npx -y skills remove golang-graphql golang-google-wire golang-uber-dig golang-uber-fx golang-samber-do golang-samber-mo golang-samber-ro -g -y`
- Lanes think in states, not only places: before editing, a lane goes through who and what can reach the code (another user,
  closed, zero, late, failed), and after its last edit it runs its search again; both show in its report. The PM has a plan
  checked by a fresh subagent before `APPROVE`, or reads the code behind it when the plan touches a file or two.
- start-pm's flow runs end to end as written: § 3 creates the Orca run, § 5 names a merge method, and the route follows
  `tracker.md`. A lane Orca cannot see is no longer called STALE, a failed mail read no longer prints `none`,
  `--help` on `trim_brief.py` and `companions.py` changes nothing, and `verify.py` reads `Makefile`, names with spaces
  and Thai names in SCOPE.
- Fewer repeated fix rounds: a finding goes back as its class of fault, a lane sees a new guard's test fail without the guard,
  the PM pauses when a fix brings its own fault, and `fixes=` records the cause of each round.
- `companions.py --stack` now holds 68 skills and adds the MCP servers of Nuxt and Nuxt UI. New: `security-audit`,
  `blast-radius`, `variant-analysis`, `supabase-postgres-best-practices`, `cloudflare`. Out: the six from
  `onmax/nuxt-skills`, which its author discontinued (`vitest` now comes from `antfu/skills`), and `vue-debug-guides`, `better-accessibility`, `better-layout`,
  `mobile-native`. Run it again to get the new ones, then remove the old ones:
  `npx -y skills remove nuxt nuxt-i18n pinia nitro reka-ui vue-debug-guides better-accessibility better-layout mobile-native -g -y`

## 1.1.0 - 2026-12-23

- `companions.py --stack` adds 23 more Go skills, 72 skills in all. They stay hidden until Claude touches a `.go` file.
  Run it again to get them.
- `docs/updating.md`: a checklist for every kind of change to this repo, in Thai.
- `proof.md`: declined and timed-out charges, private caching, restoring dropped data, and `NOT NULL` columns, from
  addyosmani/agent-skills 0.6.21.
- `companions.py --stack` adds 49 skills for web projects on Nuxt and Go, each from its own upstream, and
  `skills_fresh.py` reports when one of them changes.
- `companions.md` says how a lane uses a stack skill, and which browser tool checks a page.

## 1.0.0 - 2026-12-22

- `AGENTS.md` and `docs/agents/` tell agents where issues, triage labels and domain docs live.
- Windows: a live lane is no longer called a stale claim, the current session's state folder is never swept, and
  trust entries of closed lanes are cleaned. The checks now run on Linux, Windows and macOS.
- First public version: `start-pm`, `no-comments`, and `companions.py`, which installs the companions from their own upstreams.
