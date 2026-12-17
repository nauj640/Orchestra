#!/usr/bin/env python3
"""Deterministic task ledger. One coordinator writer; opt-in direct checks."""
import argparse
import json
import os
import re
import shlex
import stat
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import routing
import analytics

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
        require(isinstance(t.get("complexity","standard"),str) and t.get("complexity","standard") in routing.LEVELS, f"{i}: invalid complexity")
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
    dependency_waves(tasks)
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


def dependency_waves(tasks):
    """Stable topological layers without recursive traversal."""
    rank = {i: n for n, i in enumerate(tasks)}
    remaining = {i: len(t["depends"]) for i, t in tasks.items()}
    successors = {i: [] for i in tasks}
    for i, t in tasks.items():
        for d in t["depends"]:
            require(d in tasks, f"{i}: missing dependency")
            successors[d].append(i)
    frontier = [i for i in tasks if not remaining[i]]
    waves, count = [], 0
    while frontier:
        waves.append(frontier)
        count += len(frontier)
        following = []
        for i in frontier:
            for child in successors[i]:
                remaining[child] -= 1
                if remaining[child] == 0:
                    following.append(child)
        frontier = sorted(following, key=rank.__getitem__)
    require(count == len(tasks), "circular dependency: " + ", ".join(sorted(i for i, n in remaining.items() if n)))
    return waves


def effective_states(tasks, waves=None):
    """Resolve each task once, in dependency order."""
    states = {}
    for wave in dependency_waves(tasks) if waves is None else waves:
        for i in wave:
            t = tasks[i]
            state = t["status"]
            if state == "PENDING" and any(states[d] in {"FAILED", "SKIPPED", "BLOCKED"} for d in t["depends"]):
                state = "BLOCKED"
            states[i] = state
    return states


def effective(tasks, i):
    return effective_states(tasks)[i]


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


def context_packet(doc, tasks, t, policy):
    packet={"source":doc["source"],"task":{k:t[k] for k in ("id","title","agent","reads","writes","acceptance","checks","attempts")},
            "route":routing.recommend(t,policy),"dependencies":[],
            "rules":["Read relevant approved source and original files; summaries are not proof.",
                     "Only authorized paths and checks; do not mutate task ledger.",
                     "Return actual evidence, unknowns and blockers; no unapproved external calls."]}
    for dep in t["depends"]:
        d=tasks[dep]; r=d.get("receipt",{})
        summary=r.get("summary","")
        packet["dependencies"].append({"id":dep,"status":d["status"],"summary":summary[:1200],
                                        "summary_truncated":len(summary)>1200,
                                        "checks":[{"name":c["name"],"exit_code":c["exit_code"]} for c in r.get("checks",[])]})
    return packet


def record_packet(packet, policy):
    if analytics.enabled(policy):
        analytics.record(Path.cwd(),"context",packet["route"]["model"] or "declared",
                         len(json.dumps(packet,ensure_ascii=True,indent=2).encode("utf-8"))+1)


def reserve(tasks, ids, parallel, attempts, now):
    require(ids and len(set(ids)) == len(ids), "duplicate or empty reservation")
    allowed = next_wave(tasks, parallel, attempts)
    require(all(i in allowed for i in ids), f"not in available wave: {allowed}")
    for i in ids:
        t = tasks[i]
        t["status"] = "RUNNING"
        t["attempts"] += 1
        t["history"].append({"at": now, "event": "start", "attempt": t["attempts"]})


def close_task(task, receipt, passed, now):
    require(task["status"] == "RUNNING", "task is not running")
    check_receipt(task, receipt, passed)
    task["status"] = "DONE" if passed else "FAILED"
    task["receipt"] = receipt
    task["history"].append({"at": now, "event": task["status"], "receipt": receipt})


def finish_batch(tasks, done, failed, now):
    seen = set()
    for passed, files in ((True, done), (False, failed)):
        for path in files:
            receipt = json.loads(Path(path).read_text(encoding="utf-8"))
            require(isinstance(receipt, dict), "receipt required")
            i = receipt.get("task_id")
            require(isinstance(i,str) and i in tasks and i not in seen, "unknown or duplicate receipt")
            seen.add(i)
            close_task(tasks[i], receipt, passed, now)
    require(seen, "no receipts supplied")
    return sorted(seen)


def direct_command(task, policy):
    # Command text in the ledger is NOT an authorization. Match a separate,
    # user-approved exact argv in policy; no shell, globs or interpolation.
    approved = policy.get("direct_checks", [])
    require(isinstance(approved,list) and all(isinstance(a,list) and a and
            all(string(x) and "\x00" not in x for x in a) for a in approved),
            "invalid direct_checks policy")
    require(task["agent"] == "tester" and not task["writes"] and
            task.get("complexity","standard") != "complex" and len(task["checks"]) == 1,
            "direct check requires a single-command read-only non-complex tester")
    matches = [a for a in approved if shlex.join(a) == task["checks"][0]]
    require(len(matches) == 1, "check not explicitly authorized in direct_checks")
    argv = matches[0].copy()
    if argv[0] in {"python","python3"}:
        argv[0] = sys.executable
    return argv


def verify_direct(path, doc, tasks, task, policy, parallel, attempts, now):
    require(not path.is_symlink() and not path.parent.is_symlink(), "unsafe ledger")
    argv = direct_command(task, policy)
    reserve(tasks, [task["id"]], parallel, attempts, now)
    directory = Path.cwd()/".ai"/"contexto"/"checks"
    for p in (directory.parent.parent, directory.parent, directory):
        p.mkdir(mode=0o700, exist_ok=True)
        require(stat.S_ISDIR(p.lstat().st_mode), "unsafe check evidence directory")
    validate(doc)
    atomic_json(path,doc)  # interruption leaves a recoverable RUNNING reservation
    reserved = path.read_bytes()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    log = directory/f'{task["id"]}-{task["attempts"]}-{stamp}.log'
    with os.fdopen(os.open(log,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f:
        try:
            result = subprocess.run(argv,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,
                                    timeout=120,check=False,shell=False)
            code, detail = result.returncode, "exit code from process"
        except subprocess.TimeoutExpired:
            code, detail = 124, "timeout (120s); no successful completion"
        except OSError as exc:
            code, detail = 127, "launch failed; no process result"
            f.write(str(exc).encode("utf-8",errors="replace"))
    require(path.read_bytes()==reserved, "ledger changed during check; inspect and recover")
    evidence = f'{log.relative_to(Path.cwd()).as_posix()}; {detail}'
    receipt = {"task_id":task["id"],"summary":"Direct check: "+detail,
               "checks":[{"name":task["checks"][0],"exit_code":code,"evidence":evidence}]}
    close_task(task, receipt, code==0, datetime.now(timezone.utc).isoformat())
    validate(doc)
    atomic_json(path,doc)
    return {"id":task["id"],"status":task["status"],"receipt":receipt,
            "next":next_wave(tasks,parallel,attempts)}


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
    if action in {"route","context","evidence"}:
        require(args.id in tasks, "unknown task")
        t=tasks[args.id]
        if action=="route":
            return {"id":args.id,**routing.recommend(t,policy)}
        if action=="evidence":
            return {"id":args.id,"status":t["status"],"receipt":t.get("receipt")}
        require(t["status"]=="RUNNING","reserve task using start before building context")
        packet = context_packet(doc,tasks,t,policy)
        record_packet(packet,policy)
        return packet
    if action == "validate":
        return {"valid": True, "tasks": len(tasks)}
    if action == "next":
        return {"next": next_wave(tasks, parallel, attempts)}
    if action in {"status", "report"}:
        states = effective_states(tasks)
        rows = [{"id": i, "title": t["title"], "status": states[i], "attempts": t["attempts"]} for i, t in tasks.items()]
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
    if action in {"start","dispatch"}:
        reserve(tasks,args.ids,parallel,attempts,now)
        if action == "dispatch":
            packets = [context_packet(doc,tasks,tasks[i],policy) for i in args.ids]
            analytics.enabled(policy)  # validate before persisting
            validate(doc)
            atomic_json(path,doc)
            for packet in packets:
                record_packet(packet,policy)
            return {"reserved":args.ids,"packets":packets}
    elif action == "finish-batch":
        closed = finish_batch(tasks,args.done,args.failed,now)
        validate(doc)
        atomic_json(path,doc)
        return {"closed":closed,"next":next_wave(tasks,parallel,attempts)}
    elif action == "verify":
        require(not policy_path.is_symlink() and not policy_path.parent.is_symlink(), "unsafe policy")
        require(args.id in tasks, "unknown task")
        return verify_direct(path,doc,tasks,tasks[args.id],policy,parallel,attempts,now)
    else:
        require(args.id in tasks, "unknown task")
        t = tasks[args.id]
        if action == "finish":
            receipt = json.loads(Path(args.receipt).read_text(encoding="utf-8"))
            close_task(t,receipt,args.result=="done",now)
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
    for name in ("route","context","evidence"):
        sub.add_parser(name).add_argument("id")
    for name in ("start","dispatch"):
        sub.add_parser(name).add_argument("ids", nargs="+")
    batch = sub.add_parser("finish-batch")
    batch.add_argument("--done",nargs="+",default=[])
    batch.add_argument("--failed",nargs="+",default=[])
    sub.add_parser("verify").add_argument("id")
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
