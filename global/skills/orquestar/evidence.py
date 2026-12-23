"""Local per-attempt change evidence for Mission Control.

Stored under ORCHESTRA_HOME/changes, outside the repository. Never added to prompts,
receipts or exports, and no model calls. Capture is best effort: it must not change
the outcome of a task.

States. pendiente/sin confirmar (the write may be partial), aplicado and revertido
come from the executor that wrote the files. observado means the files changed while
an adapter or command was running, so authorship cannot be verified.
"""
import difflib
import hashlib
import json
import re
import stat
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import mission_state as state
import planificar as plan

MAX_FILE = 96000
MAX_LINES = 1500
MAX_SCOPE = 200
MAX_RECORDS = 200
MAX_BYTES = 20_000_000
MAX_DAYS = 30
TICKET = re.compile(r"[a-f0-9]{32}")
SECRET = re.compile(
    r"sk-[A-Za-z0-9_-]{16,}|gsk_[A-Za-z0-9]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
    r"|AIza[0-9A-Za-z_-]{20,}|AQ\.[A-Za-z0-9_-]{30,}|AKIA[0-9A-Z]{16}|xox[abprs]-[A-Za-z0-9-]{10,}")


def protected(name):
    """Name based rules shared with the web executor. Protected files are never read."""
    low = PurePosixPath(name).name.lower()
    return (not plan.safe_path(name) or name == "**"
            or any(part.startswith(".") or part.lower() in ("node_modules", "vendor", "credentials", "secrets")
                   for part in name.split("/"))
            or any(word in low for word in ("credential", "secret", "id_rsa", "id_ed25519", ".env"))
            or PurePosixPath(low).suffix in (".pem", ".key", ".pfx", ".p12", ".db", ".sqlite", ".kdbx"))


def folder(root):
    return state.home()/"changes"/state.digest(str(root))[:32]


def look(root, name):
    """None when absent, bytes when safe to keep, otherwise a marker without content."""
    p = root/name
    try:
        info = p.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return None
    mark = dict(size=info.st_size, mtime=info.st_mtime_ns)
    if protected(name) or not stat.S_ISREG(info.st_mode) or p.resolve() != p:
        return dict(skip="protegido", **mark)
    if info.st_size > MAX_FILE:
        return dict(skip="grande", **mark)
    return p.read_bytes()


def observe(root, writes):
    """Snapshot the declared write scope. Returns None when it cannot be enumerated."""
    if not writes or "**" in writes:
        return None
    names = set()
    for entry in writes:
        if not plan.safe_path(entry):
            return None
        if (root/entry).is_dir():
            found = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others",
                                    "--exclude-standard", "--", entry], capture_output=True, timeout=6, check=True)
            names.update(x for x in found.stdout.decode("utf8", "replace").split("\0") if x)
        else:
            names.add(entry)
        if len(names) > MAX_SCOPE:
            return None
    return {name: look(root, name) for name in sorted(names)}


def text(value):
    if value is None:
        return ""
    if b"\0" in value:
        return None
    try:
        return value.decode("utf8")
    except UnicodeDecodeError:
        return None


def describe(path, old, new, origin=None):
    action = "Renombrado" if origin else "Creado" if old is None else "Borrado" if new is None else "Modificado"
    row = dict(path=path, action=action, diff=[])
    if origin:
        row["from"] = origin
        return row
    markers = [v for v in (old, new) if isinstance(v, dict)]
    if markers or protected(path):
        row["note"] = ("Ruta protegida. No se guarda contenido." if protected(path) or
                       any(v["skip"] == "protegido" for v in markers) else
                       "Archivo demasiado grande. No se guarda contenido.")
        return row
    if any(v is not None and len(v) > MAX_FILE for v in (old, new)):
        row["note"] = "Archivo demasiado grande. No se guarda contenido."
        return row
    before, after = text(old), text(new)
    if before is None or after is None:
        size = lambda v: "no existía" if v is None else str(len(v))+" bytes"
        row["note"] = "Binario. " + size(old) + " → " + size(new) + "."
        return row
    if "PRIVATE KEY-----" in before + after:
        row["note"] = "Contiene una clave privada. No se guarda contenido."
        return row
    lines = list(difflib.unified_diff(before.splitlines(), after.splitlines(),
                 "antes/"+path if old is not None else "/dev/null",
                 "después/"+path if new is not None else "/dev/null", lineterm=""))
    if not lines and old != new:
        row["note"] = "Solo cambian los finales de línea o el salto final." if before or after else "Archivo vacío."
    row["diff"] = [SECRET.sub("[credencial omitida]", line[:2000]) for line in lines[:MAX_LINES]]
    if len(lines) > MAX_LINES:
        row["cut"] = True
    return row


def compare(before, after):
    """Real changes only. Identical delete and create pairs are reported as a rename."""
    names = sorted(set(before) | set(after))
    changed = [(n, before.get(n), after.get(n)) for n in names if before.get(n) != after.get(n)]
    removed = [(n, o) for n, o, new in changed if new is None and isinstance(o, bytes) and o]
    moved = {}
    for name, old, new in changed:
        if old is None and isinstance(new, bytes):
            source = next((n for n, data in removed if data == new and n not in moved.values()), None)
            if source:
                moved[name] = source
    return [describe(name, old, new, moved.get(name)) for name, old, new in changed if name not in moved.values()]


def read_index(directory):
    file = directory/"index.json"
    if file.is_symlink() or not file.is_file():
        return []
    try:
        return json.loads(file.read_bytes())
    except ValueError:
        return []


def prune(directory, rows):
    cutoff = time.time() - MAX_DAYS*86400
    kept, total = [], 0
    for row in reversed(rows):
        total += row["bytes"]
        if row["saved"] >= cutoff and len(kept) < MAX_RECORDS and total <= MAX_BYTES:
            kept.append(row)
    keep = {row["ticket"]+".json" for row in kept} | {"index.json"}
    for file in directory.glob("*.json"):
        if file.name not in keep:
            file.unlink(missing_ok=True)
    return kept[::-1]


def store(root, record):
    directory = folder(root)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    with state.lock(directory/"index.json"):
        rows = [r for r in read_index(directory) if r["ticket"] != record["ticket"]]
        file = directory/(record["ticket"]+".json")
        plan.atomic_json(file, record)
        summary = {k: record[k] for k in ("ticket", "task", "attempt", "start", "source", "state")}
        summary.update(files=[{k: f[k] for k in ("path", "action", "from") if k in f} for f in record["files"]],
                       bytes=file.stat().st_size, saved=record["saved"])
        plan.atomic_json(directory/"index.json", prune(directory, rows+[summary]))


def capture(root, task, ticket, source, before, after, status):
    """Save one attempt. Returns the record, or None if capture was not possible."""
    try:
        if not TICKET.fullmatch(ticket):
            return None
        start = next((e.get("at") for e in reversed(task.get("history") or []) if e.get("event") == "start"), None)
        record = dict(version=1, ticket=ticket, task=task["id"], attempt=task["attempts"], start=start,
                      source=source, state=status, saved=time.time(),
                      at=datetime.now(timezone.utc).isoformat(), files=compare(before, after))
        store(root, record)
        return record
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        return None


def settle(root, record, status):
    if record is None:
        return
    try:
        store(root, dict(record, state=status))
    except (OSError, ValueError, TypeError, KeyError):
        pass


def summaries(root):
    """Latest capture per task attempt, for the board. Matching uses the attempt start time."""
    out = {}
    try:
        for row in read_index(folder(root)):
            out[(row["task"], row["attempt"], row["start"])] = {
                k: row[k] for k in ("ticket", "source", "state", "files")}
    except (OSError, KeyError, TypeError):
        return {}
    return out


def attempts(root, task):
    """Every recorded start of this task, with its evidence or an explicit absence."""
    known = summaries(root)
    result = []
    for event in task.get("history") or []:
        if event.get("event") != "start":
            continue
        number, start = event.get("attempt"), event.get("at")
        row = dict(attempt=number, start=start, captured=False)
        found = known.get((task["id"], number, start))
        if found:
            try:
                data = json.loads(plan.specialists.read_safe(folder(root)/(found["ticket"]+".json"), 8_000_000))
                row.update(captured=True, source=data["source"], state=data["state"], files=data["files"])
            except (OSError, ValueError, KeyError):
                pass
        result.append(row)
    return result
