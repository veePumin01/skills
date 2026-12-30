# Stack skills to offer when a ticket needs one

`companions.py --stack` installs only what most web projects use. These were tried with it and left out: a skill's
description sits in every session, and a strong model knows most of this already. The list is a start, not a limit:
any skill the ticket gains from may be offered (`references/companions.md` § Stack skills in a lane).

Install one on the operator's yes: `npx -y skills add <source> --skill <name> -g -y`. Without `-g` it goes into the
repo you stand in only, which fits a skill that one repo needs.

| Source | Skills | For |
|---|---|---|
| `https://ui.nuxt.com` | `nuxt-ui` | pages with Nuxt UI, where its MCP server is not connected |
| `vuejs-ai/skills` | `vue-best-practices` | Vue components |
| `harlan-zw/nuxt-seo` | `nuxtjs-seo` | robots, sitemap and OG images with `@nuxtjs/seo` |
| `coreyhaines31/marketingskills` | `seo-audit`, `schema`, `ai-seo` | an SEO audit, JSON-LD, being found by AI search |
| `Illyism/seo-skills` | `domain-migration` | a domain move, or many URLs that change |
| `cursor/plugins` | `blast-radius` | what a change can break, proven by a run; starts only when typed or read |
| `trailofbits/skills` | `variant-analysis` | other places with the bug you just found |
| `supabase/agent-skills` | `supabase-postgres-best-practices` | PostgreSQL queries, indexes and schema |
| `docker/skills` | `docker-build-strategies`, `docker-compose-patterns`, `docker-destructive-guardrails` | a Dockerfile, a `compose.yaml`, a question before Docker deletes |
| `ueberdosis/tiptap` | `tiptap` | a rich text editor |
| `phuryn/product-engineering` | `saas-authorization`, `transactional-email` | who may see or change what; email sent once and not lost |
| `samber/cc-skills-golang` | the table below | Go |

`golang-how-to` picks among the Go skills. All the others wait for a `.go` file, so they cost nothing in a repo without Go.

| Go work | Skills |
|---|---|
| choose | `golang-how-to` |
| an API | `golang-database`, `golang-swagger`, `golang-error-handling`, `golang-security`, `golang-testing`, `golang-grpc` |
| style and design | `golang-code-style`, `golang-naming`, `golang-design-patterns`, `golang-data-structures`, `golang-structs-interfaces`, `golang-dependency-injection`, `golang-documentation` |
| refactor, lint | `golang-refactoring`, `golang-modernize`, `golang-lint` |
| panics, races, timeouts | `golang-safety`, `golang-concurrency`, `golang-context` |
| find a cause | `golang-troubleshooting`, `golang-gopls` |
| speed and signals | `golang-performance`, `golang-benchmark`, `golang-observability` |
| a command line tool | `golang-cli`, `golang-spf13-cobra`, `golang-spf13-viper` |
| a library the repo already has | `golang-stretchr-testify`, `golang-samber-hot`, `golang-samber-lo`, `golang-samber-oops`, `golang-samber-slog` |

Advice in two of them not to follow as written; put it in the lane's `RULES:`:

- `golang-troubleshooting` runs `env | grep API_KEY`, which prints a secret: look at variable names only. Its
  `go mod edit -go=1.21` lowers the project's Go version.
- `golang-documentation` sets its own README layout and files such as `llms.txt`: take its part on doc comments only.
