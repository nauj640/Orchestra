#!/usr/bin/env python3
"""Restricted adapter for the synthetic lab; not a system sandbox."""
import json
import subprocess
import sys
from pathlib import Path

PYTHON=__PYTHON__
PLANNER=__PLANNER__
ROOT=Path(__ROOT__)
IDS=set(__IDS__)
TESTS={name:[name] for name in __TESTS__}
TESTS["all"]=["discover","-v"]
VERSION=__VERSION__
SIMPLE={"validate","status","next","report"}
if VERSION in {"2.6.0-rc.1","2.6.0-rc.2","2.6.0-rc.3","2.6.0-rc.4","2.6.0-rc.5","2.6.0-rc.6"}:SIMPLE.add("ready")
SINGLE={"route","context","evidence"}


def receipt_ok(path,ident=None):
    if not isinstance(path,str) or not path.startswith(".ai/receipts/"):return False
    file=ROOT/path
    if path!=f".ai/receipts/{file.stem}.json" or file.stem not in IDS or (ident and file.stem!=ident):return False
    try:
        return (file.is_file() and not any(p.is_symlink() for p in (file,file.parent,file.parent.parent))
                and json.loads(file.read_text())["task_id"]==file.stem)
    except (OSError,ValueError,TypeError,KeyError):return False


def main():
    args=sys.argv[1:]
    if Path.cwd().resolve()!=ROOT or not args:return 2
    action,rest=args[0],args[1:]
    if any((ROOT/".ai"/n).is_symlink() for n in ("tareas.json","politica.json","tareas.md")) or (ROOT/".ai").is_symlink():return 2
    if action=="capabilities" and not rest:
        print(json.dumps({"strategy":__STRATEGY__,"version":VERSION,"commands":sorted(SIMPLE|({"prepare","advance"} if VERSION=="2.6.0-rc.6" else set())|({"finalize"} if VERSION in {"2.6.0-rc.5","2.6.0-rc.6"} else set())|({"complete-batch"} if VERSION in {"2.6.0-rc.4","2.6.0-rc.5","2.6.0-rc.6"} else set())|({"report --brief","status --brief"} if "ready" in SIMPLE else set())|{"start","finish","retry","recover","skip","check"} |
            (SINGLE if VERSION!="2.3.0" else set()) |
            ({"dispatch","finish-batch","verify"} if VERSION in {"2.5.0-rc.6","2.6.0-rc.1","2.6.0-rc.2","2.6.0-rc.3","2.6.0-rc.4","2.6.0-rc.5","2.6.0-rc.6"} else set()))}))
        return 0
    if action=="check" and len(rest)==1 and rest[0] in TESTS:
        return subprocess.call([PYTHON,"-m","unittest",*TESTS[rest[0]]],cwd=ROOT)
    allowed=("ready" in SIMPLE and action in {"report","status"} and rest==["--brief"] or action in SIMPLE and not rest or
             VERSION!="2.3.0" and action in SINGLE and len(rest)==1 and rest[0] in IDS or
             (action=="start" or (VERSION in {"2.6.0-rc.4","2.6.0-rc.5","2.6.0-rc.6"} and action=="complete-batch") or VERSION in {"2.5.0-rc.6","2.6.0-rc.1","2.6.0-rc.2","2.6.0-rc.3","2.6.0-rc.4","2.6.0-rc.5","2.6.0-rc.6"} and action=="dispatch") and 1<=len(rest)<=2 and len(set(rest))==len(rest) and all(x in IDS for x in rest))
    if VERSION=="2.6.0-rc.6":
        if action=="prepare" and not rest:allowed=True
        if action=="advance" and 1<=len(rest)<=2 and len(set(rest))==len(rest) and all(t in IDS for t in rest):allowed=True
    if action=="finalize" and VERSION in {"2.6.0-rc.5","2.6.0-rc.6"} and len(rest)==2 and rest[0]=="--review":
        allowed=receipt_ok(rest[1],"T005")
    if action=="finish" and len(rest)==4 and rest[0] in IDS and rest[1] in {"done","failed"} and rest[2]=="--receipt":
        allowed=receipt_ok(rest[3],rest[0])
    if VERSION in {"2.5.0-rc.6","2.6.0-rc.1","2.6.0-rc.2","2.6.0-rc.3","2.6.0-rc.4","2.6.0-rc.5","2.6.0-rc.6"} and action=="finish-batch":
        mode=None;seen=set();allowed=bool(rest)
        for token in rest:
            if token in {"--done","--failed"}:
                if mode==token:allowed=False
                mode=token
            elif not mode or token in seen or not receipt_ok(token):allowed=False
            else:seen.add(token)
        allowed=allowed and bool(seen)
    if VERSION in {"2.5.0-rc.6","2.6.0-rc.1","2.6.0-rc.2","2.6.0-rc.3","2.6.0-rc.4","2.6.0-rc.5","2.6.0-rc.6"} and action=="verify" and rest==["T004"]:allowed=True
    if action in {"retry","recover","skip"} and len(rest)==3 and rest[0] in IDS and rest[1]=="--reason" and 0<len(rest[2])<=1000:allowed=True
    if not allowed:
        print("Comando fuera del contrato del laboratorio",file=sys.stderr);return 2
    return subprocess.call([PYTHON,PLANNER,*args],cwd=ROOT)

if __name__=="__main__":sys.exit(main())
