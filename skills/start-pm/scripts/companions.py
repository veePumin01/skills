#!/usr/bin/env python3
"""Install the companions start-pm works with, each from its own upstream: python3 companions.py [--dry-run]

Matt Pocock's skills, Orca's two skills for lanes, and the caveman and ponytail plugins of Claude Code.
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


def main(dry_run=False):
    failed = []
    for step in STEPS:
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
    sys.exit(main("--dry-run" in sys.argv[1:]))
