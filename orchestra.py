#!/usr/bin/env python3
"""Gestor local de Mission Control. Solo consulta GitHub por petición expresa."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

REMOTE = "https://github.com/nauj640/Orchestra.git"
HOME = Path.home() / ".orchestra-app"
PANEL = Path("global/skills/orquestar/mission.py")
VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)(?:-rc\.(\d+))?")


def version(value):
    match = VERSION.fullmatch(value)
    if not match:
        raise ValueError("Versión no reconocida")
    return (*map(int, match.groups()[:3]), int(match[4]) if match[4] else float("inf"))


def git(*args):
    return subprocess.run(
        ["git", "-c", "core.autocrlf=false", "-c", "advice.detachedHead=false", *args], check=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120,
        env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),  # no console under pythonw
    ).stdout.strip()


def latest():
    tags = git("ls-remote", "--refs", "--tags", REMOTE, "refs/tags/v*")
    available = {}
    for line in tags.splitlines():
        commit, ref = line.split()
        tag = ref.removeprefix("refs/tags/v")
        if re.fullmatch(r"\d+\.\d+\.\d+", tag) and version(tag) >= version("2.7.0"):
            available[tag] = commit
    if not available:
        raise ValueError("No hay etiquetas estables compatibles desde 2.7.0")
    target = max(available, key=version)
    return target, available[target]


def verify(root, target):
    version(target)
    manifest = root / f"v{target}-manifest.json"
    if (root / "VERSION").read_text().strip() != target:
        raise ValueError("VERSION no coincide con la versión solicitada")
    expected = json.loads(manifest.read_text(encoding="utf-8"))
    actual = {}
    for folder in ("skills", "agents", "project-template"):
        directory = root / "global" / folder
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError(f"Directorio no válido · {directory}")
        for path in directory.rglob("*"):
            if path.is_symlink():
                raise ValueError(f"Enlace no admitido · {path}")
            if path.is_dir() or "__pycache__" in path.parts or path.suffix in (".pyc", ".pyo"):
                continue
            key = path.relative_to(root if folder != "project-template" else root / "global")
            actual[key.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    alias = "global/skills/doctor/STANDALONE.md"
    if alias in actual:
        actual["global/skills/orchestra-doctor/SKILL.md"] = actual[alias]
    if actual != expected or PANEL.as_posix() not in actual:
        raise ValueError(f"No se pudo validar el manifiesto de {target}. Se conserva la instalación actual.")


def state():
    path = HOME / "estado.json"
    if not path.exists():
        return None, None
    data = json.loads(path.read_text(encoding="utf-8"))
    for item in (data["actual"], data["anterior"]):
        if item is not None:
            version(item)
    return data["actual"], data["anterior"]


def activate(target, previous):
    verify(HOME / target, target)
    with tempfile.NamedTemporaryFile(mode="w", dir=HOME, delete=False) as out:
        json.dump({"actual": target, "anterior": previous}, out)
    os.replace(out.name, HOME / "estado.json")
    print(f"Activa · {target}. Abre el panel con la opción panel.")


def install(target, current, source=None, commit=None):
    if current and version(target) <= version(current):
        print(f"Se mantiene {current}. No hay una versión posterior.")
        return
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        base = Path(tmp)
        if source is None:
            source = base / "descarga"
            git("clone", "--quiet", "--depth", "1", "--single-branch", "--branch",
                "v" + target, REMOTE, str(source))
            # The tag may be annotated. Compare its object, not just HEAD.
            if git("-C", str(source), "rev-parse", "refs/tags/v" + target) != commit:
                raise ValueError("La etiqueta cambió durante la descarga. Vuelve a comprobarla.")
        package = base / "panel"
        package.mkdir()
        for name in ("skills", "agents", "project-template"):
            shutil.copytree(source / "global" / name, package / "global" / name,
                            symlinks=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))
        for name in ("VERSION", f"v{target}-manifest.json", "LICENSE"):
            shutil.copyfile(source / name, package / name)
        plugin = Path("global/.claude-plugin/plugin.json")
        (package / plugin).parent.mkdir()
        shutil.copyfile(source / plugin, package / plugin)
        verify(package, target)
        dest = HOME / target
        if dest.exists():
            verify(dest, target)
            name = f"v{target}-manifest.json"
            if (dest / name).read_bytes() != (package / name).read_bytes():
                raise ValueError("Ya existe otra copia con esa versión. Revisa las dos antes de continuar.")
        else:
            package.rename(dest)
        activate(target, current)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("accion", choices=["instalar", "estado", "comprobar", "actualizar", "volver", "panel"])
    parser.add_argument("--desde", type=Path, help="Carpeta local de confianza que contiene VERSION y global")
    parser.add_argument("--port", type=int, default=8765)
    if len(sys.argv) == 1:
        choices = ("instalar", "panel", "comprobar", "actualizar", "volver", "estado")
        print("Orchestra · Mission Control")
        for index, name in enumerate(choices, 1):
            print(index, name.capitalize())
        option = input("Elige una opción o pulsa Intro para salir > ").strip()
        if not option:
            return 0
        if option not in {str(n) for n in range(1, len(choices) + 1)}:
            parser.error("Opción desconocida")
        args = parser.parse_args([choices[int(option) - 1]])
    else:
        args = parser.parse_args()
    action = args.accion
    current, previous = state()
    print(f"Panel · {current or 'sin instalar'} · Anterior · {previous or 'ninguna'}", flush=True)
    if args.desde and action not in ("instalar", "actualizar"):
        parser.error("--desde solo corresponde a instalar o actualizar")
    if action == "estado":
        if current:
            verify(HOME / current, current)
            print("Manifiesto correcto")
        return 0
    if action == "comprobar":
        target, _ = latest()
        print("Última estable ·", target)
        print("Disponible" if not current or version(target) > version(current) else "Sin actualización posterior")
        return 0
    if action == "instalar" and current:
        raise ValueError("Ya instalado. Usa actualizar.")
    if action != "instalar" and not current:
        raise ValueError("Primero usa instalar.")
    if action == "panel":
        if not 0 <= args.port <= 65535:
            parser.error("Puerto fuera de rango")
        root = HOME / current
        verify(root, current)
        return subprocess.call([sys.executable, "-B", str(root / PANEL), "serve", "--port", str(args.port)],
                               cwd=HOME, env=dict(os.environ, ORCHESTRA_OPEN_PANEL="1",
                                   ORCHESTRA_HOME=os.environ.get("ORCHESTRA_HOME") or str(HOME / "perfil")))
    if action == "volver":
        if not previous:
            raise ValueError("No hay versión anterior.")
        activate(previous, current)
        return 0
    if args.desde:
        source = args.desde.expanduser().resolve(strict=True)
        if not (source / "VERSION").exists() and (source / "Orchestra/VERSION").is_file():
            source = source / "Orchestra"
        target = (source / "VERSION").read_text().strip()
        version(target)
        install(target, current, source=source)
    else:
        target, commit = latest()
        print("Última estable ·", target)
        install(target, current, commit=commit)
    return 0


if __name__ == "__main__":
    if sys.version_info < (3, 11):
        sys.exit("Se necesita Python 3.11 o posterior")
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as error:
        sys.exit(f"Git no pudo completar la operación. Comprueba la red y el acceso al repositorio. Código {error.returncode}.")
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f"Operación interrumpida · {error}")
