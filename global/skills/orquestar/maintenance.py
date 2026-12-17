#!/usr/bin/env python3
"""Explicit preview/apply maintenance. Preserve ledger histories and lock files."""
import argparse
import hashlib
import importlib.util
import json
import math
import os
import re
import sys
import time
from pathlib import Path

import planificar as plan

spec=importlib.util.spec_from_file_location("orchestra_distillation",Path(__file__).with_name("destilar-gratis.py"))
dist=importlib.util.module_from_spec(spec); spec.loader.exec_module(dist)
CACHE_NAME=re.compile(r"[0-9a-f]{64}\.json")
MAX_SESSION=8_000_000


def existing_dir(root, rel):
    p=root
    for part in Path(rel).parts:
        p=p/part
        if p.is_symlink() or (p.exists() and not p.is_dir()):
            raise ValueError("unsafe maintenance directory")
    return p


def expired(path, ttl, now):
    if path.is_symlink() or not path.is_file() or not CACHE_NAME.fullmatch(path.name): return False
    try:
        if path.stat().st_size>dist.MAX_RESPONSE_BYTES: return False
        obj=json.loads(path.read_text(encoding="utf-8"))
        created=obj["created"]
        return (obj["key"]==path.stem and type(created) in (int,float) and math.isfinite(created)
                and now-created>ttl*86400 and isinstance(obj.get("summary"),str))
    except (OSError,ValueError,TypeError,KeyError,OverflowError):
        return False


def candidates(root, ttl, days, now):
    cache=existing_dir(root,".ai/contexto/cache")
    sessions=existing_dir(root,".ai/sesiones")
    expired_files=sorted(p for p in cache.iterdir() if expired(p,ttl,now)) if cache.is_dir() else []
    old=[]
    if sessions.is_dir():
        for p in sessions.iterdir():
            if not p.is_symlink() and p.is_file() and p.suffix==".md":
                st=p.stat()
                if st.st_size<=MAX_SESSION and now-st.st_mtime>days*86400:
                    old.append(p)
    return expired_files,sorted(old)


def archive(root, source, move=False):
    """Content-addressed, never overwrite a different archive."""
    before=source.stat()
    if source.is_symlink() or not source.is_file() or before.st_size>MAX_SESSION:
        raise ValueError("unsafe archive source")
    content=source.read_bytes()
    if len(content)>MAX_SESSION: raise ValueError("archive source too large")
    digest=hashlib.sha256(content).hexdigest()
    directory=dist.safe_dir(root,".ai/contexto/archive/"+("sesiones" if move else "planes"))
    target=directory/f"{source.stem[:100]}--{digest}{source.suffix}"
    if target.is_symlink(): raise ValueError("unsafe archive target")
    try:
        with target.open("xb") as f:
            f.write(content); f.flush(); os.fsync(f.fileno())
    except FileExistsError:
        if not target.is_file() or target.stat().st_size!=len(content) or target.read_bytes()!=content:
            raise ValueError("archive collision")
    if target.read_bytes()!=content: raise ValueError("archive verification failed")
    if move:
        after=source.stat()
        if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):
            raise ValueError("session changed during archive; original preserved")
        source.unlink()
    return target.name


def run(root, days=30, apply=False, archive_plan=False):
    if type(days) is not int or not 1<=days<=3650: raise ValueError("days must be 1..3650")
    ttl=dist.settings(root)["cache_ttl_days"]
    now=time.time()
    cache,sessions=candidates(root,ttl,days,now)
    result={"mode":"apply" if apply else "preview","expired_cache":len(cache),
            "old_sessions":len(sessions),"deleted_cache":0,"archived_sessions":0,"archived_plan":None}
    source=root/".ai/tareas.json"
    if archive_plan:
        if source.is_symlink() or not source.is_file() or source.stat().st_size>MAX_SESSION:
            raise ValueError("missing/unsafe/oversized task state")
        tasks=plan.validate(json.loads(source.read_text(encoding="utf-8")))
        if any(t["status"] not in {"DONE","SKIPPED"} for t in tasks.values()):
            raise ValueError("archive plan requires DONE/SKIPPED only")
        result["archived_plan"]="eligible"
    if not apply: return result
    if cache:
        locks=dist.safe_dir(root,".ai/contexto/locks")
        with dist.cache_lock(locks,"maintenance",5):
            for p in cache:
                # A writer may have refreshed the entry after preview.
                if expired(p,ttl,time.time()):
                    p.unlink();result["deleted_cache"]+=1
    for p in sessions:
        if not p.is_symlink() and p.is_file() and now-p.stat().st_mtime>days*86400:
            archive(root,p,True)
            result["archived_sessions"]+=1
    if archive_plan:
        result["archived_plan"]=archive(root,source)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--session-days",type=int,default=30)
    p.add_argument("--apply",action="store_true",help="explicitly delete expired cache and archive old session notes")
    p.add_argument("--archive-plan",action="store_true",help="copy closed plan, never modify ledger")
    a=p.parse_args()
    try:
        print(json.dumps(run(Path.cwd(),a.session_days,a.apply,a.archive_plan),indent=2))
    except (OSError,ValueError,TypeError,dist.ProviderUnavailable) as e:
        print("Maintenance stopped: "+str(e),file=sys.stderr);return 2
    return 0


if __name__=="__main__":
    sys.exit(main())
