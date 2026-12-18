#!/usr/bin/env python3
"""Read-only skill discovery and explicitly approved local text imports; never installs or runs skills."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
import specialists as safe

ASSETS=Path(__file__).parent/"studio"
MAX_TEXT=65536
MAX_REGISTRY=131072
MAX_SKILLS=128
NAME=re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
REV=re.compile(r"[a-f0-9]{40}")
DIGEST=re.compile(r"[a-f0-9]{64}")

def valid(name):
    return isinstance(name,str) and len(name)<=80 and bool(NAME.fullmatch(name)) and name not in {"con","prn","aux","nul"} and not re.fullmatch(r"(com|lpt)[1-9]",name)

def require(cond,msg):
    if not cond: raise ValueError(msg)

def index():
    return json.loads((ASSETS/"ecc-index.json").read_text(encoding="utf-8"))

def regpath(root):return Path(root)/".ai/skills.json"
def skillpath(root,name):return Path(root)/".ai/skills"/(name+".md")
def noticepath(root,name):return Path(root)/".ai/skills"/(name+".LICENSE.txt")

def read_registry(root):
    raw=safe.read_safe(regpath(root),MAX_REGISTRY,missing=True)
    if raw is None:return {}
    doc=json.loads(raw,object_pairs_hook=safe.unique_object)
    require(isinstance(doc,dict) and set(doc)=={"version","skills"} and type(doc["version"]) is int and doc["version"]==1,"invalid skills registry")
    entries=doc["skills"]
    require(isinstance(entries,dict) and len(entries)<=MAX_SKILLS,"too many registered skills")
    for n,e in entries.items():
        require(valid(n) and isinstance(e,dict) and set(e)=={"sha256","source","revision","notice_sha256"},"invalid skill entry")
        require(isinstance(e["sha256"],str) and DIGEST.fullmatch(e["sha256"]),"invalid skill hash")
        require(e["source"] in {"local","https://github.com/affaan-m/ECC"},"invalid skill provenance")
        if e["source"]=="local":
            require(e["revision"] is None and e["notice_sha256"] is None,"invalid local provenance")
        else:
            require(isinstance(e["revision"],str) and REV.fullmatch(e["revision"]) and isinstance(e["notice_sha256"],str) and DIGEST.fullmatch(e["notice_sha256"]),"invalid ECC provenance")
    return entries

def catalog(root):
    entries=read_registry(root);result={}
    for n,e in entries.items():
        try:
            raw=safe.read_safe(skillpath(root,n),MAX_TEXT)
            ok=safe.sha(raw)==e["sha256"]
            if e["notice_sha256"]:
                ok=ok and safe.sha(safe.read_safe(noticepath(root,n),MAX_TEXT))==e["notice_sha256"]
            issue=None if ok else "Skill modificada; requiere revisión"
        except (ValueError,OSError):ok=False;issue="Skill ausente o ilegible"
        result[n]={**e,"valid":bool(ok),"issue":issue}
    return result

def validate_shape(t):
    if "skills" not in t and "skill_pins" not in t:return
    names=t.get("skills");pins=t.get("skill_pins")
    require(isinstance(names,list) and 0<len(names)<=8 and all(valid(n) for n in names) and len(set(names))==len(names),"invalid task skills (max 8)")
    require(isinstance(pins,dict) and set(pins)==set(names) and all(isinstance(v,str) and DIGEST.fullmatch(v) for v in pins.values()),"skills must be pinned")

def issues(tasks,approved,err=None):
    out={}
    for i,t in tasks.items():
        for n in t.get("skills",[]):
            e=approved.get(n)
            if not e or not e["valid"] or e["sha256"]!=t["skill_pins"][n]:
                out[i]=err or ("Skill no vigente: "+n)
                break
    return out

def inspect_catalog(tasks,root,force=False):
    if not force and not any(t.get("skills") for t in tasks.values()):return {},None
    try:return catalog(root),None
    except (ValueError,OSError,TypeError,KeyError):return {},"Registro de skills inválido"

def hints(t):
    return [{"name":n,"path":".ai/skills/"+n+".md","sha256":t["skill_pins"][n]} for n in t.get("skills",[])]

def git_cmd(root,*args):
    # No shell, no remote access or lazy fetching, no execution of repo scripts.
    env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0",GIT_TERMINAL_PROMPT="0",GIT_NO_LAZY_FETCH="1",
               GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull,GIT_ALLOW_PROTOCOL="")
    p=subprocess.run(["git","-C",str(root),*args],capture_output=True,env=env,timeout=12,check=False)
    require(p.returncode==0,"cannot verify local ECC Git object; use official full clone and pinned commit")
    require(len(p.stdout)<=MAX_TEXT,"Git object exceeds size limit")
    return p.stdout

def git_blob(root,ref,optional=False):
    try:
        typ=git_cmd(root,"cat-file","-t",ref).decode().strip()
    except ValueError:
        if optional:return b""
        raise
    require(typ=="blob","ECC item is not a blob")
    size=int(git_cmd(root,"cat-file","-s",ref))
    require(size<=MAX_TEXT,"ECC blob too large")
    return git_cmd(root,"cat-file","blob",ref)

def read_ecc(root,name):
    root=root.absolute();safe.safe_parent(root);info=safe.safe_info(root)
    require(info is not None and root.is_dir(),"ECC checkout missing")
    repo=index();entry=next((x for x in repo["entries"] if x["name"]==name),None)
    require(entry is not None,"name absent from pinned ECC catalog")
    origin=git_cmd(root,"config","--local","--get","remote.origin.url").decode().strip().removesuffix(".git")
    require(origin.casefold() in {"https://github.com/affaan-m/ecc","git@github.com:affaan-m/ecc","ssh://git@github.com/affaan-m/ecc"},"ECC must use official origin")
    revision=repo["revision"]
    tree=git_cmd(root,"rev-parse",revision+":skills/"+name).decode().strip()
    require(tree==entry["tree"],"ECC tree differs from official pinned catalog")
    base=revision+":skills/"+name
    # Git object path is exact, not working copy; do not follow a symlink entry.
    mode=git_cmd(root,"ls-tree",revision,"skills/"+name+"/SKILL.md").decode().split()
    require(bool(mode) and mode[0] in {"100644","100755"},"ECC SKILL.md must be regular Git file")
    raw=git_blob(root,base+"/SKILL.md")
    root_license=git_blob(root,revision+":LICENSE")
    extra=git_blob(root,base+"/LICENSE",optional=True) or git_blob(root,base+"/LICENSE.md",optional=True)
    license_text=root_license+(b"\n\n--- Skill-specific license ---\n"+extra if extra else b"")
    require(len(license_text)<=MAX_TEXT,"license too large")
    return raw,license_text,repo["source"],revision

def valid_text(raw):
    text=raw.decode("utf-8")
    require(bool(text.strip()) and "\x00" not in text,"skill must be nonempty UTF-8 text")
    return text

def atomic_registry(root,old,new):
    p=regpath(root);safe.safe_parent(p);safe.safe_info(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    require(read_registry(root)==old,"registry changed: preview again")
    fd,tmp=tempfile.mkstemp(prefix=".skills-",dir=p.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump({"version":1,"skills":new},f,indent=2,sort_keys=True);f.write("\n")
        require(read_registry(root)==old,"registry changed: preview again")
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def ensure_copy(p,raw,write=False):
    old=safe.read_safe(p,MAX_TEXT,missing=True)
    require(old is None or old==raw,"existing different file will not be overwritten: "+str(p))
    if write and old is None:
        p.parent.mkdir(parents=True,exist_ok=True);safe.safe_parent(p)
        with os.fdopen(os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|getattr(os,"O_NOFOLLOW",0),0o600),"wb") as f:f.write(raw)

def run(args,root):
    if args.action=="catalog":return index()
    if args.action=="list":return {"skills":[{"name":n,**e} for n,e in sorted(catalog(root).items())]}
    old=read_registry(root);new=dict(old);name=args.name
    require(valid(name),"invalid skill name")
    text=license_text=None
    if args.action=="import":
        if args.ecc_checkout:
            raw,notice,source,rev=read_ecc(Path(args.ecc_checkout),name)
        else:
            raw=safe.read_safe(Path(args.local_file).absolute(),MAX_TEXT);notice=None;source="local";rev=None
        text=valid_text(raw);license_text=valid_text(notice) if notice else None
        e={"sha256":safe.sha(raw),"source":source,"revision":rev,"notice_sha256":safe.sha(notice) if notice else None}
        require(name not in old or old[name]==e,"different registered definition: use a different name")
        new[name]=e;require(len(new)<=MAX_SKILLS,"too many registered skills")
        ensure_copy(skillpath(root,name),raw)
        if notice:ensure_copy(noticepath(root,name),notice)
    else:
        require(name in old,"skill not registered")
        e=new.pop(name)
    proposal={"action":args.action,"name":name,"entry":e,"new":new}
    digest=safe.approval_fingerprint(regpath(root),old,proposal)
    if not args.apply:return {"preview":True,"entry":e,"name":name,"text":text,"license":license_text,"confirm":digest,"note":"Text guidance only; no scripts are installed or executed. Review entire content and license."}
    require(args.confirm==digest,"preview changed or missing approval")
    if args.action=="import":
        ensure_copy(skillpath(root,name),raw,True)
        if notice:ensure_copy(noticepath(root,name),notice,True)
    atomic_registry(root,old,new)
    return {"ok":True,"name":name,"action":args.action}

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("catalog");sub.add_parser("list")
    for action in ("import","unregister"):
        sp=sub.add_parser(action);sp.add_argument("name")
        if action=="import":
            grp=sp.add_mutually_exclusive_group(required=True);grp.add_argument("--ecc-checkout");grp.add_argument("--local-file")
        sp.add_argument("--apply",action="store_true");sp.add_argument("--confirm")
    try:print(json.dumps(run(p.parse_args(),Path.cwd()),ensure_ascii=True,indent=2))
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as e:
        print(json.dumps({"error":str(e)},ensure_ascii=True),file=sys.stderr);return 1
    return 0
if __name__=="__main__":sys.exit(main())
