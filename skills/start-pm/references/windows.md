# Windows

Claude Code, Git for Windows, Python 3, `gh`
and Orca are installed first; `where claude`, `where git`, `where gh`, `where orca` each print a path.

- Run the kit's scripts as `py -3 <skill folder>\scripts\<name>.py`; `python3` may open the Store.
- Shell lines in these pages are for Git Bash, which Claude Code's Bash tool uses. In PowerShell, use the
  same commands without `$(...)`, `~` in quotes or pipes between two `git` calls.
- The launch line uses the shortcut's bare name (`occ --model <m>`): a full path with a space in it breaks
  in the shell. A `doskey` alias does not exist in a lane's terminal; a `.cmd` file does.
- `dispatch.py` cannot set the compact window here: put `CLAUDE_CODE_AUTO_COMPACT_WINDOW` in the shortcut
  (`references/launch-command.md` § When a lane compacts).
- Quote a path with a space as one argument: `--worktree "path:C:\Users\An Intern\lane"`.
- `dispatch.py` says the terminal shows no agent prompt although Claude is open: read the tail it
  printed, and report it as a kit bug.

Checked by simulation, not on a real Windows machine: on the first run, start one ship ticket and fix what
fails before starting more lanes.
