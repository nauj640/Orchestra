"""Shared Mission Control invariants. No network, model calls or execution."""
import hashlib
import json
import os
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def home():
    return Path(os.environ.get("ORCHESTRA_HOME") or Path.home()/".orchestra")


@contextmanager
def lock(path):
    # OS releases a dead writer's lock. Never remove the inode while waiters exist.
    key = digest(os.path.normcase(str(Path(path).resolve())))
    directory = Path(tempfile.gettempdir()) / ("orchestra-" + digest(str(Path.home()))[:16])
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink() or (hasattr(os, "getuid") and directory.stat().st_uid != os.getuid()):
        raise ValueError("Unsafe lock directory")
    with (directory/key).open("a+b") as f:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
        yield


def pins(task, tasks):
    return {i: digest([tasks[i].get(k) for k in
                       ("title", "acceptance", "reads", "writes", "attempts", "status", "receipt")])
            for i in task.get("references", [])}


def stale(task, tasks):
    return "reference_pins" in task and task["reference_pins"] != pins(task, tasks)


def guard(task, tasks):
    if task.get("agent") == "code-reviewer":
        for i in task.get("references", []):
            if tasks[i]["status"] != "DONE" or stale(tasks[i], tasks):
                raise ValueError(f"{i}: QA requiere evidencia vigente y tarea terminada")


def audit(meta, action, ids, actor, **details):
    meta.setdefault("events", []).append(dict(at=datetime.now(timezone.utc).isoformat(),
        action=action, ids=ids, actor=actor, **details))


def paused(path, doc):
    return doc.get("mission", {}).get("paused") or ((home()/"paused").exists() or (home()/"freeze-running").exists()) and (
        home()/"projects.json").is_file() and any(
            Path(v["root"])/".ai"/"tareas.json" == Path(path).resolve()
            for v in json.loads((home()/"projects.json").read_bytes()).values())
