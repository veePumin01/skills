#!/usr/bin/env python3
"""Install the companions start-pm works with, each from its own upstream: python3 companions.py [--stack] [--dry-run]

Matt Pocock's skills, Orca's two skills for lanes, and the caveman and ponytail plugins of Claude Code.
--stack adds a short list for web projects on Nuxt and Go. Every installed skill puts
its description in every session: add one only for a library most of the team's projects share.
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
    # The 14 its author recommends installing together, then three this stack needs.
    ("samber/cc-skills-golang", ("golang-how-to", "golang-code-style", "golang-data-structures", "golang-database",
                                 "golang-design-patterns", "golang-documentation", "golang-error-handling",
                                 "golang-modernize", "golang-naming", "golang-refactoring", "golang-safety",
                                 "golang-security", "golang-testing", "golang-troubleshooting",
                                 "golang-concurrency", "golang-context", "golang-swagger")),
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
