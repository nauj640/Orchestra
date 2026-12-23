#!/usr/bin/env python3
"""Workflow Studio: render local draft graphs and validate/approve their patch. Never launches agents."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import tempfile
import os
from datetime import datetime, timezone
from copy import deepcopy
import re
import skills_catalog

import planificar as plan
import specialists

ASSETS=Path(__file__).parent/"studio"
MAX_BYTES=8_000_000

def jsdata(value):
    return json.dumps(value,ensure_ascii=True).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")

def static_data():
    return {"templates":json.loads((ASSETS/"templates.json").read_text(encoding="utf-8")),
            "ecc_catalog":json.loads((ASSETS/"ecc-index.json").read_text(encoding="utf-8"))["entries"]}

def page(snapshot,mode):
    template=(ASSETS/"index.html").read_text(encoding="utf-8")
    return template.replace("/*STUDIO_CSS*/",(ASSETS/"style.css").read_text(encoding="utf-8")).replace(
        "/*STUDIO_JS*/",(ASSETS/"app.js").read_text(encoding="utf-8")).replace("/*STUDIO_DATA*/",jsdata({"mode":mode,"snapshot":snapshot}))

def demo_page():
    d=json.loads((ASSETS/"demo.json").read_text(encoding="utf-8"));d.update(static_data())
    return page(d,"demo")

def read_object(path,limit=MAX_BYTES):
    raw=specialists.read_safe(Path(path).absolute(),limit)
    return raw,json.loads(raw,object_pairs_hook=specialists.unique_object)

def layout_valid(layout,ids):
    plan.require(isinstance(layout,dict) and set(layout)<=set(ids),"layout IDs do not match plan")
    for p in layout.values():
        plan.require(isinstance(p,dict) and set(p)=={"x","y"} and all(type(v) is int and 0<=v<=1000000 for v in p.values()),"invalid layout position")
    return layout

def snapshot(source,policy,root,include_git=True,metadata=None):
    import panel
    raw,doc=read_object(source)
    tasks=plan.validate(doc)
    plan.require(len(tasks)<=500,"Studio admite hasta 500 nodos; usa el monitor de oleadas para planes mayores")
    data=panel.snapshot(source,policy,root,include_git,metadata)
    plan.require(source.read_bytes()==raw,"ledger changed: refresh studio")
    layout=layout_valid(doc.get("studio_layout",{}),tasks)
    approved,err=skills_catalog.inspect_catalog(tasks,root,force=True)
    for row in data["tasks"]:
        gate=tasks[row["id"]].get("gate")
        if gate:
            row["gate"]={k:gate[k] for k in ("back","limit","minutes","tokens","repeat") if k in gate}
            row["gateState"]='Aprobada' if gate['approved'] else 'Espera'
            row["roundCount"]=len(gate['rounds'])
            row["gateLocked"]=bool(gate["rounds"] or gate["approved"])
    data.update(static_data(),base_sha256=specialists.sha(raw),layout=layout,
                approved_skills=[{"name":n,**{k:e[k] for k in ("source","valid","issue")}} for n,e in sorted(approved.items())],
                skill_registry_error=err)
    return data

def binding(t):
    return {"gate":t.get("gate"),"depends":t["depends"],"specialist":t.get("specialist"),"specialist_pin":t.get("specialist_pin"),
            "skills":t.get("skills",[]),"skill_pins":t.get("skill_pins",{})}

def prepare(source,policy_path,draft_path,root):
    raw,doc=read_object(source)
    _,draft=read_object(draft_path)
    tasks=plan.validate(doc)
    plan.require(isinstance(draft,dict) and set(draft)=={"version","kind","base_sha256","tasks","layout"} and
                 type(draft["version"]) is int and draft["version"]==1 and draft["kind"]=="orchestra-workflow",
                 "expected a real Studio workflow draft")
    plan.require(draft["base_sha256"]==specialists.sha(raw),"draft is stale or demo; refresh Studio")
    plan.require(not any(t["status"]=="RUNNING" for t in tasks.values()),"pause execution before applying a draft")
    plan.require(isinstance(draft["tasks"],list) and len(draft["tasks"])==len(tasks),"draft must preserve existing tasks")
    layout=layout_valid(draft["layout"],tasks)
    approved,regerr=plan.agent_catalog(tasks,root,force=True)
    skills,skillerr=skills_catalog.inspect_catalog(tasks,root,force=True)
    policy_raw,policy=(read_object(policy_path) if policy_path.exists() else (b"",{}))
    plan.require(isinstance(policy,dict),"invalid policy")
    seen=set();diff=[];now=datetime.now(timezone.utc).isoformat()
    for row in draft["tasks"]:
        plan.require(isinstance(row,dict) and set(row)-{"gate"}=={"id","depends","specialist","skills"},"draft cannot edit contracts or roles")
        i=row["id"]
        plan.require(isinstance(i,str) and i in tasks and i not in seen,"unknown or duplicate task")
        seen.add(i);t=tasks[i];before=deepcopy(binding(t))
        deps=row["depends"];name=row["specialist"];names=row["skills"]
        plan.require(plan.strings(deps) and all(d in tasks for d in deps),"invalid dependencies")
        plan.require(name is None or specialists.valid_name(name),"invalid specialist")
        plan.require(isinstance(names,list) and len(names)<=8 and all(skills_catalog.valid(n) for n in names) and len(set(names))==len(names),"invalid skills")
        if "gate" in row:
            plan.require(t["status"]=="PENDING" and not t.get("gate",{}).get("approved"),"decision locked")
            t["depends"]=deps
            plan.rounds.configure(tasks,t,row["gate"])
        if t["status"]!="PENDING":
            plan.require(deps==before["depends"] and name==before["specialist"] and names==before["skills"],"only pending tasks may change")
            continue
        t["depends"]=deps
        if name is None:
            t.pop("specialist",None);t.pop("specialist_pin",None)
        else:
            e=approved.get(name)
            plan.require(e is not None and e["valid"] and e["role"]==t["agent"],"specialist not approved or incompatible: "+name)
            t.update(specialist=name,specialist_pin=specialists.pin(e))
        if not names:
            t.pop("skills",None);t.pop("skill_pins",None)
        else:
            for n in names:
                plan.require(n in skills and skills[n]["valid"],"skill not approved: "+n)
            t.update(skills=names,skill_pins={n:skills[n]["sha256"] for n in names})
        after=binding(t)
        if before!=after:
            diff.append({"id":i,"before":before,"after":deepcopy(after),"route":plan.task_route(t,policy)})
            t["history"].append({"at":now,"event":"studio","reason":"Flujo revisado y aprobado","before":before,"after":deepcopy(after)})
    plan.require(seen==set(tasks),"missing tasks")
    doc["studio_layout"]=layout
    plan.validate(doc)
    preview={"changes":diff,"layout":layout,"waves":plan.dependency_waves(tasks)}
    confirm=specialists.approval_fingerprint(source,{"ledger":specialists.sha(raw),"policy":specialists.sha(policy_raw)},preview)
    return raw,doc,preview,confirm

def apply_draft(source,policy,draft,root,apply=False,confirm=None):
    raw,doc,preview,digest=prepare(source,policy,draft,root)
    if not apply:return {"preview":True,**preview,"confirm":digest}
    plan.require(confirm==digest,"preview changed or missing approval")
    raw2,doc2,_,digest2=prepare(source,policy,draft,root)
    plan.require(raw==raw2 and digest==digest2,"draft changed; preview again")
    specialists.safe_parent(source.absolute());specialists.safe_info(source.absolute())
    plan.require(source.read_bytes()==raw,"ledger changed")
    plan.atomic_json(source,doc2)
    return {"ok":True,"changes":len(preview["changes"]),"waves":preview["waves"]}

def validate_template(path):
    _,recipe=read_object(path,100000)
    plan.require(isinstance(recipe,dict) and set(recipe)<={"kind","version","name","nodes","layout","gates"} and
                 recipe.get("kind")=="orchestra-template" and type(recipe.get("version")) is int and recipe["version"]==1,
                 "invalid template")
    plan.require(isinstance(recipe.get("name"),str) and 0<len(recipe["name"])<=100 and recipe["name"].strip(),"invalid template name")
    nodes=recipe.get("nodes")
    plan.require(isinstance(nodes,list) and 0<len(nodes)<=100,"invalid template nodes")
    graph={}
    for n in nodes:
        plan.require(isinstance(n,list) and len(n)==4,"invalid template node")
        i,title,role,depends=n
        plan.require(isinstance(i,str) and plan.ID.fullmatch(i) and i not in graph and isinstance(title,str) and 0<len(title)<=160 and title.strip() and isinstance(role,str) and role in plan.AGENTS and plan.strings(depends),"invalid template node fields")
        graph[i]={"id":i,"depends":depends}
    plan.require(all(d in graph for t in graph.values() for d in t["depends"]),"unknown dependency")
    waves=plan.dependency_waves(graph)
    layout_valid(recipe.get("layout",{}),graph)
    gates=recipe.get("gates",{})
    plan.require(isinstance(gates,dict) and gates.keys()<=graph.keys(),"unknown decision")
    for i,gate in gates.items():
        plan.rounds.configure(graph,dict(graph[i],status="PENDING"),gate)
    return {"gates":gates,"template":recipe["name"],"waves":waves,"nodes":nodes,"note":"Abstract recipe only: derive an approved spec, scopes and checks before execution."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--demo",type=Path,help="Generate a standalone fictitious demo HTML")
    p.add_argument("--file",type=Path,default=Path(".ai/tareas.json"))
    p.add_argument("--policy",type=Path,default=Path(".ai/politica.json"))
    p.add_argument("--draft",type=Path)
    p.add_argument("--template",type=Path)
    p.add_argument("--apply",action="store_true");p.add_argument("--confirm")
    a=p.parse_args()
    try:
        plan.require(sum(x is not None for x in (a.demo,a.draft,a.template))==1,"choose demo, draft or template")
        if a.demo:
            plan.require(not a.apply and not a.demo.exists(),"refusing to overwrite demo")
            a.demo.write_text(demo_page(),encoding="utf-8")
        elif a.template:
            plan.require(not a.apply,"template is not executable")
            print(json.dumps(validate_template(a.template),ensure_ascii=True,indent=2))
        else:
            with plan.mc.lock(a.file):
                print(json.dumps(apply_draft(a.file.absolute(),a.policy.absolute(),a.draft.absolute(),Path.cwd(),a.apply,a.confirm),ensure_ascii=True,indent=2))
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
        print(json.dumps({"error":str(e)},ensure_ascii=True),file=sys.stderr);return 1
    return 0
if __name__=="__main__":sys.exit(main())
