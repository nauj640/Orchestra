"""Offline RC2 integration checks, including old ledger and SQLite schema."""
import json
import os
import shlex
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SKILL=ROOT/"global/skills/orquestar"
sys.path.insert(0,str(SKILL))
import analytics
import routing

def task(i,role="implementador",depends=(),writes=(),checks=("check",)):
    return dict(id=i,title=i,agent=role,depends=list(depends),reads=[],writes=list(writes),
                acceptance="approved",checks=list(checks),attempts=0,status="PENDING",history=[])


class RC2(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.ai=self.root/".ai";self.ai.mkdir()
        self.ledger=self.ai/"tareas.json"
        self.policy=self.ai/"politica.json"
        self.policy.write_text("{}")
        self.tasks=[task("A",writes=["a.py"]),task("B",writes=["b.py"]),task("C",depends=["A","B"])]
        self.save()
    def save(self):
        self.ledger.write_text(json.dumps({"version":1,"source":"spec.md","tasks":self.tasks}))
    def cmd(self,*args,ok=True):
        p=subprocess.run([sys.executable,str(SKILL/"planificar.py"),*args],cwd=self.root,capture_output=True,text=True)
        if ok:self.assertEqual(p.returncode,0,p.stderr);return json.loads(p.stdout)
        self.assertNotEqual(p.returncode,0);return p
    def receipt(self,i,code=0):
        p=self.ai/(i+".json")
        p.write_text(json.dumps(dict(task_id=i,summary="tested",checks=[dict(name="check",exit_code=code,evidence="test") ])))
        return str(p)
    def test_dispatch_and_batch_equivalence(self):
        d=self.cmd("dispatch","A","B")
        self.assertEqual(d["reserved"],["A","B"])
        self.assertEqual([x["task"]["attempts"] for x in d["packets"]],[1,1])
        self.assertEqual(analytics.summary(self.root)["contexts"],2)
        self.assertEqual(self.cmd("context","A"),d["packets"][0])
        a,b=self.receipt("A"),self.receipt("B")
        self.assertEqual(self.cmd("finish-batch","--done",a,b)["next"],["C"])
        self.assertTrue(self.cmd("validate")["valid"])
    def test_atomic_batch_bad_second_receipt(self):
        self.cmd("dispatch","A","B")
        before=self.ledger.read_bytes()
        self.cmd("finish-batch","--done",self.receipt("A"),self.receipt("B",1),ok=False)
        self.assertEqual(before,self.ledger.read_bytes())
        self.cmd("finish-batch","--done",self.receipt("A"),"--failed",self.receipt("B",1))
        self.assertEqual(self.cmd("status")["tasks"][2]["status"],"BLOCKED")
    def test_dispatch_conflict_and_invalid_policy_no_write(self):
        self.tasks[1]["writes"]=["a.py"];self.save();before=self.ledger.read_bytes()
        self.cmd("dispatch","A","B",ok=False)
        self.assertEqual(before,self.ledger.read_bytes())
        self.policy.write_text('{"analytics":{"enabled":"no"}}')
        self.cmd("dispatch","A",ok=False)
        self.assertEqual(before,self.ledger.read_bytes())
    def direct(self,code=0):
        argv=["python","-c",f"print('actual log'); raise SystemExit({code})"]
        self.tasks=[task("T004","tester",checks=[shlex.join(argv)]),task("R","code-reviewer",depends=["T004"])]
        self.save()
        return argv
    def test_direct_opt_in_and_actual_evidence(self):
        argv=self.direct()
        before=self.ledger.read_bytes()
        self.cmd("verify","T004",ok=False);self.assertEqual(before,self.ledger.read_bytes())
        self.policy.write_text(json.dumps({"direct_checks":[argv]}))
        r=self.cmd("verify","T004")
        self.assertEqual((r["status"],r["next"]),("DONE",["R"]))
        evidence=r["receipt"]["checks"][0]["evidence"].split(";")[0]
        self.assertIn("actual log",(self.root/evidence).read_text())
        self.cmd("verify","T004",ok=False)
        self.cmd("verify","R",ok=False)
    def test_direct_failure_blocks(self):
        argv=self.direct(7)
        self.policy.write_text(json.dumps({"direct_checks":[argv]}))
        r=self.cmd("verify","T004")
        self.assertEqual((r["status"],r["receipt"]["checks"][0]["exit_code"]),("FAILED",7))
        self.assertEqual(r["next"],[])
    def test_direct_rejects_writes_complex_and_symlink(self):
        argv=self.direct()
        self.policy.write_text(json.dumps({"direct_checks":[argv]}))
        self.tasks[0]["writes"]=["x"];self.save();self.cmd("verify","T004",ok=False)
        self.tasks[0]["writes"]=[];self.tasks[0]["complexity"]="complex";self.save();self.cmd("verify","T004",ok=False)
        self.tasks[0]["complexity"]="standard";self.save()
        elsewhere=self.root/"elsewhere";elsewhere.mkdir()
        (self.ai/"contexto").symlink_to(elsewhere,target_is_directory=True)
        self.cmd("verify","T004",ok=False);self.assertFalse(list(elsewhere.iterdir()))
    def test_routing_reason(self):
        t=self.tasks[0];t["complexity"]="fast"
        r=routing.recommend(t,{"routing":{"allow_fast_writes":False}})
        self.assertEqual(r["model"],"sonnet");self.assertIn("desactivado",r["reason"])
        self.assertNotIn("no declarada",r["reason"])
    def test_old_db_migrates_on_import_not_report(self):
        db=analytics.location(self.root,True)
        with sqlite3.connect(db) as con:
            con.executescript(analytics.SCHEMA.split("CREATE TABLE IF NOT EXISTS cli_runs")[0])
        old=db.read_bytes()
        self.assertIsNone(analytics.summary(self.root)["tokens"])
        self.assertEqual(db.read_bytes(),old)
        event=dict(type="result",session_id=str(uuid.uuid4()),modelUsage={"claude-sonnet":dict(inputTokens=3,outputTokens=5,cacheReadInputTokens=11,cacheCreationInputTokens=13)},total_cost_usd=.12)
        self.assertTrue(analytics.import_cli_result(self.root,event))
        self.assertFalse(analytics.import_cli_result(self.root,event))
        stats=analytics.summary(self.root)
        self.assertEqual((stats["tokens"],stats["cli_sessions"],stats["cli_cost_usd"],stats["cache_read_tokens"]),(8,1,.12,11))
        event["total_cost_usd"]=.15
        with self.assertRaises(ValueError):analytics.import_cli_result(self.root,event)
        self.assertEqual(analytics.summary(self.root)["cli_cost_usd"],.12)
    def test_cli_import_missing_fields_and_optout(self):
        event=dict(type="result",session_id=str(uuid.uuid4()),modelUsage={"m":dict(inputTokens=3,outputTokens=5)})
        p=self.root/"run.jsonl"
        p.write_text(json.dumps({"type":"assistant","message":"DO_NOT_STORE"})+"\n"+json.dumps(event)+"\n")
        self.policy.write_text('{"analytics":{"enabled":false}}')
        cmd=[sys.executable,str(SKILL/"analytics.py"),"import-cli","--file",str(p)]
        self.assertNotEqual(subprocess.run(cmd,cwd=self.root,capture_output=True).returncode,0)
        self.policy.write_text("{}")
        self.assertEqual(subprocess.run(cmd,cwd=self.root,capture_output=True).returncode,0)
        s=analytics.summary(self.root)
        self.assertIsNone(s["cli_cost_usd"]);self.assertIsNone(s["cache_read_tokens"])
        self.assertNotIn(b"DO_NOT_STORE",analytics.location(self.root).read_bytes())
        p.write_text(json.dumps(event)+"\n"+json.dumps(event))
        with self.assertRaises(ValueError):analytics.read_cli_result(p)

if __name__=="__main__":unittest.main()
