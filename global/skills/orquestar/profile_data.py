"""Version of the operator's profile, and the copy made before its format changes.

Project folders are never opened here. No network, model calls or execution.
"""
import json
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from mission_state import home, lock
from planificar import atomic_json

VERSION = 1
MARKER = "schema.json"
# Everything a migration may change, so everything that is copied first. Evidence
# (changes/), logs/ and pause flags are not configuration and stay where they are.
CONFIG = ("projects.json", "routes29.json", "level0-models.json", "templates29", "contracts28",
          "asistente.json", "packs")


def unversioned(root):
    """2.9 and earlier wrote no version. Their files are already in format 1."""


# MIGRATIONS[n] turns a format n profile into format n + 1.
MIGRATIONS = {0: unversioned}


def read_marker(path):
    if not path.exists():
        return dict(version=0)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if type(data["version"]) is not int or data["version"] < 0:
            raise ValueError
        return data
    except (ValueError, TypeError, KeyError):
        raise ValueError(f"No se puede leer {path}. No se ha cambiado ningún dato.") from None


def clone(source, target):
    if source.is_dir() and not source.is_symlink():
        shutil.copytree(source, target, symlinks=True)
    else:
        shutil.copy2(source, target, follow_symlinks=False)


def backup(root, version):
    """Copy the configuration. A folder with its final name is a complete copy."""
    present = [name for name in CONFIG if (root / name).exists()]
    if not present:
        return None
    folder = root / "backups"
    folder.mkdir(mode=0o700, exist_ok=True)
    # mkdtemp keeps names apart even when the clock has not moved (Windows).
    partial = Path(tempfile.mkdtemp(prefix=f"v{version}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-",
                                    suffix=".parcial", dir=folder))
    for item in present:
        clone(root / item, partial / item)
    return partial.rename(partial.with_suffix(""))


def restore(root, copy):
    """Put the configuration back as it was in this copy. None means it was empty."""
    for name in CONFIG:
        target = root / name
        if target.is_dir() and not target.is_symlink():
            shutil.rmtree(target)
        else:
            target.unlink(missing_ok=True)
        if copy and (copy / name).exists():
            clone(copy / name, target)


def prepare():
    """Bring the profile to this version. Returns the copy made, or None."""
    root = home()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    marker = root / MARKER
    with lock(marker):
        data = read_marker(marker)
        version = data["version"]
        if version > VERSION:
            raise ValueError(f"Estos datos son de una versión más nueva de Orchestra. Actualízala. "
                             f"No se ha cambiado nada en {root}.")
        if version == VERSION:
            return None
        if "copy" in data:
            # The last migration was cut short. Keep what is there now, then start again.
            previous = data["copy"] and root / "backups" / data["copy"]
            if previous and not previous.is_dir():
                raise ValueError(f"Una migración quedó a medias y falta su copia {previous}. "
                                 "No se ha cambiado nada.")
            backup(root, version)
            restore(root, previous)
        copy = backup(root, version)
        atomic_json(marker, dict(version=version, copy=copy and copy.name))
        try:
            for step in range(version, VERSION):
                MIGRATIONS[step](root)
        except BaseException:
            restore(root, copy)
            atomic_json(marker, dict(version=version))
            raise
        atomic_json(marker, dict(version=VERSION))
        return copy
