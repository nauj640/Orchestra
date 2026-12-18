"""Offline byte comparison. No network, no language model."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import comparar as c

def measure(variant):
    plugin=c.ROOT/"plugins"/variant
    folder=plugin/"skills/orquestar"
    with tempfile.TemporaryDirectory() as tmp:
        lab=Path(tmp)/"lab"
        c.prepare_lab(lab,plugin)
        def run(*args):
            return subprocess.check_output([sys.executable,str(folder/"planificar.py"),*args],cwd=lab)
        original=c.load(lab/".ai/tareas.json")
        packet=run("dispatch","T001","T002")
        task=original["tasks"][0]
        original["tasks"]=[dict(task,id=f"T{i:03}") for i in range(100)]
        c.dump(lab/".ai/tareas.json",original)
        full=run("report")
        doc=(lab/".ai/tareas.md").read_bytes()
        brief=run("report","--brief") if variant!="base" else full
        assert doc==(lab/".ai/tareas.md").read_bytes()
        return [len((folder/"SKILL.md").read_bytes()),len(packet),len(brief)],json.loads(packet),doc
if __name__=="__main__":
    a,x,m=measure("base")
    b,y,n=measure("rc2")
    assert x==y and m==n
    print("Bytes UTF-8. Misma información de dispatch y mismo Markdown completo. No son tokens.")
    for label,old,new in zip(["SKILL.md","dispatch (2 tareas)","report (100 tareas, P5 breve)"],a,b):
        print(f"{label}: {old} → {new} ({100*(new/old-1):.1f}%)")
