"""Test helper: put a fake command (a /bin/sh script) at `path` and return the path that starts it."""
import os, sys


def fake_cli(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.chmod(path, 0o755)
    if sys.platform != "win32":
        return path
    # Windows starts no shell script: a .cmd hands it to the sh that Git for Windows brings
    with open(path + ".cmd", "w", encoding="utf-8") as f:
        f.write(f'@sh "{path}" %*\n')
    return path + ".cmd"
