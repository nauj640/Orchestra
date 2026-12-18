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

def audit_notice(event):
    cwd=event.get("cwd")
    if not isinstance(cwd,str) or not Path(cwd).is_absolute():return None
    root=Path(cwd)
    policy=root/".ai/politica.json"
    if not policy.is_file() or any(p.is_symlink() for p in (policy,*policy.parents)):return None
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/doctor"))
    import prompt_audit
    audit=prompt_audit.report(root,registry=False)
    n=sum(audit["counts"][k] for k in ("STALE","ERROR"))
    if n:return f"Orchestra Doctor: {n} incidencia(s) de integridad/versión local. Usa /orchestra:doctor integrity para revisar."
    return None



if __name__ == "__main__":
    try:
        event=json.loads(sys.stdin.read(65536))
        messages=[notice(event)]
        try:messages.append(audit_notice(event))
        except Exception:pass
        message=" ".join(m for m in messages if m)
        if message:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": message}}))
    except (OSError, ValueError, TypeError, AttributeError):
        pass
