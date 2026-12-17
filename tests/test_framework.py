import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT/"global/skills/orquestar/planificar.py"
sys.path.insert(0,str(SCRIPT.parent))
DETECT = ROOT/"global/skills/bootstrap/detectar.py"
DISTILL = ROOT/"global/skills/orquestar/destilar-gratis.py"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


plan=load("plan",SCRIPT)
detect=load("detect",DETECT)
distill=load("distill",DISTILL)
install=load("install",ROOT/"install.py")


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.doc=json.loads((ROOT/"examples/tareas.json").read_text())

    def test_graph(self):
        tasks=plan.validate(self.doc)
        self.assertEqual(plan.next_wave(tasks,3,2),["T001"])

    def test_duplicate(self):
        self.doc["tasks"].append(copy.deepcopy(self.doc["tasks"][0]))
        with self.assertRaisesRegex(ValueError,"duplicate"):
            plan.validate(self.doc)

    def test_missing_dependency(self):
        self.doc["tasks"][0]["depends"]=["nope"]
        with self.assertRaisesRegex(ValueError,"missing"):
            plan.validate(self.doc)

    def test_cycle(self):
        self.doc["tasks"][0]["depends"]=["T004"]
        with self.assertRaisesRegex(ValueError,"circular"):
            plan.validate(self.doc)

    def test_unknown_agent(self):
        self.doc["tasks"][0]["agent"]="unknown"
        with self.assertRaisesRegex(ValueError,"unknown agent"):
            plan.validate(self.doc)

    def test_readonly_agent_cannot_write(self):
        self.doc["tasks"][0]["writes"]=["file.py"]
        with self.assertRaisesRegex(ValueError,"read-only"):
            plan.validate(self.doc)

    def test_bad_path(self):
        self.doc["tasks"][0]["reads"]=["../secret"]
        with self.assertRaisesRegex(ValueError,"scope"):
            plan.validate(self.doc)

    def complete_first(self):
        t=self.doc["tasks"][0]
        t.update(status="DONE",attempts=1,receipt={"task_id":"T001","summary":"ok","checks":[{"name":"contrato localizado","exit_code":0,"evidence":"verified"}]})

    def test_parallel(self):
        self.complete_first()
        tasks=plan.validate(self.doc)
        self.assertEqual(plan.next_wave(tasks,3,2),["T002","T003"])
        self.assertEqual(plan.next_wave(tasks,1,2),["T002"])

    def test_write_conflict(self):
        self.complete_first()
        self.doc["tasks"][2]["writes"]=["backend"]
        self.assertEqual(plan.next_wave(plan.validate(self.doc),3,2),["T002"])

    def test_read_write_conflict(self):
        self.complete_first()
        self.doc["tasks"][2]["reads"]=["backend/api.py"]
        self.assertEqual(plan.next_wave(plan.validate(self.doc),3,2),["T002"])

    def test_unknown_scope_exclusive(self):
        self.complete_first()
        self.doc["tasks"][1]["writes"]=["**"]
        self.assertEqual(plan.next_wave(plan.validate(self.doc),3,2),["T002"])

    def test_block_dependents(self):
        self.doc["tasks"][0].update(status="FAILED",attempts=1)
        tasks=plan.validate(self.doc)
        self.assertEqual(plan.effective(tasks,"T004"),"BLOCKED")
        self.assertEqual(plan.next_wave(tasks,3,2),[])

    def test_bad_evidence(self):
        self.complete_first()
        self.doc["tasks"][0]["receipt"]["checks"][0]["exit_code"]=1
        with self.assertRaisesRegex(ValueError,"failed check"):
            plan.validate(self.doc)

    def test_missing_evidence(self):
        self.complete_first()
        self.doc["tasks"][0]["receipt"]["checks"]=[]
        with self.assertRaisesRegex(ValueError,"cover"):
            plan.validate(self.doc)

    def test_empty_plan(self):
        self.doc["tasks"]=[]
        with self.assertRaisesRegex(ValueError,"nonempty"):
            plan.validate(self.doc)

    def test_cli_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"tasks.json"
            p.write_text(json.dumps(self.doc))
            def cli(*args,code=0):
                r=subprocess.run([sys.executable,str(SCRIPT),"--file",str(p),"--policy",str(Path(tmp)/"missing"),*args],capture_output=True,text=True)
                self.assertEqual(r.returncode,code,r.stderr)
                return json.loads(r.stdout) if code==0 else None
            self.assertEqual(cli("next")["next"],["T001"])
            cli("start","T002",code=1)
            cli("start","T001")
            self.assertEqual(cli("next")["next"],[])
            cli("recover","T001","--reason","agent stopped")
            self.assertEqual(cli("status")["tasks"][1]["status"],"BLOCKED")
            cli("retry","T001","--reason","different approach")
            cli("start","T001")
            receipt=Path(tmp)/"receipt.json"
            receipt.write_text(json.dumps({"task_id":"T001","summary":"verified","checks":[{"name":"contrato localizado","exit_code":0,"evidence":"actual result"}]}))
            cli("finish","T001","done","--receipt",str(receipt))
            self.assertEqual(cli("next")["next"],["T002","T003"])
            cli("start","T002","T003")
            cli("recover","T002","--reason","interrupted")
            cli("retry","T002","--reason","retry")
            cli("start","T002")
            cli("recover","T002","--reason","failed again")
            cli("retry","T002","--reason","third attempt",code=1)
            cli("report")
            self.assertTrue(p.with_suffix(".md").is_file())


class BootstrapTests(unittest.TestCase):
    def test_monorepo_and_manager(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=Path(tmp)
            (r/"backend").mkdir()
            (r/"frontend").mkdir()
            (r/"backend/pyproject.toml").write_text('[project]\nname="api"\ndependencies=["fastapi","pytest"]')
            (r/"frontend/package.json").write_text('{"packageManager":"pnpm@9","scripts":{"test":"vitest"},"dependencies":{"phaser":"*"}}')
            result=detect.detect(r)
            components={c["path"]:c for c in result["components"]}
            self.assertIn("fastapi",components["backend"]["stack"])
            self.assertIn("phaser",components["frontend"]["stack"])
            self.assertEqual(components["frontend"]["commands"]["test"][0]["candidate"],"pnpm run test")
            self.assertEqual(components["backend"]["commands"]["test"][0]["candidate"],"pytest")
    def test_no_invented_pytest(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=Path(tmp)
            (r/"pyproject.toml").write_text('[project]\nname="api"')
            self.assertNotIn("test",detect.detect(r)["components"][0]["commands"])


class DistillTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)

    def test_explicit_and_lines(self):
        (self.root/"code.py").write_text("print(1)\nprint(2)")
        (self.root/"other.py").write_text("not selected")
        data=distill.collect(self.root,["code.py"],1000)
        self.assertIn("2: print(2)",data)
        self.assertNotIn("not selected",data)

    def test_secrets_and_binary(self):
        for name,content in [(".env","FAKE=abc"),("secret.pem","fake"),("db.sqlite","fake"),("config.py","password = 'syntheticvalue'"),("dump.txt","a\0b")]:
            (self.root/name).write_text(content)
            with self.subTest(name=name),self.assertRaises(ValueError):
                distill.collect(self.root,[name],1000)

    def test_missing_and_traversal(self):
        for name in ("missing.py","../escape.py","/tmp/out.py"):
            with self.subTest(name=name),self.assertRaises(ValueError):
                distill.collect(self.root,[name],1000)

    def test_budget(self):
        (self.root/"code.py").write_text("a"*100)
        with self.assertRaises(ValueError):
            distill.collect(self.root,["code.py"],10)

    def test_symlink(self):
        (self.root/"real.py").write_text("safe")
        (self.root/"link.py").symlink_to(self.root/"real.py")
        with self.assertRaises(ValueError):
            distill.collect(self.root,["link.py"],1000)

    def test_local_failure_no_fallback(self):
        (self.root/"code.py").write_text("print(1)")
        import os
        cwd=Path.cwd()
        try:
            os.chdir(self.root)
            with patch.object(sys,"argv",["distilar","--file","code.py","--no-cache"]),patch.object(distill,"request_provider",side_effect=distill.ProviderUnavailable("offline")) as mock:
                self.assertEqual(distill.main(),2)
                self.assertEqual(mock.call_count,2)
            self.assertFalse(list((self.root/".ai/contexto").glob("contexto-*.md")))
        finally:
            os.chdir(cwd)


class InstallTests(unittest.TestCase):
    def test_preview_install_repeat_preserve(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=Path(tmp)
            g=r/"global"
            p=r/"project"
            p.mkdir()
            (p/"CLAUDE.md").write_text("user rules")
            self.assertEqual(install.install(p,g,"global",False,False),2)
            self.assertFalse(g.exists())
            self.assertEqual(install.install(p,g,"global",False,True),2)
            self.assertTrue((g/"agents/arquitecto.md").is_file())
            self.assertEqual((p/"CLAUDE.md").read_text(),"user rules")
            self.assertEqual(install.install(p,g,"global",False,True),2)
    def test_symlink_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/"outside").write_text("original")
            (p/"CLAUDE.md").symlink_to(p/"outside")
            with self.assertRaises(ValueError):
                install.install(p,p/"global","project",False,True)
            self.assertEqual((p/"outside").read_text(),"original")


if __name__=="__main__":
    unittest.main()
