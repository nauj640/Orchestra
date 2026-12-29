"""Sector packs: text only. Install from Orchestra's tags, add to a project, create orders. No model calls."""
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile

import specialists
from mission_state import digest, home, lock
from planificar import atomic_json, require

REMOTE = "https://github.com/nauj640/Orchestra.git"  # no screen or request can change it
TAG = re.compile(r"pack-([a-z][a-z0-9]*)-(\d+\.\d+\.\d+)")
ID = re.compile(r"[a-z][a-z0-9]{0,30}")
SHORT = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
PART = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*(\.(json|md))?")
MAX_FILES, MAX_BYTES = 64, 1 << 20
ROOT = Path(__file__).resolve().parents[3]


def source():
    return os.environ.get("ORCHESTRA_PACKS_SOURCE") or REMOTE  # tests use a local repository


def number(version):
    found = re.match(r"(\d+)\.(\d+)\.(\d+)(?:-rc\.(\d+))?$", str(version))
    require(found, "Versión de pack no válida")
    return (*map(int, found.groups()[:3]), int(found[4]) if found[4] else 10 ** 6)


def orchestra_version():
    try:
        return (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return None


def files(folder):
    """Every file of a pack, refusing anything that is not small plain text."""
    folder = Path(folder)
    require(folder.is_dir() and not folder.is_symlink(), "El pack no existe")
    found, total = {}, 0
    for path in sorted(folder.rglob("*")):
        name = path.relative_to(folder).as_posix()
        require(not path.is_symlink(), "El pack contiene un enlace: " + name)
        require(all(PART.fullmatch(part) for part in name.split("/")), "Archivo no permitido en el pack: " + name)
        if path.is_dir():
            continue
        require(path.suffix in (".json", ".md"), "El pack solo puede tener texto: " + name)
        total += path.stat().st_size
        require(len(found) < MAX_FILES and total <= MAX_BYTES, "El pack es demasiado grande")
        found[name] = path.read_bytes().decode("utf-8")
    return found


def parse(found, name):
    require(name in found, "Falta " + name)
    try:
        return json.loads(found[name])
    except ValueError:
        raise ValueError("JSON no válido en el pack: " + name) from None


def text(value, limit=200):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit


def strings(value):
    return isinstance(value, list) and len(value) <= 20 and all(text(v, 2000) for v in value)


def load(folder):
    """Validate a pack completely and return everything about it."""
    found = files(folder)
    meta = parse(found, "pack.json")
    require(isinstance(meta, dict) and meta.get("formato") == 1, "Formato de pack no compatible")
    require(isinstance(meta.get("id"), str) and ID.fullmatch(meta["id"]) and meta["id"] not in ("con", "prn", "aux", "nul"),
            "Identificador de pack no válido")
    require(text(meta.get("nombre"), 60) and text(meta.get("descripcion"), 300), "Falta el nombre o la descripción")
    number(meta.get("version"))
    current = orchestra_version()
    require(current is None or number(meta.get("orchestra_minima")) <= number(current),
            "Este pack necesita una versión más nueva de Orchestra")
    for name in ("criterios.md", "LEEME.md"):
        require(name in found and found[name].strip(), "Falta " + name)

    roles = meta.get("agentes")
    require(isinstance(roles, dict) and 0 < len(roles) <= 12, "El pack no declara agentes")
    agents = {}
    with tempfile.TemporaryDirectory() as staging:  # the project's own rules decide what an agent may be
        folder_agents = Path(staging).resolve() / ".claude" / "agents"
        folder_agents.mkdir(parents=True)
        for short, role in roles.items():
            require(SHORT.fullmatch(short), "Nombre de agente no válido: " + short)
            name = meta["id"] + "-" + short
            require("agentes/" + name + ".md" in found, "Falta el agente " + name)
            content = found["agentes/" + name + ".md"]
            (folder_agents / (name + ".md")).write_bytes(content.encode())
            entry, _ = specialists.definition(folder_agents.parents[1], name, role)
            header, body = specialists.header_lines(content)
            require(not any(line.startswith("skills:") for line in header), "Un agente de pack no usa skills: " + name)
            require("Bash" not in " ".join(line for line in header if line.startswith("tools:")),
                    "Un agente de pack no puede ejecutar órdenes (Bash): " + name)
            require(not re.search(r"!(?:`|\[)|\$\{CLAUDE_PLUGIN_ROOT\}", body), "Instrucciones dinámicas en " + name)
            description = next(line.split(": ", 1)[1].strip('"') for line in header if line.startswith("description:"))
            agents[short] = dict(name=name, role=role, entry=entry, content=content, description=description)

    questions = parse(found, "preguntas.json")
    require(isinstance(questions, list) and len(questions) <= 12 and all(
        isinstance(q, dict) and SHORT.fullmatch(str(q.get("id"))) and text(q.get("pregunta")) and
        isinstance(q.get("ayuda", ""), str) for q in questions), "preguntas.json no válido")

    orders = {}
    for name in found:
        if not name.startswith("encargos/") or not name.endswith(".json"):
            continue
        order = parse(found, name)
        require(isinstance(order, dict) and text(order.get("nombre"), 60) and text(order.get("descripcion"), 300)
                and isinstance(order.get("tarjetas"), list) and 0 < len(order["tarjetas"]) <= 8,
                "Encargo no válido: " + name)
        seen = set()
        for card in order["tarjetas"]:
            require(isinstance(card, dict) and SHORT.fullmatch(str(card.get("id"))) and card["id"] not in seen
                    and card.get("agente") in agents and text(card.get("title"), 120)
                    and text(card.get("acceptance"), 2000) and strings(card.get("checks")) and card["checks"]
                    and all(strings(card.get(k, [])) for k in ("reads", "writes", "depends", "references"))
                    and set(card.get("depends", [])) | set(card.get("references", [])) <= seen,
                    "Tarjeta no válida en " + name)
            reviewer = agents[card["agente"]]["role"] == "code-reviewer"
            require(len(card.get("writes", [])) == (0 if reviewer else 1),
                    "Cada tarjeta escribe un archivo, y el revisor ninguno: " + name)
            require(all(SHORT.fullmatch(f.rsplit(".", 1)[0]) and f.rsplit(".", 1)[-1] in ("md", "html")
                        for f in card.get("reads", []) + card.get("writes", [])),
                    "Los encargos solo usan archivos .md o .html: " + name)
            seen.add(card["id"])
        orders[Path(name).stem] = order
    require(orders, "El pack no tiene encargos")
    return dict(id=meta["id"], version=meta["version"], nombre=meta["nombre"], descripcion=meta["descripcion"],
                agents=agents, questions=questions, orders=orders, files=found,
                confirm=digest({k: digest(v) for k, v in found.items()}))


def public(pack, full=False):
    """What the panel shows. With full, every file, so the person can read it before installing."""
    view = {k: pack[k] for k in ("id", "version", "nombre", "descripcion", "confirm", "questions")}
    view["agentes"] = [dict(name=a["name"], description=a["description"]) for a in pack["agents"].values()]
    view["encargos"] = [dict(id=i, nombre=o["nombre"], descripcion=o["descripcion"]) for i, o in pack["orders"].items()]
    if full:
        view["files"] = pack["files"]
    return view


def installed_folder(pack_id):
    require(isinstance(pack_id, str) and ID.fullmatch(pack_id), "Pack no válido")
    return home() / "packs" / pack_id


def installed():
    result, damaged = {}, []
    folder = home() / "packs"
    for path in sorted(folder.iterdir()) if folder.is_dir() else []:
        if not path.is_dir() or not ID.fullmatch(path.name):
            continue
        try:
            result[path.name] = load(path)
        except (OSError, ValueError, UnicodeError) as error:
            damaged.append(dict(id=path.name, error=str(error)[:200]))
    return result, damaged


def get(pack_id):
    path = installed_folder(pack_id)
    require(path.is_dir(), "Ese pack no está instalado")
    return load(path)


def git(*args):
    return subprocess.run(
        ["git", "-c", "core.autocrlf=false", "-c", "core.symlinks=false", "-c", "advice.detachedHead=false", *args],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120,
        env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout


def published():
    """Newest version of every pack, read from the tags."""
    best = {}
    for line in git("ls-remote", "--refs", "--tags", source(), "refs/tags/pack-*").splitlines():
        found = TAG.fullmatch(line.split()[1].removeprefix("refs/tags/"))
        if found and (found[1] not in best or number(found[2]) > number(best[found[1]])):
            best[found[1]] = found[2]
    return best


def delete(folder):
    if Path(folder).exists():
        for path in Path(folder).rglob("*"):
            if path.is_file() and not path.is_symlink():
                path.chmod(0o600)  # Git marks its objects read-only, which Windows enforces
        shutil.rmtree(folder, ignore_errors=True)


def fetch(pack_id, version, use):
    """Download one published version into a temporary folder and hand it to `use`."""
    installed_folder(pack_id)
    number(version)
    temp = Path(tempfile.mkdtemp(prefix="orchestra-pack-")).resolve()
    try:
        try:
            git("clone", "-q", "--depth", "1", "--branch", f"pack-{pack_id}-{version}", source(), str(temp / "repo"))
        except (OSError, subprocess.SubprocessError):
            raise ValueError("No se pudo descargar el pack. Comprueba la conexión.") from None
        folder = temp / "repo" / "packs" / pack_id
        pack = load(folder)
        require(pack["id"] == pack_id and pack["version"] == version, "El pack no coincide con la versión publicada")
        return use(folder, pack)
    finally:
        delete(temp)


def install_folder(folder, pack):
    """Replace the installed copy as a whole; a failure keeps the previous one."""
    target = installed_folder(pack["id"])
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with lock(target.parent / "packs"):
        partial = Path(tempfile.mkdtemp(prefix=".nuevo-", dir=target.parent))
        try:
            for name, content in pack["files"].items():
                (partial / name).parent.mkdir(parents=True, exist_ok=True)
                (partial / name).write_bytes(content.encode())
            old = target.parent / (".anterior-" + pack["id"])
            delete(old)
            if target.exists():
                os.replace(target, old)
            try:
                os.replace(partial, target)
            except OSError:
                if old.exists():
                    os.replace(old, target)
                raise
            delete(old)
        finally:
            delete(partial)


def listing():
    packs, damaged = installed()
    try:
        remote, offline = published(), False
    except (OSError, ValueError, subprocess.SubprocessError):
        remote, offline = {}, True
    rows = []
    for pack_id in sorted(set(packs) | set(remote)):
        row = public(packs[pack_id]) if pack_id in packs else dict(id=pack_id, nombre=pack_id.capitalize())
        row["instalado"] = pack_id in packs
        newer = pack_id in remote and (pack_id not in packs or number(remote[pack_id]) > number(packs[pack_id]["version"]))
        if newer:
            row["disponible"] = remote[pack_id]
        rows.append(row)
    return dict(packs=rows, damaged=damaged, offline=offline)


# ---- projects -------------------------------------------------------------

def record(root):
    path = root / ".ai" / "pack.json"
    try:
        data = json.loads(specialists.read_safe(path, 65536, missing=True) or b"{}")
        require(isinstance(data, dict) and isinstance(data.get("packs", {}), dict), "")
    except ValueError:
        raise ValueError("No se puede leer .ai/pack.json del proyecto") from None
    return data.get("packs", {})


def project_file(root, name):
    path = root / name
    specialists.safe_parent(path)
    specialists.safe_info(path)
    return path


def answered_in(have):
    return {q for data in have.values() for q in data.get("answered", [])}


def answers_text(pack, answers, known=()):
    """The pack's section of negocio.md, without what an earlier pack already asked and got answered."""
    require(isinstance(answers, dict), "Respuestas no válidas")
    lines = [f"## {pack['nombre']}", ""]
    for q in pack["questions"]:
        if q["id"] in known:
            continue
        value = answers.get(q["id"], "")
        require(isinstance(value, str) and len(value) <= 2000, "Respuesta demasiado larga")
        lines += [f"**{q['pregunta']}**", "", value.strip() or "_Sin rellenar._", ""]
    return "\n".join(lines)


def agent_path(root, name):
    return project_file(root, ".claude/agents/" + name + ".md")


def text_sha(data):
    """Same text, same mark: Git may have changed the line endings."""
    return specialists.sha(data.replace(b"\r\n", b"\n"))


def keep_lf(root):
    """Agents are approved byte for byte, so Git must not rewrite their line endings."""
    path = project_file(root, ".claude/agents/.gitattributes")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"*.md text eol=lf\n")


def add(root, pack_id, answers, confirm, asked=None):
    """One approval for every agent of the pack. An agent that already exists is never overwritten.

    `asked` collects the questions of packs added in the same step, so each is written once, even blank."""
    pack = get(pack_id)
    require(confirm == pack["confirm"], "El pack ha cambiado. Revisa su contenido y vuelve a confirmar.")
    before = specialists.read_registry(root)
    updated = dict(before)
    have = record(root)
    require(pack_id not in have, "Este proyecto ya tiene ese pack")
    names = specialists.discover_names(root)
    written, kept, hashes = [], [], {}
    for agent in pack["agents"].values():
        name = agent["name"]
        path = agent_path(root, name)
        if names.get(name) or path.exists():
            current = path.read_bytes() if path.is_file() else b""
            if current != agent["content"].encode():
                kept.append(name)
                continue
        else:
            written.append((path, agent["content"]))
        updated[name] = agent["entry"]
        hashes[name] = agent["entry"]["sha256"]
    require(len(updated) <= specialists.MAX_REGISTRY, "Demasiados agentes en el proyecto")
    brief = project_file(root, "negocio.md")
    old = brief.read_text(encoding="utf-8") if brief.exists() else "# Sobre el negocio\n"
    known = answered_in(have)
    section = answers_text(pack, answers, known | (asked or set()))
    if asked is not None:
        asked.update(q["id"] for q in pack["questions"])
    answered = sorted(q["id"] for q in pack["questions"]
                      if q["id"] not in known and str(answers.get(q["id"], "")).strip())
    keep_lf(root)
    for path, content in written:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode())
    if f"## {pack['nombre']}\n" not in old:
        brief.write_bytes((old.rstrip() + "\n\n" + section).encode())
    criteria = project_file(root, f"criterios-{pack_id}.md")
    mine = pack["files"]["criterios.md"].encode()
    if not criteria.exists():
        criteria.write_bytes(mine)
    elif text_sha(criteria.read_bytes()) != text_sha(mine):
        kept.append(criteria.name)
    specialists.write_registry(root, before, updated)
    have[pack_id] = dict(version=pack["version"], agents=hashes, criteria=text_sha(mine), answered=answered)
    (root / ".ai").mkdir(exist_ok=True)
    atomic_json(project_file(root, ".ai/pack.json"), dict(packs=have))
    return dict(added=sorted(hashes), kept=kept)


def update_project(root, pack_id, confirm=None):
    """Replace the agents the person has not edited. Without confirm it only says what would change."""
    pack = get(pack_id)
    have = record(root)
    require(pack_id in have, "El proyecto no tiene ese pack")
    before = specialists.read_registry(root)
    updated, hashes = dict(before), dict(have[pack_id]["agents"])
    changes, kept = [], []
    for agent in pack["agents"].values():
        name, path = agent["name"], agent_path(root, agent["name"])
        current = specialists.sha(path.read_bytes()) if path.is_file() else None
        if current == agent["entry"]["sha256"]:
            continue
        if current != hashes.get(name):  # edited, removed or never added by this pack
            kept.append(name)
            continue
        changes.append((path, agent["content"]))
        updated[name], hashes[name] = agent["entry"], agent["entry"]["sha256"]
    criteria = project_file(root, f"criterios-{pack_id}.md")
    mine = pack["files"]["criterios.md"].encode()
    recorded = have[pack_id].get("criteria")
    current = text_sha(criteria.read_bytes()) if criteria.is_file() else None
    if current != text_sha(mine):
        if current in (None, recorded):
            changes.append((criteria, pack["files"]["criterios.md"]))
            recorded = text_sha(mine)
        else:
            kept.append(criteria.name)
    else:
        recorded = current
    names = [p.name if p == criteria else p.stem for p, _ in changes]
    view = dict(changes=names, kept=kept, version=pack["version"], confirm=pack["confirm"])
    if confirm is None:
        return view
    require(confirm == pack["confirm"], "El pack ha cambiado. Vuelve a revisar.")
    keep_lf(root)
    for path, content in changes:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode())
    specialists.write_registry(root, before, updated)
    have[pack_id] = dict(have[pack_id], version=pack["version"], agents=hashes, criteria=recorded)
    atomic_json(project_file(root, ".ai/pack.json"), dict(packs=have))
    return view


def project(root):
    """The packs of a project and the orders that can be asked for."""
    packs, _ = installed()
    result = []
    have = record(root)
    for pack_id, data in have.items():
        pack = packs.get(pack_id)
        result.append(dict(id=pack_id, version=data.get("version"), nombre=pack["nombre"] if pack else pack_id,
                           instalado=bool(pack), encargos=public(pack)["encargos"] if pack else [],
                           actualizable=bool(pack) and pack["version"] != data.get("version")))
    return result


def order_rows(root, pack_id, order_id, brief, also=()):
    """Create the order's folder and return the panel's draft cards plus the agent of each one."""
    pack = get(pack_id)
    have = record(root)
    require(pack_id in have, "El proyecto no tiene ese pack")
    require(isinstance(also, (list, tuple)) and len(also) <= 8 and all(
        isinstance(i, str) and ID.fullmatch(i) and i in have and i != pack_id for i in also),
        "Solo se puede revisar con los criterios de otro pack del proyecto")
    extra = [f"criterios-{i}.md" for i in dict.fromkeys(also)]
    for name in extra:
        require(project_file(root, name).is_file(), "Falta " + name + " en el proyecto")
    order = pack["orders"].get(order_id)
    require(order, "Encargo no disponible")
    require(isinstance(brief, str) and brief.strip() and len(brief) <= 8000, "Describe qué necesitas")
    approved = specialists.catalog(root)
    for card in order["tarjetas"]:
        name = pack["agents"][card["agente"]]["name"]
        require(approved.get(name, {}).get("valid") and approved[name]["role"] == pack["agents"][card["agente"]]["role"],
                "El agente " + name + " no está aprobado en este proyecto")
    base = project_file(root, "entregas")
    base.mkdir(exist_ok=True)
    number_ = 1
    while (base / f"{order_id}-{number_}").exists():
        number_ += 1
    folder = f"entregas/{order_id}-{number_}"
    project_file(root, folder).mkdir()
    project_file(root, folder + "/encargo.md").write_bytes(("# Encargo\n\n" + brief.strip() + "\n").encode())
    token = secrets.token_hex(3)
    ids = {card["id"]: f"P{token}-{card['id']}"[:64] for card in order["tarjetas"]}
    shared = ["negocio.md", folder + "/encargo.md"]
    rows, agents = [], {}
    for card in order["tarjetas"]:
        agent = pack["agents"][card["agente"]]
        reads = shared + [folder + "/" + f for f in card.get("reads", [])]
        acceptance = card["acceptance"]
        if agent["role"] == "code-reviewer":
            reads += [f"criterios-{pack_id}.md", *extra]
            if extra:
                acceptance += " Aplica también todas las reglas de " + " y ".join(extra) + "."
        rows.append(dict(id=ids[card["id"]], title=card["title"], acceptance=acceptance, agent=agent["role"],
                         references=[ids[i] for i in card.get("references", [])],
                         depends=[ids[i] for i in card.get("depends", [])], reads=reads,
                         writes=[folder + "/" + f for f in card.get("writes", [])], checks=card["checks"]))
        agents[ids[card["id"]]] = dict(specialist=agent["name"], specialist_pin=specialists.pin(approved[agent["name"]]))
    return rows, agents, folder


def action(cmd, root_of):
    """The panel's /api/packs. root_of(key) gives a managed project's folder."""
    op = cmd.get("op")
    if op == "list":
        return listing()
    if op == "installed":
        return dict(packs=[public(pack) for pack in installed()[0].values()])
    if op == "show":
        if cmd.get("version"):
            return fetch(cmd.get("id"), cmd["version"], lambda _, pack: public(pack, True))
        return public(get(cmd.get("id")), True)
    if op == "install":
        def apply(folder, pack):
            require(cmd.get("confirm") == pack["confirm"], "El pack ha cambiado. Vuelve a revisarlo.")
            install_folder(folder, pack)
            return public(pack)
        return fetch(cmd.get("id"), cmd.get("version"), apply)
    if op == "remove":
        folder = installed_folder(cmd.get("id"))
        require(folder.is_dir(), "Ese pack no está instalado")
        delete(folder)
        return {}
    root = root_of(cmd.get("project"))
    with lock(root / ".ai" / "pack.json"):
        if op == "project":
            return dict(packs=project(root), answered=sorted(answered_in(record(root))))
        if op == "add":
            return add(root, cmd.get("id"), cmd.get("answers", {}), cmd.get("confirm"))
        if op == "update":
            return update_project(root, cmd.get("id"), cmd.get("confirm"))
    raise ValueError("Orden desconocida")
