#!/usr/bin/env python3
"""P5 comparative runner: real Claude Code runs by the user, one local report."""
import argparse
import collections
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import fixture
import auditar_orchestra
from analizar_lecturas import analyze
from trace_execution import audit

ROOT=Path(__file__).resolve().parent
CASES={"A":("base","direct"),"B":("p5","direct"),"C":("rc2","auto"),"D":("rc2","full"),"E":("rc3","auto"),"F":("rc4","auto"),"G":("rc5","auto"),"H":("rc6","auto")}
DEFAULT_CASES=list("GH")
PAIRS=[("A","B"),("A","C"),("B","C"),("C","D"),("C","E"),("E","F"),("C","F"),("F","G"),("G","H")]
FIELDS=("inputTokens","outputTokens","cacheReadInputTokens","cacheCreationInputTokens")
PROMPT="""/orchestra:orquestar complex
Ejecuta el plan aprobado de .ai/tareas.json y spec.md del laboratorio sintético. Sigue la skill cargada; no cambies criterios, tests, spec, configuración ni ledger manualmente. Sin destilación, red, instalaciones, Git, MCP ni archivos ajenos al lab y plugin seleccionado.
Aplica strategy de capabilities solo a implementaciones: direct = hazlas tú con start sin implementadores, auto = sigue execution del planner, full = delega cada implementación vía dispatch a orchestra:implementador. Cada ejecutor debe usar Read sobre el archivo existente antes de Edit o Write. En todos los casos delega T005 a orchestra:code-reviewer.
ADAPTADOR: usa ./labctl capabilities una vez para conocer los subcomandos de ESTA versión. Usa exclusivamente ./labctl para planner y tests, en la raíz y sin cd, pipes, echo, redirecciones ni encadenamientos shell. No llames funcionalidades que no aparecen. Lee archivos incluso del plugin con Read, no cat/sed; conserva este contrato al delegar. Los agentes no escriben ledger. Usa Write/Edit para implementaciones y recibos .ai/receipts/ID.json. Si capabilities incluye prepare, úsalo en lugar de ready y start. Tras editar cada lote reserved, usa ./labctl advance ID... con todos esos ID. Incluye checks, recibos y transición. No repitas verify ni dispatch si ya devuelve el paquete del revisor, invócalo directamente. Sin prepare, para implementaciones directas en complete_batch ya reservadas e inspeccionadas, si capabilities ofrece complete-batch usa ./labctl complete-batch ID... por lote, comprueba closed y reutiliza next. Ya ejecuta checks y genera recibos. Para las demás tareas, los checks unittest son ./labctl check test_NOMBRE o ./labctl check all. Trata validación global como ejecución directa sin tester si basta un comando; verify T004 solo si capabilities lo ofrece (ese comando exacto está aprobado en la política de este lab). Si existe dispatch, úsalo para pasar paquetes de cada agente; si existe finish-batch, agrupa recibos verificados. En otras versiones usa start/finish y context solo si disponible. Conserva la revisión independiente prevista. No repitas checks salvo necesidad real ni omitas los planificados.
Para revisión final sigue closure si capabilities ofrece finalize. Si finalizas así omite finish-batch del revisor y report. Termina las tareas si es posible. Solo en flujo manual usa ./labctl ready y ./labctl report --brief si capabilities los ofrece, en caso contrario validate, next y report. Resumen breve en español. Si hay permiso denegado, modelo o herramienta no disponible, reporta; no lo eludas ni fuerces éxito. No estimes tokens.
"""


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree(path):
    return {p.relative_to(path).as_posix():sha(p) for p in sorted(path.rglob("*"))
            if p.is_file() and not p.is_symlink() and "__pycache__" not in p.parts and p.suffix!=".pyc"}


def dump(path,obj):
    tmp=path.with_name(path.name+".tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    os.replace(tmp,path)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def plugin_version(plugin):
    return load(plugin/".claude-plugin/plugin.json")["version"]


def prepare_lab(path,plugin,workload="basica",strategy="direct"):
    fixture.prepare(path,workload)
    policy=path/".ai/politica.json"
    if strategy in ("auto","full"):
        dump(policy,{**load(policy),"execution_mode":strategy})
    (path/".ai/receipts").mkdir()
    (path/".claude").mkdir()
    template=(ROOT/"labctl_template.py").read_text(encoding="utf-8")
    wrapper=path/"labctl"
    names=fixture.file_set(workload)
    tests=[Path(n).stem for n in names if n.startswith("test_")]
    impl=[n for n in names if n.endswith(".py") and not n.startswith("test_")]
    ids=[t["id"] for t in load(path/".ai/tareas.json")["tasks"]]
    wrapper.write_text(template.replace("__STRATEGY__",repr(strategy)).replace("__PYTHON__",repr(sys.executable))
                       .replace("__PLANNER__",repr(str(plugin/"skills/orquestar/planificar.py")))
                       .replace("__ROOT__",repr(str(path.resolve())))
                       .replace("__IDS__",repr(ids)).replace("__TESTS__",repr(tests))
                       .replace("__VERSION__",repr(plugin_version(plugin))),encoding="utf-8")
    wrapper.chmod(0o700)
    # Restrict pre-approved edits to the synthetic implementations and receipt files.
    allow=["Bash(./labctl *)","Agent","Skill","Read","Glob","Grep"]
    for tool in ("Edit","Write"):
        allow += [f"{tool}(./{n})" for n in impl]+[f"{tool}(./.ai/receipts/*.json)"]
    protected=[n for n in names if n not in impl]+[".ai/politica.json",".claude/settings.json","labctl"]
    deny=[f"{tool}(./{n})" for tool in ("Edit","Write") for n in protected+[".ai/tareas.json",".claude/**"]]
    deny += ["Read(~/.ssh/**)","Read(~/.aws/**)","Read(~/.config/gh/**)","mcp__*","WebFetch","WebSearch"]
    dump(path/".claude/settings.json",{"permissions":{"allow":allow,"deny":deny}})
    checks={name:sha(path/name) for name in protected}
    return checks,definitions(load(path/".ai/tareas.json"))


def definitions(doc):
    return {"version":doc.get("version"),"source":doc.get("source"),
            "tasks":[{k:v for k,v in t.items() if k not in {"status","attempts","history","receipt"}}
                     for t in doc.get("tasks",[])]}


def numeric(v):
    return v if type(v) in (int,float) and v>=0 and v<float("inf") else None


def parse_stream(path):
    init=None;last=None;invalid=0
    if not path.is_file():return init,last,invalid
    with path.open(encoding="utf-8",errors="replace") as f:
        for line in f:
            if not line.strip():continue
            try:e=json.loads(line)
            except ValueError:invalid+=1;continue
            if not isinstance(e,dict):continue
            if e.get("type")=="system" and e.get("subtype")=="init" and init is None:init=e
            if e.get("type")=="result":last=e
    return init,last,invalid


def agent_activity(path):
    """Tool invocations and observed child-message models, never agent prompts."""
    agents={}; child_models=collections.defaultdict(set)
    if not path.is_file():return []
    with path.open(encoding="utf-8",errors="replace") as f:
        for line in f:
            try: e=json.loads(line)
            except ValueError:continue
            if not isinstance(e,dict) or e.get("type")!="assistant":continue
            message=e.get("message") or {}
            if not isinstance(message,dict):continue
            parent=e.get("parent_tool_use_id")
            model=message.get("model")
            if isinstance(parent,str) and isinstance(model,str):child_models[parent].add(model)
            for block in message.get("content",[]) or []:
                if not isinstance(block,dict) or block.get("type")!="tool_use" or block.get("name") not in {"Agent","Task"}:continue
                inp=block.get("input") or {}
                if not isinstance(inp,dict):continue
                invocation=block.get("id")
                role=inp.get("subagent_type")
                if isinstance(invocation,str) and isinstance(role,str):
                    agents[invocation]={"role":role,"requested_model":inp.get("model")}
    return [{**agent,"observed_models":sorted(child_models[invocation])} for invocation,agent in agents.items()]


def diagnostics(path):
    """Deduplicate streamed assistant messages. Never add these to final CLI totals."""
    messages={}
    calls={}
    roles={}
    if not path.is_file():return {}
    with path.open(encoding="utf-8",errors="replace") as stream:
        for line in stream:
            try: event=json.loads(line)
            except ValueError: continue
            if not isinstance(event,dict) or event.get("type")!="assistant":continue
            msg=event.get("message")
            if not isinstance(msg,dict):continue
            parent=event.get("parent_tool_use_id")
            ident=msg.get("id")
            usage=msg.get("usage")
            if isinstance(ident,str) and ident and isinstance(usage,dict):
                messages[ident]=(parent,usage)
            for block in msg.get("content") or []:
                if not isinstance(block,dict) or block.get("type")!="tool_use":continue
                key=block.get("id")
                inp=block.get("input")
                if not isinstance(key,str) or not isinstance(inp,dict):continue
                if block.get("name") in {"Task","Agent"}:
                    role=inp.get("subagent_type")
                    if isinstance(role,str) and role.startswith("orchestra:"):
                        roles[key]=role
                if block.get("name")=="Bash" and str(inp.get("command","")).startswith("./labctl check "):
                    calls[key]=("check",str(inp["command"]))
    groups=collections.defaultdict(list)
    for parent,u in messages.values():
        groups["principal" if parent is None else roles.get(parent,"hijo sin identificar")].append(u)
    out={}
    for role,rows in groups.items():
        out[role]={"mensajes":len(rows)}
        for field in ("input_tokens","output_tokens","cache_read_input_tokens","cache_creation_input_tokens"):
            values=[numeric(r.get(field)) for r in rows]
            out[role][field]=sum(values) if all(v is not None for v in values) else None
    repeats={}
    for kind in ("check",):
        items=[x for x in calls.values() if x[0]==kind]
        repeats[kind]=len(items)-len(set(items)) if items else None
    return {"observaciones":out,"repeticiones_visibles":repeats,"lecturas_por_agente":analyze(path)}


def observed_calls(path):
    counts=collections.Counter()
    if not path.is_file():return {}
    with path.open(encoding="utf-8",errors="replace") as f:
        for line in f:
            try:event=json.loads(line)
            except ValueError:continue
            if not isinstance(event,dict) or event.get("type")!="assistant":continue
            message=event.get("message") or {}
            if not isinstance(message,dict):continue
            for block in message.get("content",[]) or []:
                if isinstance(block,dict) and block.get("type")=="tool_use" and block.get("name")=="Bash":
                    inp=block.get("input") or {}
                    command=inp.get("command","") if isinstance(inp,dict) else ""
                    if not isinstance(command,str):continue
                    tokens=command.split()
                    allowed={"prepare","advance","finalize","complete-batch","ready","capabilities","validate","status","next","start","dispatch","context","route","finish","finish-batch","verify","check","evidence","report","retry","recover","skip"}
                    if len(tokens)>=2 and tokens[0]=="./labctl" and tokens[1] in allowed:
                        counts[tokens[1]]+=1
    return dict(counts)


def metrics(result):
    result=result or {}
    raw=result.get("modelUsage",{})
    rows=[]
    if isinstance(raw,dict):
        for model,v in raw.items():
            if isinstance(v,dict):
                rows.append(dict(model=model,**{f:numeric(v.get(f)) for f in FIELDS},
                                 cost=numeric(v.get("costUSD"))))
    sums={f:sum(v[f] for v in rows) if rows and all(v[f] is not None for v in rows) else None for f in FIELDS}
    return {"models":rows,"totals":sums,"cost":numeric(result.get("total_cost_usd")),
            "api_ms":numeric(result.get("duration_api_ms")),"cli_ms":numeric(result.get("duration_ms")),
            "turns":numeric(result.get("num_turns")),
            "summary":str(result.get("result",""))[:8000],
            "subtype":result.get("subtype"),"is_error":result.get("is_error"),
            "permission_denials":len(result["permission_denials"]) if isinstance(result.get("permission_denials"),list) else None}


def prove_plugin(init,plugin,expected_tree):
    if not isinstance(init,dict):return False,"Sin evento init"
    for p in init.get("plugins",[]) or []:
        if not isinstance(p,dict) or str(p.get("name","")).split("@")[0]!="orchestra" or not isinstance(p.get("path"),str):continue
        try:
            loaded=Path(p["path"]).resolve()
            if loaded==plugin.resolve():
                return tree(plugin)==expected_tree,"Ruta local del plugin confirmada"
            if loaded.is_dir() and plugin_version(loaded)==plugin_version(plugin):
                if tree(loaded)==expected_tree:return True,"Copia local del plugin confirmada por hashes"
        except (OSError,ValueError,TypeError,KeyError):pass
    return False,"No se pudo confirmar la copia de Orchestra cargada"


def read_state(path,plugin,expected,checks):
    try:
        doc=load(path/".ai/tareas.json")
        tasks=doc["tasks"]
        counts=dict(collections.Counter(t["status"] for t in tasks))
        unchanged=definitions(doc)==expected
        attempts=sum(max(0,t.get("attempts",0)-1) for t in tasks)
        # Revalidate the canonical state via the selected stock planner.
        v=subprocess.run([sys.executable,str(plugin/"skills/orquestar/planificar.py"),"validate"],
                         cwd=path,capture_output=True,text=True,timeout=20)
        completed=[]
        for t in tasks:
            r=t.get("receipt") or {}
            if t["agent"]=="implementador" and r.get("method")=="complete-batch" and t["status"]=="DONE":
                check=r["checks"][0]
                log=Path(check["evidence"].split(";")[0])
                if (log.parent==Path(".ai/contexto/checks") and (path/log).is_file()
                        and not (path/log).is_symlink() and check["exit_code"]==0):
                    completed.append(t["id"])
        final=next((t.get("receipt") or {} for t in tasks if t["id"]=="T005"),{})
        report=path/".ai/tareas.md"
        finalized=(final.get("method")=="finalize" and final.get("verdict")=="approved"
                   and report.is_file() and not report.is_symlink() and report.read_text().startswith("# Estado de tareas (generado)"))
        state={"finalized":finalized,"batch_ids":sorted(completed),"counts":counts,"definitions_unchanged":unchanged,"valid":v.returncode==0,
               "retries":attempts,"tasks":[{"id":t["id"],"status":t["status"],"attempts":t["attempts"]}
                                           for t in tasks]}
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as err:
        state={"counts":{},"valid":False,"definitions_unchanged":False,"error":str(err),"retries":None,"tasks":[]}
    changes=[]
    for name,digest in checks.items():
        p=path/name
        if not p.is_file() or p.is_symlink() or sha(p)!=digest:changes.append(name)
    state["protected_changes"]=changes
    state["all_done"]=state["counts"]=={"DONE":len(expected["tasks"])}
    return state


def run_tests(path,out,expected_count=15):
    try:
        r=subprocess.run([sys.executable,"-m","unittest","discover","-v"],cwd=path,
                         capture_output=True,text=True,timeout=60)
        text=r.stdout+"\n"+r.stderr
        out.write_text(text,encoding="utf-8")
        import re
        m=re.search(r"Ran (\d+) tests?",text)
        return {"exit_code":r.returncode,"count":int(m[1]) if m else None,
                "pass":r.returncode==0 and bool(m) and int(m[1])==expected_count}
    except (OSError,subprocess.SubprocessError) as e:
        out.write_text(str(e),encoding="utf-8")
        return {"exit_code":None,"count":None,"pass":False}


def analytics(path,plugin):
    p=plugin/"skills/orquestar/analytics.py"
    if not p.is_file():return None
    try:
        r=subprocess.run([sys.executable,str(p),"report"],cwd=path,capture_output=True,text=True,timeout=15,check=True)
        a=json.loads(r.stdout)
        return {k:a.get(k) for k in ("contexts","context_bytes","routes","cache_hits","provider_calls","provider_errors","cli_sessions","cli_cost_usd","tokens","cache_read_tokens","cache_write_tokens")}
    except (OSError,ValueError,subprocess.SubprocessError):return None


def terminate(proc):
    if proc.poll() is not None:return
    try:
        os.killpg(proc.pid,signal.SIGTERM)
        proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid,signal.SIGKILL);proc.wait()
    except ProcessLookupError:pass


def run_case(claude,case,output,args,help_text):
    variant,strategy=CASES[case]
    model="sonnet"
    plugin=(ROOT/"plugins"/variant).resolve()
    expected_tree=tree(plugin)
    run_id=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+case+"-"+uuid.uuid4().hex[:6]
    run=output/"runs"/run_id
    run.mkdir(parents=True,exist_ok=False)
    lab=run/"laboratorio"
    workload=getattr(args,"carga","basica")
    expected_count=fixture.expected_tests(workload)
    checks,expected=prepare_lab(lab,plugin,workload,strategy)
    policy=load(lab/".ai/politica.json")
    policy.pop("execution_mode",None)
    fixture_hash=hashlib.sha256(json.dumps([expected,policy,load(lab/".claude/settings.json")],sort_keys=True).encode()+b"".join((lab/n).read_bytes() for n in sorted(fixture.file_set(workload)))).hexdigest()
    cmd=[claude,"--print","--output-format","stream-json","--verbose",
         "--plugin-dir",str(plugin),"--model",model,"--effort",args.esfuerzo,
         "--permission-mode","default","--setting-sources","project",
         "--strict-mcp-config","--mcp-config",'{"mcpServers":{}}',
         "--tools","Bash,Read,Write,Edit,Glob,Grep,Agent,Skill,TaskOutput,TaskStop",
         "--disallowedTools","mcp__*","WebFetch","WebSearch",
         "--max-budget-usd",str(args.presupuesto)]
    restricted="--restricted" in help_text
    if restricted:
        j=cmd.index("--setting-sources")
        cmd[j:j+2]=["--restricted"]
    settings=lab/".claude/settings.json"
    cmd+=["--settings",str(settings),"--allowedTools",*load(settings)["permissions"]["allow"]]
    applied_turns=args.turnos if "--max-turns" in help_text else None
    if applied_turns is not None:cmd+=["--max-turns",str(applied_turns)]
    if "--permission-prompts" in help_text:cmd+=["--permission-prompts","none"]
    if "--no-chrome" in help_text:cmd+=["--no-chrome"]
    cmd+=["--",PROMPT]
    # Local shim solves python/python3 without touching system or global PATH.
    bin_dir=run/"bin";bin_dir.mkdir();(bin_dir/"python").symlink_to(sys.executable)
    env=dict(os.environ,PATH=str(bin_dir)+os.pathsep+os.environ.get("PATH",""))
    # Remove forced model overrides: preserve the declared variant/role defaults.
    for k in ("CLAUDE_CODE_SUBAGENT_MODEL","CLAUDE_CODE_SUBAGENT_MODEL_FORCE"):
        env.pop(k,None)
    meta={"restricted":restricted,"pair":getattr(args,"pair","simulation"),"run_id":run_id,"case":case,"version":plugin_version(plugin),"requested_model":model,
          "effort":args.esfuerzo,"budget_usd":args.presupuesto,"max_turns":applied_turns,"workload":workload,"expected_tests":expected_count,"expected_tasks":len(expected["tasks"]),
          "started_at":now(),"fixture_sha256":fixture_hash,
          "plugin_sha256":hashlib.sha256(json.dumps(expected_tree,sort_keys=True).encode()).hexdigest(),
          "prompt_sha256":hashlib.sha256(PROMPT.encode()).hexdigest()}
    dump(run/"inicio.json",meta)
    start=time.monotonic();state="finalizado";rc=None
    print(f"\n[{case}] Iniciando Claude {model}, {meta['version']}. Límite estimado {args.presupuesto:.2f} USD.",flush=True)
    stream=run/"claude.jsonl";err=run/"claude-stderr.txt"
    try:
        with stream.open("w",encoding="utf-8") as stdout,err.open("w",encoding="utf-8") as stderr:
            proc=subprocess.Popen(cmd,cwd=lab,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,start_new_session=True)
            try:
                while proc.poll() is None:
                    elapsed=time.monotonic()-start
                    if elapsed>args.timeout:
                        state="timeout";terminate(proc);break
                    try:proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        print(f"  {int(time.monotonic()-start)} s…",flush=True)
                rc=proc.returncode
            except KeyboardInterrupt:
                state="interrumpido";terminate(proc);rc=proc.returncode
    except OSError as e:
        state="error de arranque";err.write_text(str(e),encoding="utf-8")
    elapsed=round(time.monotonic()-start,2)
    init,last,invalid=parse_stream(stream)
    confirmed,why=prove_plugin(init,plugin,expected_tree)
    if tree(plugin)!=expected_tree:confirmed,why=False,"Los archivos del plugin cambiaron durante la prueba"
    init=init or {}
    models=metrics(last)
    agents=agent_activity(stream)
    state_report=read_state(lab,plugin,expected,checks)
    test_report={"exit_code":None,"count":None,"pass":False}
    # Avoid executing modified acceptance tests or code from a failed/incomplete run.
    if state=="finalizado" and rc==0 and state_report["all_done"] and state_report["valid"] and not state_report["protected_changes"] and state_report["definitions_unchanged"]:
        test_report=run_tests(lab,run/"tests.txt",expected_count)
        state_report=read_state(lab,plugin,expected,checks)
    imported=None
    if last:
        try:
            r=subprocess.run([sys.executable,str(plugin/"skills/orquestar/analytics.py"),"import-cli","--file",str(stream)],cwd=lab,capture_output=True,text=True,timeout=20)
            imported=json.loads(r.stdout).get("added") if r.returncode==0 else None
        except (OSError,ValueError,subprocess.SubprocessError):pass
    stored={**meta,"cli_analytics_imported":imported,"finished_at":now(),"wall_seconds":elapsed,"process_state":state,"returncode":rc,
            "actual_model":init.get("model"),"claude_version":init.get("claude_code_version"),
            "plugin_confirmed":confirmed,"plugin_confirmation":why,
            "loaded_plugins":sorted(str(p.get("name","")) for p in init.get("plugins",[]) if isinstance(p,dict)),
            "mcp_servers":sorted(str(p.get("name","")) for p in init.get("mcp_servers",[]) if isinstance(p,dict)),
            "diagnostics":diagnostics(stream),"agent_activity":agents,"observed_labctl_calls":observed_calls(stream),
            "review_agent_seen":any(a["role"]=="orchestra:code-reviewer" for a in agents),
            "skill_visible":any(str(x).lstrip("/")=="orchestra:orquestar" for x in (init.get("skills") or [])+(init.get("slash_commands") or [])),
            "invalid_stream_lines":invalid,"metrics":models,"task_state":state_report,
            "tests":test_report,"analytics":analytics(lab,plugin)}
    stored["functional_pass"]=bool(state=="finalizado" and rc==0 and last and models["subtype"]=="success" and models["is_error"] is False and confirmed and
                                   isinstance(stored["actual_model"],str) and model in stored["actual_model"].lower() and
                                   state_report["valid"] and state_report["all_done"] and state_report["definitions_unchanged"] and
                                   not state_report["protected_changes"] and test_report["pass"])
    stored["execution"]=audit(stream,lab,expected,strategy)
    stored["comparable"]=bool(stored["execution"]["valid"] and not invalid and stored["functional_pass"] and stored["claude_version"] and
                               models["cost"] is not None and models["permission_denials"]==0 and stored["review_agent_seen"] and
                               all(x is not None for x in models["totals"].values()))
    if case in ("F","G","H"):
        expected_ids=sorted(t["id"] for t in expected["tasks"] if t["agent"]=="implementador")
        if (state_report.get("batch_ids")!=expected_ids or not stored["observed_labctl_calls"].get("advance" if case=="H" else "complete-batch")
                or stored["execution"].get("direct")!=len(expected_ids)):
            stored["comparable"]=False
            stored["diagnosis"]=case+" sin cobertura completa de complete-batch o sin evidencia de ejecución directa."
    if case=="H" and stored["observed_labctl_calls"].get("prepare")!=1:
        stored["comparable"]=False
        stored["diagnosis"]="No se observa una única reserva prepare."
    if case in ("G","H") and not (state_report.get("finalized") and stored["observed_labctl_calls"].get("finalize")
                             and stored["review_agent_seen"]):
        stored["comparable"]=False
        stored["diagnosis"]="Sin evidencia de finalize con revisión independiente e informe."
    if not stored["functional_pass"]:
        # No raw stderr in report (may accidentally contain sensitive environment info).
        stored["diagnosis"]="Revisa los registros locales del caso. No se repite automáticamente."
    dump(run/"resultado.json",stored)
    write_report(output)
    print(f"[{case}] {'SUPERADO' if stored['functional_pass'] else 'NO VALIDADO'} · {elapsed:.1f} s · informe actualizado",flush=True)
    return stored


def fmt(v):
    if v is None:return "N/D"
    if isinstance(v,int):return f"{v:,}".replace(",",".")
    if isinstance(v,float):return f"{v:.4f}".rstrip("0").rstrip(".")
    return str(v).replace("|","\\|").replace("\n"," ")


def cell(v):
    return fmt(v)


def table(headers,rows):
    return ["| "+" | ".join(headers)+" |","| "+" | ".join("---" for _ in headers)+" |"]+[
        "| "+" | ".join(cell(v) for v in row)+" |" for row in rows]


def compare_pair(a,b,require_model):
    if a and b and a.get("pair")!=b.get("pair"):return "Pendiente de la pareja de la misma ronda."
    if not(a and b and a.get("comparable") and b.get("comparable")):return "Pendiente: faltan dos ejecuciones válidas con métricas completas, sin permisos denegados registrados y estrategia verificable, lectura previa y revisión independiente observadas."
    same=("restricted","fixture_sha256","prompt_sha256","claude_version","effort","budget_usd","max_turns")
    mismatch=[k for k in same if a.get(k)!=b.get(k)]
    if require_model and a["actual_model"]!=b["actual_model"]:mismatch.append("modelo coordinador efectivo")
    if not require_model and a["plugin_sha256"]!=b["plugin_sha256"]:mismatch.append("versión efectiva del plugin")
    if a["loaded_plugins"]!=b["loaded_plugins"] or a["mcp_servers"]!=b["mcp_servers"]:mismatch.append("plugins/MCP cargados (plugins distintos: "+", ".join(sorted(set(a["loaded_plugins"])^set(b["loaded_plugins"])))+")")
    if {a["case"],b["case"]}=={"C","D"} and a["plugin_sha256"]!=b["plugin_sha256"]:mismatch.append("plugin RC2")
    if {a["case"],b["case"]}in ({"E","F"},{"F","G"},{"G","H"}) and any(r["execution"]["implementers"] for r in (a,b)):
        mismatch.append("intervención de implementadores")
    if mismatch:return "No comparable: difieren "+", ".join(mismatch)+"."
    def diff(old,new):
        if not old:return "N/D"
        return f"{100*(new-old)/old:+.1f}%"
    x,y=a["metrics"],b["metrics"]
    return ("Cambio del segundo respecto al primero (negativo = reducción): coste estimado "+diff(x["cost"],y["cost"])+
            "; entrada nueva "+diff(x["totals"]["inputTokens"],y["totals"]["inputTokens"])+
            "; salida "+diff(x["totals"]["outputTokens"],y["totals"]["outputTokens"])+
            "; lectura de caché "+diff(x["totals"]["cacheReadInputTokens"],y["totals"]["cacheReadInputTokens"])+
            "; escritura de caché "+diff(x["totals"]["cacheCreationInputTokens"],y["totals"]["cacheCreationInputTokens"])+
            "; tiempo local "+diff(a["wall_seconds"],b["wall_seconds"])+". Una corrida no demuestra ahorro generalizable.")


def summary_rows(latest):
    report=[]
    rows=[]
    for c in CASES:
        r=latest.get(c)
        if not r:continue
        m=r["metrics"];t=m["totals"]
        rows.append([c,"OK" if r["functional_pass"] else "NO VALIDADO",r.get("actual_model"),
                     m["cost"],t["inputTokens"],t["outputTokens"],t["cacheReadInputTokens"],t["cacheCreationInputTokens"],
                     r["wall_seconds"],f"{r['task_state']['counts'].get('DONE',0)}/{r['expected_tasks']} · {r['tests']['count'] if r['tests']['pass'] else 'N/D'}/{r['expected_tests']}"])
    report+=table(["Caso","Estado","Coordinador observado","USD estimado","Entrada nueva","Salida","Caché lectura","Caché escritura","Tiempo s","Tareas · tests"],rows)
    report+=["","A = RC6 directa · B = RC1 directa · C = RC2 automática · D = RC2 delegada · E = RC3 automática · F = RC4 determinista · G = RC5 con finalize · H = RC6 con prepare y advance.",""]
    return report


def write_report(output):
    runs=[]
    for p in sorted((output/"runs").glob("*/resultado.json")):
        try:runs.append(load(p))
        except (OSError,ValueError):continue
    report=["# Informe comparativo P5 — Orchestra","",f"Actualizado: {now()}","",
            "Mediciones de Claude Code en modo no interactivo, desde laboratorios nuevos. Los costes son estimaciones, no factura. Los tokens de caché se muestran aparte; no son todos tokens nuevos.",
            "No se incluyen claves, prompts completos ni logs brutos. No se estima lo que no se ha registrado. Las cachés del proveedor pueden reutilizarse entre casos; no se garantiza igualdad de condiciones térmicas.","",
            "## Resumen global",""]
    # Keep one latest result per workload and case; never compare different workloads.
    latest={}
    for r in runs:latest[(r.get("workload","basica"),r["case"])]=r
    for workload in ("basica","ampliada"):
        if workload=="ampliada" and not any(k[0]==workload for k in latest):continue
        report += ["",f"### Carga {workload}",""]
        report += summary_rows({c:latest.get((workload,c)) for c in CASES})
    groups={}
    for r in runs:
        k=(r["workload"],r["requested_model"],r["pair"])
        groups.setdefault(k,{})[r["case"]]=r
    report+=["","## Comparaciones por ronda",""]
    for (workload,model,pair),pair_runs in groups.items():
        for left,right in PAIRS:
            a,b=pair_runs.get(left),pair_runs.get(right)
            if a and b:
                report.append(f"- {workload} / {model} / {pair[-7:]} · {left} → {right} · "+compare_pair(a,b,True))
    report += ["","## Detalle histórico de cada ejecución",""]
    for r in runs:
        m=r["metrics"];st=r["task_state"];test=r["tests"]
        report += [f"### {r['run_id']}","",
                   f"- Versión: {r['version']}; solicitado: {r['requested_model']}; efectivo: {fmt(r.get('actual_model'))}.",
                   f"- Claude Code: {fmt(r.get('claude_version'))}; esfuerzo: {r['effort']}; presupuesto estimado por corrida: {r['budget_usd']}; límite turnos: {r['max_turns']}.",
                   f"- Modo restringido del CLI: {r.get('restricted',False)}.",
                   f"- Plugin: {r['plugin_confirmation']}; skill visible: {r['skill_visible']}; plugins: {fmt(', '.join(x for x in r['loaded_plugins'] if isinstance(x,str)))}; MCP: {fmt(', '.join(x for x in r['mcp_servers'] if isinstance(x,str)))}.",
                   f"- Estado del proceso: {r['process_state']}; código de salida: {fmt(r['returncode'])}; resultado CLI: {fmt(m['subtype'])}; permisos denegados registrados: {fmt(m['permission_denials'])}.",
                   f"- Tiempo local: {r['wall_seconds']} s; duración API: {fmt(m['api_ms'])} ms; turnos: {fmt(m['turns'])}.",
                   f"- Plan válido: {st['valid']}; definición intacta: {st['definitions_unchanged']}; estados: {fmt(st['counts'])}; reintentos: {fmt(st['retries'])}.",
                   f"- Archivos protegidos modificados: {fmt(', '.join(st['protected_changes']) or 'ninguno')}; tests independientes: {fmt(test['count'])}, código: {fmt(test['exit_code'])}, pasa: {test['pass']}.",
                   f"- Carga: {r.get('workload','basica')}; importación CLI: {fmt(r.get('cli_analytics_imported'))}.",
                   f"- Analytics: {fmt(r['analytics']) if r['analytics'] is not None else 'No disponible en este caso'}.",
                   f"- Estrategia observada (solicitudes visibles, no prueba de lectura completa): {r.get('execution')}. Apto para contraste: {r['comparable']}.",
                   f"- Cierres deterministas con log: {r['task_state'].get('batch_ids',[])}.",
                   f"- Diagnóstico parcial por rol y repeticiones de lectura/check visibles (no sumar a totales, repetir puede ser necesario): {fmt(r.get('diagnostics',{}))}.",
                   f"- Agentes observados en el stream: {fmt(r.get('agent_activity',[]))}. Un modelo ausente no se infiere.",
                   f"- Revisión independiente invocada: {r.get('review_agent_seen')}; operaciones labctl observadas en stream: {fmt(r.get('observed_labctl_calls',{}))} (ausente no prueba cero).",
                   f"- Resultado funcional: {'SUPERADO' if r['functional_pass'] else 'NO VALIDADO'}.",
                   ""]
        if m["models"]:
            report+=table(["Modelo","Entrada","Salida","Caché lectura","Caché escritura","USD est."],
                          [[x["model"],*[x[f] for f in FIELDS],x["cost"]] for x in m["models"]])
        else:report.append("Sin desglose de tokens por modelo.")
        report+=["","Resumen devuelto por Claude (no sustituye la validación independiente):",""]
        report += ["    "+line for line in (m["summary"] or "No disponible").splitlines()]
        if r.get("diagnosis"):report+=["",r["diagnosis"]]
        report+=["",f"Datos originales locales: runs/{r['run_id']}/claude.jsonl y resultado.json.",""]
    report+=["## Limitaciones","",
             "- La carga básica es pequeña y la ampliada es un pipeline sintético de 8 tareas; ninguna acredita escalabilidad en un proyecto real. Ejecuciones headless y la primera prueba interactiva no son directamente comparables.",
             "- No se descuenta el coste de instrucciones ni se calcula ahorro de tokens por inferencia. Las métricas se leen de la salida del CLI; si faltan, se marcan N/D.",
             "- Los permisos de herramientas y la política son equivalentes entre variantes; el adaptador expone solo los subcomandos de cada versión. Las restricciones del CLI no sustituyen un aislamiento de sistema operativo.",
             "- Una comparación sólida necesita varias repeticiones con orden alternado y condiciones equivalentes de caché. Los resultados históricos se conservan; el resumen utiliza el último caso ejecutado.",""]
    output.mkdir(parents=True,exist_ok=True)
    traces=sorted(p for p in (output/"runs").glob("*/claude.jsonl") if p.is_file() and not p.is_symlink())
    if traces:
        try:
            report.extend(["",auditar_orchestra.report(traces)])
        except (ValueError,TypeError,OSError) as exc:
            report.append("Auditoría parcial no disponible: "+type(exc).__name__)
    target=output/"RESULTADOS_ORCHESTRA.md"
    tmp=target.with_suffix(".tmp");tmp.write_text("\n".join(report),encoding="utf-8");os.replace(tmp,target)
    return target


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--caso",choices=["recomendado","todos","rapido","rc3","rc4","rc5","rc6",*CASES],default="recomendado")
    parser.add_argument("--carga",choices=["basica","ampliada"],default="basica")
    parser.add_argument("--presupuesto",type=float,default=1.50,help="límite estimado USD por ejecución (puede sobrepasarse)")
    parser.add_argument("--esfuerzo",choices=["low","medium","high"],default="medium")
    parser.add_argument("--turnos",type=int,default=60)
    parser.add_argument("--timeout",type=int,default=600,help="segundos por ejecución")
    parser.add_argument("--solo-informe",action="store_true")
    parser.add_argument("--repeticiones",type=int,default=1,help="rondas explícitas, alternando el orden")
    parser.add_argument("--orden",choices=["normal","inverso"],default="normal")
    args=parser.parse_args()
    os.umask(0o077)
    output=ROOT/"resultados"
    if args.solo_informe:
        print(write_report(output));return 0
    if not 1<=args.repeticiones<=4:parser.error("repeticiones 1..4")
    if not 0.01<=args.presupuesto<=10 or not 1<=args.turnos<=150 or not 30<=args.timeout<=3600:
        parser.error("presupuesto 0.01..10, turnos 1..150 y timeout 30..3600")
    claude=shutil.which("claude")
    if not claude:
        p=Path.home()/".local/bin/claude"
        if p.is_file() and os.access(p,os.X_OK):claude=str(p)
    if not claude:
        print("Claude Code no encontrado. Abre una terminal donde claude --version funcione.");return 2
    checks=subprocess.run([claude,"--help"],capture_output=True,text=True,timeout=20)
    help_text=checks.stdout+checks.stderr
    required=["--plugin-dir","--output-format","--model","--effort","--setting-sources","--strict-mcp-config",
              "--mcp-config","--max-budget-usd","--settings","--allowedTools","--permission-mode","--tools","--disallowedTools"]
    if "--restricted" in help_text:required.remove("--setting-sources")
    missing=[x for x in required if x not in help_text]
    if checks.returncode or missing:
        print("CLI incompatible con la prueba automática. Opciones ausentes:",", ".join(missing));return 2
    cases=["G","H"] if args.caso=="rc6" else ["F","G"] if args.caso=="rc5" else ["E","F"] if args.caso=="rc4" else ["C","E"] if args.caso=="rc3" else ["A","C"] if args.caso=="rapido" else list(CASES) if args.caso=="todos" else DEFAULT_CASES.copy() if args.caso=="recomendado" else [args.caso]
    if args.orden=="inverso":cases.reverse()
    cases=[case for n in range(args.repeticiones) for case in (cases if n%2==0 else list(reversed(cases)))]
    for case in cases:
        key=CASES[case][0]
        plugin=ROOT/"plugins"/key
        if not (plugin/".claude-plugin/plugin.json").is_file() or plugin_version(plugin)!={"base":"2.5.0-rc.6","p5":"2.6.0-rc.1","rc2":"2.6.0-rc.2","rc3":"2.6.0-rc.3","rc4":"2.6.0-rc.4","rc5":"2.6.0-rc.5","rc6":"2.6.0-rc.6"}[key]:
            parser.error("Plugin ausente o incorrecto: "+key)
    print("Modo de evaluación restringido" if "--restricted" in help_text else "Sin --restricted disponible. Se usará configuración de proyecto.")
    print("PRUEBA REAL: "+", ".join(cases)+" · carga "+args.carga)
    if "--max-turns" not in help_text:print("CLI sin --max-turns: se conservan timeout y presupuesto estimado.")
    print(f"Límite orientativo agregado: {len(cases)*args.presupuesto:.2f} USD; no garantiza factura ni cuota. No usa bypass de permisos.")
    print("Ejecutará código sintético generado y usará tu sesión de Claude Code. No modifica GitHub ni instala plugins. No es un sandbox de SO.")
    try:answer=input("Escribe SI para iniciar las llamadas reales: ").strip().upper()
    except (EOFError,KeyboardInterrupt):return 0
    if answer!="SI":print("Cancelado, sin llamadas.");return 0
    output.mkdir(parents=True,exist_ok=True)
    batch=uuid.uuid4().hex
    for index,case in enumerate(cases):
        args.pair=batch+"-"+str(index//(len(cases)//args.repeticiones))
        r=run_case(claude,case,output,args,help_text)
        if not r["functional_pass"]:
            print("Detenido tras una ejecución no validada para conservar cuota. No se repite automáticamente.")
            print(output/"RESULTADOS_ORCHESTRA.md");return 1
    print("\nInforme listo:",output/"RESULTADOS_ORCHESTRA.md")
    return 0


if __name__=="__main__":
    sys.exit(main())
