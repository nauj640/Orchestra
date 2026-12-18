#!/usr/bin/env python3
"""Quiet opt-in collection of numerical Claude transcript observations; no model/network calls."""
import json
import os
import re
import sys
import stat
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills"/"orquestar"))
import analytics
import specialists

LIMIT=8*1024*1024
MAX_LINE=2*1024*1024
ID=re.compile(r"msg_[A-Za-z0-9_-]{1,180}")
MODEL=re.compile(r"[A-Za-z0-9_.:-]{1,128}")
FIELDS=("input_tokens","output_tokens","cache_read_input_tokens","cache_creation_input_tokens")

def extract(row):
    if not isinstance(row,dict) or row.get("type")!="assistant":return None
    m=row.get("message")
    if not isinstance(m,dict) or m.get("role")!="assistant":return None
    ident,model,u=m.get("id"),m.get("model"),m.get("usage")
    if not isinstance(ident,str) or not ID.fullmatch(ident) or not isinstance(model,str) or not MODEL.fullmatch(model) or not isinstance(u,dict):return None
    # Ignore synthetic rows and records without a recognizable numeric usage.
    numbers=tuple(u.get(k) for k in FIELDS)
    if any((i<2 or n is not None) and (type(n) is not int or not 0<=n<=10**12) for i,n in enumerate(numbers)):return None
    if not any(n for n in numbers):return None
    return (specialists.sha(ident.encode()),model,*numbers)

def transcript(event):
    kind=event.get("hook_event_name")
    if kind not in {"Stop","SubagentStop","SessionEnd"}:return None
    value=event.get("agent_transcript_path" if kind=="SubagentStop" else "transcript_path")
    if not isinstance(value,str):return None
    p=Path(value).expanduser()
    if not p.is_absolute() or ".." in p.parts or p.suffix!=".jsonl":return None
    # Only the transcript named by the hook, in the configured Claude project store.
    config=Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home()/".claude").expanduser().absolute()
    projects=config/"projects"
    if not p.is_relative_to(projects):return None
    specialists.safe_parent(p)
    info=specialists.safe_info(p)
    if info is None or not stat.S_ISREG(info.st_mode):return None
    return p

def read_tail(path):
    # Bounded reads, no history enumeration; ignore incomplete or huge records.
    with os.fdopen(os.open(path,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0)),"rb") as f:
        info=os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode):return []
        start=max(0,info.st_size-LIMIT)
        f.seek(start)
        raw=f.read(LIMIT)
    if start:raw=raw.partition(b"\n")[2]
    rows=[]
    for line in raw.splitlines():
        if len(line)>MAX_LINE:continue
        try:
            r=extract(json.loads(line))
            if r:rows.append(r)
        except (ValueError,TypeError,UnicodeError):continue
    return rows

def collect(event):
    cwd=event.get("cwd")
    if not isinstance(cwd,str) or not Path(cwd).is_absolute():return False
    root=Path(cwd)
    # No parent traversal, no automatic activation in unrelated projects.
    policy=root/".ai/politica.json"
    raw=specialists.read_safe(policy,65536,missing=True)
    if raw is None:return False
    config=json.loads(raw)
    if not analytics.auto_enabled(config):return False
    p=transcript(event)
    if p is None:return False
    rows=read_tail(p)
    if rows:analytics.record_observed(root,rows)
    return bool(rows)

if __name__=="__main__":
    try:collect(json.loads(sys.stdin.read(1048576)))
    except Exception:pass  # Never block the agent or return content to its context.
