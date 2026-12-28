"""Assemble the files the Windows installer ships. Downloads are pinned by SHA-256."""
import argparse
import hashlib
from pathlib import Path
import shutil
import tarfile
import urllib.request
import zipfile

REPO = Path(__file__).resolve().parents[1]
GIT_TAG, GIT = "v2.56.1.windows.2", "MinGit-2.56.1.2-64-bit.zip"
PYTHON_TAG, PYTHON = "20261215", "cpython-3.12.16+20261215-x86_64-pc-windows-msvc-install_only_stripped.tar.gz"
DOWNLOADS = {
    GIT: (f"https://github.com/git-for-windows/git/releases/download/{GIT_TAG}/{GIT}",
          "e9a9cad9be796c049d2bf709aadb728d85615011675b8e0c67548bda66f30d28"),
    PYTHON: (f"https://github.com/astral-sh/python-build-standalone/releases/download/{PYTHON_TAG}/{PYTHON}",
             "51ce1061f62891598a63d3adefd55d4e6381ac82f2d2dbc7fe352511789831da"),
}
LICENSES = f"""Orchestra Studio incluye estos programas, cada uno con su propia licencia.

Python {PYTHON.split('-')[1].split('+')[0]} (python-build-standalone): python\\LICENSE.txt
https://github.com/astral-sh/python-build-standalone/releases/tag/{PYTHON_TAG}

Git para Windows (MinGit), licencia GPL versión 2: git\\LICENSE.txt
Código fuente: https://github.com/git-for-windows/git/releases/tag/{GIT_TAG}
"""


def fetch(name, cache):
    url, expected = DOWNLOADS[name]
    path = cache / name
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        path.unlink()
        raise ValueError(f"La suma de {name} no coincide")
    return path


def payload(target):
    """The panel version shipped inside the installer, as orchestra.py expects it."""
    version = (REPO / "VERSION").read_text().strip()
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")
    for name in ("skills", "agents", "project-template", ".claude-plugin"):
        shutil.copytree(REPO / "global" / name, target / "global" / name, ignore=ignore)
    for name in ("VERSION", f"v{version}-manifest.json", "LICENSE"):
        shutil.copyfile(REPO / name, target / name)
    return version


def build(out, cache):
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    with tarfile.open(fetch(PYTHON, cache)) as archive:
        archive.extractall(out, filter="data")  # creates out/python
    with zipfile.ZipFile(fetch(GIT, cache)) as archive:
        archive.extractall(out / "git")
    shutil.copyfile(REPO / "installer" / "launcher.py", out / "launcher.py")
    shutil.copyfile(REPO / "orchestra.py", out / "orchestra.py")
    shutil.copyfile(REPO / "LICENSE", out / "LICENSE.txt")
    (out / "LICENCIAS.txt").write_text(LICENSES, encoding="utf-8-sig")
    version = payload(out / "payload")
    for required in ("python/pythonw.exe", "python/LICENSE.txt", "git/cmd/git.exe", "git/LICENSE.txt"):
        if not (out / required).is_file():
            raise ValueError(f"Falta {required}")
    return version


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=REPO / "build" / "stage")
    parser.add_argument("--cache", type=Path, default=REPO / "build" / "descargas")
    args = parser.parse_args()
    print(build(args.out.resolve(), args.cache.resolve()))
