"""Read-only local tools for Mission Control."""
import base64
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess
import sys
import threading
import analytics

TEXT = set("md txt py css js ts json csv log sql html xml yml yaml toml rst ini tsx jsx java c h cpp cs rs go".split())
FORMATS = TEXT | {"jpg","jpeg","png","webp","pdf","xlsx","zip"}
def safe(path):
    name = path.name.casefold()
    if name.startswith('.') or ':' in name or name.endswith((' ','.')) or name in ('config.json','auth.json','settings.json','node_modules','__pycache__','venv') or any(k in name for k in ('secret','credential','password','token','id_rsa','private_key')):
        return False
    s = path.lstat()
    if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0) & 1024:
        return False
    return stat.S_ISDIR(s.st_mode) or (stat.S_ISREG(s.st_mode) and s.st_nlink==1 and path.suffix[1:].lower() in FORMATS)


def locate(root, value):
    path = root
    if value:
        for name in value.split('/'):
            if not name or '/' in name or '\\' in name or ':' in name or name.startswith('.'):
                raise ValueError('Ruta restringida')
            path = path/name
            if not safe(path) or not path.resolve(strict=True).is_relative_to(root):
                raise ValueError('Ruta restringida')
    return path


def usage(root):
    try:
        s=analytics.summary(root)
        keys=('input_tokens','output_tokens','cache_read_tokens','cache_write_tokens')
        return [dict(source=label,count=row[count],**{k:row[k] for k in keys}) for label,row,count in
                [('CLI y manual',s,'usage_samples'),('Observado',s['observed'],'responses')] if row[count]]
    except (ValueError,OSError,sqlite3.Error):
        return None


def directories(value):
    """List local folder names only. Never return file contents or run Git here."""
    if not isinstance(value,str) or len(value)>4096 or '\x00' in value:
        raise ValueError('Ruta inválida')
    value=value.strip().strip('"')
    if value.startswith(('//','\\\\')) or (os.name=='nt' and ':' in value[2:]):
        raise ValueError('Usa una carpeta local')
    folder=Path(value or '~').expanduser()
    if not folder.is_absolute():
        raise ValueError('Usa una ruta absoluta o ~ para tu carpeta personal')
    folder=folder.resolve(strict=True)
    if not folder.is_dir():
        raise ValueError('Selecciona una carpeta')
    rows=[]
    with os.scandir(folder) as entries:
        for entry in entries:
            if entry.name.startswith('.') or entry.name in {'node_modules','__pycache__'}:
                continue
            try:
                if entry.is_dir(follow_symlinks=False) and not (os.name=='nt' and entry.stat(follow_symlinks=False).st_file_attributes & 1024):
                    rows.append(dict(name=entry.name,path=entry.path,git=(Path(entry.path)/'.git').exists()))
            except OSError:
                continue
    root=next((x for x in (folder,*folder.parents) if (x/'.git').exists()),None)
    return dict(path=str(folder),parent=str(folder.parent),root=str(root) if root else None,
                rows=sorted(rows,key=lambda x:(not x['git'],x['name'].casefold())))


PICKER = threading.Lock()
# Each script receives the start folder as an argument, never inside the code.
TK_DIALOG = """
import sys
try:
    import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass
try:
    import tkinter
    from tkinter import filedialog
    window=tkinter.Tk(); window.withdraw(); window.attributes('-topmost',True)
    path=filedialog.askdirectory(parent=window,initialdir=sys.argv[1],title=sys.argv[2],mustexist=True)
    sys.stdout.buffer.write((path or '').encode('utf-8'))
except Exception:
    sys.exit(3)
"""
MAC_DIALOG = """on run argv
activate
try
return POSIX path of (choose folder with prompt (item 2 of argv) default location (POSIX file (item 1 of argv)))
on error number -128
return ""
end try
end run"""
TITLE = 'Elige la carpeta del proyecto'


def dialog_command(start):
    """Command that shows this system's folder dialog, and its cancel exit code."""
    if sys.platform=='darwin':
        tool=shutil.which('osascript')
        return ([tool,'-e',MAC_DIALOG,start,TITLE],0) if tool else None
    if os.name!='nt':
        if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
            return None
        if tool:=shutil.which('zenity'):
            return ([tool,'--file-selection','--directory','--title='+TITLE,'--filename='+start.rstrip('/')+'/'],1)
        if tool:=shutil.which('kdialog'):
            return ([tool,'--title',TITLE,'--getexistingdirectory',start],1)
    # -I keeps the panel's working folder out of the import path.
    return ([sys.executable,'-I','-c',TK_DIALOG,start,TITLE],0)


def pick_folder(value):
    """Ask on this computer's screen. available=False means the page must list folders itself."""
    try:
        start=directories(value)['path']
    except (ValueError,OSError,RuntimeError):
        start=str(Path.home())
    command=dialog_command(start)
    if not command:
        return dict(available=False)
    argv,cancelled=command
    if not PICKER.acquire(blocking=False):
        raise ValueError('Ya hay un selector de carpetas abierto')
    try:
        done=subprocess.run(argv,capture_output=True,timeout=600,
                            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except subprocess.TimeoutExpired:
        return dict(available=True,path=None)
    except OSError:
        return dict(available=False)
    finally:
        PICKER.release()
    path=done.stdout.decode('utf-8','replace').rstrip('\r\n')
    if done.returncode==0 and path:
        return dict(available=True,path=str(Path(path)))
    if done.returncode in (0,cancelled):
        return dict(available=True,path=None)
    return dict(available=False)


def action(cmd, projects):
    op=cmd['op']
    if op=='folders':
        return directories(cmd.get('path',''))
    if op=='pick-folder':
        return pick_folder(cmd.get('path',''))
    if op=='metrics':
        return {k:usage(Path(v['root'])) for k,v in projects.items() if not v.get('readonly')}
    root=Path(projects[cmd['project']]['root'])
    if root.resolve(strict=True)!=root:
        raise ValueError('Vuelve a vincular la carpeta')
    if op in ('agents-list','agents-preview','agents-create','agents-registry','agents-save','agents-delete','agents-undo'):
        if projects[cmd['project']].get('readonly'):
            raise ValueError('Proyecto de solo lectura')
        import agent_profiles
        return agent_profiles.action(root,cmd)
    if op=='doctor':
        import panel
        result=panel.doctor.inspect(root)
        result['repo']=(root/'.git').exists()
        return result
    path=locate(root,cmd.get('path',''))
    if op=='tree':
        rows=[]
        for i,p in enumerate(path.iterdir()):
            if i>=3000:
                return dict(rows=rows,partial=True)
            try:
                if safe(p):
                    info=p.lstat()
                    folder=stat.S_ISDIR(info.st_mode)
                    rows.append(dict(name=p.name,dir=folder,size=None if folder else info.st_size))
            except OSError:
                continue
        return dict(rows=rows)
    if op=='file' and path!=root and path.is_file():
        with path.open('rb') as f:
            raw=f.read(8*1024*1024+1)
        if len(raw)>8*1024*1024:
            raise ValueError('Más de 8 MiB. Abre el archivo en tu equipo.')
        ext=path.suffix[1:].lower()
        return dict(content=base64.b64encode(raw).decode(),ext=ext,text=ext in TEXT)
    raise ValueError('Operación no disponible')
