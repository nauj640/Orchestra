#!/usr/bin/env python3
"""Approved project specialists, pinned to exact local agent files. No model calls."""
import argparse
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

READ = frozenset({"Read", "Grep", "Glob"})
WRITE = READ | {"Edit", "Write", "Bash"}
ROLE_TOOLS = {
    "implementador": WRITE, "tester": WRITE, "code-reviewer": READ,
    "explorador": READ, "arquitecto": READ, "destilador": READ,
}
MODEL_RANK = {"haiku": 0, "sonnet": 1, "opus": 2}
MIN_MODEL = {
    "implementador": "sonnet", "tester": "sonnet", "code-reviewer": "sonnet",
    "explorador": "haiku", "arquitecto": "opus", "destilador": "haiku",
}
RESERVED = set(ROLE_TOOLS) | {"default", "general-purpose", "explore", "plan", "con", "prn", "aux", "nul"} | {
    f"{p}{i}" for p in ("com", "lpt") for i in range(1,10)}
NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
DIGEST = re.compile(r"[0-9a-f]{64}")
MAX_REGISTRY = 64
MAX_AGENT_BYTES = 64 * 1024
MAX_SCOPE_FILES = 256


def require(condition, message):
    if not condition: raise ValueError(message)


def valid_name(name):
    return isinstance(name,str) and len(name)<=48 and bool(NAME.fullmatch(name)) and name not in RESERVED


def safe_info(path):
    try:
        info=path.lstat()
    except FileNotFoundError:
        return None
    require(not stat.S_ISLNK(info.st_mode) and not getattr(info,"st_file_attributes",0)&0x400,
            "unsafe link: "+str(path))
    return info


def safe_parent(path):
    for p in reversed(path.parents):
        info=safe_info(p)
        if info is not None: require(stat.S_ISDIR(info.st_mode),"not a directory: "+str(p))


def read_safe(path, maximum, missing=False):
    safe_parent(path)
    info=safe_info(path)
    if info is None and missing: return None
    require(info is not None and stat.S_ISREG(info.st_mode),"missing/non-regular file: "+str(path))
    require(info.st_size<=maximum,"file too large: "+str(path))
    # Refuse symlinks even if replaced between lstat and open, on platforms supporting O_NOFOLLOW.
    with os.fdopen(os.open(path,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)),"rb") as f:
        data=f.read(maximum+1)
    require(len(data)<=maximum,"file too large: "+str(path))
    return data


def canonical(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(",",":")).encode("utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate_entry(name, entry):
    require(valid_name(name),"invalid specialist name")
    require(isinstance(entry,dict) and set(entry)=={"role","model","sha256"},"invalid registered specialist entry")
    role,model,digest=entry["role"],entry["model"],entry["sha256"]
    require(isinstance(role,str) and role in ROLE_TOOLS,"unknown specialist base role")
    require(isinstance(model,str) and model in MODEL_RANK and MODEL_RANK[model]>=MODEL_RANK[MIN_MODEL[role]],
            "specialist declared model below role minimum")
    require(isinstance(digest,str) and bool(DIGEST.fullmatch(digest)),"invalid specialist digest")
    return entry


def registry_path(root):
    return Path(root)/".ai/agentes.json"


def unique_object(pairs):
    result={}
    for key,value in pairs:
        require(key not in result,"duplicate JSON key in specialist registry")
        result[key]=value
    return result


def read_registry(root):
    raw=read_safe(registry_path(root),MAX_AGENT_BYTES,missing=True)
    if raw is None: return {}
    doc=json.loads(raw,object_pairs_hook=unique_object)
    require(isinstance(doc,dict) and set(doc)=={"version","agents"} and type(doc["version"]) is int and doc["version"]==1,
            "invalid specialist registry version")
    entries=doc["agents"]
    require(isinstance(entries,dict) and len(entries)<=MAX_REGISTRY,"invalid specialist registry")
    for n,e in entries.items(): validate_entry(n,e)
    return entries


def header_lines(text):
    lines=text.splitlines()
    require(bool(lines) and lines[0]=="---","expected agent frontmatter")
    require("---" in lines[1:],"unclosed agent frontmatter")
    end=lines.index("---",1)
    require(end<=64,"agent frontmatter exceeds limit")
    return lines[1:end], "\n".join(lines[end+1:])


def discover_names(root):
    folder=Path(root)/".claude/agents"
    safe_parent(folder)
    info=safe_info(folder)
    if info is None:return {}
    require(stat.S_ISDIR(info.st_mode),"invalid agents directory")
    result={};count=0
    def err(exc): raise exc
    for dirname, dirs, files in os.walk(folder,followlinks=False,onerror=err):
        for d in dirs: safe_info(Path(dirname)/d)
        for f in files:
            if not f.lower().endswith(".md"):continue
            count+=1
            require(count<=MAX_SCOPE_FILES,"too many project agents for collision check")
            p=Path(dirname)/f
            text=read_safe(p,MAX_AGENT_BYTES).decode("utf-8-sig")
            lines=text.splitlines()
            if not lines or lines[0]!="---":continue
            header,_=header_lines(text)
            names=[line.split(":",1)[1].strip() for line in header if re.match(r"^name\s*:",line)]
            require(len(names)==1,"ambiguous agent name: "+str(p.relative_to(folder)))
            m=re.fullmatch(r'(?:"([\w-]+)"|\'([\w-]+)\'|([\w-]+))(?:\s*#.*)?',names[0])
            require(m is not None,"unsupported existing agent name syntax: "+str(p.relative_to(folder)))
            name=next(x for x in m.groups() if x is not None).casefold()
            result.setdefault(name,[]).append(p)
    return result


def definition(root,name,role,discovered=None):
    require(valid_name(name),"invalid specialist name")
    require(role in ROLE_TOOLS,"invalid base role")
    path=Path(root)/".claude/agents"/(name+".md")
    data=read_safe(path,MAX_AGENT_BYTES)
    names=discover_names(root) if discovered is None else discovered
    require(names.get(name,[])==[path],"agent name duplicated or does not match canonical filename")
    text=data.decode("utf-8")
    lines,body=header_lines(text)
    fields={}
    for line in lines:
        # Deliberately only accept the narrow generated agent format, not arbitrary YAML.
        m=re.fullmatch(r"(name|description|model|tools|skills): (.+)",line)
        require(m is not None and m[1] not in fields,"unsupported or duplicate frontmatter field")
        fields[m[1]]=m[2]
    if "skills" in fields:
        raw = fields.pop("skills")
        skills = json.loads(raw)
        require(isinstance(skills,list) and 1 <= len(skills) <= 8 and
                all(isinstance(s,str) and re.fullmatch(r"(?:[a-z][a-z0-9_-]{0,63}:)?[a-z][a-z0-9_-]{0,63}",s) for s in skills)
                and len(set(skills)) == len(skills) and json.dumps(skills) == raw,
                "invalid native skill list")
    require(set(fields)=={"name","description","model","tools"} and fields["name"]==name,
            "frontmatter identity or required fields invalid")
    desc=fields["description"]
    if desc.startswith('"'):
        desc=json.loads(desc)
    else:
        require(not any(c in desc for c in ":#{}[]&*!>|"),"quote description as a JSON string")
    require(isinstance(desc,str) and bool(desc.strip()) and len(desc)<=220 and all(c.isprintable() for c in desc),"invalid description")
    tools=[v.strip() for v in fields["tools"].split(",")]
    # Bash may be left out: an agent that writes texts does not need to run commands.
    require(len(tools)==len(set(tools)) and set(tools) in (ROLE_TOOLS[role],ROLE_TOOLS[role]-{"Bash"}),
            "agent tools incompatible with selected base role")
    require(bool(body.strip()),"empty agent prompt")
    entry=validate_entry(name,{"role":role,"model":fields["model"],"sha256":sha(data)})
    return entry,text


def catalog(root):
    """One local scan per command; no prompt bodies returned, errors fail closed."""
    entries=read_registry(root)
    if not entries:return {}
    try:
        names=discover_names(root)
    except (OSError,ValueError,TypeError) as exc:
        # Report class only to avoid leaking arbitrary content or full paths to panel.
        return {n:{**e,"valid":False,"issue":"No se pudo verificar el directorio de agentes"} for n,e in entries.items()}
    result={}
    for name,e in entries.items():
        try:
            actual,_=definition(root,name,e["role"],names)
            ok=actual==e
            issue=None if ok else "Definición modificada; revisa y vuelve a registrar"
        except (OSError,ValueError,TypeError):
            ok=False;issue="Definición no disponible, incompatible o nombre duplicado"
        result[name]={**e,"valid":ok,"issue":issue}
    return result


def validate_binding_shape(task):
    if "specialist" not in task and "specialist_pin" not in task:return
    name=task.get("specialist");pin=task.get("specialist_pin")
    require(valid_name(name),"invalid task specialist")
    require(isinstance(pin,dict) and set(pin)=={"model","sha256"},"specialist must be pinned")
    validate_entry(name,{"role":task["agent"],**pin})


def binding_issue(task, approved):
    name=task.get("specialist")
    if name is None:return None
    e=approved.get(name)
    if e is None:return "Especialista no registrado"
    if not e["valid"]:return e["issue"]
    if e["role"]!=task["agent"]:return "Rol base incompatible"
    if task["specialist_pin"]!={k:e[k] for k in ("model","sha256")}:return "Asignación obsoleta; vuelve a seleccionar"
    return None


def pin(entry):
    return {k:entry[k] for k in ("model","sha256")}


def route_with_specialist(route, task):
    """Keep minimum capacity, never auto-downgrade an approved profile."""
    if "specialist" not in task:return route
    declared=task["specialist_pin"]["model"]
    recommended=route["model"]
    model=None if recommended is None else max((recommended,declared),key=MODEL_RANK.__getitem__)
    reason=(f"Modelo declarado del especialista: {declared}; routing desactivado." if model is None else
            f"Modelo del especialista: {declared}; recomendación base: {recommended}; recomendación final: {model}. "
            "Cualquier aumento de capacidad/coste requiere aprobación.")
    return {**route,"model":model,"specialist":task["specialist"],"base_role":task["agent"],
            "declared_model":declared,"base_recommended_model":recommended,
            "base_reason":route["reason"],"reason":reason}


def approval_fingerprint(path, before, proposal):
    return sha(str(path.absolute()).encode()+b"\0"+canonical(before)+b"\0"+canonical(proposal))


def write_registry(root,expected,updated):
    path=registry_path(root)
    safe_parent(path);safe_info(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    safe_parent(path);safe_info(path)
    require(read_registry(root)==expected,"registry changed: preview again")
    fd,temp=tempfile.mkstemp(prefix=".agents-",suffix=".tmp",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump({"version":1,"agents":updated},f,ensure_ascii=False,indent=2,sort_keys=True);f.write("\n")
        require(read_registry(root)==expected,"registry changed: preview again")
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):os.unlink(temp)


def run(args,root):
    root=root.absolute()
    if args.action=="list":
        return {"agents":[{"name":n,**e} for n,e in sorted(catalog(root).items())]}
    before=read_registry(root)
    require(valid_name(args.name),"invalid specialist name")
    updated=dict(before)
    if args.action=="register":
        entry,text=definition(root,args.name,args.role)
        require(args.name not in before or before[args.name]["role"]==args.role,
                "cannot change registered base role; remove and explicitly register again")
        updated[args.name]=entry
        require(len(updated)<=MAX_REGISTRY,"too many registered agents")
    else:
        require(args.name in before,"specialist not registered")
        entry=before[args.name];updated.pop(args.name);text=None
    proposal={"action":args.action,"name":args.name,"entry":entry,"updated":updated}
    fingerprint=approval_fingerprint(registry_path(root),before,proposal)
    if not args.apply:
        return {"preview":True,"action":args.action,"name":args.name,"entry":entry,"definition":text,
                "confirm":fingerprint,"note":"Requires user approval. Existing task pins do not change; stale assignments must be reassigned."}
    require(args.confirm==fingerprint,"preview changed or missing approval fingerprint")
    if args.action=="register":
        current,_=definition(root,args.name,args.role)
        require(current==entry,"agent modified; preview again")
    write_registry(root,before,updated)
    return {"ok":True,"action":args.action,"name":args.name,"entry":entry}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("list")
    for action in ("register","unregister"):
        sp=sub.add_parser(action);sp.add_argument("name")
        if action=="register":sp.add_argument("--role",choices=sorted(ROLE_TOOLS),required=True)
        sp.add_argument("--apply",action="store_true");sp.add_argument("--confirm")
    try:
        print(json.dumps(run(p.parse_args(),Path.cwd()),ensure_ascii=True,indent=2))
    except (OSError,ValueError,TypeError,KeyError) as e:
        print(json.dumps({"error":str(e)},ensure_ascii=True),file=sys.stderr);return 1
    return 0


if __name__=="__main__":sys.exit(main())
