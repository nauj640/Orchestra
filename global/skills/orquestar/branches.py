"""Branches of a registered repository, read from git. Never checks out or edits files; no model calls."""
import json
import os
import re
import subprocess
from pathlib import Path

import engines
from planificar import require

MAX_BRANCHES = 30
MAX_FILES = 40
MAX_COMMITS = 100
_compared = {}


def git(root, *args, timeout=10, **options):
    # No optional locks: looking must not get in the way of someone working in that folder.
    return subprocess.run(["git", "-C", str(root), "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
                          capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout, **options)


def text(root, *args):
    result = git(root, *args)
    require(result.returncode == 0, "Git no pudo leer el repositorio")
    return result.stdout.decode("utf-8", "replace")


def refs(root):
    """Local and remote branches by name."""
    remotes = sorted(text(root, "remote").split(), key=len, reverse=True)
    form = "%00".join(("%(refname)", "%(objectname)", "%(committerdate:unix)", "%(authorname)", "%(symref)",
                       "%(subject)"))
    found = {}
    for line in text(root, "for-each-ref", "--format=" + form, "refs/heads", "refs/remotes").splitlines():
        ref, sha, date, author, symref, subject = line.split("\0", 5)
        if symref:
            continue
        if ref.startswith("refs/heads/"):
            side, name = "local", ref[len("refs/heads/"):]
        else:
            rest = ref[len("refs/remotes/"):]
            prefix = next((r + "/" for r in remotes if rest.startswith(r + "/")), None)
            if not prefix:
                continue
            side, name = "remote", rest[len(prefix):]
        entry = found.setdefault(name, dict(name=name, local=None, remote=None))
        # With several remotes, origin wins.
        if side == "local" or not entry["remote"] or ref.startswith("refs/remotes/origin/"):
            entry[side] = dict(sha=sha, date=int(date or 0), author=author, subject=subject[:200],
                               ref=name if side == "local" else rest)
    return found


def base_name(root, found, current):
    head = git(root, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
    default = head.stdout.decode("utf-8", "replace").strip().removeprefix("refs/remotes/origin/")
    return next((n for n in (default, "main", "master", current) if n in found), None)


def counts(root, left, right):
    """Commits only in left, and only in right."""
    result = git(root, "rev-list", "--left-right", "--count", left + "..." + right)
    return tuple(map(int, result.stdout.split())) if result.returncode == 0 else (0, 0)


def compare(root, base, sha):
    key = (str(root), base, sha)
    if key not in _compared:
        behind, ahead = counts(root, base, sha)
        diff = git(root, "diff", "--name-status", "--no-renames", "-z", base + "..." + sha)
        parts = diff.stdout.decode("utf-8", "replace").split("\0") if diff.returncode == 0 else []
        files = [dict(status=status, path=path) for status, path in zip(parts[::2], parts[1::2]) if status]
        if len(_compared) > 500:
            _compared.clear()
        _compared[key] = dict(ahead=ahead, behind=behind, files=files[:MAX_FILES], file_count=len(files))
    return _compared[key]


def worktrees(root):
    """Folders where a branch is checked out, the registered one included."""
    result = {}
    for block in text(root, "worktree", "list", "--porcelain").split("\n\n"):
        fields = dict(line.partition(" ")[::2] for line in block.splitlines())
        if fields.get("branch", "").startswith("refs/heads/") and Path(fields.get("worktree", "")).is_dir():
            result[fields["branch"][len("refs/heads/"):]] = Path(fields["worktree"])
    return result


def unsaved(folder):
    result = git(folder, "status", "--porcelain", "--no-renames", "-z", "--untracked-files=normal")
    if result.returncode != 0:
        return []
    return [entry[3:] for entry in result.stdout.decode("utf-8", "replace").split("\0") if entry]


def cards(folder):
    """Cards of another folder's local plan, so it does not need to be registered.

    Returns the first MAX_FILES, drafts included and unfinished ones first, and how many there are.
    """
    path = folder / ".ai" / "tareas.json"
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 4_000_000:
            return None, 0
        doc = json.loads(path.read_text(encoding="utf-8"))
        # A card that has not been approved yet lives apart from the plan.
        found = [(t, str(t["status"])) for t in doc["tasks"]]
        found += [(t, "DRAFT") for t in doc.get("mission", {}).get("drafts", {}).values()]
        found.sort(key=lambda pair: pair[1] in ("DONE", "SKIPPED"))
        return [dict(id=str(t["id"])[:64], title=str(t.get("title", ""))[:120], status=status[:16])
                for t, status in found[:MAX_FILES]], len(found)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None, 0


def layout(commits):
    """Give each commit (newest first) a lane and a color, and each row the [from, to, color] lines that cross it."""
    lanes, colors = [], []  # The commit each lane is heading to below the current row, and the color of its line.
    drawn = 0

    def start():
        nonlocal drawn
        if None not in lanes:
            lanes.append(None)
            colors.append(0)
        lane = lanes.index(None)
        colors[lane], drawn = drawn, drawn + 1
        return lane

    width = 1
    for commit in commits:
        before = list(zip(lanes, colors))
        mine = [i for i, sha in enumerate(lanes) if sha == commit["sha"]]
        lane = mine[0] if mine else start()
        color = colors[lane]
        for i in mine:
            lanes[i] = None
        top = [[i, lane if sha == commit["sha"] else i, c] for i, (sha, c) in enumerate(before) if sha]
        passing = [[i, i, c] for i, (sha, c) in enumerate(before) if sha and sha != commit["sha"]]
        out = []
        for n, parent in enumerate(commit["parents"]):
            # The first parent goes straight down; a merged one joins the lane already heading to it.
            if not n:
                target = lane
            elif parent in lanes:
                target = lanes.index(parent)
            else:
                target = start()
            lanes[target] = parent
            out.append([lane, target, colors[target]])
        commit.update(lane=lane, color=color, top=top,
                      bottom=passing + [line for line in out if line not in passing],
                      below=[[i, colors[i]] for i, sha in enumerate(lanes) if sha])
        width = max(width, len(lanes))
    return width


def history(root, found, current, rows):
    """Recent commits of every branch as a graph, with a row on top for each folder with unsaved files."""
    form = "%x00".join(("%H", "%P", "%ct", "%an", "%s"))
    log = git(root, "log", "--date-order", "--max-count=" + str(MAX_COMMITS), "--format=" + form,
              "--branches", "--remotes", "HEAD")
    commits = []
    for line in log.stdout.decode("utf-8", "replace").splitlines() if log.returncode == 0 else []:
        sha, parents, date, author, subject = line.split("\0", 4)
        commits.append(dict(sha=sha, parents=parents.split(), date=int(date), author=author,
                            subject=subject[:200], refs=[], head=False, unsaved=False))
    by_sha = {c["sha"]: c for c in commits}
    head = git(root, "rev-parse", "--verify", "--quiet", "HEAD").stdout.decode().strip()
    if head in by_sha:
        by_sha[head]["head"] = True
    for name, entry in found.items():
        local, remote = entry["local"], entry["remote"]
        synced = bool(local and remote and local["sha"] == remote["sha"])
        if local and local["sha"] in by_sha:
            by_sha[local["sha"]]["refs"].append(dict(name=name, kind="branch", branch=name, synced=synced))
        if remote and not synced and remote["sha"] in by_sha:
            by_sha[remote["sha"]]["refs"].append(dict(name=remote["ref"], kind="remote", branch=name, synced=False))
    tags = git(root, "for-each-ref", "--format=%(refname:short)%00%(objectname)%00%(*objectname)", "refs/tags")
    for line in tags.stdout.decode("utf-8", "replace").splitlines():
        name, sha, peeled = line.split("\0")
        if (peeled or sha) in by_sha:
            by_sha[peeled or sha]["refs"].append(dict(name=name, kind="tag", branch=None, synced=False))
    for commit in commits:
        commit["refs"].sort(key=lambda r: (r["branch"] != current, r["kind"], r["name"]))
    pending = [dict(sha="unsaved:" + row["name"], parents=[found[row["name"]]["local"]["sha"]], date=None, author="",
                    subject="Cambios sin guardar · " + str(row["unsaved_count"]), head=False, unsaved=True,
                    refs=[dict(name=row["name"], kind="branch", branch=row["name"], synced=False)])
               for row in rows if row["unsaved_count"] and found[row["name"]]["local"]]
    commits[:0] = pending
    return dict(commits=commits, width=layout(commits), limited=len(commits) - len(pending) == MAX_COMMITS)


def files_of(root, sha):
    """Files a commit changed against its first parent."""
    require(isinstance(sha, str) and re.fullmatch("[0-9a-f]{40,64}", sha), "Commit inválido")
    result = git(root, "log", "-1", "-m", "--first-parent", "--name-status", "--no-renames", "-z", "--format=", sha)
    require(result.returncode == 0, "No se encontró el commit")
    parts = [p.lstrip("\n") for p in result.stdout.decode("utf-8", "replace").split("\0")]
    parts = [p for p in parts if p]
    files = [dict(status=status, path=path) for status, path in zip(parts[::2], parts[1::2])]
    return dict(files=files[:MAX_FILES], file_count=len(files))


def snapshot(root):
    found = refs(root)
    head = git(root, "symbolic-ref", "--quiet", "--short", "HEAD")
    current = head.stdout.decode("utf-8", "replace").strip()
    base = base_name(root, found, current)
    open_in = worktrees(root)

    def newest(entry):
        return max((x for x in (entry["local"], entry["remote"]) if x), key=lambda x: x["date"])

    base_sha = newest(found[base])["sha"] if base else None
    ordered = sorted(found.values(), key=lambda e: (e["name"] != current, e["name"] != base, -newest(e)["date"]))
    rows = []
    for entry in ordered[:MAX_BRANCHES]:
        name, local, remote = entry["name"], entry["local"], entry["remote"]
        # Show your own copy unless the remote one is strictly newer.
        unpulled, unpushed = counts(root, remote["sha"], local["sha"]) if local and remote else (0, 0)
        tip = remote if not local or (unpulled and not unpushed) else local
        row = dict(name=name, sha=tip["sha"][:8], date=tip["date"], author=tip["author"], subject=tip["subject"],
                   current=name == current, base=name == base, local=bool(local), remote=bool(remote),
                   unpushed=unpushed, unpulled=unpulled, ahead=0, behind=0, files=[], file_count=0,
                   folder=None, unsaved=[], unsaved_count=0, cards=None, card_count=0)
        if base_sha and name != base:
            row.update(compare(root, base_sha, tip["sha"]))
        folder = open_in.get(name)
        if folder:
            changed = unsaved(folder)
            row.update(unsaved=changed[:MAX_FILES], unsaved_count=len(changed))
            if folder.resolve() != root:
                shown, total = cards(folder)
                row.update(folder=str(folder), cards=shown, card_count=total)
        rows.append(row)
    graph = history(root, found, current, rows)
    fetch_head = Path(text(root, "rev-parse", "--git-path", "FETCH_HEAD").strip())
    fetch_head = fetch_head if fetch_head.is_absolute() else root / fetch_head
    return dict(base=base, current=current, branches=rows, graph=graph, hidden=max(0, len(found) - len(rows)),
                has_remote=bool(text(root, "remote").strip()),
                fetched=int(fetch_head.stat().st_mtime) if fetch_head.is_file() else None)


def fetch(root):
    """Update the remote-tracking branches with this computer's own git access. Never merges or switches."""
    require(engines.settings()["active"] != "privado", "El perfil privado no permite conectar con el remoto")
    require(text(root, "remote").strip(), "Este repositorio no tiene remoto")
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    try:
        # A new session has no terminal, so a missing credential fails instead of waiting for input.
        result = git(root, "-c", "gc.auto=0", "-c", "maintenance.auto=false", "fetch", "--all", "--prune",
                     "--no-tags", "--no-recurse-submodules", "--quiet", timeout=60, env=env, start_new_session=True)
    except subprocess.TimeoutExpired:
        result = None
    require(result and result.returncode == 0,
            "No se pudo traer del remoto. Comprueba la conexión y el acceso de git en este equipo.")
