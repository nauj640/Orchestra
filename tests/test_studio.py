"""Offline P2 end-to-end draft, registry, server and import checks."""
import json
import subprocess
import sys
import tempfile
import threading
import urllib.request
import urllib.error
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
SKILL=ROOT/"global/skills/orquestar"
sys.path.insert(0,str(SKILL))
import studio
import panel
import skills_catalog
import specialists
from test_rc2 import task
from http.server import ThreadingHTTPServer

class StudioTest(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        self.root=Path(d.name);self.ai=self.root/".ai";self.ai.mkdir()
        self.ledger=self.ai/"tareas.json";self.policy=self.ai/"politica.json"
        self.policy.write_text("{}")
        self.tasks=[task("A",writes=["a.py"]),task("B",writes=["b.py"]),task("C",role="tester",depends=["A"])]
        self.save()
        self.draft=self.root/"draft.json"
    def save(self):self.ledger.write_text(json.dumps({"version":1,"source":"spec.md","tasks":self.tasks}))
    def read(self):return json.loads(self.ledger.read_text())
    def cmd(self,script,*args,ok=True):
        r=subprocess.run([sys.executable,str(SKILL/script),*map(str,args)],cwd=self.root,capture_output=True,text=True)
        if ok:self.assertEqual(r.returncode,0,r.stderr);return json.loads(r.stdout)
        self.assertNotEqual(r.returncode,0,r.stdout);return r
    def planner(self,*args,**kw):return self.cmd("planificar.py",*args,**kw)
    def edit(self,mutator=lambda d:None):
        doc=self.read()
        d={"version":1,"kind":"orchestra-workflow","base_sha256":specialists.sha(self.ledger.read_bytes()),
           "tasks":[{"id":t["id"],"depends":t["depends"],"specialist":t.get("specialist"),"skills":t.get("skills",[])} for t in doc["tasks"]],"layout":{"A":{"x":35,"y":50}}}
        mutator(d);self.draft.write_text(json.dumps(d));return d
    def preview(self):return self.cmd("studio.py","--draft",self.draft)
    def apply(self):
        p=self.preview();return self.cmd("studio.py","--draft",self.draft,"--apply","--confirm",p["confirm"])
    def skill(self,name="python-patterns"):
        p=self.root/"my-skill.md";p.write_text("# Private example\nMISION_PRIVADA\n")
        args=("import",name,"--local-file",p)
        prev=self.cmd("skills_catalog.py",*args)
        self.assertFalse((self.ai/"skills.json").exists())
        self.cmd("skills_catalog.py",*args,"--apply","--confirm",prev["confirm"])
        return p
    def test_patch_preserves_task_contract(self):
        self.edit(lambda d:d["tasks"][2]["depends"].append("B"));raw=self.ledger.read_bytes()
        p=self.preview();self.assertEqual(raw,self.ledger.read_bytes())
        self.assertEqual(p["waves"],[["A","B"],["C"]])
        self.assertEqual(p["changes"][0]["id"],"C")
        self.cmd("studio.py","--draft",self.draft,"--apply",ok=False)
        self.apply();actual=self.read()
        self.assertEqual(actual["tasks"][:2],self.tasks[:2])
        t=actual["tasks"][2]
        self.assertEqual(t["depends"],["A","B"])
        self.assertEqual({k:v for k,v in t.items() if k not in {"history","depends"}},{k:v for k,v in self.tasks[2].items() if k not in {"history","depends"}})
        self.assertEqual(t["history"][-1]["event"],"studio")
        self.assertEqual(actual["studio_layout"],{"A":{"x":35,"y":50}})
    def test_cycle_and_contract_mutation_rejected(self):
        self.edit(lambda d:d["tasks"][0]["depends"].append("C"))
        self.cmd("studio.py","--draft",self.draft,ok=False)
        self.edit(lambda d:d["tasks"][0].update(agent="tester"))
        self.cmd("studio.py","--draft",self.draft,ok=False)
        self.edit(lambda d:d.update(layout={"A":{"x":float("inf"),"y":0}}))
        self.cmd("studio.py","--draft",self.draft,ok=False)
    def test_stale_preview_and_running_ledger(self):
        self.edit()
        p=self.preview()
        self.policy.write_text('{"routing":{"enabled":false}}')
        self.cmd("studio.py","--draft",self.draft,"--apply","--confirm",p["confirm"],ok=False)
        self.planner("dispatch","A")
        self.cmd("studio.py","--draft",self.draft,ok=False)
        self.edit()
        self.cmd("studio.py","--draft",self.draft,ok=False)
    def test_demo_cannot_apply(self):
        self.edit(lambda d:d.update(base_sha256="DEMO"))
        self.cmd("studio.py","--draft",self.draft,ok=False)
        self.assertIn("DEMO",studio.demo_page())
    def test_import_assignment_dispatch_and_stale(self):
        self.skill()
        self.edit(lambda d:d["tasks"][0].update(skills=["python-patterns"]))
        self.apply()
        self.assertEqual(self.read()["tasks"][0]["skills"],["python-patterns"])
        packet=self.planner("dispatch","A")["packets"][0]
        self.assertEqual(packet["task"]["skill_hints"][0]["path"],".ai/skills/python-patterns.md")
        self.assertNotIn("MISION_PRIVADA",json.dumps(packet))
        self.assertEqual(self.read()["tasks"][0]["history"][-1]["skills"],["python-patterns"])
        self.planner("recover","A","--reason","test")
        self.planner("retry","A","--reason","retry")
        path=self.ai/"skills/python-patterns.md";path.write_text("changed")
        self.assertEqual(self.planner("next")["next"],["B"])
        self.assertIn("A",self.planner("next")["skill_issues"])
        self.planner("dispatch","A",ok=False)
        self.edit(lambda d:d["tasks"][0].update(skills=[]));self.apply()
        self.assertEqual(self.planner("next")["next"],["A","B"])
    def test_import_confirmation_and_no_overwrite(self):
        p=self.root/"s.md";p.write_text("first")
        args=("import","skill-x","--local-file",p)
        prev=self.cmd("skills_catalog.py",*args)
        p.write_text("second")
        self.cmd("skills_catalog.py",*args,"--apply","--confirm",prev["confirm"],ok=False)
        self.assertFalse((self.ai/"skills").exists())
        p.write_text("first");prev=self.cmd("skills_catalog.py",*args)
        self.cmd("skills_catalog.py",*args,"--apply","--confirm",prev["confirm"])
        p.write_text("different")
        self.cmd("skills_catalog.py",*args,ok=False)
        self.assertEqual((self.ai/"skills/skill-x.md").read_text(),"first")
    def test_unregistered_skill_cannot_apply(self):
        self.edit(lambda d:d["tasks"][0].update(skills=["unapproved"]))
        self.cmd("studio.py","--draft",self.draft,ok=False)
    def test_skill_references_panel_no_content(self):
        self.skill()
        self.edit(lambda d:d["tasks"][0].update(skills=["python-patterns"]));self.apply()
        data=studio.snapshot(self.ledger,self.policy,self.root,False)
        self.assertEqual(data["tasks"][0]["skills"],["python-patterns"])
        self.assertTrue(data["approved_skills"][0]["valid"])
        self.assertNotIn("MISION_PRIVADA",json.dumps(data))
        self.assertEqual(len(data["ecc_catalog"]),328)
    def test_template_validates_but_never_executes(self):
        self.draft.write_text(json.dumps({"kind":"orchestra-template","version":1,"name":"Bug", "nodes":[["A","Fix","implementador",[]],["B","Test","tester",["A"]]],"layout":{}}))
        self.assertEqual(self.cmd("studio.py","--template",self.draft)["waves"],[["A"],["B"]])
        self.cmd("studio.py","--template",self.draft,"--apply",ok=False)
        bad=json.loads(self.draft.read_text());bad["nodes"][0][3]=["B"];self.draft.write_text(json.dumps(bad))
        self.cmd("studio.py","--template",self.draft,ok=False)
    def test_http_studio_stays_read_only(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),panel.make_handler(self.ledger,self.policy,self.root,False))
        th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        url="http://127.0.0.1:"+str(server.server_port)
        with urllib.request.urlopen(url+"/studio") as r:self.assertIn("Workflow Studio",r.read().decode())
        with urllib.request.urlopen(url+"/api/studio") as r:self.assertEqual(json.load(r)["base_sha256"],specialists.sha(self.ledger.read_bytes()))
        with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(urllib.request.Request(url+"/studio",data=b"{}",method="POST"))
        self.assertEqual(e.exception.code,405)
    def test_ecc_import_pinned_git_blob(self):
        root=self.root/"ecc";root.mkdir()
        def git(*args):
            r=subprocess.run(["git","-C",str(root),*args],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr);return r.stdout.strip()
        git("init");git("config","user.email","test@example.invalid");git("config","user.name","Test")
        git("remote","add","origin","https://github.com/affaan-m/ECC.git")
        p=root/"skills/example/SKILL.md";p.parent.mkdir(parents=True);p.write_text("approved object")
        (root/"LICENSE").write_text("MIT test fixture");git("add",".");git("commit","-m","fixture")
        rev=git("rev-parse","HEAD");tree=git("rev-parse","HEAD:skills/example")
        idx={"source":"https://github.com/affaan-m/ECC","revision":rev,"entries":[{"name":"example","tree":tree}]}
        p.write_text("unapproved working-copy modification")
        with patch.object(skills_catalog,"index",return_value=idx):
            raw,notice,source,revision=skills_catalog.read_ecc(root,"example")
            self.assertEqual(raw,b"approved object")
            self.assertEqual(revision,rev);self.assertEqual(notice,b"MIT test fixture")
            git("remote","set-url","origin","https://github.com/untrusted/ECC")
            with self.assertRaises(ValueError):skills_catalog.read_ecc(root,"example")
    def test_template_all_builtins(self):
        for t in studio.static_data()["templates"]:
            data={"kind":"orchestra-template","version":1,"name":t["name"],"nodes":t["nodes"]}
            self.draft.write_text(json.dumps(data))
            self.assertEqual(studio.validate_template(self.draft)["template"],t["name"])
if __name__=="__main__":unittest.main()
