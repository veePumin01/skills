#!/usr/bin/env python3
"""Install the companions start-pm works with, each from its own upstream: python3 companions.py [--stack] [--dry-run]

Matt Pocock's skills, Orca's two skills for lanes, and the caveman and ponytail plugins of Claude Code.
--stack adds a set for web projects on Nuxt and Go. An installed skill puts its description in every
session, unless it sets `paths`: then it waits for a matching file. docs/updating.md says which to add.
Safe to run again. A failed step does not stop the others; any failure exits 1.
"""
import shutil, subprocess, sys

SKILLS = ("npx", "-y", "skills", "add")
PLUGIN = ("claude", "plugin")
STEPS = (
    (*SKILLS, "mattpocock/skills", "--skill", "*", "-g", "-y"),
    (*SKILLS, "stablyai/orca", "--skill", "orchestration", "--skill", "orca-cli", "-g", "-y"),
    (*PLUGIN, "marketplace", "add", "JuliusBrussee/caveman"),
    (*PLUGIN, "install", "caveman@caveman"),
    (*PLUGIN, "marketplace", "add", "DietrichGebert/ponytail"),
    (*PLUGIN, "install", "ponytail@ponytail"),
)
STACK = tuple((*SKILLS, source, *(x for name in names for x in ("--skill", name)), "-g", "-y") for source, names in (
    ("https://ui.nuxt.com", ("nuxt-ui",)),  # the site's own copy: cloning nuxt/ui runs past a minute
    ("harlan-zw/nuxt-seo", ("nuxtjs-seo",)),
    # No longer maintained. Its `nuxt` and `nitro` teach Nuxt 5: README.md says what differs on Nuxt 4.
    ("onmax/nuxt-skills", ("nuxt", "nuxt-i18n", "pinia", "nitro", "reka-ui", "vitest")),
    ("vuejs-ai/skills", ("vue-best-practices", "vue-debug-guides")),  # the maintained original of onmax's copies
    ("amElnagdy/guard-skills", ("test-guard",)),
    ("jakubkrehel/skills", ("better-accessibility", "better-layout")),
    ("emilkowalski/skills", ("mobile-native",)),
    ("coreyhaines31/marketingskills", ("seo-audit", "schema", "ai-seo")),
    ("Illyism/seo-skills", ("domain-migration",)),
    # golang-how-to picks among the rest, which set `paths` and stay out of sessions that touch no .go file.
    # Left out: the six others without `paths`, which would sit in every session.
    ("samber/cc-skills-golang", ("golang-how-to", "golang-benchmark", "golang-cli", "golang-code-style",
                                 "golang-concurrency", "golang-context", "golang-data-structures", "golang-database",
                                 "golang-dependency-injection", "golang-design-patterns", "golang-documentation",
                                 "golang-error-handling", "golang-google-wire", "golang-gopls", "golang-graphql",
                                 "golang-grpc", "golang-lint", "golang-modernize", "golang-naming",
                                 "golang-observability", "golang-performance", "golang-refactoring", "golang-safety",
                                 "golang-samber-do", "golang-samber-hot", "golang-samber-lo", "golang-samber-mo",
                                 "golang-samber-oops", "golang-samber-ro", "golang-samber-slog", "golang-security",
                                 "golang-spf13-cobra", "golang-spf13-viper", "golang-stretchr-testify",
                                 "golang-structs-interfaces", "golang-swagger", "golang-testing",
                                 "golang-troubleshooting", "golang-uber-dig", "golang-uber-fx")),
    ("docker/skills", ("docker-destructive-guardrails", "docker-build-strategies", "docker-compose-patterns")),
    ("ueberdosis/tiptap", ("tiptap",)),
    ("greensock/gsap-skills", ("gsap-core", "gsap-frameworks", "gsap-scrolltrigger", "gsap-timeline", "gsap-plugins",
                               "gsap-utils", "gsap-performance")),
    ("microsoft/playwright-cli", ("playwright-cli",)),
    ("phuryn/product-engineering", ("saas-authorization", "transactional-email")),
))


def main(dry_run=False, stack=False):
    failed = []
    for step in STEPS + (STACK if stack else ()):
        print("$ " + " ".join(step), flush=True)
        if dry_run:
            continue
        exe = shutil.which(step[0])  # finds npx.cmd on Windows
        if not exe or subprocess.run([exe, *step[1:]]).returncode:
            failed.append(" ".join(step) + ("" if exe else f"  ({step[0]} is not on PATH)"))
    for line in failed:
        print("FAILED " + line)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main("--dry-run" in sys.argv[1:], "--stack" in sys.argv[1:]))
