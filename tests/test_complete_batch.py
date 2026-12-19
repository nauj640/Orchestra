import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

PLANNER=Path(__file__).resolve().parents[1]/"global/skills/orquestar/planificar.py"


class Batch(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        (self.root/".ai").mkdir()
        self.ledger=self.root/".ai/tareas.json"
        self.policy=self.root/".ai/politica.json"
        self.setup_plan()

    def setup_plan(self,second="print(2)",policy=True):
        commands={"A":["python","-c","print(1)"],"B":["python","-c",second]}
        tasks=[dict(id=i,agent="implementador",status="PENDING",history=[],attempts=0,
                    reads=["spec.md"],writes=[i+".py"],checks=[shlex.join(commands[i])],
                    title=i,depends=[],acceptance="command succeeds") for i in commands]
        tasks.append(dict(tasks[0],id="C",depends=["A","B"],writes=["C.py"]))
        self.ledger.write_text(json.dumps(dict(version=1,source="spec.md",tasks=tasks)))
        self.policy.write_text(json.dumps({"complete_checks":commands} if policy else {}))

    def cli(self,*args,ok=True):
        res=subprocess.run([sys.executable,str(PLANNER),*args],cwd=self.root,capture_output=True,text=True)
        self.assertEqual(res.returncode,0 if ok else 1,res.stderr+res.stdout)
        return json.loads(res.stdout if ok else res.stderr)

    def test_transition(self):
        self.assertEqual(self.cli("ready")["complete_batch"],["A","B"])
        self.cli("start","A","B")
        r=self.cli("complete-batch","A","B")
        self.assertEqual(r["closed"],{"A":"DONE","B":"DONE"})
        self.assertEqual(r["next"],["C"])
        self.assertEqual(self.cli("evidence","C")["status"],"PENDING")
        for i in "AB":
            receipt=self.cli("evidence",i)["receipt"]
            self.assertEqual(receipt["method"],"complete-batch")
            self.assertTrue((self.root/receipt["checks"][0]["evidence"].split(";")[0]).is_file())
        self.cli("complete-batch","A",ok=False)

    def test_partial_failure(self):
        self.setup_plan("raise SystemExit(7)")
        self.cli("start","A","B")
        r=self.cli("complete-batch","A","B")
        self.assertEqual(r["closed"],{"A":"DONE","B":"FAILED"})
        self.assertEqual(r["next"],[])
        self.assertEqual(self.cli("evidence","B")["receipt"]["checks"][0]["exit_code"],7)

    def test_preflight(self):
        self.cli("start","A","B")
        before=self.ledger.read_bytes()
        for ids in (["A","C"],["A","A"],["A","unknown"]):
            self.cli("complete-batch",*ids,ok=False)
        self.policy.write_text("{}")
        self.cli("complete-batch","A","B",ok=False)
        self.assertEqual(self.ledger.read_bytes(),before)
        self.assertFalse((self.root/".ai/contexto").exists())

    def test_manual_only(self):
        self.setup_plan(policy=False)
        self.assertNotIn("complete_batch",self.cli("ready"))
        self.cli("start","A")
        self.cli("complete-batch","A",ok=False)

    def test_delegated(self):
        self.cli("dispatch","A")
        self.cli("complete-batch","A",ok=False)

    def test_modified_definition(self):
        self.cli("start","A")
        doc=json.loads(self.ledger.read_bytes())
        doc["tasks"][0]["acceptance"]="changed"
        self.ledger.write_text(json.dumps(doc))
        self.cli("complete-batch","A",ok=False)

    def test_policy_during_check(self):
        self.setup_plan("from pathlib import Path; Path('.ai/politica.json').write_text('{}')")
        self.cli("start","A","B")
        before=self.ledger.read_bytes()
        self.cli("complete-batch","B","A",ok=False)
        self.assertEqual(self.ledger.read_bytes(),before)
        self.assertEqual(len(list((self.root/".ai/contexto/checks").glob("*.log"))),1)

    def test_mismatch_and_complex(self):
        policy=json.loads(self.policy.read_text())
        policy["complete_checks"]["B"]=["python","-c","print(9)"]
        self.policy.write_text(json.dumps(policy))
        doc=json.loads(self.ledger.read_bytes())
        doc["tasks"][0]["complexity"]="complex"
        self.ledger.write_text(json.dumps(doc))
        self.assertNotIn("complete_batch",self.cli("ready"))
