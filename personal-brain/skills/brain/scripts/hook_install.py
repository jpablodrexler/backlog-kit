#!/usr/bin/env python3
"""Add (or remove) the brain's hooks in the user's Claude Code settings.

    python3 hook_install.py                   # auto-save: SessionEnd hook
    python3 hook_install.py --sync            # git sync: SessionStart hook
    python3 hook_install.py [--sync] --remove # disable either

Edits $CLAUDE_HOME/settings.json (default ~/.claude/settings.json); keeps everything else.
"""
import json
import os
import sys
from pathlib import Path


def settings_path():
    return Path(os.environ.get("CLAUDE_HOME") or Path.home() / ".claude") / "settings.json"


def main(argv):
    sync = "--sync" in argv
    event, name, args, timeout = ("SessionStart", "brain.py", " sync --hook", 60) if sync else ("SessionEnd", "session_end.py", "", 30)
    label = "git sync" if sync else "auto-save"
    script = Path(__file__).resolve().with_name(name)
    command = f'"{sys.executable}" "{script}"{args}'
    path = settings_path()
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    groups = data.setdefault("hooks", {}).setdefault(event, [])
    mine = lambda h: name in h.get("command", "") and "brain" in h.get("command", "").lower()
    for g in groups:                                  # drop any earlier copy of this hook
        g["hooks"] = [h for h in g.get("hooks", []) if not mine(h)]
    groups[:] = [g for g in groups if g.get("hooks")]
    if "--remove" not in argv:
        groups.append({"hooks": [{"type": "command", "command": command, "timeout": timeout}]})
    if not groups:
        del data["hooks"][event]
    if not data["hooks"]:
        del data["hooks"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print((f"{label} removed from " if "--remove" in argv else f"{label} enabled in ") + str(path))


if __name__ == "__main__":
    main(sys.argv[1:])
