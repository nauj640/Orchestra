#!/usr/bin/env python3
"""Local dashboard: read-only task state; explicit local analytics opt-in only."""
import argparse
import heapq
import json
import os
import re
import secrets
import subprocess
import threading
import time
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import planificar as plan
import analytics
import routing
import skills_catalog
import studio

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"doctor"))
import doctor
import specialists

ASSETS = Path(__file__).resolve().parent / "dashboard"
MARKER = "<!-- claude-control-center generated -->"
MAX_JSON = 8_000_000
MODEL_DIR = Path(__file__).resolve().parents[2] / "agents"


def read_json(path):
    if path.is_symlink() or path.stat().st_size > MAX_JSON:
        raise ValueError("Archivo de estado no permitido o demasiado grande")
    return json.loads(path.read_text(encoding="utf-8"))


def stamp():
    return datetime.now(timezone.utc).isoformat()


def parse_time(value):
    try:
        dt = datetime.fromisoformat(value)
        return dt if dt.tzinfo else None
    except (ValueError, TypeError):
        return None


def short(value, limit=1200):
    return str(value)[:limit] if value is not None else ""


def events_for(task):
    return [e for e in task["history"] if isinstance(e, dict)]


def task_times(task, now, parsed_events=None):
    start = None
    total = 0
    known = False
    if parsed_events is None:
        parsed_events = ((e,parse_time(e.get("at"))) for e in events_for(task))
    for event,at in parsed_events:
        if event.get("event") == "start":
            start = at
        elif event.get("event") in {"DONE", "FAILED", "recover"}:
            if at and start:
                total += max(0, (at-start).total_seconds())
                known = True
            start = None
    if start and task["status"] == "RUNNING":
        total += max(0, (now-start).total_seconds())
        known = True
    return round(total) if known else None


def waves_for(tasks):
    """Theoretical dependency layers; actual dispatch comes from next_wave."""
    return plan.dependency_waves(tasks)


def configured_models(root):
    # Describes discovered declarations, not the model invoked by Claude.
    result = {}
    for agent in sorted(plan.AGENTS):
        sources = [root/".claude/agents"/f"{agent}.md", Path.home()/".claude/agents"/f"{agent}.md", MODEL_DIR/f"{agent}.md"]
        declared = []
        seen = set()
        for p in sources:
            try:
                if p in seen or p.is_symlink() or not p.is_file() or p.stat().st_size > 100_000:
                    continue
                seen.add(p)
                text = p.read_text(encoding="utf-8")
                front = text.split("\n---",1)[0]
                match = re.search(r"^model:\s*([\w.-]+)\s*$",front,re.M)
                if match:
                    declared.append(match.group(1))
            except OSError:
                continue
        result[agent] = " / ".join(dict.fromkeys(declared)) or None
    return result


def git_info(root):
    def run(*args):
        env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_PAGER="cat")
        # No shell, no pager, no network, no commands inferred from tasks.
        return subprocess.run(["git","-c","core.fsmonitor=false","-c","core.untrackedCache=false",*args],
                              cwd=root,env=env,capture_output=True,timeout=3,check=True).stdout.decode("utf-8","replace")
    try:
        branch=run("rev-parse","--abbrev-ref","HEAD").strip()
        head=run("rev-parse","--short","HEAD").strip()
        fields=run("status","--porcelain=v1","-z","--untracked-files=normal","--ignore-submodules=all").split("\0")
        rows=[]; i=0
        while i<len(fields):
            entry=fields[i]; i+=1
            if len(entry)<4: continue
            code,path=entry[:2],entry[3:]
            original=None
            if ("R" in code or "C" in code) and i<len(fields):
                original=fields[i]; i+=1
            rows.append({"status":code,"path":short(path,500),"from":short(original,500)})
        return {"available":True,"branch":short(branch,200),"head":short(head,40),"total":len(rows),"files":rows[:150]}
    except (OSError,subprocess.SubprocessError):
        return {"available":False,"files":[]}


def memory_info(root):
    known=["CLAUDE.md",".ai/tareas.json",".ai/tareas.md",".ai/handoff.md",".ai/decisiones.md",".ai/politica.json",".ai/agentes.json",".ai/skills.json"]
    files=[]
    for rel in known:
        p=root/rel
        try:
            if not p.is_symlink() and p.is_file():
                stat=p.stat()
                files.append({"path":rel,"bytes":stat.st_size,"updated":datetime.fromtimestamp(stat.st_mtime,timezone.utc).isoformat()})
            else:
                files.append({"path":rel,"missing":True})
        except OSError:
            files.append({"path":rel,"missing":True})
    cache=root/".ai/contexto/cache"
    count=size=0
    try:
        if not any(p.is_symlink() for p in (root/".ai",cache.parent,cache)) and cache.is_dir():
            with os.scandir(cache) as entries:
                for entry in entries:
                    if entry.name.endswith(".json") and entry.is_file(follow_symlinks=False):
                        count += 1
                        size += entry.stat(follow_symlinks=False).st_size
    except OSError:
        return {"files":files,"cache":None}
    return {"files":files,"cache":{"entries":count,"bytes":size}}


class MetadataCache:
    """One bounded cache per server; task state is never cached."""
    def __init__(self, ttl=15):
        self.ttl = ttl
        self.lock = threading.Lock()
        self.value = None
        self.expires = 0

    def get(self, root, include_git, force=False):
        with self.lock:
            if force or self.value is None or time.monotonic() >= self.expires:
                self.value = {
                    "models": configured_models(root),
                    "memory": memory_info(root),
                    "git": git_info(root) if include_git else {"available":False,"files":[]},
                    "metadata_updated": stamp(),
                }
                self.expires = time.monotonic() + self.ttl
            return self.value


def live_agents(root):
    folder=root/".ai/orchestra-live"
    result=[]
    try:
        if folder.is_symlink() or folder.parent.is_symlink() or not folder.is_dir():return []
        for n,p in enumerate(folder.iterdir()):
            if n>=256:break
            if not re.fullmatch(r"[0-9a-f]{64}[.]json",p.name):continue
            try:
                if not p.is_file():continue
                event=json.loads(specialists.read_safe(p,1024))
                role=event["role"]
                ago=time.time()-event["at"]
                if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,120}",role) or type(event["started"])!=bool:continue
                if 0<=ago<(14400 if event["started"] else 60):
                    result.append({"role":role,"started":event["started"],"at":event["at"]})
            except (OSError,ValueError,TypeError,KeyError,OverflowError):continue
    except OSError:return []
    return sorted(result,key=lambda x:x["at"],reverse=True)


def snapshot(source, policy_path, root, include_git=True, metadata=None, force_metadata=False):
    doc=read_json(source)
    tasks=plan.validate(doc)
    policy=read_json(policy_path) if policy_path.exists() else {}
    parallel, attempts=policy.get("max_parallel",3),policy.get("max_attempts",2)
    plan.require(type(parallel) is int and 1<=parallel<=16,"max_parallel must be 1..16")
    plan.require(type(attempts) is int and 1<=attempts<=10,"max_attempts must be 1..10")
    now=datetime.now(timezone.utc)
    waves=waves_for(tasks)
    effective=plan.effective_states(tasks,waves)
    approved,registry_error=plan.agent_catalog(tasks,root,force=True)
    specialist_issues=plan.specialist_issues(tasks,approved,registry_error)
    skill_registry,skill_error=skills_catalog.inspect_catalog(tasks,root)
    skill_issues=skills_catalog.issues(tasks,skill_registry,skill_error)
    next_ids=plan.next_wave(tasks,parallel,attempts,{**specialist_issues,**skill_issues})
    meta=(metadata or MetadataCache()).get(root,include_git,force_metadata)
    models=meta["models"]
    signals=live_agents(root) if source.absolute()==(root/".ai/tareas.json").absolute() else []
    rows=[]; history=[]; earliest=None; latest=None; sequence=0
    min_time=datetime.min.replace(tzinfo=timezone.utc)

    def record_history(task_id, events):
        nonlocal earliest, latest, sequence
        for e in events:
            dt=parse_time(e.get("at"))
            if dt is not None and e.get("event") not in {"assign","studio"}:
                if earliest is None or dt<earliest: earliest=dt
                if latest is None or dt>latest: latest=dt
            # Keep the latest 100 only, with original order for equal timestamps.
            key=(dt or min_time,-sequence)
            sequence+=1
            if len(history)<100 or key>history[0][:2]:
                rec=e.get("receipt") if isinstance(e.get("receipt"),dict) else {}
                entry=(*key,{"id":task_id,"event":short(e.get("event"),60),"at":short(e.get("at"),80),
                             "reason":short(e.get("reason") or rec.get("summary"),500)})
                if len(history)<100: heapq.heappush(history,entry)
                else: heapq.heapreplace(history,entry)
            yield e,dt
    for wave, ids in enumerate(waves,1):
        for i in ids:
            t=tasks[i]
            state=effective[i]
            missing=[{"id":dep,"status":effective[dep]} for dep in t["depends"] if effective[dep]!="DONE"]
            reason=""
            if state=="BLOCKED":
                reason="Dependencia no satisfecha: "+", ".join(x["id"] for x in missing if x["status"] in {"FAILED","BLOCKED","SKIPPED"})
            elif state=="PENDING":
                if t["attempts"]>=attempts: reason="Límite de intentos alcanzado"
                elif missing: reason="Esperando "+", ".join(x["id"] for x in missing)
                elif i not in next_ids: reason="En espera por concurrencia o conflicto de archivos"
            elif state=="FAILED":
                reason="Reintento disponible" if t["attempts"]<attempts else "Límite de intentos alcanzado"
            issue=specialist_issues.get(i)
            if issue and t["status"] in {"PENDING","RUNNING"}: reason="Especialista: "+issue
            skill_issue=skill_issues.get(i)
            if skill_issue and t["status"] in {"PENDING","RUNNING"}: reason="Skills: "+skill_issue
            r=t.get("receipt") if isinstance(t.get("receipt"),dict) else {}
            # A recovered process has no receipt for the interrupted attempt.
            ev=events_for(t)
            if ev and ev[-1].get("event") == "recover":
                r={}
            if state=="RUNNING" and not reason:
                start=next((x for x in reversed(ev) if x.get("event")=="start"),{})
                since=parse_time(start.get("at"))
                role=t.get("specialist") or t["agent"]
                matches=[x for x in signals if x["role"]==role and since and x["at"]>=since.timestamp()]
                reason="Reserva activa" if not start.get("delegated") else "Delegada · pendiente de recibo"
                if matches:
                    reason+=" · "+("Inicio observado en el rol" if matches[0]["started"] else "Fin observado en el rol")
            checks=[]
            real={c.get("name"):c for c in r.get("checks",[]) if isinstance(c,dict) and isinstance(c.get("name"),str)} if isinstance(r.get("checks"),list) else {}
            for name in t["checks"]:
                c=real.get(name)
                # A previous receipt is not a current pass after retry.
                code=c.get("exit_code") if c and state in {"DONE","FAILED"} else None
                checks.append({"name":short(name),"exit_code":code if type(code) is int else None,
                               "evidence":short(c.get("evidence"),1800) if c and state in {"DONE","FAILED"} else ""})
            rows.append({"id":i,"title":short(t["title"]),"agent":t["agent"],"specialist":t.get("specialist"),"specialist_issue":issue,"skills":t.get("skills",[]),"skill_issue":skill_issue,
                         "model":t.get("specialist_pin",{}).get("model",models[t["agent"]]),
                         "recommended_model":plan.task_route(t,policy)["model"],"state":state,"raw_state":t["status"],"wave":wave,"attempts":t["attempts"],
                         "ready":i in next_ids,"reason":reason,"depends":t["depends"],"reads":t["reads"],"writes":t["writes"],
                         "acceptance":short(t["acceptance"],3000),"duration":task_times(t,now,record_history(i,ev)),
                         "checks":checks,"receipt":short(r.get("summary"),1800) if state in {"DONE","FAILED"} else ""})
    counts=Counter(effective.values())
    elapsed=None
    if earliest:
        # Wall span through last event when no task is running; not agent CPU time.
        elapsed=max(0,round(((now if counts["RUNNING"] else latest)-earliest).total_seconds()))
    history.sort(reverse=True)
    metrics=analytics.summary(root)
    try: metrics["auto_transcript_enabled"]=analytics.auto_enabled(policy)
    except (ValueError,TypeError): metrics["auto_transcript_enabled"]=False
    return {"agent_signals":signals,"project":root.name,"source":short(doc["source"],500),"state_file":source.name,
            "updated":stamp(),"state_updated":datetime.fromtimestamp(source.stat().st_mtime,timezone.utc).isoformat(),
            "counts":dict(counts),"total":len(tasks),"next":next_ids,"max_parallel":parallel,"max_attempts":attempts,
            "elapsed":elapsed,"tasks":rows,"waves":waves,"events":[e[2] for e in history],"models":models,
            "specialists":[{"name":n,**{k:e[k] for k in ("role","model","valid","issue")}} for n,e in sorted(approved.items())],
            "registry_error":registry_error,"memory":meta["memory"],"git":meta["git"],"metadata_updated":meta["metadata_updated"],
            "metrics":metrics}


def html_page(data=None, live=True, token=None, doctor_report=None):
    template=(ASSETS/"index.html").read_text(encoding="utf-8")
    css=(ASSETS/"style.css").read_text(encoding="utf-8")
    js=(ASSETS/"app.js").read_text(encoding="utf-8")
    # JSON in an inert script element; escape markup before embedding.
    encoded=json.dumps({"live":live,"snapshot":data,"token":token if live else None,"commands":json.loads((ASSETS/"commands.json").read_text(encoding="utf-8")),"doctor":doctor_report},ensure_ascii=True).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return template.replace("/*PANEL_CSS*/",css).replace("/*PANEL_JS*/",js).replace("/*PANEL_DATA*/",encoded)


def write_static(path, html, source):
    if path.resolve()==source.resolve() or path.is_symlink() or any(p.is_symlink() for p in path.parents):
        raise ValueError("Destino de HTML no permitido")
    if path.exists():
        with path.open(encoding="utf-8") as existing:
            if existing.read(len(MARKER)) != MARKER:
                raise ValueError("No se sobrescribe un archivo no generado por el panel")
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".panel-",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f: f.write(html)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def make_handler(source, policy, root, include_git=True):
    token=secrets.token_urlsafe(32)
    page=html_page(token=token)
    metadata=MetadataCache()
    config_lock=threading.Lock()
    canonical=root/".ai/politica.json"

    def auto_status():
        if policy!=canonical:return {"enabled":False,"available":False,"reason":"El panel usa una política alternativa; modifica la política explícitamente fuera del panel."}
        try:
            config=json.loads(specialists.read_safe(canonical,65536),object_pairs_hook=specialists.unique_object)
            if not isinstance(config,dict):raise ValueError("invalid policy")
            allowed=analytics.enabled(config)
            section=config.get("analytics",{})
            if type(section.get("auto_transcript",False)) is not bool:raise ValueError("invalid opt-in")
            return {"enabled":analytics.auto_enabled(config),"available":allowed,"reason":None if allowed else "Analytics está desactivado por la política general."}
        except (OSError,ValueError,TypeError,AttributeError):
            return {"enabled":False,"available":False,"reason":"Inicializa el proyecto o revisa .ai/politica.json."}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def respond(self,code,content,kind):
            b=content.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type",kind+"; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            if self.headers.get("Host") not in {f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}"}:
                self.respond(403,"Host no permitido","text/plain"); return
            if self.path=="/":
                self.respond(200,page,"text/html")
            elif self.path=="/api/doctor":
                try:
                    result=doctor.inspect(root)
                    result["audit"]=doctor.prompt_audit.report(root,global_dir=Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home()/".claude"))
                    self.respond(200,json.dumps(result,ensure_ascii=True),"application/json")
                except (OSError,ValueError,TypeError,KeyError,AttributeError,RecursionError):
                    self.respond(409,json.dumps({"error":"Auditoría no disponible; revisa la instalación."}),"application/json")
            elif self.path=="/api/analytics-config":
                with config_lock: result=auto_status()
                self.respond(200,json.dumps(result,ensure_ascii=True),"application/json")
            elif self.path in {"/studio","/api/studio"}:
                try:
                    data=studio.snapshot(source,policy,root,include_git,metadata)
                    if self.path=="/studio": self.respond(200,studio.page(data,"live"),"text/html")
                    else: self.respond(200,json.dumps(data,ensure_ascii=True),"application/json")
                except (FileNotFoundError,ValueError,TypeError,KeyError,OSError,RecursionError,AttributeError):
                    self.respond(409,"Plan no disponible o inválido; valida el estado antes de abrir Studio.","text/plain")
            elif self.path in {"/api/state","/api/state?refresh=1"}:
                try:
                    data=snapshot(source,policy,root,include_git,metadata,self.path.endswith("?refresh=1"))
                    self.respond(200,json.dumps(data,ensure_ascii=True),"application/json")
                except FileNotFoundError:
                    self.respond(404,json.dumps({"error":"Esperando archivo de tareas. Inicia o prepara un plan."}),"application/json")
                except (ValueError,TypeError,KeyError,OSError,RecursionError,AttributeError) as e:
                    # No path or raw JSON leaked in error.
                    self.respond(409,json.dumps({"error":"Estado inválido o ilegible. Ejecuta planificar.py validate."}),"application/json")
            else:
                self.respond(404,"No encontrado","text/plain")
        def do_POST(self):
            if self.path!="/api/analytics-config":
                self.respond(405,"Solo lectura","text/plain");return
            host=self.headers.get("Host")
            if host not in {f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}"} or self.headers.get("Origin")!="http://"+host or not self.headers.get("X-Orchestra-Token","").isascii() or not secrets.compare_digest(self.headers.get("X-Orchestra-Token",""),token):
                self.respond(403,"Origen o autorización no permitidos","text/plain");return
            if self.headers.get("Content-Type")!="application/json" or self.headers.get("Transfer-Encoding") or len(self.headers.get_all("Content-Length",[]))!=1:
                self.respond(400,"Formato no permitido","text/plain");return
            try:
                length=int(self.headers["Content-Length"])
                if not 1<=length<=128:raise ValueError("invalid length")
                self.connection.settimeout(3)
                obj=json.loads(self.rfile.read(length),object_pairs_hook=specialists.unique_object)
                if not isinstance(obj,dict) or set(obj)!={"enabled"} or type(obj["enabled"]) is not bool:raise ValueError("invalid request")
            except (OSError,ValueError,TypeError):
                self.respond(400,"Solicitud inválida","text/plain");return
            with config_lock:
                try:
                    current=auto_status()
                    if not current["available"]:raise ValueError("configuration unavailable")
                    analytics.set_auto(root,obj["enabled"])
                    result=auto_status()
                    if result["enabled"]!=obj["enabled"]:raise ValueError("configuration changed")
                    self.respond(200,json.dumps(result,ensure_ascii=True),"application/json")
                except (OSError,ValueError,TypeError,AttributeError):
                    self.respond(409,json.dumps({"error":"No se pudo cambiar la configuración; revisa la política local."}),"application/json")
    return Handler


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",nargs="?",default=".ai/tareas.json")
    p.add_argument("output",nargs="?",default=".ai/panel.html")
    p.add_argument("--serve",action="store_true")
    p.add_argument("--port",type=int,default=8765)
    p.add_argument("--policy",default=".ai/politica.json")
    p.add_argument("--no-git",action="store_true")
    a=p.parse_args()
    root=Path.cwd()
    source=Path(a.source).absolute(); policy=Path(a.policy).absolute()
    try:
        if a.serve:
            plan.require(1<=a.port<=65535,"port must be 1..65535")
            with ThreadingHTTPServer(("127.0.0.1",a.port),make_handler(source,policy,root,not a.no_git)) as server:
                print(f"Orchestra Control Center: http://127.0.0.1:{server.server_port} (Ctrl+C para cerrar)",flush=True)
                server.serve_forever()
        else:
            data=snapshot(source,policy,root,not a.no_git)
            write_static(Path(a.output),html_page(data,False),source)
            print(f"Instantánea HTML escrita en {a.output} (sin actualización en vivo)")
    except KeyboardInterrupt:
        return 0
    except (ValueError,KeyError,TypeError,OSError,RecursionError,AttributeError) as e:
        print(f"Panel: {e}",file=sys.stderr); return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
