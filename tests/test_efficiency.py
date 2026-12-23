import copy
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"global/skills/orquestar"
sys.path.insert(0,str(SCRIPT))
import analytics
import maintenance
import routing
import planificar

class EfficiencyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/".ai").mkdir()
        self.doc=json.loads((ROOT/"examples/tareas.json").read_text())
        self.state=self.root/".ai/tareas.json"
        self.policy=self.root/".ai/politica.json"
        self.policy.write_text("{}")
        self.save()

    def save(self):
        self.state.write_text(json.dumps(self.doc))

    def cmd(self,*args,ok=True):
        p=subprocess.run([sys.executable,str(SCRIPT/"planificar.py"),*args],cwd=self.root,capture_output=True,text=True)
        if ok:
            self.assertEqual(p.returncode,0,p.stderr)
            return json.loads(p.stdout)
        self.assertNotEqual(p.returncode,0)
        return p

    def test_route_legacy_opt_in_fast_and_retries(self):
        t=copy.deepcopy(self.doc["tasks"][1])
        t.update(agent="implementador",reads=["x.py"],writes=["y.py"],status="PENDING",attempts=0)
        self.assertEqual(routing.recommend(t,{})["model"],"sonnet")
        self.assertIsNone(routing.effort(t,{}))
        t["complexity"]="fast"
        self.assertEqual(routing.recommend(t,{"routing":{"allow_fast_writes":False}})["model"],"sonnet")
        policy={}
        self.assertEqual(routing.recommend(t,policy)["model"],"haiku")
        self.assertEqual(routing.effort(t,policy),"low")
        for other in (dict(revision={"origin":"T1"}),dict(attempts=2),dict(attempts=1,status="FAILED")):
            self.assertEqual(routing.recommend(dict(t,**other),policy)["model"],"sonnet")
            self.assertIsNone(routing.effort(dict(t,**other),policy))
        self.assertIsNone(routing.effort(dict(t,agent="code-reviewer"),policy))
        self.assertIsNone(routing.effort(t,{"routing":{"enabled":False}}))
        t["attempts"]=1
        self.assertEqual(routing.recommend(t,policy)["model"],"sonnet")
        t.update(attempts=0,reads=["**"])
        self.assertEqual(routing.recommend(t,policy)["model"],"sonnet")
        t["complexity"]="complex"
        self.assertEqual(routing.recommend(t,policy)["model"],"opus")
        self.assertIsNone(routing.recommend(t,{"routing":{"enabled":False}})["model"])

    def test_invalid_complexity_and_policy(self):
        self.doc["tasks"][0]["complexity"]="magic"
        with self.assertRaises(ValueError): planificar.validate(self.doc)
        with self.assertRaises(ValueError): routing.configuration({"routing":{"enabled":"yes"}})

    def test_context_requires_reservation_and_excludes_history(self):
        first=self.doc["tasks"][0]
        first["history"]=[{"event":"note","reason":"PRIVATE_HISTORY_NOT_CONTEXT"}]
        self.doc["tasks"][1]["history"]=[{"event":"note","reason":"OTHER_TASK_NOT_CONTEXT"}]
        self.save()
        self.cmd("context",first["id"],ok=False)
        self.cmd("start",first["id"])
        before=self.state.read_bytes()
        packet=self.cmd("context",first["id"])
        self.assertEqual(packet["task"]["acceptance"],first["acceptance"])
        self.assertEqual(packet["task"]["checks"],first["checks"])
        self.assertNotIn("PRIVATE_HISTORY",json.dumps(packet))
        self.assertNotIn("OTHER_TASK",json.dumps(packet))
        self.assertEqual(self.state.read_bytes(),before)
        self.assertEqual(analytics.summary(self.root)["contexts"],1)

    def test_direct_dependency_receipt_and_evidence(self):
        first=self.doc["tasks"][0]
        receipt={"task_id":first["id"],"summary":"S"*1500,
                 "checks":[{"name":c,"exit_code":0,"evidence":"ORIGINAL_EVIDENCE"} for c in first["checks"]]}
        first.update(status="DONE",attempts=1,receipt=receipt)
        self.save()
        second=self.doc["tasks"][1]
        self.cmd("start",second["id"])
        packet=self.cmd("context",second["id"])
        dep=packet["dependencies"][0]
        self.assertTrue(dep["summary_truncated"])
        self.assertNotIn("ORIGINAL_EVIDENCE",json.dumps(packet))
        self.assertEqual(self.cmd("evidence",first["id"])["receipt"],receipt)

    def test_disabled_analytics_and_read_only_missing(self):
        self.assertIsNone(analytics.summary(self.root)["tokens"])
        self.assertFalse((self.root/".ai/contexto").exists())
        self.policy.write_text('{"analytics":{"enabled":false}}')
        first=self.doc["tasks"][0]["id"]
        self.cmd("start",first);self.cmd("context",first)
        self.assertFalse((self.root/".ai/contexto").exists())

    def test_aggregate_concurrency_and_manual_dedup(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertTrue(all(pool.map(lambda _:analytics.record(self.root,"cache_hit","ollama"),range(24))))
        self.assertEqual(analytics.summary(self.root)["cache_hits"],24)
        self.assertIsNone(analytics.summary(self.root)["tokens"])
        sample=str(uuid.uuid4())
        self.assertTrue(analytics.record_usage(self.root,sample,"sonnet",100,20))
        self.assertFalse(analytics.record_usage(self.root,sample,"sonnet",100,20))
        with self.assertRaises(ValueError): analytics.record_usage(self.root,sample,"sonnet",99,20)
        result=analytics.summary(self.root)
        self.assertEqual(result["tokens"],120)
        self.assertEqual(result["usage_samples"],1)

    def test_provider_observed_success_error_cache_hit(self):
        d=maintenance.dist
        p=d.settings(self.root)
        p["providers"]=["ollama","llamacpp"]
        with patch.object(d,"request_provider",side_effect=[d.ProviderUnavailable("offline"),"summary"]):
            d.distill(self.root,"material",p)
            d.distill(self.root,"material",p)
        stats=analytics.summary(self.root)
        self.assertEqual((stats["provider_calls"],stats["provider_errors"],stats["cache_hits"]),(2,1,1))
        self.assertIsNone(stats["tokens"])

    def test_cache_and_sessions_maintenance(self):
        d=maintenance.dist
        cache=d.safe_dir(self.root,".ai/contexto/cache")
        expired="a"*64;fresh="b"*64
        d.cache_write(cache,expired,"old");d.cache_write(cache,fresh,"new")
        file=cache/(expired+".json");obj=json.loads(file.read_text());obj["created"]=time.time()-8*86400;file.write_text(json.dumps(obj))
        other=cache/"unknown.json";other.write_text("{}")
        locks=d.safe_dir(self.root,".ai/contexto/locks");(locks/"keep.lock").touch()
        sessions=d.safe_dir(self.root,".ai/sesiones");old=sessions/"old.md";old.write_text("original");os.utime(old,(time.time()-31*86400,)*2)
        fresh_session=sessions/"fresh.md";fresh_session.write_text("new")
        before=self.state.read_bytes()
        preview=maintenance.run(self.root)
        self.assertEqual((preview["expired_cache"],preview["old_sessions"]),(1,1))
        self.assertTrue(file.exists() and old.exists())
        report=maintenance.run(self.root,apply=True)
        self.assertEqual((report["deleted_cache"],report["archived_sessions"]),(1,1))
        self.assertFalse(file.exists() or old.exists())
        self.assertTrue((cache/(fresh+".json")).exists() and other.exists() and fresh_session.exists() and (locks/"keep.lock").exists())
        self.assertEqual(next((self.root/".ai/contexto/archive/sesiones").glob("*.md")).read_text(),"original")
        self.assertEqual(self.state.read_bytes(),before)
        self.assertEqual(maintenance.run(self.root,apply=True)["deleted_cache"],0)

    def test_archive_plan_only_closed_and_preserves_everything(self):
        with self.assertRaises(ValueError): maintenance.run(self.root,archive_plan=True)
        for t in self.doc["tasks"]: t.update(status="SKIPPED")
        self.save();before=self.state.read_bytes()
        out=maintenance.run(self.root,apply=True,archive_plan=True)
        self.assertEqual((self.root/".ai/contexto/archive/planes"/out["archived_plan"]).read_bytes(),before)
        self.assertEqual(self.state.read_bytes(),before)

    def test_analytics_and_maintenance_reject_symlink(self):
        target=self.root/"outside";target.mkdir()
        (self.root/".ai/contexto").symlink_to(target,target_is_directory=True)
        self.assertFalse(analytics.record(self.root,"cache_hit","ollama"))
        with self.assertRaises(ValueError): maintenance.run(self.root,apply=True)
        self.assertFalse(list(target.iterdir()))

if __name__=="__main__": unittest.main()

class P5Tests(unittest.TestCase):
    def test_summary_budget(self):
        doc=json.loads((ROOT/"examples/tareas.json").read_text())
        t=dict(doc["tasks"][0],depends=list("ABCDE"))
        tasks={i:{"status":"DONE","receipt":{"summary":"a"*1000}} for i in t["depends"]}
        packet=planificar.context_packet(doc,tasks,t,{})
        self.assertEqual(sum(len(d["summary"]) for d in packet["dependencies"]),2400)
        self.assertTrue(all(d["summary_truncated"] for d in packet["dependencies"]))
        with self.assertRaises(ValueError):
            planificar.context_packet(doc,tasks,t,{"context_limits":{"dependency_chars":False}})

    def test_ready_readonly_and_brief(self):
        with tempfile.TemporaryDirectory() as td:
            state=Path(td)/".ai/tareas.json"
            state.parent.mkdir()
            original=(ROOT/"examples/tareas.json").read_bytes()
            state.write_bytes(original)
            def cli(*args):
                return json.loads(subprocess.check_output([sys.executable,str(SCRIPT/"planificar.py"),*args],cwd=td))
            self.assertEqual(cli("ready")["next"],cli("next")["next"])
            full=cli("report")
            report=state.with_suffix(".md").read_bytes()
            summary=cli("report","--brief")
            self.assertEqual(sum(summary["counts"].values()),len(full["tasks"]))
            self.assertNotIn("tasks",summary)
            self.assertEqual(report,state.with_suffix(".md").read_bytes())
            self.assertEqual(original,state.read_bytes())

    def test_skill_warning_keeps_hints(self):
        doc=json.loads((ROOT/"examples/tareas.json").read_text())
        t=dict(doc["tasks"][0],skills=["demo"],skill_pins={"demo":"a"*64})
        with patch.object(planificar.skills_catalog.safe,"read_safe",return_value=b"a"*17000):
            packet=planificar.context_packet(doc,{},t,{})
        self.assertTrue(packet["skill_warning"]["confirm_before_read"])
        self.assertEqual(packet["task"]["skill_hints"][0]["name"],"demo")

    def test_attention_capped(self):
        result=planificar.brief([{"id":str(i),"status":"FAILED"} for i in range(50)])
        self.assertEqual(len(result["attention"]),12)
        self.assertEqual(result["more"],38)
