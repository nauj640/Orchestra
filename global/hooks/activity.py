"""One bounded local lifecycle notice per agent. Never modifies the task ledger."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time


def record(e):
    kind=e.get("hook_event_name")
    if kind not in ("SubagentStart","SubagentStop"):return
    ident,role,cwd=e.get("agent_id"),e.get("agent_type"),e.get("cwd")
    if not all(isinstance(v,str) and v for v in (ident,role,cwd)):return
    if not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,120}",role):return
    ai=Path(cwd)/".ai"
    if not ai.is_absolute() or ".." in ai.parts or any(p.is_symlink() for p in (ai,*ai.parents)):return
    ledger=ai/"tareas.json"
    if ledger.is_symlink() or not ledger.is_file():return
    out=ai/"orchestra-live"
    if out.is_symlink():return
    out.mkdir(mode=0o700,exist_ok=True)
    if not out.is_dir() or out.is_symlink():return
    stamp=time.time()
    key=hashlib.sha256(json.dumps([e.get("session_id"),ident]).encode()).hexdigest()
    fd,tmp=tempfile.mkstemp(dir=out)
    try:
        with os.fdopen(fd,"w") as f:
            json.dump(dict(role=role.removeprefix("orchestra:"),started=kind=="SubagentStart",at=stamp),f)
        os.replace(tmp,out/(key+".json"))
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    for n,p in enumerate(out.iterdir()):
        if n>=256:break
        if re.fullmatch("[a-f0-9]{64}\\.json",p.name) and not p.is_symlink() and p.stat().st_mtime<stamp-86400:
            p.unlink()


if __name__=="__main__":
    try:record(json.loads(sys.stdin.buffer.read(4*1024*1024)))
    except Exception:pass
