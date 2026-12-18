#!/usr/bin/env python3
"""Generador local de especialistas Claude Code. Sin dependencias ni red."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
import unicodedata
from pathlib import Path

LECTURA = "Read, Grep, Glob"
ESCRITURA = LECTURA + ", Edit, Write, Bash"
HERRAMIENTAS = {"lectura": LECTURA, "escritura": ESCRITURA, "pruebas": ESCRITURA}
MODELOS = ("haiku", "sonnet", "opus")
# Cada plantilla tiene un alcance fijo: el generador no modifica permisos del runtime.
ROLES = {
    "coder": ("sonnet", "escritura", "Implementa cambios de código acotados al dominio asignado.",
              "Lee contratos y fuentes originales relevantes; aplica el cambio mínimo, mantén estilo y compatibilidad. "
              "Añade o ajusta pruebas solo si sus archivos están asignados y no son aceptación protegida. "
              "Si faltan rutas o cobertura, solicita asignación al coordinador."),
    "qa": ("sonnet", "pruebas", "Diseña y ejecuta pruebas del comportamiento asignado.",
           "Edita únicamente archivos de pruebas expresamente asignados; no cambies código de producción ni debilites pruebas de aceptación. "
           "Cubre casos límite y errores; no uses producción. Reporta el fallo reproducible."),
    "reviewer": ("sonnet", "lectura", "Revisa corrección, seguridad y mantenibilidad sin editar.",
                 "Inspecciona el cambio y el contrato, sin ejecutar ni modificar. Prioriza fallos demostrables; "
                 "añade findings con archivo, línea, severidad, problema y corrección mínima."),
    "explorador": ("haiku", "lectura", "Localiza hechos y relaciones relevantes del código sin editar.",
                   "Usa Grep y Glob antes de leer grandes archivos. Cita fuentes y líneas; distingue hipótesis de hechos; "
                   "no implementes ni afirmes verificaciones que no has realizado."),
    "arquitectura": ("opus", "lectura", "Evalúa decisiones de arquitectura del dominio asignado.",
                    "Contrasta opciones, contratos y dependencias; explica consecuencias y riesgos sin modificar código."),
    "destilacion": ("haiku", "lectura", "Reduce contexto del dominio sin perder evidencia.",
                   "Conserva referencias a fuentes y límites; identifica incertidumbres y no inventes resultados."),
    "generico": ("sonnet", "lectura", "Analiza el dominio especificado sin modificar archivos.",
                 "Cumple la misión dentro del alcance de lectura. Pide una nueva asignación si requiere cambios o ejecución."),
}
BASE_ROLES = {"coder":"implementador","qa":"tester","reviewer":"code-reviewer",
              "explorador":"explorador","arquitectura":"arquitecto","destilacion":"destilador"}
CONTRATO = (
    "Trabaja solo en el alcance y las rutas autorizadas. El contexto dirigido orienta, no sustituye las fuentes originales. "
    "No modifiques el ledger, política, recibos canónicos ni criterios de aceptación; el coordinador los gestiona. "
    "No amplíes permisos, delegues, hagas commits, push, instalaciones ni operaciones externas sin aprobación. "
    "No leas secretos. Ejecuta solo checks autorizados cuando tu rol lo permita. "
    "Devuelve JSON con task_id (el asignado, null si no existe), status (passed/failed/blocked), files, "
    "checks (name, exit_code, evidence), blockers y risks. Para un check manual, documenta evidencia real; "
    "si no se ejecutó o verificó, no inventes un exit_code y decláralo en blockers. "
    "files contiene rutas modificadas; en lectura es []. No declares passed si falta una comprobación requerida."
)
RESERVADOS = {"implementador", "tester", "code-reviewer", "explorador", "destilador", "arquitecto",
              "default", "general-purpose", "explore", "plan", "con", "prn", "aux", "nul",
              *(f"com{i}" for i in range(1,10)), *(f"lpt{i}" for i in range(1,10))}
NOMBRE_RE = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")


def validar_nombre(nombre: str) -> None:
    if len(nombre) > 48 or not NOMBRE_RE.fullmatch(nombre) or nombre in RESERVADOS:
        raise ValueError("Nombre no válido o reservado (kebab-case, inicia con letra, máximo 48).")


def texto(valor: str, limite: int, campo: str) -> str:
    valor = valor.strip(" ")
    if not valor or len(valor) > limite or any(unicodedata.category(c).startswith("C") or c in "\u2028\u2029" for c in valor):
        raise ValueError(f"{campo}: requiere texto de una sola línea, sin controles, máximo {limite} caracteres.")
    return valor


def generar(nombre: str, rol: str, modelo: str | None = None, herramientas: str | None = None,
            descripcion: str | None = None, mision: str | None = None) -> str:
    validar_nombre(nombre)
    if rol not in ROLES: raise ValueError("Rol desconocido.")
    defecto, alcance, desc, cuerpo = ROLES[rol]
    modelo = defecto if modelo is None else modelo
    herramientas = alcance if herramientas is None else herramientas
    if modelo not in MODELOS or MODELOS.index(modelo) < MODELOS.index(defecto):
        raise ValueError(f"Modelo incompatible: {rol} exige como mínimo {defecto}.")
    if herramientas != alcance:
        raise ValueError(f"El rol {rol} exige herramientas {alcance}; no se puede ampliar ni contradecir su alcance.")
    desc = texto(desc if descripcion is None else descripcion, 220, "Descripción")
    if rol == "generico" and mision is None:
        raise ValueError("El rol genérico necesita --mision explícita.")
    mision = texto(mision, 400, "Misión") if mision is not None else None
    # JSON string quoting is valid YAML double-quoted scalar; no frontmatter injection.
    fm = (f"---\nname: {nombre}\ndescription: {json.dumps(desc, ensure_ascii=False)}\n"
          f"model: {modelo}\ntools: {HERRAMIENTAS[alcance]}\n---\n")
    return fm + (f"Especialidad: {mision}\n\n" if mision else "") + cuerpo + "\n\n" + CONTRATO + "\n"


def _stat_safe(path: Path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise ValueError(f"No se admiten enlaces simbólicos ni reparse points: {path}")
    return info


def _check_dirs(path: Path) -> None:
    for folder in reversed((path, *path.parents)):
        info = _stat_safe(folder)
        if info and not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"No es un directorio: {folder}")


def destino(proyecto: Path, nombre: str) -> Path:
    validar_nombre(nombre)
    # absolute() deliberately does not resolve a symlink.
    root = Path(os.path.abspath(proyecto.expanduser()))
    _check_dirs(root)
    if not root.is_dir():
        raise ValueError("El proyecto debe existir.")
    plugin = Path(__file__).resolve().parents[2]
    if root == plugin or plugin in root.parents:
        raise ValueError("No crear agentes en los archivos instalados de Orchestra.")
    folder = root / ".claude" / "agents"
    _check_dirs(folder)
    return folder / f"{nombre}.md"


def comprobar_colision(target: Path, nombre: str) -> None:
    if _stat_safe(target) is not None:
        raise ValueError(f"No se sobrescribe: {target}")
    base = target.parent
    if not base.exists(): return
    # Claude discovers agent names recursively, including different file names.
    def walk_error(exc): raise exc
    for root, dirs, files in os.walk(base, followlinks=False,onerror=walk_error):
        for d in dirs:
            _stat_safe(Path(root)/d)
        for f in files:
            if not f.lower().endswith(".md"): continue
            p = Path(root)/f
            st = _stat_safe(p)
            if st is None or not stat.S_ISREG(st.st_mode): raise ValueError(f"Archivo de agente no regular: {p}")
            if p.stem.casefold() == nombre.casefold():
                raise ValueError(f"Colisión de nombre de archivo: {p}")
            with p.open(encoding="utf-8-sig") as stream:
                # Read only bounded frontmatter. Ambiguous existing definitions require manual review.
                if stream.readline().strip() != "---": continue
                header = []
                for _ in range(100):
                    line = stream.readline(4096)
                    if line.strip() == "---": break
                    if not line or len(line) >= 4095: raise ValueError(f"Frontmatter no verificable: {p}")
                    header.append(line)
                else: raise ValueError(f"Frontmatter demasiado largo: {p}")
            match = re.findall(r"^name\s*:\s*([\w-]+|\"[\w-]+\"|'[\w-]+')\s*(?:#.*)?$", "".join(header), re.M)
            if len(match) != 1: raise ValueError(f"Nombre existente no verificable: {p}")
            if match[0].strip("\"'").casefold() == nombre.casefold():
                raise ValueError(f"Colisión de nombre declarado: {p}")


def huella(path: Path, contenido: str) -> str:
    return hashlib.sha256((str(path)+"\0"+contenido).encode("utf-8")).hexdigest()


def guardar(path: Path, contenido: str, nombre: str) -> None:
    _check_dirs(path.parent)
    path.parent.mkdir(parents=True, exist_ok=True)
    _check_dirs(path.parent)
    comprobar_colision(path,nombre)
    # Exclusive creation: a concurrent writer cannot be overwritten.
    # This is not a sandbox against malicious concurrent directory swaps.
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os,"O_NOFOLLOW",0), 0o600)
    with os.fdopen(fd,"w",encoding="utf-8",newline="\n") as f:
        f.write(contenido)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--nombre", required=True)
    p.add_argument("--rol", choices=sorted(ROLES), required=True)
    p.add_argument("--modelo", choices=MODELOS)
    p.add_argument("--herramientas", choices=sorted(HERRAMIENTAS))
    p.add_argument("--descripcion")
    p.add_argument("--mision")
    p.add_argument("--proyecto", type=Path, default=Path.cwd(), help="Raíz de un proyecto existente (no plugin).")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--confirmar", help="Huella SHA-256 devuelta por vista previa aprobada.")
    a = p.parse_args(argv)
    try:
        content = generar(a.nombre,a.rol,a.modelo,a.herramientas,a.descripcion,a.mision)
        path = destino(a.proyecto,a.nombre)
        comprobar_colision(path,a.nombre)
        digest = huella(path,content)
        if not a.apply:
            print(f"Vista previa (sin escritura): {path}\n{content}\nHuella: {digest}")
            if a.nombre == "coder": print("Aviso: Orchestra ya incluye implementador; evita duplicar el rol.")
            return 0
        if a.confirmar != digest:
            raise ValueError("Confirma la huella exacta de la vista previa aprobada; no se ha escrito nada.")
        guardar(path,content,a.nombre)
        print(f"Creado: {path}\nEspecialista del proyecto; todavía no registrado. Comprueba nombre y modelo efectivos.")
        if a.rol in BASE_ROLES:
            print(f"Registro opcional: specialists.py register {a.nombre} --role {BASE_ROLES[a.rol]} (vista previa).")
        else:
            print("Perfil genérico: solo uso manual, no seleccionable en oleadas.")
        return 0
    except (OSError,ValueError,UnicodeError) as e:
        print(f"Error: {e}",file=sys.stderr)
        return 2

if __name__ == "__main__":
    sys.exit(main())
