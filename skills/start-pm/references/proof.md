# Proof by kind of ticket

Ideas from faults that got through, neither a checklist nor a limit: most tickets need none, and whoever does the work
may prove it another way or look further. Put the ones that fit this ticket on the review spec's `PROOF:` line, or in the
builder's `CHECK` lines where a command can show it.
Where RTK shortens output and every line of a diff or log is the proof, run `rtk bypass <command>`.

## Risk: money, access, personal data

- The refused person was tried, not only the allowed one: another role, another owner, signed out. Try the
  request itself too, with a field this person may not change.
- The same request sent twice moves money once. A timeout stays open until the provider answers; it is never
  written as "failed".
- An answer that differs by viewer is asked for as two users, through the cache that production uses.
- What an approval or a dry run showed still holds at the write, or the write refuses: change each shown value
  alone, deleted included.
- A command printed for a person is pasted into their interactive shell (`zsh -f -i`, bash) against a throwaway
  target. It holds no explanation, and a failed step never reaches the write (`c=$(...) && git push ...`). Recovery steps work in the order they are printed.
- A delete, move or write whose path comes from data checks the resolved path and its owner first.

## Data: a migration, a copy, a removal

- Old and new code both run at every step, because a deploy overlaps them. The step that destroys ships last,
  after a backup that was restored once.
- Killed midway and run again, it loses and doubles nothing; a second full run changes nothing.
- A copy is counted at both ends, with rows on the exact edge of each batch, and with two sources whose names or
  labels overlap.

## Screen: a page, a form, a component

- It follows a reference: reference, approved mock and real page side by side at one width, each difference
  chosen or a fault. The PM does it when the lane may not see the reference.
- Used in a browser at 320 px and at a desktop width, by mouse and by keyboard, with the console open. Each control the
  change adds or touches was tried.
- What a user comes to do there, done to its end: saved, reloaded, still there. A form can look right, pass its tests and
  save nothing.
- The empty, loading, failing and very long states were each seen. After a refused save, the screen shows what the
  server holds.
- A state or control nobody looked at is reported as not checked, never as a pass.

## Speed: a ticket that claims to be faster

- Before and after on one machine, production build, at least five runs each, taken in turns: the median, the range
  and the errors. A gap inside the range is no difference.

## Shared code: a change other code calls

- Look where a search stops: the JSON another service reads, a column, a cache key, a flag, a second repo.
- Name the one fact the change is safe because of, and prove it with a script that runs the real code.
- A new gate or lint rule fails once on a planted violation before it counts.
