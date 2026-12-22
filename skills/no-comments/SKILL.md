---
name: no-comments
description: Comment sweep - delete comments that restate code, narrate history, excuse stubs or hold dead code; keep directives, outside reasons and hidden rules. Use to clear comments over a folder, a file list or a diff.
---

# No comments

The code says what it does. A comment survives only when it carries something the code cannot: an
instruction a tool reads, a reason that lives outside this codebase, or a rule the code obeys but
cannot show. Everything else is **noise** and goes. The diff is **comment-only**: no code token changes.

Rewritten from cursor/plugins `pstack/skills/no-comments` without its subagent, so one lane runs it end to end.

## Scope

The caller's folders, files or diff. Without one: the current branch's diff against its base.

Out of scope, untouched: generated files (`*.d.ts` a tool writes, lockfiles, `.nuxt/`, `dist/`),
vendored code, applied migrations (their comments are the record of a past change), and Markdown, JSON
and YAML docs.

## Keep

A kept comment loses its padding, never a fact: every rule, number, exception, owner decision and
twin it names survives, stated exactly (`<=` stays "on or before"). Wrap at the file's usual width;
a table or ordered list stays one item per line. English.

1. **Directive**: a tool reads it. `//go:build`, `//go:embed`, `//go:generate`, `//nolint`,
   `eslint-disable*` (with its `-- reason`), `@ts-expect-error`, `@ts-ignore`, `prettier-ignore`,
   `/* @vite-ignore */`, `/// <reference>`, `#!`, SPDX or licence headers, API doc annotations.
2. **Outside reason**: the why sits in something we cannot change: a third-party API or library
   quirk, a browser or platform bug, framework behaviour, a legal, tax or money rule, a security
   choice a reader would otherwise "simplify" away. The comment names that outside thing.
3. **Hidden rule**: a business rule, edge case, concurrency or ordering constraint the code obeys but
   cannot show, such as "a due date on or before trial_end is free". State the rule, not its history.
4. **Decision pointer**: an ADR or issue number on code whose shape a reader would otherwise undo,
   such as `(ADR 0034)`. Keep the pointer and one clause of why; the ADR holds the rest.
5. **Coupling**: "keep in sync with `<path>`", "Go twin of <rule or migration>" or "do not remove". Keep it and list it under ENCODE
   in the report: a type, test or lint could replace it later. The sweep does not build that.

## Noise

Delete every comment that:

- restates the next line, the name or the signature (including doc blocks that repeat parameter names and types)
- narrates history: ticket tags (`#2810 T3:`), "added for", "fixed", "NEW:", "was X, now Y", "previously"
- excuses a stub: "simplified for brevity", "in a real app you would...", "replace with actual call"; report the stub
- holds commented-out code
- is a banner, divider or section label
- is a `TODO` / `FIXME` with no open issue number; copy its text into the report first

Inline trailing comments go the same way: `x := 1 // set x` becomes `x := 1`, nothing else on the line changes.

## Steps

1. List every in-scope file. Done when the list is written in your notes with its count.
2. Walk each file top to bottom; sort every comment into a Keep class or Noise. Delete Noise, shorten
   Keep to one line. Done when every listed file is walked; a file with no change is still walked.
3. Prove the diff is comment-only:
   ```sh
   git diff -U0 <base> -- <scope> | grep -E '^\+[^+]' | grep -v -E '^\+\s*(//|/\*|\*|<!--|#|$)'
   ```
   Each printed line must equal its removed partner minus a trailing comment. Any other printed line
   is a code change: revert it. Import order, blank lines between code and gofmt or prettier
   regrouping are code changes too. Then run the repo's own lint, typecheck, test and build (Go: `gofmt -l`
   empty, `go vet ./...`, `go test ./...`). Done when the grep leaves only trailing-comment lines and
   every check exits 0.
4. Report: files walked, comments deleted, kept per class (Directive, Outside reason, Hidden rule,
   Decision pointer, Coupling), the ENCODE list (`file:line`), removed TODOs with their text, and any comment you
   could not classify (kept, with `file:line`).
