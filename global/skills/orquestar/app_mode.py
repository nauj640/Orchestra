"""What the panel offers only when the installed launcher runs it: assistant, update and close."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request

from mission_state import home
import packs
from planificar import atomic_json

UPDATE = 75  # exit code the launcher reads as "update me"
TEMPLATE = Path(__file__).resolve().parents[2] / "project-template"
INSTALL_CLAUDE = "irm https://claude.ai/install.ps1 | iex"
RELEASES = "https://api.github.com/repos/nauj640/Orchestra/releases/tags/v"
RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.I)
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
update_cache = {}
update_lock = threading.Lock()


def enabled():
    return os.environ.get("ORCHESTRA_LAUNCHER") == "1"


def watch_parent(close):
    """Call close() when the launcher that started this panel ends, however it ends."""
    parent = int(os.environ.get("ORCHESTRA_PARENT") or 0)
    if not parent:
        return

    def wait():
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            kernel = ctypes.WinDLL("kernel32")
            kernel.OpenProcess.restype = wintypes.HANDLE
            kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            handle = kernel.OpenProcess(0x00100000, False, parent)  # SYNCHRONIZE
            if handle:
                kernel.WaitForSingleObject(handle, 0xFFFFFFFF)
        else:
            while os.getppid() == parent:
                time.sleep(0.5)
        close()

    threading.Thread(target=wait, daemon=True).start()


def read(name):
    try:
        data = json.loads((home() / name).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def claude():
    return shutil.which("claude", path=os.pathsep.join(
        [os.environ.get("PATH", ""), str(Path.home() / ".local" / "bin")]))


def run(argv, timeout):
    return subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)


def logged_in(cli):
    try:
        return run([cli, "auth", "status"], 30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def documents():
    if os.name == "nt":  # the real folder, also when OneDrive moves it
        import ctypes
        buffer = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buffer) == 0 and buffer.value:
            return Path(buffer.value)
    return Path.home() / "Documents"


def status():
    """Everything the panel needs to draw the application section."""
    notice = read("aviso.json").get("text")
    return dict(app=True, assistant=not read("asistente.json").get("done"), notice=notice,
                projects_folder=str(documents() / "Orchestra"))


def connection():
    cli = claude()
    return dict(installed=bool(cli), logged=bool(cli) and logged_in(cli), windows=os.name == "nt")


def install_claude():
    if os.name != "nt":
        raise ValueError("La instalación automática solo está disponible en Windows")
    powershell = shutil.which("powershell") or "powershell"
    try:
        done = run([powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", INSTALL_CLAUDE], 900)
    except (OSError, subprocess.SubprocessError):
        done = None
    if not claude():
        print("Instalación de Claude Code fallida\n" + (done.stdout + done.stderr if done else ""), flush=True)
        raise ValueError("No se pudo instalar Claude Code. Comprueba la conexión y vuelve a intentarlo.")
    return connection()


def login(window=False):
    """Start the official sign-in; the person finishes it in the browser."""
    cli = claude()
    if not cli:
        raise ValueError("Primero instala Claude Code")
    flags = subprocess.CREATE_NEW_CONSOLE if window and os.name == "nt" else NO_WINDOW
    pipe = None if window else subprocess.DEVNULL
    process = subprocess.Popen([cli, "auth", "login"], stdin=pipe, stdout=pipe, stderr=pipe,
                               creationflags=flags)
    threading.Thread(target=process.wait, daemon=True).start()
    return {}


def git(root, *args):
    done = run(["git", "-C", str(root), "-c", "user.name=Orchestra", "-c", "user.email=orchestra@localhost",
                "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args], 60)
    if done.returncode:
        raise ValueError("Git no pudo preparar el proyecto: " + done.stderr.strip()[:200])


def create_project(name, parent, register, chosen=(), answers=None):
    """New folder, Git repository, template and a managed registration."""
    name = name.strip() if isinstance(name, str) else ""
    if (not name or len(name) > 80 or name[0] == "." or name[-1] == "." or RESERVED.fullmatch(name)
            or any(c in '<>:"/\\|?*' or ord(c) < 32 for c in name)):
        raise ValueError("Elige un nombre sin / \\ : * ? \" < > |")
    if not (isinstance(chosen, (list, tuple)) and len(chosen) <= 8
            and all(isinstance(p, dict) and isinstance(p.get("id"), str) for p in chosen)):
        raise ValueError("Packs no válidos")
    base = Path(parent.strip() if isinstance(parent, str) and parent.strip() else documents() / "Orchestra")
    if not base.is_absolute():
        raise ValueError("Indica una carpeta completa")
    base.mkdir(parents=True, exist_ok=True)
    root = base.resolve() / name
    if root.exists():
        raise ValueError("Ya existe una carpeta con ese nombre")
    root.mkdir()
    try:
        git(root, "init", "-q")
        git(root, "symbolic-ref", "HEAD", "refs/heads/main")
        shutil.copytree(TEMPLATE, root, dirs_exist_ok=True)
        asked = set()
        for pack in chosen:  # each with the confirmation of what the person saw
            packs.add(root, pack["id"], answers or {}, pack.get("confirm"), asked)
        git(root, "add", "-A")
        git(root, "commit", "-q", "--no-verify", "-m", "Proyecto creado con Orchestra")
        key = register(dict(op="register", request="asistente-" + name[:60], root=str(root), name=name))
    except BaseException:
        remove(root)
        raise
    finish()
    return dict(project=key, root=str(root))


def remove(root):
    """Delete a folder this module has just created, including Git's read-only files."""
    for path in root.rglob("*"):
        if path.is_file() and not path.is_symlink():
            path.chmod(0o600)
    shutil.rmtree(root, ignore_errors=True)


def finish():
    atomic_json(home() / "asistente.json", dict(done=True))


def manager():
    path = os.environ.get("ORCHESTRA_MANAGER")
    if not path:
        raise ValueError("Falta el gestor de versiones")
    if path not in sys.path:
        sys.path.append(path)
    import orchestra
    return orchestra


def news(version):
    """The plain-language lines under "### Novedades" in that release's notes."""
    try:
        request = urllib.request.Request(RELEASES + version, headers={"User-Agent": "Orchestra"})
        with urllib.request.urlopen(request, timeout=6) as answer:
            body = json.load(answer)["body"] or ""
    except (OSError, ValueError, KeyError):
        return ""
    found = re.search(r"^### Novedades\s*\n(.*?)(?=^#|^Commit:|\Z)", body.replace("\r", ""), re.M | re.S)
    return found[1].strip()[:4000] if found else ""


def check_update():
    """A newer stable version, or nothing. Being offline is not an error."""
    with update_lock:
        if "result" not in update_cache:
            try:
                app = manager()
                current, _ = app.state()
                target, _ = app.latest()
                newer = current and app.version(target) > app.version(current)
                result = dict(version=target, news=news(target)) if newer else {}
            except (OSError, ValueError, subprocess.SubprocessError):
                return {}
            update_cache["result"] = result
        return update_cache["result"]


def action(cmd, busy, register):
    """Returns (answer, exit code or None). The server closes after answering when there is a code."""
    if not enabled():
        raise ValueError("Disponible solo en la aplicación instalada")
    op = cmd.get("op")
    if op == "status":
        return status(), None
    if op == "connection":
        return connection(), None
    if op == "install-claude":
        return install_claude(), None
    if op == "login":
        return login(cmd.get("window") is True), None
    if op == "create-project":
        return create_project(cmd.get("name"), cmd.get("folder"), register, cmd.get("packs") or [],
                              cmd.get("answers")), None
    if op == "skip":
        finish()
        return {}, None
    if op == "dismiss":
        (home() / "aviso.json").unlink(missing_ok=True)
        return {}, None
    if op == "check-update":
        return check_update(), None
    if op == "update":
        if busy():
            raise ValueError("Hay tareas en curso. Actualiza cuando terminen.")
        if not check_update():
            raise ValueError("No hay una versión posterior")
        return {}, UPDATE
    if op == "quit":
        if cmd.get("force") is not True and busy():
            return dict(busy=True), None
        return {}, 0
    raise ValueError("Orden desconocida")
