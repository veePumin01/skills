#!/usr/bin/env python3
"""Install the companions start-pm works with, each from its own upstream: python3 companions.py [--stack] [--dry-run]

Matt Pocock's skills, Orca's two skills for lanes, and the caveman and ponytail plugins of Claude Code.
--stack adds a set for web projects on Nuxt and Go, and the MCP servers of Nuxt and Nuxt UI. An installed skill puts its description in every
session, unless it sets `paths`: then it waits for a matching file. docs/updating.md says which to add.
Safe to run again. A failed step does not stop the others; any failure exits 1.
"""
import argparse, shutil, subprocess, sys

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
    ("vuejs-ai/skills", ("vue-best-practices",)),
    ("antfu/skills", ("vitest",)),
    ("amElnagdy/guard-skills", ("test-guard",)),
    ("cloudflare/security-audit-skill", ("security-audit",)),
    ("cursor/plugins", ("blast-radius",)),
    ("trailofbits/skills", ("variant-analysis",)),
    ("supabase/agent-skills", ("supabase-postgres-best-practices",)),
    ("cloudflare/skills", ("cloudflare",)),
    ("coreyhaines31/marketingskills", ("seo-audit", "schema", "ai-seo")),
    ("Illyism/seo-skills", ("domain-migration",)),
    # golang-how-to picks among the rest, which set `paths` and stay out of sessions that touch no .go file.
    # Left out: the six others without `paths`, which would sit in every session.
    ("samber/cc-skills-golang", ("golang-how-to", "golang-benchmark", "golang-cli", "golang-code-style",
                                 "golang-concurrency", "golang-context", "golang-data-structures",
                                 "golang-database", "golang-dependency-injection", "golang-design-patterns",
                                 "golang-documentation", "golang-error-handling", "golang-gopls",
                                 "golang-grpc", "golang-lint", "golang-modernize", "golang-naming",
                                 "golang-observability", "golang-performance", "golang-refactoring",
                                 "golang-safety", "golang-samber-hot", "golang-samber-lo",
                                 "golang-samber-oops", "golang-samber-slog", "golang-security",
                                 "golang-spf13-cobra", "golang-spf13-viper", "golang-stretchr-testify",
                                 "golang-structs-interfaces", "golang-swagger", "golang-testing",
                                 "golang-troubleshooting")),
    ("docker/skills", ("docker-destructive-guardrails", "docker-build-strategies", "docker-compose-patterns")),
    ("ueberdosis/tiptap", ("tiptap",)),
    ("greensock/gsap-skills", ("gsap-core", "gsap-frameworks", "gsap-scrolltrigger", "gsap-timeline", "gsap-plugins",
                               "gsap-utils", "gsap-performance")),
    ("microsoft/playwright-cli", ("playwright-cli",)),
    ("phuryn/product-engineering", ("saas-authorization", "transactional-email")),
))
# Current docs from the makers, for every Nuxt version, in place of a skill that ages.
MCP = (("nuxt-remote", "https://nuxt.com/mcp"), ("nuxt-ui-remote", "https://ui.nuxt.com/mcp"))


def has_mcp(name):
    exe = shutil.which("claude")
    return bool(exe) and not subprocess.run([exe, "mcp", "get", name], capture_output=True).returncode


def main(dry_run=False, stack=False):
    failed = []
    mcp = tuple(("claude", "mcp", "add", "--transport", "http", "-s", "user", *server) for server in MCP)
    for step in STEPS + (STACK + mcp if stack else ()):
        print("$ " + " ".join(step), flush=True)
        if dry_run:
            continue
        if step in mcp and has_mcp(step[-2]):  # `mcp add` fails on a name it already has
            print(f"{step[-2]} is already there")
            continue
        exe = shutil.which(step[0])  # finds npx.cmd on Windows
        if not exe or subprocess.run([exe, *step[1:]]).returncode:
            failed.append(" ".join(step) + ("" if exe else f"  ({step[0]} is not on PATH)"))
    for line in failed:
        print("FAILED " + line)
    return 1 if failed else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stack", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    sys.exit(main(a.dry_run, a.stack))
