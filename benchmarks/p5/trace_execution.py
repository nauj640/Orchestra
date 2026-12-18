"""Measure visible tool requests without copying paths or prompts to the report."""
import json
from pathlib import Path


def audit(stream, lab, expected, strategy):
    targets={name for t in expected["tasks"] if t["agent"]=="implementador" for name in t["writes"]}
    seen=set()
    writes={}
    agents={}
    unread=set()
    if not stream.is_file():
        return {"valid":False,"reason":"sin registro"}
    with stream.open(encoding="utf-8",errors="replace") as f:
        for line in f:
            try: e=json.loads(line)
            except ValueError: continue
            if not isinstance(e,dict) or e.get("type")!="assistant":continue
            parent=e.get("parent_tool_use_id")
            msg=e.get("message")
            if not isinstance(msg,dict):continue
            for b in msg.get("content") or []:
                if not isinstance(b,dict) or b.get("type")!="tool_use":continue
                data=b.get("input")
                if not isinstance(data,dict):continue
                tool=b.get("name")
                if tool in ("Agent","Task"):
                    agents[b.get("id")]=data.get("subagent_type")
                name=data.get("file_path")
                if not isinstance(name,str):continue
                try: name=(lab/name).resolve().relative_to(lab.resolve()).as_posix()
                except (ValueError,OSError,RuntimeError):continue
                if name not in targets:continue
                key=(parent,name)
                if tool=="Read":seen.add(key)
                if tool in ("Write","Edit"):
                    if key not in seen:unread.add(name)
                    writes.setdefault(name,set()).add(parent)
    direct=sum(v=={None} for v in writes.values())
    delegated=sum(all(p is not None and agents.get(p)=="orchestra:implementador" for p in v) for v in writes.values())
    n=sum(role=="orchestra:implementador" for role in agents.values())
    valid=(not unread and len(targets)==direct+delegated and
           (strategy=="auto" or (strategy=="direct" and direct==len(targets) and n==0)
            or (strategy=="full" and delegated==len(targets) and n>0)))
    return dict(valid=valid,strategy=strategy,targets=len(targets),direct=direct,
                delegated=delegated,implementers=n,missing_prior_read=len(unread))
