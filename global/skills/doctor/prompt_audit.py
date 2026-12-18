#!/usr/bin/env python3
"""Read-only, bounded prompt checks against packaged reference and approved registries."""
import json
import re
import sys
from itertools import islice
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"skills/orquestar"))
import specialists as safe
import skills_catalog
import planificar as plan

MAX_BYTES=65536
MAX_FILES=128
BASELINE=Path(__file__).with_name("prompt-baseline.json")
KEY=re.compile(r"(?:agents/[a-z][a-z0-9-]*\.md|skills/[a-z][a-z0-9-]*/SKILL\.md)")
NAME=re.compile(r"[a-z][a-z0-9-]{0,79}")
LEVEL={"OK":0,"REVIEW":1,"STALE":2,"ERROR":3}

def reference():
    doc=json.loads(safe.read_safe(BASELINE,262144))
    if not isinstance(doc,dict) or not isinstance(doc.get("current"),dict) or not isinstance(doc.get("previous"),dict):
        raise ValueError("invalid reference")
    return doc

def report(project,root=ROOT,global_dir=None,registry=True):
    project=Path(project).absolute();root=Path(root).absolute()
    ref=reference()
    current=ref["current"];previous=ref["previous"]
    rows=[]
    def add(name,kind,scope,status,message,details=None,bytes_=None):
        rows.append({"name":name,"kind":kind,"scope":scope,"status":status,"message":message,"details":details or [],"bytes":bytes_})
    def scan(path,key,scope,approved=False):
        name=key.split("/")[1].removesuffix(".md")
        kind="Agente" if key.startswith("agents/") else "Skill"
        try:
            raw=safe.read_safe(path,MAX_BYTES)
            digest=safe.sha(raw)
            text=raw.decode("utf-8-sig")
            if not text.strip() or "\x00" in text:raise ValueError("invalid prompt text")
            if digest==current.get(key) or digest==ref.get("standalone",{}).get(key):
                status="OK";message="Coincide con la referencia de Orchestra"
            elif digest in previous.get(key,[]):
                status="STALE";message="Coincide con una versión anterior conocida; revisar actualización"
            elif approved:
                status="OK";message="Registro aprobado e íntegro"
            else:
                status="REVIEW";message="Personalizado o versión no identificada; no sobrescribir"
            add(name,kind,scope,status,message,bytes_=len(raw))
        except (OSError,ValueError,TypeError):
            add(name,kind,scope,"ERROR","Archivo ausente, ilegible, demasiado grande o enlace inseguro")
    for key in sorted(current):
        if not KEY.fullmatch(key):raise ValueError("unsafe reference key")
        if key=="skills/doctor/SKILL.md" and not (root/".claude-plugin/plugin.json").is_file() and (root/"skills/orchestra-doctor/SKILL.md").is_file():
            alias="skills/orchestra-doctor/SKILL.md"
            scan(root/alias,alias,"Orchestra")
        else:scan(root/key,key,"Orchestra")
    # Detect local custom prompts/duplicate stock copies, never traverse nested arbitrary paths.
    scopes=[("Proyecto",project/".claude")]
    if global_dir is not None:scopes.append(("Global",Path(global_dir).expanduser().absolute()))
    registered_agents={};registered_skills={}
    if registry:
        for kind,reader in [("Agente",safe.catalog),("Skill",skills_catalog.catalog)]:
            try:
                entries=reader(project)
                if kind=="Agente":registered_agents=entries
                else:registered_skills=entries
                for name,item in sorted(entries.items()):
                    status="OK" if item["valid"] else "ERROR"
                    msg="Registro aprobado e íntegro" if item["valid"] else "Registro no coincide; revisar y volver a aprobar"
                    if kind=="Skill" and item["valid"] and item.get("source")=="https://github.com/affaan-m/ECC":
                        if item.get("revision")!=skills_catalog.index()["revision"]:
                            status="REVIEW";msg="Revisión distinta del catálogo ECC incluido; última versión remota no comprobada"
                    if item["valid"]:
                        key=f"agents/{name}.md" if kind=="Agente" else f"skills/{name}/SKILL.md"
                        path=project/".claude/agents"/(name+".md") if kind=="Agente" else skills_catalog.skillpath(project,name)
                        scan(path,key,"Registro proyecto",approved=True)
                        if status=="REVIEW":
                            if rows[-1]["status"]=="OK":rows[-1]["status"]="REVIEW"
                            rows[-1]["details"].append(msg)
                    else:add(name,kind,"Registro proyecto",status,msg)
            except (OSError,ValueError,TypeError,KeyError,AttributeError):
                add("registro",kind,"Registro proyecto","ERROR","Registro inválido o ilegible")
    for scope,folder in scopes:
        seen=0
        if folder==root:continue
        for kind,sub in [("Agente","agents"),("Skill","skills")]:
            directory=folder/sub
            try:
                safe.safe_parent(directory);info=safe.safe_info(directory)
                if info is None:continue
                import stat
                if not stat.S_ISDIR(info.st_mode):raise ValueError("unsafe directory")
                children=list(islice(directory.iterdir(),MAX_FILES+1))
                if len(children)>MAX_FILES:add("límite",kind,scope,"REVIEW","Inventario parcial: límite de entradas")
                for child in sorted(children[:MAX_FILES]):
                    # Only known global stock names: other global skills are not assumed relevant.
                    name=child.stem if kind=="Agente" else child.name
                    key=f"agents/{name}.md" if kind=="Agente" else f"skills/{name}/SKILL.md"
                    if not NAME.fullmatch(name) or (kind=="Agente" and child.suffix!=".md"):continue
                    if scope=="Global" and key not in current and key not in ref.get("standalone",{}):continue
                    seen+=1
                    if seen>MAX_FILES:
                        add("límite",kind,scope,"REVIEW","Inventario parcial: límite de archivos");break
                    if kind=="Agente" and name in registered_agents and scope=="Proyecto":continue
                    scan(folder/key,key,scope)
                    if key in current:
                        rows[-1]["details"].append("Copia con nombre oficial; evitar duplicados si se usa plugin")
                        if rows[-1]["status"]=="OK":rows[-1]["status"]="REVIEW";rows[-1]["message"]="Copia coincidente; comprobar modo de instalación"
            except (OSError,ValueError,TypeError):
                add("directorio",kind,scope,"ERROR","Directorio inseguro o inaccesible")
    # Check pinned assignments only if there is a readable valid ledger.
    if registry:
        try:
            raw=safe.read_safe(project/".ai/tareas.json",8_000_000,missing=True)
            if raw is not None:
                tasks=plan.validate(json.loads(raw))
                for tid,task in tasks.items():
                    if task["status"] not in {"PENDING","RUNNING"}:continue
                    issue=safe.binding_issue(task,registered_agents)
                    skill_issues=skills_catalog.issues({tid:task},registered_skills)
                    if issue or skill_issues:add(tid,"Asignación","Plan","STALE","Agente o skill asignado no coincide con registro vigente")
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            add("plan","Asignación","Plan","REVIEW","Plan no verificable; ejecuta validación")
    counts={status:sum(r["status"]==status for r in rows) for status in LEVEL}
    return {"reference":ref["version"],"rows":rows,"counts":counts,"remote_checked":False,
            "note":"Integridad de Orchestra y registros locales; diagnóstico semántico delegado al comando nativo /doctor prompt-audit. Sin red ni ejecución de prompts."}
