#!/usr/bin/env python3
"""Deterministic task ledger. One coordinator writer; no command execution."""
import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

AGENTS = {"explorador", "destilador", "arquitecto", "implementador", "tester", "code-reviewer"}
STATES = {"PENDING", "RUNNING", "DONE", "FAILED", "SKIPPED"}
ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}$")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def string(value):
    return isinstance(value, str) and bool(value.strip())


def strings(items):
    return isinstance(items, list) and all(string(i) for i in items) and len(items) == len(set(items))


def safe_path(p):
    return p == "**" or (
        not any(c in p for c in "\\:*?[]")
        and not PurePosixPath(p).is_absolute()
        and all(part not in ("", ".", "..") for part in p.split("/"))
    )


def overlap(a, b):
    a, b = a.casefold(), b.casefold()
    return a == "**" or b == "**" or a == b or a.startswith(b + "/") or b.startswith(a + "/")


def conflict(a, b):
    # Unknown scope is exclusive, including readers. Exact writes vs reads/writes.
    if "**" in a["writes"] + a["reads"] + b["writes"] + b["reads"]:
        return True
    return any(overlap(x, y) for x in a["writes"] for y in b["reads"] + b["writes"]) or any(
        overlap(x, y) for x in b["writes"] for y in a["reads"]
    )


def validate(doc):
    require(isinstance(doc, dict) and type(doc.get("version")) is int and doc["version"] == 1, "version must be 1")
    require(string(doc.get("source")), "approved source required")
    require(isinstance(doc.get("tasks"), list) and doc["tasks"], "nonempty tasks required")
    tasks = {}
    for t in doc["tasks"]:
        require(isinstance(t, dict), "task must be object")
        i = t.get("id")
        require(isinstance(i, str) and ID.fullmatch(i), "invalid task ID")
        require(i not in tasks, f"duplicate ID: {i}")
        require(string(t.get("title")) and string(t.get("acceptance")), f"{i}: title/acceptance needed")
        require(t.get("agent") in AGENTS, f"{i}: unknown agent")
        for field in ("depends", "reads", "writes", "checks"):
            require(strings(t.get(field)), f"{i}: invalid {field}")
        require(all(safe_path(p) for p in t["reads"] + t["writes"]), f"{i}: invalid file scope")
        require(t["agent"] not in {"explorador", "destilador", "arquitecto", "code-reviewer"} or not t["writes"], f"{i}: read-only agent cannot write")
        require(bool(t["checks"]), f"{i}: checks required")
        require(t.get("status") in STATES, f"{i}: invalid status")
        require(type(t.get("attempts")) is int and t["attempts"] >= 0, f"{i}: invalid attempts")
        require(isinstance(t.get("history"), list), f"{i}: history required")
        if t["status"] in {"RUNNING", "DONE", "FAILED"}:
            require(t["attempts"] > 0, f"{i}: status needs attempt")
        if t["status"] == "DONE":
            check_receipt(t, t.get("receipt"), True)
        tasks[i] = t
    for i, t in tasks.items():
        require(i not in t["depends"], f"{i}: self dependency")
        require(all(d in tasks for d in t["depends"]), f"{i}: missing dependency")
        if t["status"] in {"RUNNING", "DONE"}:
            require(all(tasks[d]["status"] == "DONE" for d in t["depends"]), f"{i}: unresolved dependency")
    remaining = set(tasks)
    while remaining:
        ready = {i for i in remaining if not (set(tasks[i]["depends"]) & remaining)}
        require(ready, "circular dependency: " + ", ".join(sorted(remaining)))
        remaining -= ready
    return tasks


def check_receipt(t, receipt, passed):
    require(isinstance(receipt, dict), "receipt required")
    require(receipt.get("task_id") == t["id"], "receipt task mismatch")
    require(string(receipt.get("summary")), "receipt summary required")
    checks = receipt.get("checks")
    require(isinstance(checks, list), "checks list required")
    names = []
    for c in checks:
        require(isinstance(c, dict) and string(c.get("name")) and string(c.get("evidence")), "invalid check evidence")
        require(type(c.get("exit_code")) is int, "actual integer exit_code required")
        names.append(c["name"])
        if passed:
            require(c["exit_code"] == 0, "failed check cannot complete task")
    require(len(names) == len(set(names)), "duplicate receipt checks")
    if passed:
        require(set(names) == set(t["checks"]), "receipt must cover all planned checks")
    return receipt


def effective(tasks, i):
    t = tasks[i]
    if t["status"] != "PENDING":
        return t["status"]
    if any(effective(tasks, d) in {"FAILED", "SKIPPED", "BLOCKED"} for d in t["depends"]):
        return "BLOCKED"
    return "PENDING"


def next_wave(tasks, max_parallel, max_attempts):
    active = [t for t in tasks.values() if t["status"] == "RUNNING"]
    wave = []
    for t in tasks.values():
        if len(active) + len(wave) >= max_parallel:
            break
        if t["status"] != "PENDING" or t["attempts"] >= max_attempts:
            continue
        if not all(tasks[d]["status"] == "DONE" for d in t["depends"]):
            continue
        if any(conflict(t, other) for other in active + wave):
            continue
        wave.append(t)
    return [t["id"] for t in wave]


def atomic_json(path, value):
    fd, temp = tempfile.mkstemp(prefix=".tasks-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def run(args):
    path = Path(args.file)
    doc = json.loads(path.read_text(encoding="utf-8"))
    tasks = validate(doc)
    policy_path = Path(args.policy)
    policy = json.loads(policy_path.read_text(encoding="utf-8")) if policy_path.exists() else {}
    parallel, attempts = policy.get("max_parallel", 3), policy.get("max_attempts", 2)
    require(type(parallel) is int and 1 <= parallel <= 16, "max_parallel must be 1..16")
    require(type(attempts) is int and 1 <= attempts <= 10, "max_attempts must be 1..10")
    action = args.action
    if action == "validate":
        return {"valid": True, "tasks": len(tasks)}
    if action == "next":
        return {"next": next_wave(tasks, parallel, attempts)}
    if action in {"status", "report"}:
        rows = [{"id": i, "title": t["title"], "status": effective(tasks, i), "attempts": t["attempts"]} for i, t in tasks.items()]
        if action == "report":
            lines = ["# Estado de tareas (generado)", "", f"Fuente: {doc['source']}", "", "| ID | Tarea | Estado | Intentos |", "|---|---|---|---|"]
            for t in rows:
                title = t["title"].replace("|", "\\|").replace("\n", " ")
                lines.append(f"| {t['id']} | {title} | {t['status']} | {t['attempts']} |")
            out = path.with_suffix(".md")
            require(not out.is_symlink(), "report symlink rejected")
            require(not out.exists() or out.read_text(encoding="utf-8").startswith("# Estado de tareas (generado)"), "refusing to overwrite manual report")
            out.write_text("\n".join(lines)+"\n", encoding="utf-8")
            return {"report": str(out), "tasks": rows}
        return {"tasks": rows}
    now = datetime.now(timezone.utc).isoformat()
    if action == "start":
        require(len(set(args.ids)) == len(args.ids), "duplicate reservation")
        allowed = next_wave(tasks, parallel, attempts)
        require(all(i in allowed for i in args.ids), f"not in available wave: {allowed}")
        for i in args.ids:
            t = tasks[i]
            t["status"] = "RUNNING"
            t["attempts"] += 1
            t["history"].append({"at": now, "event": "start", "attempt": t["attempts"]})
    else:
        require(args.id in tasks, "unknown task")
        t = tasks[args.id]
        if action == "finish":
            require(t["status"] == "RUNNING", "task is not running")
            receipt = json.loads(Path(args.receipt).read_text(encoding="utf-8"))
            passed = args.result == "done"
            check_receipt(t, receipt, passed)
            t["status"] = "DONE" if passed else "FAILED"
            t["receipt"] = receipt
            t["history"].append({"at": now, "event": t["status"], "receipt": receipt})
        elif action == "recover":
            require(t["status"] == "RUNNING", "task is not running")
            require(string(args.reason), "recovery reason needed")
            t["status"] = "FAILED"
            t["history"].append({"at": now, "event": "recover", "reason": args.reason})
        elif action == "retry":
            require(t["status"] == "FAILED", "only failed tasks can retry")
            require(t["attempts"] < attempts, "attempt limit reached")
            require(string(args.reason), "different strategy required")
            t["status"] = "PENDING"
            t["history"].append({"at": now, "event": "retry", "reason": args.reason})
        elif action == "skip":
            require(t["status"] in {"PENDING", "FAILED"}, "cannot skip active or completed task")
            require(string(args.reason), "skip reason needed")
            t["status"] = "SKIPPED"
            t["history"].append({"at": now, "event": "skip", "reason": args.reason})
    validate(doc)
    atomic_json(path, doc)
    return {"ok": True, "action": action}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", default=".ai/tareas.json")
    parser.add_argument("--policy", default=".ai/politica.json")
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("validate", "next", "status", "report"):
        sub.add_parser(name)
    sub.add_parser("start").add_argument("ids", nargs="+")
    f = sub.add_parser("finish")
    f.add_argument("id")
    f.add_argument("result", choices=["done", "failed"])
    f.add_argument("--receipt", required=True)
    for name in ("recover", "retry", "skip"):
        p = sub.add_parser(name)
        p.add_argument("id")
        p.add_argument("--reason", required=True)
    try:
        print(json.dumps(run(parser.parse_args()), ensure_ascii=True, indent=2))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=True), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
