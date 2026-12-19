"""Start the RC6 monitor against an existing project. No plugin installation."""
from pathlib import Path
import subprocess
import sys
import argparse

parser=argparse.ArgumentParser()
parser.add_argument("project",nargs="?",type=Path,default=Path.cwd())
parser.add_argument("--port",default=8766,type=int)
args=parser.parse_args()
project=args.project.expanduser().resolve()
if not (project/".ai/tareas.json").is_file():
    sys.exit("No hay .ai/tareas.json aquí. Abre la terminal en la raíz del proyecto real o pasa su carpeta como argumento.")
script=Path(__file__).resolve().parent/"plugins/rc6/skills/orquestar/panel.py"
print("Proyecto observado:",project,flush=True)
try:
    sys.exit(subprocess.call([sys.executable,str(script),"--serve","--port",str(args.port),"--no-git"],cwd=project))
except KeyboardInterrupt:
    pass
