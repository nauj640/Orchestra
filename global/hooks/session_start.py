#!/usr/bin/env python3
"""Read-only, bounded notification for initialized projects."""
import json
import sys
from pathlib import Path


def notice(event):
    cwd = event.get("cwd")
    if not isinstance(cwd, str) or not cwd:
        return None
    root = Path(cwd)
    ai = root / ".ai"
    policy = ai / "politica.json"
    if not root.is_absolute() or any(p.is_symlink() for p in (policy, *policy.parents)):
        return None
    if not policy.is_file():
        return None
    if (ai / "handoff.md").is_file() or (ai / "tareas.json").is_file():
        return "Orchestra: hay estado local. Para continuar, usa /orchestra:resume; no relances tareas activas automáticamente."
    return None


if __name__ == "__main__":
    try:
        message = notice(json.loads(sys.stdin.read(65536)))
        if message:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": message}}))
    except (OSError, ValueError, TypeError, AttributeError):
        pass
