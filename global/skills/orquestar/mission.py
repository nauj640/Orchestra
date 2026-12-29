"""Local Mission Control. Explicit one-shot Claude execution or local queue."""
import app_mode
import argparse
import json
import os
import secrets
import signal
import sys
import subprocess
import threading
import time
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

import branches
import rounds
import loop_flow
import portable
import engines
import evidence
import mission_state as state
import pilot
import profile_data
import model_manager
import web_claude
import mission_tools as tools
import packs
import proposals
import pause_control as pc
import planificar as plan
from mission_state import audit, digest, guard, home, lock, stale
from planificar import require

HERE = Path(__file__).resolve().parent
FIELDS = ("title", "acceptance", "agent", "references", "depends", "reads", "writes", "checks")
ERRORS = (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError)


def now():
    return datetime.now(timezone.utc).isoformat()


def read(path, default):
    require(not path.is_symlink() and path.resolve() == path, "Ruta de control no permitida")
    if not path.exists():
        return default
    return json.loads(plan.specialists.read_safe(path, 16_777_216))


def git(root, flag):
    return subprocess.check_output(["git", "-C", str(root), "rev-parse", flag],
        stderr=subprocess.DEVNULL, text=True, timeout=4).strip()


def ledger(root):
    return root/".ai"/"tareas.json"


def load(root):
    require(root.is_dir() and root.resolve() == root and (root/".git").exists(),
            "Repositorio desconectado")
    doc = read(ledger(root), {"version":1, "source":"Mission Control", "tasks":[]})
    require(doc.get("version")==1 and plan.string(doc.get("source")) and
            isinstance(doc["tasks"],list), "Plan inválido")
    tasks = plan.validate(doc) if doc["tasks"] else {}
    policy = read(root/".ai"/"politica.json", {})
    parallel, attempts = policy.get("max_parallel", 3), policy.get("max_attempts", 2)
    require(type(parallel) is int and 1 <= parallel <= 16 and
            type(attempts) is int and 1 <= attempts <= 10, "Límites inválidos")
    plan.routing.execution_mode(policy)
    for k in ("mission_auto_agents","mission_adapter_agents","mission_auto_writes"):
        require(plan.strings(policy.get(k,[])), "Política inválida: "+k)
    return doc, tasks, policy


def save(root, doc):
    tasks=plan.validate(doc)
    if "studio_layout" in doc:
        for i in tasks:
            if i not in doc["studio_layout"]:
                n=len(doc["studio_layout"])
                doc["studio_layout"][i]={"x":40+280*(n%5),"y":60+180*(n//5)}
    path = ledger(root)
    require(path.resolve() == path, "Ruta no permitida")
    path.parent.mkdir(mode=0o700, exist_ok=True)
    require(len(json.dumps(doc, ensure_ascii=False, indent=2).encode()) < 16_777_215,
            "Registro lleno. Archiva el plan antes de continuar")
    plan.atomic_json(path, doc)


def ready(root, tasks, policy):
    issues = plan.specialist_issues(tasks, *plan.agent_catalog(tasks, root))
    issues.update(plan.skills_catalog.issues(tasks, *plan.skills_catalog.inspect_catalog(tasks, root)))
    return plan.next_wave(tasks, policy.get("max_parallel", 3), policy.get("max_attempts", 2), issues)


def card(data, tasks, name=None, template=False):
    task = {k:data[k] for k in FIELDS}
    task.update(id=name or "MC-"+secrets.token_hex(5), attempts=0, history=[], status="PENDING")
    refs = task["references"]
    require(plan.strings(refs) and all(i in tasks for i in refs), "Referencias inválidas")
    if task["agent"] == "code-reviewer":
        if not template:
            guard(task, tasks)
        task["depends"] = list(dict.fromkeys(task["depends"] + refs))
        task["checks"] = list(dict.fromkeys(task["checks"] + ["QA "+i for i in refs] + ["QA conjunto"]))
    plan.validate(dict(version=1, source="preview", tasks=[*tasks.values(), task]))
    for p in task["writes"]:
        require(not any(plan.overlap(p, x) for x in (".git",".ai",".claude")),
                "Escritura fuera de alcance")
    return task


def generate(doc, tasks, policy):
    """Consume terminal attempts once. Never cascade a rule into generated cards."""
    meta = doc.get("mission", {})
    changed = False
    for rule in meta.get("rules", []):
        src = tasks.get(rule["source"])
        if not src or src.get("generated") or src["status"] != rule["when"]:
            continue
        key = digest([src["id"], src["attempts"], src["status"]])
        template = rule["template"]
        if template["agent"] == "code-reviewer" and any(
                tasks.get(i,{}).get("status") != "DONE" for i in template["references"]):
            continue
        history = meta.setdefault("processed", [])
        fingerprint = digest([rule["id"], key])
        if fingerprint in history:
            continue
        history.append(fingerprint)
        changed = True
        try:
            t = card(rule["template"], tasks)
            require(rule["id"] == digest([rule["source"],rule["when"],rule["template"]]),
                    "Plantilla modificada")
        except ERRORS as exc:
            audit(meta, "rule-blocked", [src["id"]], "rule", reason=str(exc))
            continue
        t["generated"] = rule["id"]
        auto = (rule["auto"] is True and policy.get("auto_flow") is True
                and rule["policy"] == digest(policy) and rule["source_doc"] == doc["source"]
                and t["agent"] in policy.get("mission_auto_agents", [])
                and set(t["writes"]) <= set(policy.get("mission_auto_writes", [])))
        if auto:
            t["queued"] = True
            tasks[t["id"]] = t
            doc["tasks"].append(t)
        else:
            meta.setdefault("drafts", {})[t["id"]] = t
        audit(meta, "auto" if auto else "draft", [src["id"], t["id"]], "rule",
              reason="Requiere aprobación de alcance" if rule["auto"] and not auto else "")
    return changed


def apply(root, doc, tasks, policy, cmd):
    op, ids = cmd["op"], cmd.get("ids", [])
    meta = doc.setdefault("mission", {})
    drafts = meta.setdefault("drafts", {})
    rules = meta.setdefault("rules", [])
    require(plan.strings(ids), "Selección inválida")
    blocked = state.paused(ledger(root), doc)
    if op in ('revision','gate','accept-gate','return-gate'):
        flow=flows.get(root,{})
        require(len(ids)==1 and (not flow.get('active') or
                (op=='accept-gate' and flow.get('waiting')==ids[0])), 'Detén la secuencia antes de revisar')
        t=tasks[ids[0]]
        if op=='revision':
            ids=[t['id'],rounds.revision(t,tasks,meta,cmd['reason'],card,cmd['owner'],now())]
        elif op=='gate':
            rounds.configure(tasks,t,cmd['gate'])
        else:
            ids=rounds.decision(t,tasks,meta,cmd,card,now())
    elif op=='autonomy':
        require(cmd['mode'] in tools.MODES and not flows.get(root,{}).get('active'),'Detén la secuencia antes de cambiar de modo')
        meta['autonomy']=cmd['mode']
    elif op=='restore-revision':
        require(len(ids)==1 and ids[0] not in tasks and ids[0] not in drafts,'ID ocupado')
        drafts[ids[0]]=meta['cancelled_revisions'].pop(ids[0])
        for parent in tasks.values():
            history=parent.get('gate',{}).get('rounds',[])
            if history and history[-1]['id']==ids[0]:
                history[-1].pop('cancelled',None)
    elif op=='model':
        require(len(ids)==1 and cmd['model'] in tools.MODELS,'Modelo no válido')
        t=tasks.get(ids[0]) or drafts[ids[0]]
        require(t['status']=='PENDING' and not t.get('queued') and not flows.get(root,{}).get('active'),'Tarea no editable')
        t['web_model']=cmd['model']
        tools.model(t,policy)
    elif op=='correction':
        require(len(ids)==1,'Selecciona una revisión')
        ids=[tools.correction(cmd,tasks[ids[0]],tasks,meta,card)]
    elif op=="pack-order":
        rows,agents,_=packs.order_rows(root,cmd.get('id'),cmd.get('order'),cmd.get('brief'),cmd.get('also',[]))
        proposed=proposals.batch(rows,tasks,drafts,card)
        for i,binding in agents.items():proposed[i].update(binding)
        drafts.update(proposed)
        ids=list(proposed)
    elif op=="draft-batch":
        proposed=proposals.batch(cmd["cards"],tasks,drafts,card)
        drafts.update(proposed)
        ids=list(proposed)
    elif op in ("new", "edit", "rule"):
        name = None
        if op == "edit":
            require(len(ids)==1 and ids[0] in drafts, "Solo se editan borradores")
            name = ids[0]
        if name and drafts[name].get("proposal"):
            other={**tasks,**{i:t for i,t in drafts.items() if i!=name}}
            t=card(cmd["card"],other,name,template=True)
            proposals.validate_scope(t)
            proposals.check_links(t,other)
            t["proposal"]=True
        else:
            t = card(cmd["card"], tasks, name, template=op=="rule")
        if op=="rule" and cmd["when"]=="FAILED":
            require(cmd["trigger"] not in t["depends"],"Un fallo no satisface una dependencia")
        if op == "rule":
            source = cmd["trigger"]
            require(source in tasks and not tasks[source].get("generated"), "Origen inválido")
            require(cmd["when"] in ("DONE","FAILED"), "Evento inválido")
            require(t["agent"] != "code-reviewer" or
                    (cmd["when"] == "DONE" and source in t["references"]), "Origen QA incompatible")
            template = {k:t[k] for k in FIELDS}
            key = digest([source, cmd["when"], template])
            require(all(r["id"] != key for r in rules), "Regla duplicada")
            rules.append(dict(id=key, source=source, when=cmd["when"], template=template,
                              auto=cmd.get("auto") is True, policy=digest(policy),
                              source_doc=doc["source"]))
            ids = [source]
        else:
            if name:
                for key in ('web_model','correction','revision','specialist','specialist_pin','skills','skill_pins','complexity'):
                    if key in drafts[name]:t[key]=drafts[name][key]
            if name and drafts[name].get("generated"):
                t["generated"] = drafts[name]["generated"]
            drafts[t["id"]] = t
            ids = [t["id"]]
    elif op in ("remove-rule","mode"):
        r = next((r for r in rules if r["id"] == cmd["rule"]), None)
        require(r, "Regla no disponible")
        if op == "mode":
            r["auto"] = cmd["auto"] is True
        else:
            rules.remove(r)
        ids = [r["source"]]
    elif op in ("pause","resume","emergency"):
        meta["paused"] = op != "resume"
        if op == "emergency":
            for t in tasks.values():
                if t.get("worker"):
                    t["worker"]["request"] = "stop"
    else:
        require(ids, "Selecciona tareas")
        if op=="approve":
            ordered=[]
            remaining=set(ids)
            while remaining:
                for i in ids:
                    if i not in remaining:continue
                    needed=set(drafts[i]["depends"]+drafts[i]["references"])
                    if needed<=tasks.keys()|set(ordered):
                        ordered.append(i)
                        remaining.remove(i)
                        break
                else:raise ValueError("Aprueba antes los borradores de los que depende la selección")
            ids=ordered
        if op=="discard":
            for k,other in drafts.items():
                require(k in ids or not set(ids).intersection(other["depends"]+other["references"]),
                        "Primero desvincula o descarta "+k)
        for i in ids:
            if op in ("approve","discard"):
                t = drafts.pop(i)
                if op=='discard' and t.get('revision'):
                    meta.setdefault('cancelled_revisions',{})[i]=t
                    for parent in tasks.values():
                        history=parent.get('gate',{}).get('rounds',[])
                        if history and history[-1]['id']==i:
                            history[-1]['cancelled']=True
                            parent['history'].append(dict(event='cancel-review',at=now(),revision=i))
                if op == "approve":
                    if t.get("proposal") and t["agent"]=="code-reviewer":
                        require(all(tasks[j]["status"]=="DONE" and not stale(tasks[j],tasks) for j in t["depends"]),
                                "QA pendiente. Termina primero las tareas vinculadas.")
                    guard(t, tasks)
                    require(i not in tasks,"ID duplicado")
                    doc["tasks"].append(t)
                    tasks[i] = t
                continue
            t = tasks[i]
            if op in ("launch","priority","withdraw"):
                require(t["status"] == "PENDING", i+": tarea no pendiente")
                if op == "launch":
                    require(not pilot.location(root,t).exists(),"Contrato activo. Usa el ejecutor web o retira el contrato")
                    require(not blocked and not t.get("queued") and i in ready(root,tasks,policy),
                            i+": no disponible en la oleada")
                    t["queued"] = True
                elif op == "priority":
                    t["priority"] = not t.get("priority")
                else:
                    require(t.pop("queued",False), "No está en cola")
            elif op == "retry":
                require(t["status"]=="FAILED" and t["attempts"] < policy.get("max_attempts",2)
                        and plan.string(cmd.get("reason")), "Reintento no permitido")
                t["status"]="PENDING"
                t["history"].append(dict(at=now(),event="retry",reason=cmd["reason"]))
            elif op in ("stop","suspend","continue"):
                w = t["worker"]
                require(alive(w["ticket"]) and w["phase"] in ("active","paused") and
                        (op=="stop" or (w["can_pause"] and not w.get("request") and
                         (op=="continue") == (w["phase"]=="paused"))), "Control no disponible")
                require(not blocked or op!="continue", "Cola pausada")
                w["request"]=op
            else:
                raise ValueError("Orden desconocida")
    audit(meta, op, ids, "local", request=cmd["request"])


def alive(ticket):
    require(len(ticket)==32 and ticket.isalnum(),"Intento inválido")
    try:
        return time.time()-(home()/"logs"/(ticket+".beat")).stat().st_mtime < 5
    except FileNotFoundError:
        return False


def board_info(task, source):
    """Expose the last successful close and explicit specification metadata only."""
    import re
    closed = next((e.get("at") for e in reversed(task.get("history") or [])
                   if isinstance(e, dict) and e.get("event") == "DONE"), None)
    label = task.get("spec") or task.get("spec_id")
    if not isinstance(label, (str, int)) or not str(label).strip():
        label = None
        for pool in [[task.get("title", "")], task.get("reads", []), [source]]:
            ids = {int(num) for text in pool for num in
                   re.findall(r"(?i)(?:^|[^a-z0-9])specs?[\s_./#-]*(\d{1,8})(?!\d)", str(text))}
            if ids:
                if len(ids) == 1:
                    label = f"Spec {ids.pop():03d}"
                break
    return dict(specName=str(label).strip() if label is not None else None,
                closedAt=closed if task.get("status") == "DONE" else None)


def snapshot(root):
    doc, tasks, policy = load(root)
    meta = doc.get("mission", {})
    waves = {i:n for n,wave in enumerate(plan.dependency_waves(tasks),1) for i in wave}
    available = ready(root,tasks,policy)
    rows = []
    captured = evidence.summaries(root)
    routes29=engines.settings()
    profiles={}
    for t in [*tasks.values(), *meta.get("drafts",{}).values()]:
        i = t["id"]
        row = {k:t[k] for k in (*FIELDS,"id","status","attempts") if k in t}
        try:
            row['route29']=engines.resolve(root,t,routes29)
        except ValueError:
            row['routeError']=True
        row.update(gate=t.get('gate'),revision=t.get('revision'),
                   affected=[x['id'] for x in tasks.values() if i in x['depends']])
        if i in tasks and rounds.waiting(t) and t['gate'].get('repeat','single')!='single':
            try:row['segment']=list(loop_flow.segment(tasks,t))
            except ValueError as exc:row['loopError']=str(exc)
        row.update(board_info(t,doc.get("source")))
        start=next((e for e in reversed(t.get('history') or []) if e.get('event')=='start'),None)
        row['captured']=start and captured.get((i,start.get('attempt'),start.get('at')))
        row['specialist']=t.get('specialist')
        try:
            route=row.get('route29')
            selected=effective_model(t,policy,route)
            profile_key=digest({k:t.get(k) for k in ('agent','specialist','specialist_pin','skills','skill_pins')})
            if profile_key not in profiles:profiles[profile_key]=portable.instructions(root,t)[0]
            row['profile29']=profiles[profile_key]
        except (OSError,ValueError,TypeError,KeyError) as exc:
            row['profileError']=str(exc) if isinstance(exc,ValueError) else 'Revisa las asignaciones del agente'
            selected='Revisar política'
        row.update(contract28=pilot.location(root,t).is_file(),model=selected,choice=t.get('web_model','auto'),issues=tools.issues(t),
                   correction=t.get('correction'),delegated=bool(t.get('skills') or t.get('specialist')))
        row.update(extra_reads=web_claude.extra_reads(t),verification=web_claude.verification(t),lab_checks=web_claude.lab_checks.candidate(t),proposal=bool(t.get("proposal")),references=t.get("references",[]), worker=t.get("worker"),
                   queued=t.get("queued") is True, priority=t.get("priority") is True,
                   generated=bool(t.get("generated")))
        row.update(wave=waves.get(i), ready=i in available, stale=stale(t,tasks),
                   waiting=[d for d in t["depends"] if tasks.get(d,{}).get("status")!="DONE"],
                   receipt=t.get("receipt") if t["status"] in ("DONE","FAILED") else None)
        if i not in tasks:
            row["status"]="DRAFT"
        if row["worker"]:
            w=dict(row["worker"])
            if time.time()-w["reserved_at"]>5 and not alive(w["ticket"]):
                w["phase"]="unknown"
            row["worker"]=w
        rows.append(row)
    flow=flows.get(root,{})
    return dict(cancelled=list(meta.get("cancelled_revisions",{})),autonomy=meta.get('autonomy','Manual'),flow=dict(active=flow.get('active'),message=flow.get('message'),remaining=len(flow.get('remaining',[]))),
                rev=digest([doc,policy]), tasks=rows, branch=branch(root),
                source=doc["source"], paused=bool(meta.get("paused")), events=meta.get("events",[])[-30:],
                rules=meta.get("rules",[]), limit=policy.get("max_attempts",2))


def branch(root):
    return subprocess.run(["git","-C",str(root),"symbolic-ref","--short","HEAD"], timeout=4,
        capture_output=True,text=True).stdout.strip() or "HEAD"


def registry():
    return home()/"projects.json"


def change(cmd):
    require(plan.string(cmd["request"]) and len(cmd["request"])<=100, "Falta ID de orden")
    with lock(registry()):
        projects = read(registry(), {})
        op = cmd["op"]
        if op=="register":
            from desktop import directories
            require(plan.string(cmd.get("root")), "Selecciona la carpeta del repositorio")
            info=directories(cmd["root"])
            if cmd.get("readonly") is True:
                folder=Path(info["path"])
                require(folder!=folder.parent,"Elige una carpeta de proyecto, no la raíz del disco")
                key=digest(os.path.normcase(str(folder)))[:20]
                require(key not in projects,"Carpeta ya vinculada. Revisa Personalización → Proyectos y colores.")
                name=(cmd.get("name") or "").strip() or folder.name
                require(plan.string(name) and len(name)<=160,"Nombre inválido")
                projects[key]=dict(name=name,root=str(folder),readonly=True)
                plan.atomic_json(registry(),projects)
                return key
            require(info["root"],"No hay un repositorio Git en esta ruta. Selecciona la carpeta del clon local.")
            require(info["root"]==info["path"],"Para gestionar, selecciona la raíz Git · "+info["root"])
            root=Path(info["root"])
            try:
                actual=Path(git(root,"--show-toplevel")).resolve()
            except subprocess.CalledProcessError:
                raise ValueError("Git no puede abrir esta carpeta. Comprueba los permisos y el propietario del repositorio.") from None
            require(actual==root,"Selecciona la raíz Git")
            load(root)
            key=digest(os.path.normcase(str(root)))[:20]
            require(key not in projects,"Proyecto ya registrado. Si está oculto, entra en Personalización → Proyectos y colores.")
            name=(cmd.get("name") or "").strip() or root.name
            require(plan.string(name) and len(name)<=160,"Nombre de proyecto inválido")
            projects[key]=dict(name=name,root=str(root))
            plan.atomic_json(registry(),projects)
            return key
        if op in ("freeze-all","thaw-all"):
            flag=home()/"freeze-running"
            if op=="freeze-all":flag.touch(mode=0o600)
            else:flag.unlink(missing_ok=True)
            return
        if op=="probe-start":
            require(not (home()/"paused").exists(),"Reanuda las colas primero")
            pc.probe.start(control)
            return
        if op in ("probe-stop","probe-suspend","probe-continue"):
            pc.probe.request(op.split("-")[1])
            return
        if op in ("pause-all","resume-all","stop-all"):
            flag=home()/"paused"
            if op=="resume-all":
                flag.unlink(missing_ok=True)
            else:
                flag.touch(mode=0o600)
            if op=="stop-all":
                pc.probe.request("stop")
                for path in list(flows):finish_flow(path,"Parada global")
                errors=[]
                for p in projects.values():
                    if p.get("readonly"):continue
                    try:
                        modify(Path(p["root"]), dict(cmd,op="emergency"), emergency=True)
                    except ERRORS:
                        errors.append(p["name"])
                require(not errors, "Sin confirmar: "+", ".join(errors))
            return
        root=Path(projects[cmd["project"]]["root"])
        if projects[cmd["project"]].get("readonly"):
            require(op=="unlink","Carpeta de solo lectura")
            del projects[cmd["project"]]
            plan.atomic_json(registry(),projects)
            return
        if op=="emergency":finish_flow(root,"Secuencia cancelada")
        if op=="unlink":
            if root.is_dir() and ledger(root).is_file():
                with lock(ledger(root)):
                    _,tasks,_=load(root)
                    require(not any(t.get("queued") or t.get("worker") for t in tasks.values()),
                            "Retira la cola y detén los procesos antes de desvincular")
            require(not flows.get(root,{}).get("active"),"Cancela la secuencia antes de desvincular")
            del projects[cmd["project"]]
            plan.atomic_json(registry(),projects)
        else:
            modify(root,cmd)


def modify(root,cmd,emergency=False):
    with lock(ledger(root)):
        doc,tasks,policy=load(root)
        if any(e.get("request")==cmd["request"] for e in doc.get("mission",{}).get("events",[])):
            return
        require(emergency or digest([doc,policy])==cmd["rev"], "Estado actualizado. Revisa la selección")
        apply(root,doc,tasks,policy,cmd)
        save(root,doc)
        f=flows.get(root,{})
        if cmd['op']=='accept-gate' and f.get('waiting') in cmd.get('ids',[]):
            f['barriers'][f['waiting']]=True


def managed_root(key):
    project=read(registry(),{}).get(key) if isinstance(key,str) else None
    require(project and not project.get("readonly"),"Selecciona un proyecto gestionado")
    root=Path(project["root"])
    load(root)
    return root


def board():
    result=[]
    for key,p in read(registry(),{}).items():
        try:
            if p.get("readonly"):
                root=Path(p["root"])
                require(root.is_dir() and root.resolve()==root,"Carpeta no disponible")
                result.append(dict(id=key,**p,branch="Solo lectura",tasks=[],rules=[],flow={},rev=key))
                continue
            result.append(dict(id=key,**p,**snapshot(Path(p["root"]))))
        except ERRORS:
            result.append(dict(id=key,**p,error="Desconectado o plan inválido",tasks=[]))
    return dict(projects=result,paused=(home()/"paused").exists(), frozen=pc.frozen(),probe=pc.probe.snapshot(), agents=sorted(plan.AGENTS),
                home_plan=Path('.ai/tareas.json').is_file())


def orphaned(t):
    """A worker entry whose process stopped beating: the panel or the computer was closed."""
    w=t.get("worker")
    return bool(w) and time.time()-w["reserved_at"]>5 and not alive(w["ticket"])


def managed_roots():
    """Managed project folders, skipping whatever the registry has that cannot be read."""
    try:
        return [Path(p["root"]) for p in read(registry(),{}).values() if not p.get("readonly")]
    except (*ERRORS,AttributeError):
        return []


def recover_orphans():
    """Close interrupted attempts as failed, as `recover` does, so nothing stays blocked."""
    for root in managed_roots():
        try:
            with lock(ledger(root)):
                doc,tasks,_=load(root)
                lost=[t for t in tasks.values() if orphaned(t)]
                for t in lost:
                    del t["worker"]
                    plan.close_task(t,dict(task_id=t["id"],summary="Interrumpida al cerrarse Orchestra",checks=[]),False,now())
                    audit(doc.setdefault("mission",{}),"recover",[t["id"]],"app",reason="Interrumpida al cerrarse Orchestra")
                if lost:save(root,doc)
        except ERRORS:
            continue


def busy():
    """True while something is executing: a task with a worker, a running sequence or a web request."""
    if web_requests or any(f.get("active") for f in flows.values()):
        return True
    for root in managed_roots():
        try:
            _, tasks, _ = load(root)
        except ERRORS:
            continue
        if any(t.get("worker") and not orphaned(t) for t in tasks.values()):
            return True
    return False


def claim(root, trusted, adapter):
    with lock(ledger(root)):
        doc,tasks,policy=load(root)
        require(digest(policy)==trusted, "Política modificada. Revisa y reinicia el ejecutor")
        if state.paused(ledger(root),doc):
            return
        for i in ready(root,tasks,policy):
            t=tasks[i]
            if pilot.location(root,t).exists() or t.get("queued") is not True:
                continue
            try:
                argv=plan.direct_command(t,policy)
                direct=True
            except ValueError:
                if not adapter or t["agent"] not in policy.get("mission_adapter_agents",[]):
                    continue
                argv=[sys.executable,adapter] if Path(adapter).suffix==".py" else [adapter]
                direct=False
            plan.reserve(tasks,[i],policy.get("max_parallel",3),policy.get("max_attempts",2),now())
            ticket=secrets.token_hex(16)
            t["worker"]=dict(reserved_at=time.time(),ticket=ticket,phase="reserved",can_pause=sys.platform.startswith("linux"))
            packet=None if direct else plan.context_packet(doc,tasks,t,policy)
            audit(doc["mission"],"reserve",[i],"worker",attempt=t["attempts"])
            save(root,doc)
            return i,ticket,argv,packet,t["checks"][0]


def control(proc,w,group=None):
    op=w.pop("request",None)
    if op=="stop":
        if group is not None:
            group.stop()
        else:
            os.killpg(proc.pid,signal.SIGKILL)
        w["phase"]="stopping"
    elif op in ("suspend","continue") and w["can_pause"]:
        if group is not None:
            group.freeze(op=="suspend")
            w["phase"]="paused" if op=="suspend" else "active"
            return
        os.killpg(proc.pid,signal.SIGSTOP if op=="suspend" else signal.SIGCONT)
        w["phase"]="pausing" if op=="suspend" else "resuming"
    if w["phase"] in ("pausing","resuming"):
        status=Path(f"/proc/{proc.pid}/stat").read_text().rsplit(")",1)[1].split()[0]
        if w["phase"]=="pausing" and status=="T":
            w["phase"]="paused"
        if w["phase"]=="resuming" and status not in ("T","t","Z"):
            w["phase"]="active"


def execute(root, job, trusted):
    i,ticket,argv,packet,check=job
    proc=None
    group=None
    log=home()/"logs"/(ticket+".log")
    reason="Fallo de ejecución"
    receipt=None
    passed=False
    seen=None
    try:
        log.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        beat=log.with_suffix(".beat")
        beat.touch(mode=0o600)
        with log.open("xb") as out:
            with lock(ledger(root)):
                doc,tasks,policy=load(root)
                t=tasks[i]
                w=t["worker"]
                require(w["ticket"]==ticket and not w.get("request") and
                        not state.paused(ledger(root),doc) and digest(policy)==trusted
                        and not stale(t,tasks), "Reserva interrumpida")
                guard(t,tasks)
                if not (packet and '_control28' in packet):
                    try:
                        seen=evidence.observe(root,t['writes'])
                    except ERRORS:
                        seen=None
                launch=subprocess.Popen
                if os.name=="nt":
                    from windows_job import Job
                    group=Job()
                    launch=group.start
                    w["can_pause"]=group.can_pause
                proc=launch(argv,cwd=root,stdin=subprocess.PIPE if packet else subprocess.DEVNULL,
                    stdout=out,stderr=subprocess.STDOUT if not packet else None,start_new_session=os.name=="posix")
                w.update(phase="active",pid=proc.pid)
                t["history"].append(dict(at=now(),event="started"))
                audit(doc["mission"],"started",[i],"worker",attempt=t["attempts"])
                save(root,doc)
            if packet:
                def feed():
                    try:
                        with proc.stdin:
                            proc.stdin.write(json.dumps(packet).encode())
                    except OSError:
                        pass
                threading.Thread(target=feed,daemon=True).start()
            last_tick=time.monotonic()
            elapsed=0.0
            reason="Proceso terminado"
            while proc.poll() is None:
                time.sleep(.2)
                beat.touch()
                if proc.poll() is not None:
                    break
                with lock(ledger(root)):
                    doc,tasks,policy=load(root)
                    w=tasks[i]["worker"]
                    require(w["ticket"]==ticket, "Intento sustituido")
                    before=dict(w)
                    tick=time.monotonic()
                    if w["phase"]!="paused":
                        elapsed+=tick-last_tick
                    last_tick=tick
                    if elapsed > (3600 if packet else 120):
                        w["request"]="stop"
                        reason="Tiempo agotado"
                    if w.get("request")=="stop" and reason=="Proceso terminado":
                        reason="Cancelada por el usuario"
                    pc.reconcile(w)
                    control(proc,w,group)
                    if w!=before:
                        if w["phase"]!=before["phase"] and w["phase"] in ("paused","active"):
                            tasks[i]["history"].append(dict(at=now(),event="pause" if w["phase"]=="paused" else "resume"))
                        audit(doc["mission"],w["phase"],[i],"worker")
                        save(root,doc)
        passed=proc.returncode==0 and reason=="Proceso terminado"
        if packet and reason=="Proceso terminado":
            require(log.stat().st_size<=262144,"Recibo demasiado grande")
            receipt=json.loads(log.read_bytes())
            if passed and packet.get('_control28'):
                proof=receipt.get('pilot',{})
                require(proof.get('reservation')==digest(packet['_control28']) and
                        proof.get('attempt')==t['attempts'],'Evidencia de otra reserva')
            plan.check_receipt(t,receipt,passed)
        elif not packet:
            receipt=dict(task_id=i,summary=reason,checks=[dict(name=check,exit_code=proc.returncode,evidence=str(log))])
    except ERRORS as exc:
        reason=str(exc) or "Error de ejecución"
        receipt=None
        passed=False
    finally:
        if group is not None:
            group.close()
        if proc and proc.poll() is None:
            if group is None:
                control(proc,dict(request="stop"))
            proc.wait()
    with lock(ledger(root)):
        doc,tasks,policy=load(root)
        t=tasks[i]
        require(t["worker"]["ticket"]==ticket, "Intento sustituido")
        del t["worker"]
        if seen is not None:
            try:
                after=evidence.observe(root,t['writes'])
                if after is not None:
                    evidence.capture(root,t,ticket,'observado',seen,after,'observado')
            except ERRORS:
                pass
        if stale(t,tasks) or digest(policy)!=trusted:
            reason="Fuentes o política modificadas. Revisión requerida"
            receipt=None
            passed=False
        if passed and packet and packet.get('_control28'):
            try:
                require(receipt['pilot']['output']==digest(web_claude.bundle(root,t)),
                        'El contenido cambió antes del cierre')
                receipt['pilot']['verified']=True
            except ERRORS as exc:
                passed=False
                receipt['summary']='Cierre bloqueado · '+str(exc)
                receipt['checks']=[dict(name=t['checks'][0],exit_code=1,evidence=str(exc))]
        if receipt is None:
            receipt=dict(task_id=i,summary=reason,checks=[])
        plan.close_task(t,receipt,passed,now())
        audit(doc["mission"],t["status"],[i],"worker",log=str(log))
        save(root,doc)


def work(root,adapter,once):
    trusted=digest(load(root)[2])
    if adapter:
        require(Path(adapter).is_absolute() and Path(adapter).is_file(),"Ruta absoluta de adaptador requerida")
    print("Ejecutor activo en",root,flush=True)
    while True:
        job=claim(root,trusted,adapter)
        if once:
            if job:
                execute(root,job,trusted)
            return
        if job:
            threading.Thread(target=execute,args=(root,job,trusted)).start()
        else:
            time.sleep(1)


def automation():
    while True:
        time.sleep(1)
        try:
            poll_flows()
            projects = read(registry(),{})
        except ERRORS:
            continue
        for p in projects.values():
            if p.get("readonly"):continue
            root=Path(p["root"])
            try:
                with lock(ledger(root)):
                    doc,tasks,policy=load(root)
                    if generate(doc,tasks,policy):
                        save(root,doc)
            except ERRORS:
                continue


# Grants only live in this server, never in the repository. All mutations hold the registry lock.
flows={}
web_requests=[]  # web actions being served now

def finish_flow(root,reason):
    if root in flows:flows[root]=dict(active=False,message=reason)

def scope_pin(t):
    return digest({k:t.get(k) for k in (*FIELDS,'complexity','web_model','specialist','skills','skill_pins','specialist_pin','revision')})

def effective_model(t,policy,route):
    if not route:return tools.model(t,policy)
    if route['engine']=='claude':return tools.model(dict(t,web_model=route['model']),policy)
    return route['model']


def execution_scope(root,t,policy):
    route=engines.resolve(root,t)
    if route:engines.verify(root,t,route,policy)
    else:web_claude.allowed(policy)
    profile=portable.instructions(root,t)[0]
    if profile and 'skill_bytes' in policy.get('context_limits',{}):
        require(profile['size']<=plan.budget(policy,'skill_bytes',16384),'Instrucciones superiores al límite del proyecto')
    return dict(model=effective_model(t,policy,route),route=route,profile=profile)


def authorize_scope(root,selected,policy,cmd):
    require(isinstance(cmd.get('models'),dict) and set(cmd['models'])==set(selected),
            'Confirma el modelo de cada tarea seleccionada')
    for key in ('routes','profiles'):
        require(isinstance(cmd.get(key,{}),dict) and set(cmd.get(key,{}))<=set(selected),
                'Revisa la selección de motores y perfiles')
    grants={}
    for i,t in selected.items():
        grant=execution_scope(root,t,policy)
        require(cmd['models'][i]==grant['model'] and cmd.get('routes',{}).get(i)==grant['route']
                and cmd.get('profiles',{}).get(i)==grant['profile'],'Confirma el motor y las instrucciones de '+i)
        grants[i]=grant
    return grants


def begin_loop(root,doc,tasks,policy,cmd):
    require(not flows.get(root,{}).get('active') and doc.get('mission',{}).get('autonomy')=='Automático',
            'Selecciona Automático y espera al fin de la secuencia')
    target=tasks[cmd['task']]
    gate=target['gate']
    rounds.configure(tasks,dict(id=target['id'],status='PENDING'),{k:gate[k] for k in ('back','limit','minutes','tokens','repeat')})
    selected=loop_flow.segment(tasks,target)
    grants=authorize_scope(root,selected,policy,cmd)
    f=dict(active=True,mode='Automático',grants=grants,loop=target['id'],unknown=cmd.get('unknown') is True,
           owner=cmd['owner'],remaining=[],running={},count=0,source=doc['source'],policy=digest(policy))
    add_round(root,doc,tasks,policy,f,cmd.get('reason',''))
    flows[root]=f
    try:advance(root,doc,tasks,policy)
    except ERRORS as exc:
        finish_flow(root,str(exc))
        raise
    return {}


def add_round(root,doc,tasks,policy,f,reason):
    target=tasks[f['loop']]
    ids=loop_flow.replay(root,doc,tasks,target,policy,reason,f['owner'],now(),f['unknown'],card)
    updated={}
    for i in ids:
        t=tasks[i]
        previous=f['grants'][t['revision']['parent']]
        require(execution_scope(root,t,policy)==previous,'La ruta o el perfil de la revisión ha cambiado')
        updated[i]=previous
    f['grants']=updated
    save(root,doc)
    f['barriers']={i:False for i in ids if rounds.waiting(tasks[i])}
    f.update(remaining=ids.copy(),running={},pins={i:scope_pin(tasks[i]) for i in ids},
             attempts={i:0 for i in ids},decision=digest(target),count=f['count']+len(ids))


def begin_flow(root,doc,tasks,policy,cmd):
    require(not flows.get(root,{}).get('active'),'Ya existe una oleada en curso')
    mode=doc.get('mission',{}).get('autonomy','Manual')
    require(mode in tools.MODES and cmd.get('mode')==mode,'Revisa el modo de ejecución')
    require(mode!='Manual','En modo manual se ejecuta una tarjeta cada vez')
    ids=cmd.get('ids')
    require(plan.strings(ids) and 0<len(ids)<=40,'Selecciona de 1 a 40 tareas aprobadas')
    available=ready(root,tasks,policy)
    require(set(ids).intersection(available),'No hay tareas disponibles en la selección')
    require(mode=='Automático' or set(ids)<=set(available),'Solo la oleada disponible')
    for i in ids:
        t=tasks[i]
        require(not rounds.waiting(t) and not t.get('revision') and t['status']=='PENDING' and not t.get('queued'),
                i+' no está disponible para ejecución web')
        require(all(tasks[j]['status']=='DONE' or j in ids for j in t['depends']),i+' requiere dependencias externas')
    grants=authorize_scope(root,{i:tasks[i] for i in ids},policy,cmd)
    flows[root]=dict(active=True,mode=mode,grants=grants,remaining=ids.copy(),running={},pins={i:scope_pin(tasks[i]) for i in ids},attempts={i:tasks[i]['attempts'] for i in ids},
                     policy=digest(policy),source=doc['source'],message='Iniciando',count=len(ids))
    try:advance(root,doc,tasks,policy)
    except ERRORS as exc:
        finish_flow(root,str(exc))
        raise

def advance(root,doc,tasks,policy):
    f=flows.get(root,{})
    if not f.get('active'):return
    require(not any(t.get('worker',{}).get('request')=='stop' for t in tasks.values() if t['id'] in f['running']),
            'Cancelada por detención de una tarea')
    require(digest(policy)==f['policy'] and doc['source']==f['source'] and
            doc.get('mission',{}).get('autonomy','Manual')==f['mode'],'Cambio de configuración')
    target=tasks[f['loop']] if 'loop' in f else None
    if target:
        require(digest(target)==f['decision'] and all(scope_pin(tasks[i])==v for i,v in f['pins'].items()),
                'Cambió el alcance del bucle')
        if state.paused(ledger(root),doc):
            f['message']='En pausa'
            return
        selected=loop_flow.segment(tasks,target)
        qa=loop_flow.reviewer(target,selected)
    for i,attempt in list(f['running'].items()):
        if (target and tasks[i] is qa and loop_flow.rejection(qa) and qa['attempts']==attempt
                and target['gate']['repeat'] in ('qa','auto') and not f['remaining'] and len(f['running'])==1):
            add_round(root,doc,tasks,policy,f,loop_flow.feedback(qa))
            break
        t=tasks[i]
        require(t['attempts']==attempt and t['status'] in ('RUNNING','DONE'),i+' interrumpida o fallida')
        if t['status']=='DONE':
            require(not stale(t,tasks),i+' desactualizada')
            del f['running'][i]
    if not f['remaining'] and not f['running']:
        if target:
            if target['gate']['repeat']=='auto' and qa and qa.get('receipt',{}).get('verdict')=='Aprobado':
                rounds.decision(target,tasks,doc['mission'],dict(op='accept-gate',confirm=True),card,now())
                save(root,doc)
                finish_flow(root,'QA aprobado. Siguiente paso habilitado sin ejecutar.')
            else:
                finish_flow(root,'Tramo completado. Esperando aprobación humana.')
            return
        finish_flow(root,'Completadas '+str(f['count'])+' tareas')
        return
    if state.paused(ledger(root),doc):
        f['message']='En pausa'
        return
    for i in f['remaining']:
        t=tasks[i]
        require(t['status']=='PENDING' and not t.get('queued') and scope_pin(t)==f['pins'][i] and t['attempts']==f['attempts'][i],
                'Cambio de alcance o estado en '+i)
    if not f['running']:
        if target:
            loop_flow.budget(target['gate'],tasks,now(),f['unknown'])
        if target:
            # Follow the topological order even if another branch is ready.
            i=f['remaining'][0]
            if i in f['barriers'] and not f['barriers'][i]:
                f['waiting']=i
                f['message']='Esperando aprobación de '+i
                return
            f.pop('waiting',None)
        candidates=[i for i in ready(root,tasks,policy) if i in f['remaining']]
        if target:
            candidates=[i] if i in candidates else []
        require(candidates,'Sin tareas disponibles. Revisa las dependencias y los límites.')
        for i in candidates:
            t=tasks[i]
            require(execution_scope(root,t,policy)==f['grants'][i],'Configuración modificada en '+i)
            docs=web_claude.bundle(root,t)
            web_claude.lab_checks.contract(t,docs)
            web_claude.preflight(t,docs)
        for i in candidates:
            t=tasks[i]
            start_web(root,doc,tasks,policy,dict(task=i,route29=f['grants'][i]['route'],
                       profile29=f['grants'][i]['profile'],verify_lab=True,verify_mode=web_claude.verification(t),
                       extra_reads=web_claude.extra_reads(t)))
            f['remaining'].remove(i)
            f['running'][i]=t['attempts']
    f['message']='En curso · '+', '.join(f['running'])+' · pendientes '+str(len(f['remaining']))

def poll_flows():
    with lock(registry()):
        roots={Path(x['root']) for x in read(registry(),{}).values() if not x.get('readonly')}
        for root,f in list(flows.items()):
            if not f.get('active'):continue
            try:
                require(root in roots,'Proyecto desvinculado')
                with lock(ledger(root)):advance(root,*load(root))
            except ERRORS as exc:finish_flow(root,'Detenida · '+str(exc))


def start_web(root,doc,tasks,policy,cmd):
    i=cmd["task"]
    t=tasks[i]
    require(t["status"]=="PENDING" and not t.get("queued") and i in ready(root,tasks,policy),
            "Se requiere una tarea aprobada, disponible y fuera de la cola")
    guard(t,tasks)
    docs=web_claude.bundle(root,t)
    contract=pilot.approved(root,t,doc,policy,docs)
    pre=pilot.evaluate(contract,docs,'before') if contract else []
    pilot.enforce(pre)
    local=web_claude.lab_checks.contract(t,docs)
    require(not local or cmd.get("verify_lab") is True,"Confirma las pruebas locales. Recarga la página.")
    mode=web_claude.verification(t)
    if mode:
        require(cmd.get("verify_mode")==mode,"Confirma el alcance actualizado desde el panel.")
        web_claude.preflight(t,docs)
    extras=web_claude.extra_reads(t)
    require(not extras or cmd.get("extra_reads")==extras,"Confirma los módulos de prueba locales")
    grant=execution_scope(root,t,policy)
    route,selected=grant['route'],grant['model']
    require(route==cmd.get('route29') and grant['profile']==cmd.get('profile29'),
            'El motor o las instrucciones cambiaron. Vuelve a confirmar.')
    plan.reserve(tasks,[i],policy.get("max_parallel",3),policy.get("max_attempts",2),now())
    packet=plan.context_packet(doc,tasks,t,policy,root=root)
    if grant['profile']:
        packet['_profile29']=grant['profile']
        t['history'][-1]['profile_pin']=grant['profile']['pin']
    packet["model"]=selected
    if route:
        packet['_route29']=route
    t['history'][-1]['engine']=route['engine'] if route else 'claude'
    t["history"][-1]["requested_model"]=selected
    packet["input_digest"]=digest(docs)
    if local:packet["verify_lab"]=True
    if mode:packet["verify_mode"]=mode
    if t["agent"]=="code-reviewer":
        packet["dependencies"]=[]
        packet["contracts"]=[{k:tasks[j][k] for k in ("id","title","acceptance","checks")} for j in t.get("references",[])]
    ticket=secrets.token_hex(16)
    packet['_control28']=dict(ticket=ticket,attempt=t['attempts'],pin=digest(contract),pre=pre)
    t["worker"]=dict(reserved_at=time.time(),ticket=ticket,phase="reserved",can_pause=sys.platform.startswith("linux"))
    audit(doc.setdefault("mission",{}),route["engine"] if route else "claude",[i],"web",attempt=t["attempts"])
    save(root,doc)
    job=(i,ticket,[sys.executable,str(HERE/"web_claude.py")],packet,t["checks"][0])
    threading.Thread(target=execute,args=(root,job,digest(policy)),daemon=True).start()
    return {"started":True}

def web_action(cmd):
    if cmd['op'] in ('metrics','export'):
        # Keep a consistent ledger snapshot. Do not hold the scheduler lock during compression.
        with lock(registry()):
            project=read(registry(),{})[cmd['project']]
            require(not project.get('readonly'),'Carpeta de solo lectura')
            root=Path(project['root'])
            with lock(ledger(root)):
                _,tasks,_=load(root)
        if cmd['op']=='metrics':return tools.metrics(root,tasks)
        return tools.export(root,tasks,cmd.get('details') is True)
    if cmd['op'] in ('branches','branches-fetch'):
        # Neither lock is held while git runs: a slow remote must not stall the board.
        with lock(registry()):
            project=read(registry(),{})[cmd['project']]
            require(not project.get('readonly'),'Carpeta de solo lectura')
            root=Path(project['root'])
        require(root.is_dir() and root.resolve()==root and (root/'.git').exists(),'Repositorio desconectado')
        if cmd['op']=='branches-fetch':
            require(cmd.get('confirm') is True,'Activa la descarga desde el panel')
            branches.fetch(root)
        elif cmd.get('commit'):
            return branches.files_of(root,cmd['commit'])
        return branches.snapshot(root)
    if cmd['op']=='route-discover':
        with lock(registry()):
            project=read(registry(),{})[cmd['project']]
            require(not project.get('readonly'),'Carpeta de solo lectura')
            root=Path(project['root'])
            with lock(ledger(root)):
                doc,_,policy=load(root)
                require(cmd['rev']==digest([doc,policy]),'Recarga el proyecto')
        return engines.discover(cmd,policy)
    with lock(registry()):
        project=read(registry(),{})[cmd["project"]]
        require(not project.get("readonly"),"Carpeta de solo lectura")
        root=Path(project["root"])
        with lock(ledger(root)):
            doc,tasks,policy=load(root)
            if cmd['op'] in ('route-list','route-save'):
                t=tasks[cmd['task']]
                if cmd['op']=='route-save':
                    require(cmd.get('confirm') is True and cmd.get('rev')==digest([doc,policy]),
                            'Revisa la configuración antes de guardar')
                    require(not flows.get(root,{}).get('active') and not any(x.get('worker') for x in tasks.values()),
                            'Espera a que finalice la ejecución')
                return engines.inspect(root,t,cmd)
            if cmd['op']=='report28':
                return pilot.report(root,tasks,policy,cmd.get('limit',0))
            if cmd['op'] in ('contract28','approve28','remove28'):
                return pilot.inspect(root,doc,tasks,policy,cmd)
            if cmd['op']=='changes':return tools.git_changes(root,tasks[cmd['task']])
            if cmd['op']=='evidence':return dict(attempts=evidence.attempts(root,tasks[cmd['task']]))
            if cmd['op']=='cancel-wave':
                finish_flow(root,'Sin nuevos inicios. Los procesos activos siguen en marcha.')
                return {}
            if cmd["op"]=="example":
                require(all(i in tasks for i in ("T001","T002","T003")) and project["name"]=="MMO","Ejemplo solo para MMO")
                return dict(text=(HERE/"inventario-ejemplo.md").read_text(encoding="utf-8"))
            if cmd["op"]=="preview":
                return proposals.preview(cmd["text"],tasks)
            if cmd["op"]=="files":
                return {"files":web_claude.files(root,cmd["query"])}
            require(cmd.get("confirm") is True and cmd["rev"]==digest([doc,policy]),
                    "El proyecto cambió. Vuelve a abrir la tarjeta.")
            require(not state.paused(ledger(root),doc),"Proyecto en pausa")
            if cmd['op']=='loop':
                return begin_loop(root,doc,tasks,policy,cmd)
            if cmd['op']=='chat':
                web_claude.allowed(policy)
            if cmd["op"]=="run":
                require(not flows.get(root,{}).get("active"),"Hay una secuencia activa")
                return start_web(root,doc,tasks,policy,cmd)
            if cmd["op"]=="wave":
                begin_flow(root,doc,tasks,policy,cmd)
                return {"started":True}
            require(cmd["op"]=="chat","Acción desconocida")
    return web_claude.chat(root,policy,cmd)


def handler(base=None):
    import panel
    token=secrets.token_urlsafe(32)
    import html
    version_file=HERE.parents[2]/"VERSION"
    version=version_file.read_text(encoding="utf-8").strip() if version_file.is_file() else "local"
    page=(HERE/"mission.html").read_text(encoding="utf-8").replace("TOKEN_VALUE", token).replace("BUILD_VERSION",html.escape(version))
    base=base or panel.make_handler(Path.cwd()/".ai/tareas.json",Path.cwd()/".ai/politica.json",Path.cwd())

    class Mission(base):
        def respond(self,code,content,kind):
            if code==200 and kind=="text/html" and self.path!="/mission":
                import re
                match=re.fullmatch(r"/mission/project/([a-f0-9]{20})/(monitor|studio)",self.path)
                url="/mission"+("#"+match[1] if match else "")
                if '<nav aria-label="Secciones">' in content:
                    nav='<nav aria-label="Secciones">'
                    content=content.replace(nav,nav+f'<a class="nav" href="{url}"><span>←</span> Mission Control</a>',1)
                else:
                    nav='<div class="topactions">'
                    content=content.replace(nav,nav+f'<a class="btn quiet" href="{url}">← Mission Control</a>',1)
                if match:
                    content=content.replace('id="monitor" class="btn quiet" href="/"',
                        'id="monitor" class="btn quiet" href="/mission/project/'+match[1]+'/monitor"')
            super().respond(code,content,kind)

        def allowed(self):
            return self.headers.get("Host") in {f"{h}:{self.server.server_port}" for h in ("localhost","127.0.0.1")}

        def do_GET(self):
            if not self.allowed():
                return self.respond(403,"Host inválido","text/plain")
            if self.path.startswith("/mission/project/"):
                try:
                    _,_,_,key,view=self.path.split("/")
                    entry=read(registry(),{})[key]
                    root=Path(entry["root"])
                    if entry.get("readonly"):
                        require(view=="monitor" and root.is_dir() and root.resolve()==root,"Solo monitor")
                        import tempfile
                        with tempfile.TemporaryDirectory() as td:
                            temp=Path(td)/"tareas.json"
                            empty=dict(version=1,source="Mission Control",mission={},tasks=[])
                            info="Solo lectura · Sin plan de Orchestra"
                            try:
                                doc=read(ledger(root),empty)
                                plan.validate(doc)
                                if doc is not empty:info="Solo lectura · "+doc["source"]
                            except ERRORS:
                                doc=empty
                                info="Solo lectura · Plan incompatible"
                            plan.atomic_json(temp,doc)
                            data=panel.snapshot(temp,Path(td)/"politica.json",Path(td),False)
                            data.update(project=root.name,source=info,state_updated=None)
                            return self.respond(200,panel.html_page(data,live=False),"text/html")
                    load(root)
                    if not ledger(root).exists():
                        import tempfile
                        with tempfile.TemporaryDirectory() as td:
                            temp=Path(td)/"tareas.json"
                            plan.atomic_json(temp,dict(version=1,source="Mission Control",mission={},tasks=[]))
                            args=(temp,root/".ai/politica.json",root)
                            content=(panel.studio.page(panel.studio.snapshot(*args,True,{}),"static")
                                     if view=="studio" else panel.html_page(panel.snapshot(*args),live=False))
                            return self.respond(200,content,"text/html")
                    args=(ledger(root),root/".ai/politica.json",root)
                    if view=="studio":
                        content=panel.studio.page(panel.studio.snapshot(*args,True,{}),"static")
                    else:
                        content=panel.html_page(panel.snapshot(*args),live=False)
                    return self.respond(200,content,"text/html")
                except ERRORS:
                    return self.respond(409,"Plan no disponible","text/plain")
            if self.path=="/mission":
                return self.respond(200,page,"text/html")
            if self.path=="/api/level0":
                if self.headers.get("X-Orchestra-Token")!=token:
                    return self.respond(403,"Acceso denegado","text/plain")
                try:
                    return self.respond(200,json.dumps(model_manager.snapshot()),"application/json")
                except ERRORS:
                    return self.respond(409,json.dumps({"error":"Catálogo no disponible; revisar configuración local"}),"application/json")
            if self.path=="/api/mission":
                if self.headers.get("X-Orchestra-Token")!=token:
                    return self.respond(403,"Acceso denegado","text/plain")
                return self.respond(200,json.dumps(board()),"application/json")
            return super().do_GET()

        def do_POST(self):
            if self.path not in {"/api/mission","/api/level0","/api/web","/api/desktop","/api/app","/api/packs"}:
                return super().do_POST()
            if (not self.allowed() or self.headers.get("Origin")!="http://"+self.headers["Host"]
                    or self.headers.get("X-Orchestra-Token")!=token
                    or self.headers.get("Content-Type")!="application/json"):
                return self.respond(403,"Orden denegada","text/plain")
            try:
                n=int(self.headers.get("Content-Length","0"))
                require(0<n<=(262144 if self.path=="/api/level0" else 524288),"Tamaño de orden inválido")
                cmd=json.loads(self.rfile.read(n))
                require(isinstance(cmd,dict),"Orden inválida")
                if self.path=="/api/level0":
                    return self.respond(200,json.dumps(model_manager.update(cmd)),"application/json")
                if self.path=="/api/web":
                    quiet=str(cmd.get("op","")).startswith("branches")
                    if not quiet:web_requests.append(cmd)
                    try:answer=web_action(cmd)
                    finally:
                        if not quiet:web_requests.remove(cmd)
                    return self.respond(200,json.dumps(answer),"application/json")
                if self.path=="/api/packs":
                    answer=packs.action(cmd,managed_root)
                    return self.respond(200,json.dumps(answer),"application/json")
                if self.path=="/api/app":
                    answer,code=app_mode.action(cmd,busy,change)
                    self.respond(200,json.dumps(answer),"application/json")
                    if code is not None:
                        self.server.exit_code=code
                        threading.Thread(target=self.server.shutdown,daemon=True).start()
                    return
                if self.path=="/api/desktop":
                    import desktop
                    return self.respond(200,json.dumps(desktop.action(cmd,read(registry(),{}))),"application/json")
                key=change(cmd)
                self.respond(200,json.dumps(dict(project=key) if key else {}),"application/json")
            except ERRORS as exc:
                self.respond(409,json.dumps({"error":str(exc)}),"application/json")
    return Mission


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("serve","work","recover","list","command","take"))
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--adapter")
    parser.add_argument("--once",action="store_true")
    parser.add_argument("--ticket")
    parser.add_argument("--reason")
    args=parser.parse_args()
    try:profile_data.prepare()
    except (OSError,ValueError) as exc:sys.exit(f"Orchestra no puede abrir sus datos · {exc}")
    root=Path.cwd()
    if args.action=="work":
        return work(root,args.adapter,args.once)
    if args.action=="take":
        with lock(ledger(root)):
            doc,tasks,policy=load(root)
            active=[i for i in ready(root,tasks,policy) if tasks[i].get("queued")]
            require(active, "No hay encargos disponibles")
            print(plan.compact(plan.run(argparse.Namespace(file=str(ledger(root)),
                policy=str(root/".ai/politica.json"),action="dispatch",ids=active[:1]))))
        return
    if args.action=="list":
        print(json.dumps(board()))
        return
    if args.action=="command":
        change(json.load(sys.stdin))
        return
    if args.action=="recover":
        require(args.ticket and plan.string(args.reason),"Confirma el intento y la causa")
        with lock(ledger(root)):
            doc,tasks,_=load(root)
            t=next((t for t in tasks.values() if t.get("worker",{}).get("ticket")==args.ticket),None)
            require(t and not alive(args.ticket),"Intento desconocido o activo")
            del t["worker"]
            plan.close_task(t,dict(task_id=t["id"],summary=args.reason,checks=[]),False,now())
            audit(doc["mission"],"recover",[t["id"]],"cli",reason=args.reason)
            save(root,doc)
        return
    serve(args.port,handler())


def serve(port,page,route="/mission"):
    import errno
    try:
        server=ThreadingHTTPServer(("127.0.0.1",port),page)
    except OSError as exc:
        if exc.errno!=errno.EADDRINUSE:raise
        server=ThreadingHTTPServer(("127.0.0.1",0),page)
        print(f"Puerto {port} ocupado. Abre la dirección disponible que aparece debajo.",flush=True)
    with server:
        url=f"http://127.0.0.1:{server.server_port}{route}"
        print(url,flush=True)
        if os.environ.get("ORCHESTRA_OPEN_PANEL")=="1":
            import webbrowser
            threading.Thread(target=webbrowser.open,args=(url,),daemon=True).start()
        if app_mode.enabled():
            app_mode.watch_parent(server.shutdown)
            recover_orphans()
            # An attempt closed seconds ago still looks alive; look once more.
            later=threading.Timer(8,recover_orphans);later.daemon=True;later.start()
        threading.Thread(target=automation,daemon=True).start()
        try:server.serve_forever()
        finally:pc.probe.close()
    if getattr(server,"exit_code",0):
        sys.exit(server.exit_code)


if __name__=="__main__":
    main()
