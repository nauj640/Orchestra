"""Starts, watches, updates and removes the installed Orchestra panel (Windows installer)."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

APP = Path(__file__).resolve().parent
sys.path[:0] = [str(APP), str(APP.parent)]  # installed layout, then this repository
import orchestra

WINDOWS = os.name == "nt"
UPDATE = 75  # exit code with which the panel asks to be updated
TIMEOUT = 30
SKIP = {"logs", "changes", "backups"}  # not configuration, so not copied before an update


def home():
    return orchestra.HOME


def profile():
    return Path(os.environ.get("ORCHESTRA_HOME") or home() / "perfil")


def environment():
    """PATH and variables of this process and its children only; the system is untouched."""
    extra = [APP / "git" / "cmd", Path.home() / ".local" / "bin"]
    paths = os.environ.get("PATH", "").split(os.pathsep)
    add = [str(p) for p in extra if str(p) not in paths]
    os.environ.update(PATH=os.pathsep.join(add + paths), ORCHESTRA_HOME=str(profile()),
                      ORCHESTRA_LAUNCHER="1", ORCHESTRA_MANAGER=str(APP), PYTHONUTF8="1",
                      PYTHONUNBUFFERED="1")


def log_file():
    folder = profile() / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "orchestra.log"
    if path.exists() and path.stat().st_size > 1_000_000:
        os.replace(path, folder / "orchestra.anterior.log")
    return path


def log(text):
    with log_file().open("a", encoding="utf-8", errors="replace") as out:
        out.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")


def acquire():
    """The single-instance lock, held while the returned file stays open. None if taken."""
    home().mkdir(parents=True, exist_ok=True)
    handle = (home() / "lanzador.lock").open("a+b")
    try:
        if WINDOWS:
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def running():
    return home() / "lanzador.json"


def note(data):
    """A message the panel shows once it is back."""
    (profile() / "aviso.json").write_text(json.dumps(data), encoding="utf-8")


def alert(message):
    """Plain message with a button that opens the log. Never a traceback."""
    log(message)
    if os.environ.get("ORCHESTRA_QUIET"):
        return
    try:
        import tkinter
        window = tkinter.Tk()
        window.title("Orchestra")
        window.attributes("-topmost", True)
        tkinter.Label(window, text=message, wraplength=360, justify="left", padx=20, pady=16).pack()
        row = tkinter.Frame(window, pady=10)
        row.pack()
        path = str(log_file())
        tkinter.Button(row, text="Abrir registro", command=lambda: os.startfile(path) if WINDOWS
                       else webbrowser.open(Path(path).as_uri())).pack(side="left", padx=6)
        tkinter.Button(row, text="Cerrar", command=window.destroy).pack(side="left", padx=6)
        window.mainloop()
    except Exception as error:  # no screen or no tkinter: the log already has the message
        log(f"Sin ventana: {error}")


def open_browser(url):
    if not os.environ.get("ORCHESTRA_QUIET"):
        webbrowser.open(url)


def python():
    """Console Python even when this runs under pythonw: children inherit its hidden console."""
    path = Path(sys.executable)
    return str(path.with_name("python.exe")) if path.name.lower() == "pythonw.exe" else str(path)


def kill(process):
    if process.poll() is None:
        if WINDOWS:  # /T also ends the tasks the panel started
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            process.kill()
    process.wait(timeout=20)


def start(port):
    """Start the active panel. Returns (process, url) once it answers, or (process, None)."""
    version, _ = orchestra.state()
    if not version:
        raise ValueError("Orchestra no está instalado")
    root = home() / version
    orchestra.verify(root, version)
    process = subprocess.Popen(
        [python(), "-B", str(root / orchestra.PANEL), "serve", "--port", str(port)], cwd=home(),
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    found, seen = [], threading.Event()

    def read():
        for line in process.stdout:
            if not found and line.startswith("http://127.0.0.1:"):
                found.append(line.strip())
                seen.set()
            log("panel: " + line.rstrip())
        seen.set()

    threading.Thread(target=read, daemon=True).start()
    end = time.monotonic() + TIMEOUT
    seen.wait(TIMEOUT)
    while found and process.poll() is None and time.monotonic() < end:
        try:
            with urllib.request.urlopen(found[0], timeout=2) as answer:
                if answer.status == 200:
                    return process, found[0]
        except OSError:
            time.sleep(0.2)
    return process, None


def copy_profile():
    target = home() / "copia-antes-de-actualizar"
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(profile(), target, ignore=lambda folder, names:
                    SKIP & set(names) if Path(folder) == profile() else set())
    return target


def restore_profile(copy):
    for item in profile().iterdir():
        if item.name not in SKIP:
            shutil.rmtree(item) if item.is_dir() else item.unlink()
    shutil.copytree(copy, profile(), dirs_exist_ok=True)


def manager(action):
    """orchestra.py in this process, with its download and verification."""
    previous = sys.argv
    sys.argv = ["orchestra.py", action]
    try:
        orchestra.main()
    finally:
        sys.argv = previous


def update(port):
    """Copy, download, verify, activate and restart. Goes back if the new panel does not answer."""
    before, _ = orchestra.state()
    copy = copy_profile()
    try:
        manager("actualizar")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        log(f"Actualización fallida: {error}")
        note(dict(text=f"No se pudo actualizar. Sigues en la versión {before}."))
        return start(port)
    after, _ = orchestra.state()
    if after == before:
        return start(port)
    try:
        process, url = start(port)
    except (OSError, ValueError) as error:
        log(f"La versión {after} no arranca: {error}")
        process, url = None, None
    if url:
        note(dict(text=f"Orchestra se ha actualizado a la versión {after}."))
        return process, url
    if process:
        kill(process)
    manager("volver")
    restore_profile(copy)
    note(dict(text=f"La versión {after} no arrancó. Sigues en la versión {before}, con tus datos como estaban."))
    return start(port)


def run():
    lock = acquire()
    if lock is None:  # already open: only show it
        for _ in range(TIMEOUT * 5):
            try:
                open_browser(json.loads(running().read_text(encoding="utf-8"))["url"])
                return 0
            except (OSError, ValueError, KeyError):
                time.sleep(0.2)
        alert("Orchestra ya se está abriendo. Espera un momento y vuelve a intentarlo.")
        return 1
    stop_file = home() / "detener"
    stop_file.unlink(missing_ok=True)
    running().unlink(missing_ok=True)
    process = None
    try:
        process, url = start(8765)
        opened, failed_at = False, None
        while True:
            if not url:
                kill(process)
                alert("Orchestra no ha podido arrancar. Abre el registro para ver el motivo.")
                return 1
            running().write_text(json.dumps(dict(url=url, pid=process.pid)), encoding="utf-8")
            port = int(url.split(":")[2].split("/")[0])
            if not opened:
                open_browser(url)
                opened = True
            while process.poll() is None:
                if stop_file.exists():
                    kill(process)
                    return 0
                time.sleep(0.3)
            running().unlink(missing_ok=True)
            code = process.returncode
            if code == 0:
                return 0
            if code == UPDATE:
                process, url = update(port)
                continue
            log(f"El panel se cerró con el código {code}")
            if failed_at and time.monotonic() - failed_at < 60:
                alert("Orchestra se ha cerrado dos veces seguidas. Abre el registro para ver el motivo.")
                return 1
            failed_at = time.monotonic()
            process, url = start(port)
    finally:
        if process and process.poll() is None:
            kill(process)
        running().unlink(missing_ok=True)
        stop_file.unlink(missing_ok=True)
        lock.close()


def stop(timeout=30):
    """Close a running Orchestra and wait until it has let go."""
    end = time.monotonic() + timeout
    while True:
        lock = acquire()
        if lock:
            (home() / "detener").unlink(missing_ok=True)
            lock.close()
            return 0
        if time.monotonic() > end:
            return 1
        (home() / "detener").write_text("", encoding="utf-8")
        time.sleep(0.3)


def setup():
    """Install the version shipped with the installer. Never goes back to an older one."""
    if stop():
        raise ValueError("Cierra Orchestra antes de instalar")
    payload = APP / "payload"
    target = (payload / "VERSION").read_text().strip()
    current, previous = orchestra.state()
    if current == target:
        installed = home() / current
        manifest = f"v{target}-manifest.json"
        if (installed / manifest).read_bytes() == (payload / manifest).read_bytes():
            orchestra.verify(installed, target)
            return 0
        # A newer build with the same number (test installers): replace it.
        old = home() / (target + ".sustituida")
        shutil.rmtree(old, ignore_errors=True)
        installed.rename(old)
        try:
            orchestra.install(target, None, source=payload)
            orchestra.activate(target, previous)
        except BaseException:
            shutil.rmtree(installed, ignore_errors=True)
            old.rename(installed)
            raise
        shutil.rmtree(old, ignore_errors=True)
        return 0
    orchestra.install(target, current, source=payload)
    return 0


def uninstall(purge):
    """Remove the panel versions; the profile only when asked. Projects are never touched."""
    if stop():
        return 1
    root = home()
    if not root.is_dir():
        return 0
    keep = profile().resolve()
    for item in root.iterdir():
        if item.resolve() == keep and not purge:
            continue
        shutil.rmtree(item, ignore_errors=True) if item.is_dir() else item.unlink(missing_ok=True)
    if not any(root.iterdir()):
        root.rmdir()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--setup", action="store_true")
    group.add_argument("--stop", action="store_true")
    group.add_argument("--uninstall", action="store_true")
    parser.add_argument("--purge", action="store_true")
    args = parser.parse_args(argv)
    environment()
    if sys.stdout is None:  # pythonw
        # Uninstalling writes nothing: an open log would keep Windows from deleting the profile.
        sys.stdout = sys.stderr = open(os.devnull if args.uninstall else log_file(), "a",
                                       encoding="utf-8", errors="replace")
    try:
        if args.setup:
            return setup()
        if args.stop:
            return stop()
        if args.uninstall:
            return uninstall(args.purge)
        return run()
    except Exception as error:
        import traceback
        log(traceback.format_exc())
        if args.setup or args.stop or args.uninstall:
            return 1
        alert(f"Orchestra no ha podido abrirse. {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
