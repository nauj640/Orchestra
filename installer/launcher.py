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
# The panel is on this computer: never ask a system or company proxy for it.
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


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
                      PYTHONUNBUFFERED="1", ORCHESTRA_PARENT=str(os.getpid()))


def log_file():
    folder = profile() / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "orchestra.log"
    try:
        if path.stat().st_size > 1_000_000:
            os.replace(path, folder / "orchestra.anterior.log")
    except OSError:  # not there yet, or another process has it open: rotate next time
        pass
    return path


def log(text):
    try:
        with log_file().open("a", encoding="utf-8", errors="replace") as out:
            out.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")
    except OSError:  # a full disk or a locked file must not stop the panel
        pass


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


def announce():
    """A named mutex while the app is open, for the installer to ask before closing it."""
    if not WINDOWS:
        return lambda: None
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32")
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.CreateMutexW(None, False, "OrchestraStudioAbierto")
    return lambda: kernel.CloseHandle(handle) if handle else None


def orphan_gone(timeout=15):
    """Wait for the panel of a launcher that was killed; it closes itself. False if it stays."""
    try:
        url = json.loads(running().read_text(encoding="utf-8"))["url"]
    except (OSError, ValueError, KeyError):
        return True
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            LOCAL.open(url, timeout=2).close()
        except OSError:
            running().unlink(missing_ok=True)
            return True
        time.sleep(0.3)
    return False


def note(data):
    """A message the panel shows once it is back."""
    try:
        (profile() / "aviso.json").write_text(json.dumps(data), encoding="utf-8")
    except OSError as error:
        log(f"No se pudo dejar el aviso: {error}")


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
            with LOCAL.open(found[0], timeout=2) as answer:
                if answer.status == 200:
                    return process, found[0]
        except OSError:
            time.sleep(0.2)
    return process, None


def pending_file():
    """Exists from just before an update until it has ended well or been undone."""
    return home() / "actualizacion.json"


def mark(data):
    temporary = pending_file().with_suffix(".tmp")
    temporary.write_text(json.dumps(data), encoding="utf-8")
    os.replace(temporary, pending_file())


def pending():
    try:
        return json.loads(pending_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def copy_profile():
    target = home() / "copia-antes-de-actualizar"
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(profile(), target, ignore=lambda folder, names:
                    SKIP & set(names) if Path(folder) == profile() else set())
    return target


def restore_profile(copy):
    """Write the copy over the profile first; only then remove what it did not have."""
    shutil.copytree(copy, profile(), dirs_exist_ok=True)
    for item in profile().iterdir():
        if item.name not in SKIP and not (copy / item.name).exists():
            shutil.rmtree(item) if item.is_dir() else item.unlink()


def manager(action):
    """orchestra.py in this process, with its download and verification."""
    previous = sys.argv
    sys.argv = ["orchestra.py", action]
    try:
        orchestra.main()
    finally:
        sys.argv = previous


def go_back(before):
    """Activate the version from before the update, by name, and put its data back."""
    current, _ = orchestra.state()
    if current != before:
        orchestra.activate(before, current)
    restore_profile(home() / "copia-antes-de-actualizar")
    pending_file().unlink()


def update(port):
    """Copy, download, verify, activate and restart. Goes back if the new panel does not answer."""
    before, _ = orchestra.state()
    try:
        copy_profile()
        mark(dict(before=before))
        manager("actualizar")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        log(f"Actualización fallida: {error}")
        pending_file().unlink(missing_ok=True)
        shutil.rmtree(home() / "copia-antes-de-actualizar", ignore_errors=True)  # frees the space
        note(dict(text=f"No se pudo actualizar. Sigues en la versión {before}."))
        return start(port)
    return conclude(port)


def conclude(port):
    """Finish a marked update, also one cut short by switching the computer off."""
    data = pending()
    before = data["before"]
    after, _ = orchestra.state()
    if not data.get("rollback"):
        if after == before:
            pending_file().unlink()
            return start(port)
        try:
            process, url = start(port)
        except (OSError, ValueError) as error:
            log(f"La versión {after} no arranca: {error}")
            process, url = None, None
        if url:
            pending_file().unlink()
            note(dict(text=f"Orchestra se ha actualizado a la versión {after}."))
            return process, url
        if process:
            kill(process)
        mark(dict(before=before, rollback=after))
    failed = pending()["rollback"]
    go_back(before)
    note(dict(text=f"La versión {failed} no arrancó. Sigues en la versión {before}, "
                   "con tus datos como estaban."))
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
    if not orphan_gone():
        alert("Sigue abierta una copia anterior de Orchestra. Reinicia el equipo y vuelve a abrirlo.")
        lock.close()
        return 1
    running().unlink(missing_ok=True)
    process = None
    withdraw = announce()
    try:
        process, url = conclude(8765) if pending() else start(8765)
        opened, failed_at = False, None
        while True:
            if not url:
                kill(process)
                alert("Orchestra no ha podido arrancar. Abre el registro para ver el motivo.")
                return 1
            try:
                running().write_text(json.dumps(dict(url=url, pid=process.pid)), encoding="utf-8")
            except OSError as error:  # full disk: the panel still works
                log(f"No se pudo anotar la dirección: {error}")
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
        withdraw()
        lock.close()


def stop(timeout=30):
    """Close a running Orchestra and wait until it has let go."""
    end = time.monotonic() + timeout
    while True:
        lock = acquire()
        if lock:
            (home() / "detener").unlink(missing_ok=True)
            gone = orphan_gone()
            lock.close()
            return 0 if gone else 1
        if time.monotonic() > end:
            return 1
        (home() / "detener").write_text("", encoding="utf-8")
        time.sleep(0.3)


def installed_state():
    """orchestra.state(), repairing an unreadable estado.json without going back a version."""
    try:
        return orchestra.state()
    except (ValueError, KeyError, TypeError) as error:
        log(f"estado.json no se puede leer: {error}")
    os.replace(home() / "estado.json", home() / "estado.json.dañado")
    intact = []
    for folder in home().iterdir():
        try:
            orchestra.version(folder.name)
            orchestra.verify(folder, folder.name)
        except (OSError, ValueError):
            continue
        intact.append(folder.name)
    if not intact:
        return None, None
    newest = max(intact, key=orchestra.version)
    orchestra.activate(newest, None)
    return newest, None


def setup():
    """Install the version shipped with the installer. Never goes back to an older one."""
    if stop():
        raise ValueError("Cierra Orchestra antes de instalar")
    installed_state()
    data = pending()
    if data and data.get("rollback"):  # an undo that was cut short comes first
        try:
            go_back(data["before"])
        except (OSError, ValueError) as error:  # the old copy is damaged: the installer replaces it
            log(f"No se pudo volver a {data['before']}: {error}")
            restore_profile(home() / "copia-antes-de-actualizar")
            pending_file().unlink(missing_ok=True)
    payload = APP / "payload"
    target = (payload / "VERSION").read_text().strip()
    current, previous = orchestra.state()
    installed = home() / target
    manifest = f"v{target}-manifest.json"
    intact = False
    if installed.is_dir():
        try:
            orchestra.verify(installed, target)
            intact = (installed / manifest).read_bytes() == (payload / manifest).read_bytes()
        except (OSError, ValueError) as error:
            log(f"La copia {target} está dañada: {error}")
    if current == target and intact:
        return 0
    if current and orchestra.version(target) < orchestra.version(current):
        try:
            orchestra.verify(home() / current, current)
        except (OSError, ValueError) as error:
            log(f"La versión {current} está dañada y este instalador trae la {target}, que es anterior. "
                f"Usa un instalador de la {current} o posterior. {error}")
            return 1
        log(f"Se mantiene la versión {current}")
        return 0
    # Damaged, or a newer build with the same number (test installers): set it aside.
    old = home() / (target + ".sustituida")
    shutil.rmtree(old, ignore_errors=True)
    if installed.exists() and not intact:
        installed.rename(old)
    try:
        if current == target:
            orchestra.install(target, None, source=payload)
            orchestra.activate(target, previous)
        else:
            orchestra.install(target, current, source=payload)
    except BaseException:
        if old.exists():
            shutil.rmtree(installed, ignore_errors=True)
            old.rename(installed)
        raise
    shutil.rmtree(old, ignore_errors=True)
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
        target = os.devnull if args.uninstall else log_file().with_name("lanzador.log")
        sys.stdout = sys.stderr = open(target, "a", encoding="utf-8", errors="replace")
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
        alert("Orchestra no ha podido abrirse. Abre el registro para ver el motivo.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
