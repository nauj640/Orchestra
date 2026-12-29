"""Install the built Orchestra-Setup.exe on a Windows runner and check the acceptance criteria."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.request

setup = Path(sys.argv[1]).resolve()
user = Path.home()
app = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Orchestra"
data = user / ".orchestra-app"
profile = data / "perfil"
desktop = Path(os.environ["USERPROFILE"]) / "Desktop" / "Orchestra Studio.lnk"
menu = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Orchestra Studio.lnk"
# A1: nothing of Python, Git or Node on PATH while installing and running.
windows = os.environ["SystemRoot"]
env = dict(os.environ, PATH=f"{windows}\\System32;{windows}", ORCHESTRA_QUIET="1")
for name in ("ORCHESTRA_HOME", "PYTHONHOME", "PYTHONPATH", "PYTHONUTF8"):
    env.pop(name, None)


def check(ok, message):
    if not ok:
        log = profile / "logs" / "orchestra.log"
        sys.exit(f"FALLO: {message}\n" + (log.read_text(errors="replace")[-4000:] if log.exists() else ""))
    print("OK ", message, flush=True)


def wait(condition, message, seconds=90):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            result = condition()
            if result:
                check(True, message)
                return result
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(0.5)
    check(False, message)


def panel_url():
    url = json.loads((data / "lanzador.json").read_text())["url"]
    urllib.request.urlopen(url, timeout=2)
    return url


def call(url, path, payload):
    base = url.rsplit("/", 1)[0]
    page = urllib.request.urlopen(url, timeout=20).read().decode()
    token = re.search(r"'X-Orchestra-Token': '([^']+)'", page)[1]
    request = urllib.request.Request(base + path, json.dumps(payload).encode() if payload else None,
        {"X-Orchestra-Token": token, "Content-Type": "application/json", "Origin": base})
    with urllib.request.urlopen(request, timeout=120) as answer:
        return json.load(answer)


def open_app():
    return subprocess.Popen([str(app / "python" / "pythonw.exe"), str(app / "launcher.py")], env=env)


def servers():
    command = ("@(Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*mission.py*serve*' }).Count")
    return int(subprocess.run(["powershell", "-NoProfile", "-Command", command], capture_output=True,
                              text=True, check=True).stdout.strip())


def digest(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in folder.rglob("*") if p.is_file() and ".git" not in p.parts}


check(not data.exists(), "equipo sin instalación previa")
# A8: data left by an orchestra.py installation is already there.
old_project = user / "proyecto-anterior"
old_project.mkdir(exist_ok=True)
subprocess.run(["git", "init", "-q", str(old_project)], check=True)
profile.mkdir(parents=True)
registry = {"anterior": dict(name="Proyecto anterior", root=str(old_project.resolve()))}
(profile / "projects.json").write_text(json.dumps(registry))

# A8: a real orchestra.py installation, made with the runner's own Python and Git.
repository = Path(__file__).resolve().parents[1]
subprocess.run([sys.executable, str(repository / "orchestra.py"), "instalar", "--desde", str(repository)],
               check=True)

subprocess.run([str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/LOG={user / 'setup.log'}"],
               env=env, check=True, timeout=600)
check((app / "python" / "pythonw.exe").is_file() and (app / "git" / "cmd" / "git.exe").is_file(),
      "I2/I3 programa en la carpeta del usuario con Python y Git")
check(desktop.is_file() and menu.is_file(), "I4 accesos directos")
check((app / "LICENCIAS.txt").is_file() and (app / "git" / "LICENSE.txt").is_file(), "I6 licencias")
check(json.loads((data / "estado.json").read_text())["actual"], "versión activa")
check(json.loads((profile / "projects.json").read_text()) == registry, "A8 proyectos anteriores intactos")
subprocess.run([str(app / "python" / "python.exe"), "-c", "import tkinter; tkinter.Tcl().eval('info patchlevel')"],
               env=env, check=True)
check(True, "I3 Python incluido con tkinter")

def announced():
    kernel = ctypes.windll.kernel32
    handle = kernel.OpenMutexW(0x00100000, False, "OrchestraStudioAbierto")
    if handle:
        kernel.CloseHandle(handle)
    return bool(handle)


first = open_app()
url = wait(panel_url, "L1 el panel abre")
check(announced(), "el instalador puede saber que está abierto")
second = open_app()
check(second.wait(60) == 0, "L2 el segundo doble clic termina")
check(servers() == 1, "A2 un solo servidor")
check(call(url, "/api/app", dict(op="status"))["app"], "modo aplicación")
made = call(url, "/api/app", dict(op="create-project", name="Primer proyecto", folder=str(user / "proyectos")))
board = call(url, "/api/mission", None)
project = next(p for p in board["projects"] if p["id"] == made["project"])
check(not project.get("readonly") and not project.get("error"), "A4 primer proyecto gestionado")
check(any(p["name"] == "Proyecto anterior" for p in board["projects"]), "A8 proyecto anterior visible")
project_files = digest(Path(made["root"]))
kept = (profile / "projects.json").read_bytes()
call(url, "/api/app", dict(op="quit"))
check(first.wait(60) == 0, "L4 cerrar desde el panel")
check(servers() == 0, "no queda ningún servidor")
check(not announced(), "cerrado deja de anunciarse")

# Running the installer again while open closes it and keeps everything.
third = open_app()
twin = open_app()  # two double clicks at the same moment
wait(panel_url, "el panel vuelve a abrir")
wait(lambda: (third.poll() is None) != (twin.poll() is None), "A2 dos a la vez dejan uno")
check(servers() == 1, "A2 un solo servidor tras abrir a la vez")
if third.poll() is not None:
    third = twin
subprocess.run([str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], env=env, check=True, timeout=600)
check(third.wait(60) == 0, "reinstalar cierra Orchestra")
check((profile / "projects.json").read_bytes() == kept, "reinstalar conserva el perfil")

fourth = open_app()
wait(panel_url, "el panel abre tras reinstalar")
uninstaller = next(app.glob("unins*.exe"))
subprocess.run([str(uninstaller), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], env=env, check=True, timeout=600)
wait(lambda: not app.exists() and not desktop.exists(), "X1 programa y accesos borrados")
check(fourth.wait(60) == 0, "X1 desinstalar cierra Orchestra")
check(not (data / "estado.json").exists(), "§5 versiones del panel borradas")
check((profile / "projects.json").read_bytes() == kept, "A7 perfil conservado")
check(digest(Path(made["root"])) == project_files, "A7 proyecto intacto")

# Removing the data as well, only when asked.
subprocess.run([str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], env=env, check=True, timeout=600)
uninstaller = next(app.glob("unins*.exe"))
subprocess.run([str(uninstaller), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/PURGE"], env=env,
               check=True, timeout=600)
wait(lambda: not app.exists() and not data.exists(), "§5 /PURGE borra los datos")
check(digest(Path(made["root"])) == project_files, "los proyectos no se tocan nunca")
