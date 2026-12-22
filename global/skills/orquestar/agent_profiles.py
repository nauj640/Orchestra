"""Local Claude agent previews. No model invocation, credential access or skill execution."""
import importlib.util
import json
import os
from pathlib import Path
import re
import stat

import specialists as safe

_spec = importlib.util.spec_from_file_location(
    "orchestra_creator", Path(__file__).resolve().parents[1] / "crear-agente/crear_agente.py")
creator = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(creator)
NAME = re.compile(r"[a-z][a-z0-9_-]{0,63}")
MAX_BYTES = 128 * 1024
MAX_SELECTION = 8


def scan(root):
    """Only direct, unambiguous Claude skills. Never send local file contents to the browser."""
    user = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    choices, warnings = {}, []
    for source, folder in (("Proyecto", root / ".claude/skills"), ("Personal", user / "skills")):
        try:
            safe.require(folder.is_absolute() and ".." not in folder.parts, "Ruta de skills inválida")
            safe.safe_parent(folder)
            info = safe.safe_info(folder)
            if info is None:
                continue
            safe.require(stat.S_ISDIR(info.st_mode), "Ruta inválida")
            for index, child in enumerate(folder.iterdir()):
                safe.require(index < 512, "Demasiadas entradas")
                if not NAME.fullmatch(child.name):
                    continue
                try:
                    data = safe.read_safe(child / "SKILL.md", MAX_BYTES, missing=True)
                    if not data:
                        continue
                    header, _ = safe.header_lines(data.decode("utf-8-sig"))
                    names = [line.split(":", 1)[1].strip().strip("\"'") for line in header
                             if re.match(r"^name\s*:", line)]
                    allowed = not any("disable-model-invocation" in line and
                                      not re.fullmatch(r"disable-model-invocation:\s*false\s*", line)
                                      for line in header)
                    if names != [child.name] or not allowed or any(
                            re.match(r"^(hooks|context|agent)\s*:", line) for line in header):
                        raise ValueError("Skill incompatible")
                    choices.setdefault(child.name, []).append(dict(
                        name=child.name, source=source, size=len(data), digest=safe.sha(data)))
                except (ValueError, OSError):
                    choices.setdefault(child.name, [])
                    choices[child.name].append(None)
        except (ValueError, OSError):
            warnings.append(source + " · no se pudo completar el catálogo")
            return [], warnings
    items = []
    for name, entries in sorted(choices.items()):
        if len(entries) == 1 and entries[0]:
            items.append(entries[0])
        else:
            warnings.append(name + " · duplicada, incompatible o no disponible")
    return items, warnings


def action(root, cmd):
    skills, warnings = scan(root)
    if cmd["op"] == "agents-list":
        roles = {key:dict(model=v[0], tools=creator.HERRAMIENTAS[v[1]])
                 for key,v in creator.ROLES.items() if key in creator.BASE_ROLES}
        return dict(skills=skills, warnings=warnings, roles=roles, models=creator.MODELOS)
    safe.require(cmd["op"] in ("agents-preview", "agents-create"), "Operación inválida")
    profile = cmd["profile"]
    safe.require(isinstance(profile, dict) and set(profile)=={"name","role","model","skills"},
                 "Perfil no válido")
    name, role = profile["name"], profile["role"]
    safe.require(safe.valid_name(name) and role in creator.BASE_ROLES, "Nombre o rol no válido")
    selected = profile["skills"]
    safe.require(isinstance(selected, dict) and len(selected)<=MAX_SELECTION, "Máximo ocho skills")
    available = {s["name"]:s for s in skills}
    preload, demand, pins = [], [], {}
    for skill, mode in sorted(selected.items()):
        safe.require(skill in available and mode in ("preload","demand"), "Skill no disponible o modo inválido")
        pins[skill] = available[skill]
        (preload if mode=="preload" else demand).append(skill)
    content = creator.generar(name,role,profile["model"])
    if preload:
        content = content.replace("\n---\n", "\nskills: "+json.dumps(preload)+"\n---\n",1)
    if demand:
        content += "\nConsulta solo si procede y con los permisos disponibles. Si falta acceso, avisa.\n"
        for skill in demand:
            prefix = ".claude" if pins[skill]["source"]=="Proyecto" else "${CLAUDE_CONFIG_DIR:-~/.claude}"
            content += f"- {skill} · {prefix}/skills/{skill}/SKILL.md\n"
    target = creator.destino(root,name)
    creator.comprobar_colision(target,name)
    digest = safe.sha(safe.canonical([str(target),content,pins]))
    if cmd["op"]=="agents-create":
        safe.require(cmd.get("confirm")==digest, "El perfil o sus skills han cambiado. Repite la vista previa.")
        creator.guardar(target,content,name)
        return dict(created=str(target.relative_to(root)), role=creator.BASE_ROLES[role])
    return dict(content=content, confirm=digest, path=str(target.relative_to(root)),
                bytes=sum(pins[n]["size"] for n in preload))
