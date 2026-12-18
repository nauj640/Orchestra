"""Diagnóstico local de trazas P5, sin ejecutar Claude ni abrir archivos del proyecto."""
import hashlib
import json
from pathlib import Path


def analyze(path):
    calls, results, errors = {}, {}, set()
    invalid = 0
    with path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except ValueError:
                invalid += 1
                continue
            if not isinstance(event, dict):
                continue
            msg = event.get("message")
            if not isinstance(msg, dict) or not isinstance(msg.get("content"), list):
                continue
            for block in msg["content"]:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use" and block.get("name") == "Read":
                    ident, args = block.get("id"), block.get("input")
                    parent = event.get("parent_tool_use_id", "unknown")
                    if (not isinstance(ident, str) or not isinstance(args, dict)
                            or not isinstance(args.get("file_path"), str)
                            or not isinstance(parent, (str, type(None)))):
                        invalid += 1
                        continue
                    calls[ident] = (parent, json.dumps(args, sort_keys=True))
                elif block.get("type") == "tool_result":
                    ident = block.get("tool_use_id")
                    if not isinstance(ident, str) or ident not in calls:
                        continue
                    if block.get("is_error"):
                        errors.add(ident)
                    elif block.get("content"):
                        raw = json.dumps(block["content"], sort_keys=True).encode()
                        results[ident] = hashlib.sha256(raw).digest()
    counts = dict(total=len(calls), primera=0, otro_agente=0, igual=0,
                  distinta=0, sin_evidencia=0, errores=0, invalidas=invalid)
    seen, previous = set(), {}
    for ident, (parent, request) in calls.items():
        key = parent, request
        if ident in errors:
            counts["errores"] += 1
        elif ident not in results or parent == "unknown":
            counts["sin_evidencia"] += 1
        else:
            if key in previous:
                category = "igual" if previous[key] == results[ident] else "distinta"
            else:
                category = "otro_agente" if request in seen else "primera"
            counts[category] += 1
            previous[key] = results[ident]
            seen.add(request)
    return counts


def main():
    root = Path("resultados/runs")
    files = sorted(root.glob("*/claude.jsonl"))
    if not files:
        raise SystemExit("No hay trazas en resultados/runs. Ejecuta desde la carpeta descomprimida de P5 RC2.")
    print("# Diagnóstico local de lecturas P5\n")
    print("Misma solicitud y respuesta visible por agente. Una coincidencia no demuestra desperdicio.\n")
    for n, path in enumerate(files, 1):
        parts = path.parent.name.split("-")
        case = parts[1] if len(parts)>1 and parts[1] in list("ABCDEFGH") else "?"
        print(f"## Ejecución {n} · {case}\n")
        for key, value in analyze(path).items():
            print(f"- {key} = {value}")
        print()


if __name__ == "__main__":
    main()
