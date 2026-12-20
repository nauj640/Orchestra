"""Local Mission Control. Web only queues work. Workers opt in from a trusted root."""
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

import mission_state as state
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
    if op in ("new", "edit", "rule"):
        name = None
        if op == "edit":
            require(len(ids)==1 and ids[0] in drafts, "Solo se editan borradores")
            name = ids[0]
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
        for i in ids:
            if op in ("approve","discard"):
                t = drafts.pop(i)
                if op == "approve":
                    guard(t, tasks)
                    require(i not in tasks,"ID duplicado")
                    doc["tasks"].append(t)
                    tasks[i] = t
                continue
            t = tasks[i]
            if op in ("launch","priority","withdraw"):
                require(t["status"] == "PENDING", i+": tarea no pendiente")
                if op == "launch":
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


def snapshot(root):
    doc, tasks, policy = load(root)
    meta = doc.get("mission", {})
    waves = {i:n for n,wave in enumerate(plan.dependency_waves(tasks),1) for i in wave}
    available = ready(root,tasks,policy)
    rows = []
    for t in [*tasks.values(), *meta.get("drafts",{}).values()]:
        i = t["id"]
        row = {k:t[k] for k in (*FIELDS,"id","status","attempts") if k in t}
        row.update(references=t.get("references",[]), worker=t.get("worker"),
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
    return dict(rev=digest([doc,policy]), tasks=rows, branch=branch(root),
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
            require(plan.string(cmd["name"]) and Path(cmd["root"]).is_absolute(), "Nombre y ruta absoluta")
            root = Path(cmd["root"]).resolve(strict=True)
            require(Path(git(root,"--show-toplevel")).resolve()==root, "Selecciona la raíz Git")
            load(root)
            key = digest(os.path.normcase(str(root)))[:20]
            require(key not in projects, "Proyecto ya registrado")
            projects[key]=dict(name=cmd["name"], root=str(root))
            plan.atomic_json(registry(),projects)
            return
        if op in ("pause-all","resume-all","stop-all"):
            flag=home()/"paused"
            if op=="resume-all":
                flag.unlink(missing_ok=True)
            else:
                flag.touch(mode=0o600)
            if op=="stop-all":
                errors=[]
                for p in projects.values():
                    try:
                        modify(Path(p["root"]), dict(cmd,op="emergency"), emergency=True)
                    except ERRORS:
                        errors.append(p["name"])
                require(not errors, "Sin confirmar: "+", ".join(errors))
            return
        root=Path(projects[cmd["project"]]["root"])
        if op=="unlink":
            if root.is_dir() and ledger(root).is_file():
                with lock(ledger(root)):
                    _,tasks,_=load(root)
                    require(not any(t.get("queued") or t.get("worker") for t in tasks.values()),
                            "Retira la cola y detén los procesos antes de desvincular")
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


def board():
    result=[]
    for key,p in read(registry(),{}).items():
        try:
            result.append(dict(id=key,**p,**snapshot(Path(p["root"]))))
        except ERRORS:
            result.append(dict(id=key,**p,error="Desconectado o plan inválido",tasks=[]))
    return dict(projects=result,paused=(home()/"paused").exists(), agents=sorted(plan.AGENTS))


def claim(root, trusted, adapter):
    with lock(ledger(root)):
        doc,tasks,policy=load(root)
        require(digest(policy)==trusted, "Política modificada. Revisa y reinicia el ejecutor")
        if state.paused(ledger(root),doc):
            return
        for i in ready(root,tasks,policy):
            t=tasks[i]
            if t.get("queued") is not True:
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
                launch=subprocess.Popen
                if os.name=="nt":
                    from windows_job import Job
                    group=Job()
                    launch=group.start
                    w["can_pause"]=group.can_pause
                proc=launch(argv,cwd=root,stdin=subprocess.PIPE if packet else subprocess.DEVNULL,
                    stdout=out,stderr=subprocess.STDOUT if not packet else None,start_new_session=os.name=="posix")
                w.update(phase="active",pid=proc.pid)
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
                    control(proc,w,group)
                    if w!=before:
                        audit(doc["mission"],w["phase"],[i],"worker")
                        save(root,doc)
        passed=proc.returncode==0 and reason=="Proceso terminado"
        if packet and reason=="Proceso terminado":
            require(log.stat().st_size<=262144,"Recibo demasiado grande")
            receipt=json.loads(log.read_bytes())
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
        if stale(t,tasks) or digest(policy)!=trusted:
            reason="Fuentes o política modificadas. Revisión requerida"
            receipt=None
            passed=False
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
        time.sleep(2)
        try:
            projects = read(registry(),{})
        except ERRORS:
            continue
        for p in projects.values():
            root=Path(p["root"])
            try:
                with lock(ledger(root)):
                    doc,tasks,policy=load(root)
                    if generate(doc,tasks,policy):
                        save(root,doc)
            except ERRORS:
                continue


def handler():
    import panel
    token=secrets.token_urlsafe(32)
    page=(HERE/"mission.html").read_text(encoding="utf-8").replace("TOKEN_VALUE", token)
    base=panel.make_handler(Path.cwd()/".ai/tareas.json",Path.cwd()/".ai/politica.json",Path.cwd())

    class Mission(base):
        def allowed(self):
            return self.headers.get("Host") in {f"{h}:{self.server.server_port}" for h in ("localhost","127.0.0.1")}

        def do_GET(self):
            if not self.allowed():
                return self.respond(403,"Host inválido","text/plain")
            if self.path.startswith("/mission/project/"):
                try:
                    _,_,_,key,view=self.path.split("/")
                    root=Path(read(registry(),{})[key]["root"])
                    load(root)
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
            if self.path=="/api/mission":
                if self.headers.get("X-Orchestra-Token")!=token:
                    return self.respond(403,"Acceso denegado","text/plain")
                return self.respond(200,json.dumps(board()),"application/json")
            return super().do_GET()

        def do_POST(self):
            if self.path!="/api/mission":
                return super().do_POST()
            if (not self.allowed() or self.headers.get("Origin")!="http://"+self.headers["Host"]
                    or self.headers.get("X-Orchestra-Token")!=token
                    or self.headers.get("Content-Type")!="application/json"):
                return self.respond(403,"Orden denegada","text/plain")
            try:
                n=int(self.headers.get("Content-Length","0"))
                require(0<n<=65536,"Tamaño de orden inválido")
                cmd=json.loads(self.rfile.read(n))
                require(isinstance(cmd,dict),"Orden inválida")
                change(cmd)
                self.respond(200,"{}","application/json")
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
    home().mkdir(mode=0o700,parents=True,exist_ok=True)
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
    with ThreadingHTTPServer(("127.0.0.1",args.port),handler()) as server:
        print(f"http://127.0.0.1:{server.server_port}/mission",flush=True)
        threading.Thread(target=automation,daemon=True).start()
        server.serve_forever()


if __name__=="__main__":
    main()
