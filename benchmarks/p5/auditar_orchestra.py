#!/usr/bin/env python3
"""Auditoría P5 local. Python 3.9+. Sin red, comandos externos ni dependencias."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import re
import sys

KEYS = ("input_tokens","output_tokens","cache_read_input_tokens","cache_creation_input_tokens")
MODEL = ("inputTokens","outputTokens","cacheReadInputTokens","cacheCreationInputTokens")
LAB = set("start prepare advance dispatch finish finalize complete-batch finish-batch ready validate check report verify status next capabilities evidence context route retry skip recover".split())
TOOLS = set("Task Agent Bash Skill Glob Grep Read Write Edit MultiEdit TaskOutput TaskStop TodoWrite".split())


def num(v):
    if type(v) in (float,int) and 0 <= v < 1e18 and math.isfinite(v):
        return v


def fmt(v):
    return "N/D" if v is None else str(v)


def total(seq):
    items = list(seq)
    return sum(items) if items and None not in items else None


def size(x):
    if isinstance(x,str):
        return len(x.encode("utf8","replace"))
    if isinstance(x,list):
        return total(size(b) for b in x)
    if isinstance(x,dict) and x.get("type")=="text":
        return size(x.get("text"))


def tool(name, args):
    if name=="Bash":
        parts=str(args.get("command","")).split()
        if len(parts)>1 and parts[0]=="./labctl" and parts[1] in LAB:
            return "labctl "+parts[1]
    if name in ("Write","Edit") and "/.ai/receipts/" in "/"+str(args.get("file_path","")):
        return "Recibo"
    return name if isinstance(name,str) and name in TOOLS else "Otra"


def category(name):
    if not isinstance(name,str):
        return "Desconocido"
    path="/"+name.replace(chr(92),"/").lower()
    leaf=path.rsplit("/",1)[-1]
    if path.endswith("/.ai/tareas.json"): return "Registro de tareas"
    if path.endswith("/.ai/tareas.md"): return "Informe de tareas"
    if "/.ai/receipts/" in path: return "Recibo"
    if "/.ai/contexto/checks/" in path: return "Log de verificación"
    if leaf in ("spec.md","claude.md","skill.md","format.md","politica.json"): return leaf
    if leaf.startswith("test_") or "/tests/" in path: return "Pruebas"
    if "/skills/" in path or "/agents/" in path: return "Plugin"
    if leaf.endswith(".py"): return "Código Python"
    if "/.ai/" in path: return "Otros datos de Orchestra"
    return "Otro archivo"


def reading_rows(data):
    readings=[]
    for i,row in enumerate(data["rows"],1):
        for k,name in row["tools"].items():
            if name!="Read": continue
            n,err=data["responses"].get(k,(None,False))
            cat,scope=data["reads"][k]
            readings.append([i,row["role"],cat,scope,n,"Error" if err else "Sin medida" if n is None else "OK"])
    return sorted(readings,key=lambda r:-(r[4] or 0))


def reading_report(files):
    out=["# Orchestra · Lecturas de RC4","",
         "Tamaño del resultado visible de Read en bytes UTF-8. El número corresponde al mensaje de la auditoría. La categoría se deduce de la ruta sin abrir el archivo. Una coincidencia de tamaño no demuestra causalidad.",""]
    for i,path in enumerate(files,1):
        data=read(path)
        case=re.search(r"-([A-H])-",path.parent.name)
        rows=reading_rows(data)
        out.extend([f"## {i} · {case[1] if case else '?'}","",
                    f"Líneas inválidas {data['bad']} · Mensajes sin ID {data['missing']} · Solicitudes {len(rows)}",""])
        hits=[r for r in rows if r[4]==9570 and r[5]=="OK"]
        for r in hits:
            out.append(f"9570 bytes · mensaje {r[0]} · {r[1]} · {r[2]}")
            print(out[-1])
        if not hits: out.append("Sin coincidencia válida de 9570 bytes.")
        out.extend(["",*table(["Mensaje","Rol","Categoría","Rango","Bytes","Estado"],rows)])
    return "\n".join(out)


def read(path):
    reads={}
    messages, agents, calls, responses = {}, {}, {}, {}
    last, bad, missing, results = {}, 0, 0, 0
    with path.open(encoding="utf8",errors="replace") as stream:
        for i,line in enumerate(stream):
            try:
                e=json.loads(line)
                if not isinstance(e,dict):
                    raise ValueError()
            except ValueError:
                bad+=1
                continue
            if e.get("type")=="result":
                last=e
                results+=1
                continue
            msg=e.get("message")
            if not isinstance(msg,dict) or e.get("type") not in ("assistant","user"):
                continue
            blocks=msg.get("content",[])
            if not isinstance(blocks,list):
                blocks=[]
            if e["type"]=="user":
                for b in blocks:
                    if isinstance(b,dict) and b.get("type")=="tool_result":
                        k=b.get("tool_use_id")
                        if isinstance(k,str):
                            responses[k]=(size(b.get("content")),bool(b.get("is_error")))
                continue
            parent=e.get("parent_tool_use_id","?")
            if parent is not None and not isinstance(parent,str):
                parent="?"
            ident=msg.get("id")
            if not isinstance(ident,str) or not ident:
                missing+=1
                ident=i
            row=messages.setdefault((parent,ident),dict(parent=parent,usage={},tools={},text=set()))
            u=msg.get("usage")
            if isinstance(u,dict):
                for key in KEYS:
                    v=num(u.get(key))
                    if v is not None:
                        row["usage"][key]=v
            for b in blocks:
                if not isinstance(b,dict):
                    continue
                if b.get("type")=="text" and isinstance(b.get("text"),str):
                    row["text"].add(b["text"])
                k=b.get("id")
                if b.get("type")!="tool_use" or not isinstance(k,str):
                    continue
                args=b.get("input")
                args=args if isinstance(args,dict) else {}
                label=tool(b.get("name"),args)
                if label=="Read":
                    reads[k]=(category(args.get("file_path")),"Parcial" if any(x in args for x in ("limit","offset","pages")) else "Sin rango")
                if label in ("Task","Agent"):
                    role=str(args.get("subagent_type","")).split(":")[-1]
                    agents[k]={"implementador":"Implementador","code-reviewer":"Revisor","tester":"Tester"}.get(role,"Otro agente")
                calls[k]=row["tools"][k]=label
    grouping=defaultdict(list)
    for (p,_),row in messages.items():
        row["role"]="Principal" if p is None else agents.get(p,"Sin identificar")
        row["values"]=[row["usage"].get(k) for k in KEYS]
        a,_,c,d=row["values"]
        row["context"]=total([a,c,d])
        grouping[row["role"]].append(row)
    model=last.get("modelUsage")
    rows=list(model.values()) if isinstance(model,dict) else []
    usage=last.get("usage")
    counts=[]
    for field,key in zip(MODEL,KEYS):
        v=total(num(m.get(field)) if isinstance(m,dict) else None for m in rows)
        counts.append(num(usage.get(key)) if v is None and isinstance(usage,dict) else v)
    return dict(reads=reads,rows=list(messages.values()),groups=grouping,counts=counts,calls=calls,
                responses=responses,bad=bad,missing=missing,results=results,
                cost=num(last.get("total_cost_usd")),turns=num(last.get("num_turns")))


def table(headers,rows):
    def line(values):
        return "| "+" | ".join(map(fmt,values))+" |"
    return [line(headers),line(["---"]*len(headers))]+[line(r) for r in rows]+[""]


def summary(rows):
    return [total(r["values"][j] for r in rows) for j in range(4)]


def detail(case,data):
    rows=data["rows"]
    lines=[f"## {case}","",f"Resultados CLI {data['results']} · Líneas inválidas {data['bad']} · Mensajes sin ID {data['missing']}",""]
    if data["results"]!=1 or data["missing"] or data["bad"]:
        lines+=["**Traza incompleta o ambigua.** Si hay varios resultados se muestra el último. Evita comparar esta ejecución.",""]
    lines+=["### Consumo por rol y cobertura",""]
    totals=summary(rows)
    lines+=table(["Origen","Mensajes","Entrada","Salida","Caché leída","Caché escrita"],
                 [[name,len(group),*summary(group)] for name,group in data["groups"].items()]
                 +[["Visible",len(rows),*totals],["CLI",None,*data["counts"]],
                   ["Visible / CLI","—",*[f"{100*x/y:.1f}%" if x is not None and y else None for x,y in zip(totals,data["counts"])]]])
    lines+=["### Herramientas ordenadas por volumen visible",""]
    tools=defaultdict(list)
    for k,name in data["calls"].items():
        tools[name].append(data["responses"].get(k,(None,False)))
    sizes=[]
    for name,entries in tools.items():
        vals=[x for x,_ in entries if x is not None]
        sizes.append([name,len(entries),len(vals),sum(vals) if vals else None,max(vals,default=None),sum(err for _,err in entries)])
    lines+=table(["Herramienta","Llamadas","Medibles","Bytes visibles","Máximo B","Errores visibles"],
                 sorted(sizes,key=lambda x:-(x[3] or 0)))
    counts=Counter(data["calls"].values())
    lines+=["### Operaciones que conviene revisar",""]
    for names,hint in [
        (["labctl start","labctl dispatch"],"Comprobar si las reservas comparten oleada y admiten un lote."),
        (["labctl ready","labctl next","labctl status","labctl validate"],"Ver si el cierre anterior ya devolvió el siguiente paso válido."),
        (["Recibo","labctl check","labctl finish","labctl finish-batch"],"Evaluar generación de recibos en Python a partir de comprobaciones autorizadas. Mantener la validación por tarea.")]:
        n=sum(counts[k] for k in names)
        if n>1:
            lines.append(f"- {n} llamadas visibles en el grupo {', '.join(names)}. {hint}")
    if lines[-1]=="":
        lines.append("Sin grupos repetidos detectados.")
    lines+=["","### Secuencia de mensajes observados",""]
    previous={}
    seq=[]
    for i,r in enumerate(rows,1):
        p=r["parent"]
        ctx=r["context"]
        old=previous.get(p)
        diff=ctx-old if None not in (ctx,old) and p!="?" else None
        previous[p]=ctx
        labels=Counter(r["tools"].values())
        ops=", ".join(f"{n} ×{v}" if v>1 else n for n,v in labels.items())
        seq.append([i,r["role"],*r["values"],ctx,diff,sum(map(size,r["text"])),ops or "—"])
    top=sorted((r for r in seq if r[3] is not None),key=lambda r:-r[3])[:3]
    if top:
        lines+=["Mayores salidas visibles en tokens · "+", ".join(f"#{r[0]} ({r[3]})" for r in top)+".",""]
    lines+=table(["Nº","Rol","Entrada","Salida","Caché leída","Caché escrita","Contexto","Δ","Texto B","Operaciones"],seq)
    lines+=table(["Mensaje","Rol","Categoría","Rango","Bytes","Estado"],reading_rows(data))
    return lines


def report(files):
    details,overview=[],[]
    for i,f in enumerate(files,1):
        m=re.search(r"-([ABCDEFGH])-",f.parent.name)
        case=f"{i} · "+(m[1] if m else "?")
        data=read(f)
        cost=data["cost"]
        overview.append([case,round(cost,6) if cost is not None else None,data["turns"],
                         *data["counts"],len(data["rows"]),len(data["calls"])])
        details.extend(detail(case,data))
    return "\n".join(["# Orchestra P5 · Auditoría local","",
        "A RC6 directa · B RC1 directa · C RC2 automática · D RC2 delegada · E RC3 automática · F RC4 determinista · G RC5 finalización · H RC6 automática.","",
        *table(["Caso","USD est.","Turnos CLI","Entrada","Salida","Caché leída","Caché escrita","Mensajes","Herramientas"],overview),
        "## Cómo interpretar las cifras","",
        "- Los totales proceden del resultado CLI. Las filas de mensajes son parciales, no se suman al total ni equivalen necesariamente a turnos CLI. Se conserva el último valor visible por campo de cada ID y ejecutor.",
        "- N/D indica datos ausentes o incompletos. Una cobertura diferente de 100 % limita la atribución. No se reparten dólares entre roles sin desglose fiable. El principal puede coordinar y programar.",
        "- Contexto es la entrada nueva más caché leída y escrita del mensaje. Δ compara mensajes consecutivos del mismo ejecutor. No mide memoria residente ni atribuye el cambio a una sola herramienta.",
        "- Bytes UTF-8 de resultados textuales observables, sin imágenes. Texto B cuenta bloques de texto distintos del asistente por mensaje. Los bytes no son tokens. Los grupos de llamadas son candidatos para revisión, no ahorro demostrado.",
        "- No se incluyen rutas, argumentos ni contenidos originales. Los casos con entornos diferentes no permiten atribuir causalidad a una versión.","",*details])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carpeta",nargs="?",type=Path,help="Carpeta de Orchestra-P5-RC4")
    arg=parser.parse_args().carpeta
    roots=[arg.expanduser()] if arg else [Path.home()/d/"Orchestra-P5-RC4" for d in ("Documentos","Descargas","Documents","Downloads")]+[Path.cwd()]
    for root in roots:
        files=sorted(p for p in (root/"resultados/runs").glob("*/claude.jsonl")
                     if p.is_file() and not p.is_symlink() and re.search(r"-[ABCDEFGH]-",p.parent.name))
        if files:
            break
    else:
        sys.exit("No encontré trazas P5. Indica como argumento la carpeta que contiene resultados/runs.")
    body=reading_report(files)
    if not any(f.stat().st_size for f in files):
        sys.exit("Las trazas están vacías.")
    for i in range(1000):
        dest=root/("LECTURAS_RC4"+(f"_{i}" if i else "")+".md")
        try:
            with dest.open("x",encoding="utf-8") as out:
                out.write(body)
            break
        except FileExistsError:
            continue
    else:
        sys.exit("No hay nombre libre para el informe.")
    print(f"{len(files)} trazas analizadas. Informe guardado en {dest}")


if __name__=="__main__":
    try:
        main()
    except OSError as exc:
        sys.exit(f"Error local al leer o escribir: {exc}")
