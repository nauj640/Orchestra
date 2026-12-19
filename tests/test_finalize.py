import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PY=Path(__file__).resolve().parents[1]/"global/skills/orquestar/planificar.py"

class Finalize(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.ai=self.root/".ai"
        self.ai.mkdir()
        self.ledger=self.ai/"tareas.json"
        task=dict(id="R",title="Review",acceptance="review",agent="code-reviewer",attempts=0,
                  status="PENDING",reads=["code"],writes=[],history=[],checks=["review"],depends=[])
        self.doc=dict(version=1,source="spec",tasks=[task])
        self.receipt=dict(task_id="R",summary="reviewed",verdict="approved",
                          checks=[dict(name="review",exit_code=0,evidence="reviewed code")])
        self.ledger.write_text(json.dumps(self.doc))

    def cmd(self,*args,ok=True):
        p=subprocess.run([sys.executable,str(PY),*args],cwd=self.root,capture_output=True,text=True)
        self.assertEqual(p.returncode,0 if ok else 1,p.stdout+p.stderr)
        return json.loads(p.stdout if ok else p.stderr)

    def finish(self,ok=True):
        (self.root/"r.json").write_text(json.dumps(self.receipt))
        before=self.ledger.read_bytes()
        result=self.cmd("finalize","--review","r.json",ok=ok)
        if not ok:self.assertEqual(self.ledger.read_bytes(),before)
        return result

    def test_approval(self):
        self.assertIn("closure",self.cmd("dispatch","R")["packets"][0])
        self.assertEqual(self.finish()["counts"],{"DONE":1})
        self.assertIn("DONE",(self.ai/"tareas.md").read_text())
        self.finish(False)

    def test_no_dispatch(self):
        self.cmd("start","R")
        self.finish(False)

    def test_disapproval_missing_evidence(self):
        self.cmd("dispatch","R")
        self.receipt["verdict"]="rejected"
        self.finish(False)
        self.receipt["verdict"]="approved"
        self.receipt["checks"]=[]
        self.finish(False)

    def test_manual_report(self):
        self.cmd("dispatch","R")
        f=self.ai/"tareas.md"
        f.write_text("manual")
        self.finish(False)
        self.assertEqual(f.read_text(),"manual")

    def test_pending(self):
        self.doc["tasks"].append(dict(self.doc["tasks"][0],id="S"))
        self.ledger.write_text(json.dumps(self.doc))
        self.assertNotIn("closure",self.cmd("dispatch","R")["packets"][0])
        self.finish(False)

    def test_missing_log(self):
        rec=dict(self.receipt,task_id="T",method="complete-batch")
        self.doc["tasks"].append(dict(self.doc["tasks"][0],id="T",agent="implementador",status="DONE",attempts=1,receipt=rec))
        self.ledger.write_text(json.dumps(self.doc))
        self.cmd("dispatch","R")
        self.finish(False)
