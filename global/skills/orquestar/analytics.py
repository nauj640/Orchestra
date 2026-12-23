#!/usr/bin/env python3
"""Local aggregate telemetry, no prompts, paths, credentials or automatic network."""
import argparse
import hashlib
import math
import os
import re
import shutil
import subprocess
import tempfile
import json
import sqlite3
import stat
import sys
import threading
import time
import uuid
from pathlib import Path

PROVIDERS = {"ollama", "llamacpp", "lmstudio", "groq", "gemini", "cerebras", "mistral", "openrouter", "freellmapi", "custom"}
MODELS = {"haiku", "sonnet", "opus", "declared"}
KINDS = {"provider_ok", "provider_error", "cache_hit", "context"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS counters (
 kind TEXT NOT NULL, label TEXT NOT NULL, n INTEGER NOT NULL,
 bytes INTEGER NOT NULL, PRIMARY KEY(kind,label));
CREATE TABLE IF NOT EXISTS usage (
 id TEXT PRIMARY KEY, model TEXT NOT NULL, input INTEGER NOT NULL, output INTEGER NOT NULL,
 cache_read INTEGER, cache_write INTEGER);
CREATE TABLE IF NOT EXISTS cli_runs (
 id TEXT PRIMARY KEY, digest TEXT NOT NULL, input INTEGER NOT NULL, output INTEGER NOT NULL,
 cache_read INTEGER, cache_write INTEGER, cost REAL);
CREATE TABLE IF NOT EXISTS observed_usage (
 id TEXT PRIMARY KEY, model TEXT NOT NULL, input INTEGER NOT NULL, output INTEGER NOT NULL,
 cache_read INTEGER, cache_write INTEGER);
"""


def enabled(policy):
    c = policy.get("analytics", {})
    if not isinstance(c, dict) or type(c.get("enabled", True)) is not bool:
        raise ValueError("analytics.enabled must be boolean")
    return c.get("enabled", True)


def auto_enabled(policy):
    return enabled(policy) and policy.get("analytics", {}).get("auto_transcript") is True


def set_auto(root, value):
    import specialists
    path=root/".ai/politica.json"
    raw=specialists.read_safe(path,65536)
    config=json.loads(raw,object_pairs_hook=specialists.unique_object)
    if not isinstance(config,dict) or type(value) is not bool:raise ValueError("invalid analytics policy")
    if value and not enabled(config):
        raise ValueError("analytics disabled in project policy")
    section=config.setdefault("analytics",{})
    if not isinstance(section,dict): raise ValueError("invalid analytics policy")
    if section.get("auto_transcript") is value: return
    section["auto_transcript"]=value
    fd,tmp=tempfile.mkstemp(prefix=".policy-",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(config,f,ensure_ascii=False,indent=2)
            f.write("\n")
        if specialists.read_safe(path,65536)!=raw:
            raise ValueError("policy changed concurrently")
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def record_observed(root, rows):
    """Deduplicate streamed/repeated messages; never combine with imported totals."""
    if not rows:return
    conn=connection(root,True)
    try:
        conn.executescript(SCHEMA)
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            for row in rows:
                ident,model,inp,out,cr,cw=row
                if not re.fullmatch(r"[a-f0-9]{64}",ident) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",model):
                    raise ValueError("invalid transcript sample")
                if any((i<2 or x is not None) and (type(x) is not int or not 0<=x<=10**12) for i,x in enumerate((inp,out,cr,cw))):
                    raise ValueError("invalid transcript counts")
                conn.execute("""
                    INSERT INTO observed_usage VALUES (?,?,?,?,?,?)
                    ON CONFLICT(id) DO UPDATE SET
                    output=MAX(observed_usage.output,excluded.output),
                    cache_read=COALESCE(observed_usage.cache_read,excluded.cache_read),
                    cache_write=COALESCE(observed_usage.cache_write,excluded.cache_write)
                    WHERE observed_usage.model=excluded.model AND observed_usage.input=excluded.input
                    AND (observed_usage.cache_read IS NULL OR excluded.cache_read IS NULL OR observed_usage.cache_read=excluded.cache_read)
                    AND (observed_usage.cache_write IS NULL OR excluded.cache_write IS NULL OR observed_usage.cache_write=excluded.cache_write)
                """,row)
    finally:
        conn.close()


def observed_summary(conn):
    totals={"responses":0,"tokens":None,"input_tokens":None,"output_tokens":None,
            "cache_read_tokens":None,"cache_write_tokens":None,"models":{}}
    if conn is None or not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='observed_usage'").fetchone():return totals
    rows=conn.execute("SELECT model,COUNT(*),SUM(input),SUM(output),COUNT(cache_read),SUM(cache_read),COUNT(cache_write),SUM(cache_write) FROM observed_usage GROUP BY model").fetchall()
    for model,n,inp,out,nr,cr,nw,cw in rows:
        totals["models"][model]={"responses":n,"tokens":inp+out,"input_tokens":inp,"output_tokens":out,
                                "cache_read_tokens":cr if nr==n else None,"cache_write_tokens":cw if nw==n else None}
    values=list(totals["models"].values())
    if values:
        for key in ("responses","tokens","input_tokens","output_tokens","cache_read_tokens","cache_write_tokens"):
            if all(v[key] is not None for v in values):totals[key]=sum(v[key] for v in values)
    return totals


def location(root, create=False):
    base = root/".ai"
    directory = base/"contexto"
    db = directory/"analytics.sqlite3"
    for p in (base, directory):
        try:
            if not stat.S_ISDIR(p.lstat().st_mode): raise ValueError("unsafe analytics directory")
        except FileNotFoundError:
            pass
        if create:
            p.mkdir(mode=0o700, exist_ok=True)
    for p in (db, *(directory/(db.name+s) for s in ("-journal","-wal","-shm"))):
        # A concurrent SQLite transaction can remove its journal at any moment.
        # Test type with one lstat instead of exists()/is_file() TOCTOU.
        try:
            if not stat.S_ISREG(p.lstat().st_mode): raise ValueError("unsafe analytics file")
        except FileNotFoundError:
            pass
    return db


def connection(root, create):
    db = location(root, create)
    if create:
        # Restrict initial file permissions even on systems with a loose umask.
        import os
        fd = os.open(db, os.O_CREAT | os.O_RDWR | getattr(os,"O_NOFOLLOW",0),0o600)
        os.close(fd)
    mode = "rw" if create else "ro"
    return sqlite3.connect(db.resolve().as_uri()+"?mode="+mode, uri=True, timeout=1 if create else .1)


# SQLite already serializes writes. Queue concurrent in-process counter updates
# before schema initialization so siblings do not spend their busy timeout racing.
_counter_writer = threading.Lock()


def record(root, kind, label, size=0):
    """Best effort; analytics must not break or retry a successful task."""
    if kind not in KINDS or label not in (MODELS if kind=="context" else PROVIDERS):
        raise ValueError("invalid telemetry event")
    if type(size) is not int or size < 0:
        raise ValueError("invalid byte count")
    with _counter_writer:
        try:
            conn=connection(root,True)
            try:
                with conn:
                    conn.executescript(SCHEMA)
                    conn.execute("INSERT INTO counters VALUES (?, ?, 1, ?) ON CONFLICT(kind,label) DO UPDATE SET n=n+1,bytes=bytes+excluded.bytes",(kind,label,size))
            finally:
                conn.close()
            return True
        except (OSError,ValueError,sqlite3.Error):
            return False


def record_usage(root, sample, model, input_tokens, output_tokens, cache_read=None, cache_write=None):
    # A stable UUID makes accidental repeated import idempotent.
    sample=str(uuid.UUID(sample))
    if model not in MODELS-{"declared"} or any(type(x) is not int or not 0<=x<=10**12 for x in (input_tokens,output_tokens)):
        raise ValueError("invalid observed usage")
    if any(x is not None and (type(x) is not int or not 0<=x<=10**12) for x in (cache_read,cache_write)):
        raise ValueError("invalid cache token values")
    conn=connection(root,True)
    try:
        with conn:
            conn.executescript(SCHEMA)
            expected=(model,input_tokens,output_tokens,cache_read,cache_write)
            cur=conn.execute("INSERT OR IGNORE INTO usage VALUES (?,?,?,?,?,?)",(sample,*expected))
            old=conn.execute("SELECT model,input,output,cache_read,cache_write FROM usage WHERE id=?",(sample,)).fetchone()
            if old != expected: raise ValueError("sample ID already exists with different values")
            return cur.rowcount==1
    finally:
        conn.close()


CLI_FIELDS=("inputTokens","outputTokens","cacheReadInputTokens","cacheCreationInputTokens")


def import_cli_result(root,result):
    """Import one final CLI result, never message-level usage (which can overlap)."""
    if not isinstance(result,dict) or result.get("type")!="result":
        raise ValueError("final CLI result required")
    session=str(uuid.UUID(str(result.get("session_id",""))))
    raw=result.get("modelUsage")
    if not isinstance(raw,dict) or not raw or len(raw)>100:
        raise ValueError("modelUsage unavailable")
    rows=[]
    for model,row in raw.items():
        if not isinstance(model,str) or not isinstance(row,dict): raise ValueError("invalid modelUsage")
        values=[row.get(k) for k in CLI_FIELDS]
        for i,v in enumerate(values):
            if (i<2 or v is not None) and (type(v) is not int or not 0<=v<=10**12):
                raise ValueError("invalid CLI token count")
        rows.append(values)
    totals=[sum(row[i] for row in rows) if all(row[i] is not None for row in rows) else None for i in range(4)]
    cost=result.get("total_cost_usd")
    if cost is not None and (type(cost) not in (int,float) or not math.isfinite(cost) or not 0<=cost<=10**9):
        raise ValueError("invalid reported estimated cost")
    identifier=hashlib.sha256(session.encode()).hexdigest()
    digest=hashlib.sha256(json.dumps([totals,cost],separators=(",",":")).encode()).hexdigest()
    conn=connection(root,True)
    try:
        with conn:
            conn.executescript(SCHEMA)
            cur=conn.execute("INSERT OR IGNORE INTO cli_runs VALUES (?,?,?,?,?,?,?)",
                             (identifier,digest,*totals,cost))
            old=conn.execute("SELECT digest FROM cli_runs WHERE id=?",(identifier,)).fetchone()
            if old!=(digest,): raise ValueError("session already imported with different totals; do not merge resumed sessions")
            return cur.rowcount==1
    finally:
        conn.close()


def read_cli_result(path):
    # JSON or one stream-json run. Do not retain prompts or transcripts in SQLite.
    if not path.is_file() or path.is_symlink() or path.stat().st_size>128*1024*1024:
        raise ValueError("CLI result must be a regular file <=128 MiB")
    try:
        result=json.loads(path.read_text(encoding="utf-8"))
        if isinstance(result,dict) and result.get("type")=="result": return result
    except ValueError:
        pass
    result=None
    with path.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip(): continue
            row=json.loads(line)
            if isinstance(row,dict) and row.get("type")=="result":
                if result is not None: raise ValueError("multiple results: import each fresh run separately")
                result=row
    if result is None: raise ValueError("no final result")
    return result


def summary(root):
    """None means unavailable/unrecorded, never fabricated zero usage."""
    empty={"tokens":None,"cost":None,"rtk_saved":None,"cache_hits":None,
           "provider_calls":None,"provider_errors":None,"providers":{},
           "contexts":None,"context_bytes":None,"routes":{},
           "observed":observed_summary(None),"usage_samples":0,"cli_sessions":0,"manual_samples":0,"cli_cost_usd":None,"input_tokens":None,"output_tokens":None,"cache_read_tokens":None,"cache_write_tokens":None}
    try:
        if not location(root).is_file(): return empty
        conn=connection(root,False)
        try:
            empty["observed"]=observed_summary(conn)
            counters=conn.execute("SELECT kind,label,n,bytes FROM counters").fetchall()
            count,inp,out,nr,cr,nw,cw=conn.execute("SELECT COUNT(*),SUM(input),SUM(output),COUNT(cache_read),SUM(cache_read),COUNT(cache_write),SUM(cache_write) FROM usage").fetchone()
            cli=(0,None,None,0,None,0,None,0,None)
            if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cli_runs'").fetchone():
                cli=conn.execute("SELECT COUNT(*),SUM(input),SUM(output),COUNT(cache_read),SUM(cache_read),COUNT(cache_write),SUM(cache_write),COUNT(cost),SUM(cost) FROM cli_runs").fetchone()
        finally:
            conn.close()
    except (OSError,ValueError,sqlite3.Error):
        return empty
    for kind,label,n,b in counters:
        if kind=="context" and label in MODELS:
            empty["routes"][label]={"count":n,"bytes":b}
            continue
        if label not in PROVIDERS or kind not in KINDS-{"context"}: continue
        row=empty["providers"].setdefault(label,{"calls":0,"errors":0,"hits":0})
        if kind=="cache_hit": row["hits"]+=n
        else:
            row["calls"]+=n
            if kind=="provider_error": row["errors"]+=n
    if empty["providers"]:
        for key,field in (("cache_hits","hits"),("provider_calls","calls"),("provider_errors","errors")):
            empty[key]=sum(x[field] for x in empty["providers"].values())
    if empty["routes"]:
        empty["contexts"]=sum(x["count"] for x in empty["routes"].values())
        empty["context_bytes"]=sum(x["bytes"] for x in empty["routes"].values())
    cli_count,ci,co,cnr,ccr,cnw,ccw,cost_count,cost=cli
    total=count+cli_count
    empty.update(manual_samples=count,cli_sessions=cli_count,cli_cost_usd=cost if cli_count and cost_count==cli_count else None)
    if total:
        inp,out=(inp or 0)+(ci or 0),(out or 0)+(co or 0)
        empty.update(tokens=inp+out,usage_samples=total,input_tokens=inp,output_tokens=out,
                     cache_read_tokens=(cr or 0)+(ccr or 0) if nr+cnr==total else None,
                     cache_write_tokens=(cw or 0)+(ccw or 0) if nw+cnw==total else None)
    return empty


RTK_CACHE={}


def rtk_gain(root,max_age=60):
    """RTK's own figures for this folder, or why there are none.

    RTK estimates command output as bytes/4 and keeps 90 days by default: never add these
    to measured model tokens or to cost.
    """
    root=Path(root).resolve()
    cached=RTK_CACHE.get(root)
    if not cached or time.monotonic()-cached[0]>=max_age:
        cached=RTK_CACHE[root]=(time.monotonic(),_rtk_gain(root))
    return dict(cached[1])


def _rtk_gain(root):
    found=shutil.which("rtk")
    # Never run a program that came with the project.
    if not found or Path(found).resolve().is_relative_to(root):
        return {"status":"absent"}
    try:
        run=subprocess.run([str(Path(found).resolve()),"gain","--project","--format","json"],cwd=root,
            capture_output=True,stdin=subprocess.DEVNULL,timeout=5,env=dict(os.environ,RTK_TELEMETRY_DISABLED="1"))
        if run.returncode or len(run.stdout)>65536:
            raise ValueError("no readable report")
        data=json.loads(run.stdout)["summary"]
        commands,before,saved=(data[k] for k in ("total_commands","total_input","total_saved"))
        if any(type(v) is not int or not 0<=v<=10**12 for v in (commands,before,saved)) or saved>before:
            raise ValueError("unexpected figures")
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
        return {"status":"unreadable"}
    if not commands:
        return {"status":"empty"}
    return {"status":"ok","commands":commands,"before":before,"saved":saved}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("report")
    auto=sub.add_parser("auto",help="opt in/out of local transcript observations in this project")
    flag=auto.add_mutually_exclusive_group(required=True)
    flag.add_argument("--enable",action="store_true")
    flag.add_argument("--disable",action="store_true")
    sub.add_parser("import-cli",help="import ONE fresh final Claude CLI JSON/JSONL result").add_argument("--file",required=True,type=Path)
    u=sub.add_parser("usage",help="only actual, non-overlapping observed measurements")
    u.add_argument("--sample",required=True,help="unique UUID")
    u.add_argument("--model",choices=sorted(MODELS-{"declared"}),required=True)
    u.add_argument("--input",type=int,required=True)
    u.add_argument("--output",type=int,required=True)
    u.add_argument("--cache-read",type=int)
    u.add_argument("--cache-write",type=int)
    a=p.parse_args()
    root=Path.cwd()
    try:
        if a.action=="report": result=summary(root)
        elif a.action=="auto":
            set_auto(root,a.enable)
            result={"auto_transcript_enabled":a.enable}
        else:
            policy=root/".ai/politica.json"
            if policy.is_symlink() or policy.parent.is_symlink(): raise ValueError("unsafe policy")
            config=json.loads(policy.read_text(encoding="utf-8")) if policy.exists() else {}
            if not enabled(config): raise ValueError("analytics disabled")
            if a.action=="import-cli":
                result={"added":import_cli_result(root,read_cli_result(a.file))}
            else:
                result={"added":record_usage(root,a.sample,a.model,a.input,a.output,a.cache_read,a.cache_write)}
        print(json.dumps(result,ensure_ascii=True,indent=2))
    except (OSError,ValueError,TypeError,sqlite3.Error) as e:
        print("Analytics unavailable: "+str(e),file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    sys.exit(main())
