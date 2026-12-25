# Proof by kind of ticket

A menu, not a list to complete: paste the lines this ticket needs into the review spec's `PROOF:` line, or
into the builder's `CHECK` lines where a command can show it. Most tickets need none; the
`BAR:` line already covers every ticket.

When a ticket is mostly about one of these, its `START:` line also gives the full checklist, always current:
`https://raw.githubusercontent.com/addyosmani/agent-skills/main/references/<name>-checklist.md`, with
`security`, `accessibility`, `performance` or `observability` as the name. Use the items the ticket touches.

## Risk: money, access, personal data

- Every protected path checks who is asking and whether they own the object, before the side effect; a
  test covers the refused principal.
- Input from outside is allowlisted; queries are parameterized; a fetch goes to known hosts.
- An update writes only the fields this caller may change, never the request body whole: a test sends an
  owner field and sees it ignored.
- Money moves once: a retried request claims its idempotency key atomically, shown by a repeated run.
- A declined charge is a final answer, recorded and replayed on retry. A timeout is an unknown one: it stays
  open until the provider says what happened, never "failed".
- A response that differs by viewer is cached `private` or not at all; a test asks as two users.
- A path built from data is resolved, then checked for root and owner, before any delete, move or write.
- Personal data has a purpose, a retention limit, and a deletion that reaches caches and backups.
- State shared between requests holds with the processes run apart, as they are deployed.
- What an approval or a dry run showed still holds at the write, or the write refuses: change each shown value
  alone, deleted included.
- A command printed for someone to run later: a failed step never reaches the write (`c=$(...) && git push ...`),
  and it was run in bash and in their shell, against a throwaway target, with its first step failing.
- A Critical or Required finding carries a rerunnable exploit or a refusing run.

## Migration: schema, stored data, removing a feature

- Expand, backfill, contract: old and new code both run at every step, and the destructive step ships
  last, on its own.
- Up, down and up again on a copy of real-shaped data, output shown. A `down` restores the shape, not the
  data: before a drop, back up what it deletes and show the restore.
- A `NOT NULL` column is made nullable before the code stops writing it, or every insert fails until the drop.
- A second run changes nothing; a run killed midway completes when run again.
- Before a removal: usage measured from logs, and a search on the fresh base finds no reference.

## Dependency: a version bump, a new package, a refactor

- The changelog is read, and the lockfile diff including transitive moves; one dependency per change.
- A new package is checked for advisories and look-alike names.
- A new gate (bundle size, import cycles, a lint rule) fails once on a planted violation before it counts:
  a misconfigured one exits 0 on everything.
- Behaviour is pinned before the change by a test or an equivalence run that gives the same output after.

## Screen: a page, a form, a component

- It follows a reference: reference, approved mock and real page side by side at one width, each difference
  chosen or a fault. The PM does it when the lane may not see the reference.
- Driven in a browser at a phone and a desktop width: no sideways scroll, no error in the console.
- Every action works by keyboard, with visible focus; a dialog holds focus and gives it back.
- Every input has a label; an error names its field and shows by more than colour. Text contrast is 4.5:1.
- The empty, loading, failing and very long states were each seen, not assumed.
- An optimistic update refetches once the request settles, so a refused change does not stay on screen.

## Speed: a ticket that claims to be faster

- Before and after on the same machine, built as production builds it, at least five runs each, taken in
  turns; report the median and the range. A gap inside the range is no difference.
- Name what limits it now. Count errors too: a failing request is often a fast one.
- The path the user waits on got faster, not only the function.
- A page's Core Web Vitals come from a performance trace; DevTools MCP's `lighthouse_audit` leaves
  performance out.

## Running service: a new endpoint, job or outside call

- Force one failure: the log line names the request and the cause, and holds no secret or personal data.
- Every outside call has a timeout, and a retry that cannot repeat the side effect.
- A rate limit or IP rule keys on the client as the proxy reports it (Cloudflare's header, or `trust proxy`
  set to the hop count, not `true`); a test sends two clients through one proxy.
- Rate, errors and duration are visible where the team already looks; an alert was fired once on purpose.

## Model: a prompt, an agent, a tool an AI may call

- Text from users, files or pages is data: one test feeds it an instruction, and nothing obeys.
- Model output is checked like user input before it reaches a query, a shell, a page or a payment.
- Tools get the least access that works, and spend per user has a limit.

## Shared code: a change other code calls

- Look where a search stops: the JSON another service reads, a column, a cache key, a flag, a second repo.
- Name the one fact the change is safe because of, and prove it with a script that runs the real code.
