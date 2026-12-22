# An example shortcut: Claude Code on Ollama cloud

For an operator with an Ollama API key and no shortcut yet. It needs Claude Code, not the Ollama app. The
name `occ` is an example; they pick their own. When this page and
<https://docs.ollama.com/integrations/claude-code> differ, follow that one.

1. The operator stores the key themselves, in their own terminal, never in this chat. Then they open a new
   terminal and restart Orca.

   macOS or Linux with zsh (for bash, `~/.bashrc`):

   ```sh
   printf 'Ollama API key: '; read -rs K; echo; (umask 077; printf 'export OLLAMA_API_KEY=%s\n' "$K" >> ~/.zshenv); unset K
   ```

   Windows PowerShell:

   ```powershell
   [Environment]::SetEnvironmentVariable('OLLAMA_API_KEY', (Read-Host 'Ollama API key'), 'User')
   ```

2. Show them the file and save it after their yes, in the folder that holds `claude` (`command -v claude`,
   `where claude`).

   macOS or Linux, `occ`, then `chmod +x`:

   ```sh
   #!/bin/sh
   # occ --model <m> [any claude option]
   [ "$1" = --model ] && [ -n "$2" ] || { echo "usage: occ --model <model> [options]" >&2; exit 2; }
   [ -n "$OLLAMA_API_KEY" ] || { echo "OLLAMA_API_KEY is not set" >&2; exit 2; }
   export ANTHROPIC_BASE_URL=https://ollama.com ANTHROPIC_AUTH_TOKEN="$OLLAMA_API_KEY" ANTHROPIC_API_KEY=""
   export ANTHROPIC_DEFAULT_OPUS_MODEL="$2" ANTHROPIC_DEFAULT_SONNET_MODEL="$2"
   export ANTHROPIC_DEFAULT_HAIKU_MODEL="$2" CLAUDE_CODE_SUBAGENT_MODEL="$2"
   exec claude "$@"
   ```

   Windows, `occ.cmd`:

   ```bat
   @echo off
   rem occ --model MODEL [any claude option]
   setlocal
   if /i not "%~1"=="--model" goto usage
   if "%~2"=="" goto usage
   if not defined OLLAMA_API_KEY echo OLLAMA_API_KEY is not set & exit /b 2
   set "ANTHROPIC_BASE_URL=https://ollama.com"
   set "ANTHROPIC_AUTH_TOKEN=%OLLAMA_API_KEY%"
   set "ANTHROPIC_API_KEY="
   set "ANTHROPIC_DEFAULT_OPUS_MODEL=%~2"
   set "ANTHROPIC_DEFAULT_SONNET_MODEL=%~2"
   set "ANTHROPIC_DEFAULT_HAIKU_MODEL=%~2"
   set "CLAUDE_CODE_SUBAGENT_MODEL=%~2"
   claude %*
   exit /b %errorlevel%
   :usage
   echo usage: occ --model MODEL [options]
   exit /b 2
   ```

3. Prove it: `occ --model <m> -p "reply with ok"` prints ok.

An `env` block in Claude's settings overrides the shortcut: `/status` shows the address in use. A key that
reached a chat or a file in git is leaked: tell the operator to replace it.
