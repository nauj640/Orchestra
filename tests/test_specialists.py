"""Offline P1 integration, no Claude/model calls."""
import importlib.util
import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SKILL=ROOT/"global/skills/orquestar"
sys.path.insert(0,str(SKILL))
import panel
import specialists
from test_rc2 import task
spec=importlib.util.spec_from_file_location("p1_generator",ROOT/"global/skills/crear-agente/crear_agente.py")
generator=importlib.util.module_from_spec(spec);spec.loader.exec_module(generator)


class Specialists(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.ai=self.root/".ai";self.ai.mkdir()
        self.agents=self.root/".claude/agents";self.agents.mkdir(parents=True)
        self.ledger=self.ai/"tareas.json"
        self.policy=self.ai/"politica.json";self.policy.write_text("{}")
        self.tasks=[task("A",writes=["a.py"]),task("B",writes=["b.py"]),
                    task("C",role="tester",depends=["A"])]
        self.save()

    def save(self):
        self.ledger.write_text(json.dumps({"version":1,"source":"spec.md","tasks":self.tasks}))
    def read(self):
        return json.loads(self.ledger.read_text())["tasks"]
    def cmd(self,script,*args,ok=True):
        p=subprocess.run([sys.executable,str(SKILL/script),*args],cwd=self.root,capture_output=True,text=True)
        if ok:
            self.assertEqual(p.returncode,0,p.stderr)
            return json.loads(p.stdout)
        self.assertNotEqual(p.returncode,0,p.stdout)
        return p
    def planner(self,*args,**kw):
        return self.cmd("planificar.py",*args,**kw)
    def registry(self,*args,**kw):
        return self.cmd("specialists.py",*args,**kw)
    def definition(self,name="coder-python",profile="coder",**kw):
        p=self.agents/(name+".md")
        p.write_text(generator.generar(name,profile,mision="MISION_PRIVADA",**kw),encoding="utf-8")
        return p
    def approved(self,name="coder-python",role="implementador",profile="coder",**kw):
        p=self.definition(name,profile,**kw)
        args=("register",name,"--role",role)
        prev=self.registry(*args)
        self.registry(*args,"--apply","--confirm",prev["confirm"])
        return p
    def assign(self,i="A",name="coder-python"):
        prev=self.planner("assign",i,name)
        return self.planner("assign",i,name,"--apply","--confirm",prev["confirm"])
    def receipt(self,i):
        p=self.ai/(i+".json")
        p.write_text(json.dumps(dict(task_id=i,summary="tested",checks=[dict(name="check",exit_code=0,evidence="test")])))
        return str(p)

    def test_legacy_no_registry_no_write(self):
        self.assertEqual(self.registry("list"),{"agents":[]})
        self.assertEqual(self.planner("next"),{"next":["A","B"]})
        self.assertEqual(self.planner("validate"),{"valid":True,"tasks":3})
        self.assertFalse((self.ai/"agentes.json").exists())
        self.planner("workflow")
        self.assertFalse((self.ai/"agentes.json").exists())

    def test_generator_all_six_roles_compatible(self):
        for profile,role in generator.BASE_ROLES.items():
            name="spec-"+profile
            self.definition(name,profile)
            e,_=specialists.definition(self.root,name,role)
            self.assertEqual(e["model"],specialists.MIN_MODEL[role])
        with self.assertRaises(ValueError):generator.generar("arch-x","arquitectura",modelo="sonnet")
        with self.assertRaises(ValueError):generator.generar("default","coder")
        self.definition("generic-x","generico")
        self.registry("register","generic-x","--role","implementador",ok=False)

    def test_register_explicit_approval_and_changed_definition(self):
        p=self.definition()
        prev=self.registry("register","coder-python","--role","implementador")
        self.assertIn("MISION_PRIVADA",prev["definition"])
        self.assertFalse((self.ai/"agentes.json").exists())
        self.registry("register","coder-python","--role","implementador","--apply",ok=False)
        p.write_text(p.read_text()+"\nChanged\n")
        self.registry("register","coder-python","--role","implementador","--apply","--confirm",prev["confirm"],ok=False)
        self.assertFalse((self.ai/"agentes.json").exists())

    def test_role_model_and_tools_never_inferred(self):
        p=self.definition()
        self.registry("register","coder-python","--role","code-reviewer",ok=False)
        original=p.read_text()
        for bad in (original.replace("model: sonnet","model: haiku"),
                    original.replace("Bash\n", "Bash, Agent\n"),
                    original.replace("model: sonnet","model: sonnet\npermissionMode: bypassPermissions")):
            p.write_text(bad)
            self.registry("register","coder-python","--role","implementador",ok=False)
        self.assertFalse((self.ai/"agentes.json").exists())

    def test_collision_and_symlink(self):
        p=self.definition()
        d=self.agents/"other";d.mkdir()
        other=d/"duplicate.md";other.write_text(p.read_text())
        self.registry("register","coder-python","--role","implementador",ok=False)
        other.unlink();outside=self.root/"outside.md";p.rename(outside);p.symlink_to(outside)
        self.registry("register","coder-python","--role","implementador",ok=False)

    def test_registry_tamper_no_fallback(self):
        self.approved();self.assign()
        (self.ai/"agentes.json").write_text('{"version":2,"agents":{}}')
        self.assertEqual(self.planner("next")["next"],["B"])
        self.planner("dispatch","A",ok=False)
        self.assign(name="default")
        self.assertTrue(self.planner("validate")["valid"])

    def test_duplicate_registry_json_fails_closed(self):
        self.approved();self.assign()
        p=self.ai/"agentes.json"
        data=p.read_text().replace('"version": 1','"version": 1, "version": 1')
        p.write_text(data)
        self.assertIn("A",self.planner("next")["specialist_issues"])
        self.assertEqual(self.planner("next")["next"],["B"])

    def test_assignment_preserves_contract_and_preview(self):
        self.approved()
        raw=self.ledger.read_bytes()
        preview=self.planner("assign","A","coder-python")
        self.assertEqual(raw,self.ledger.read_bytes())
        self.planner("assign","A","coder-python","--apply",ok=False)
        self.planner("assign","C","coder-python",ok=False)
        self.assign()
        rows=self.read();before=self.tasks[0]
        self.assertEqual({k:v for k,v in rows[0].items() if k not in {"history","specialist","specialist_pin"}},{k:v for k,v in before.items() if k!="history"})
        self.assertEqual(rows[1:],self.tasks[1:])
        self.assertEqual(rows[0]["history"][0]["event"],"assign")
        self.assertEqual(rows[0]["specialist"],"coder-python")
        self.assertEqual(self.policy.read_text(),"{}")
        self.assertEqual(preview["route"]["model"],"sonnet")

    def test_assignment_approval_bound_to_ledger_and_route(self):
        self.approved()
        prev=self.planner("assign","A","coder-python")
        self.tasks[0]["title"]="changed";self.save()
        self.planner("assign","A","coder-python","--apply","--confirm",prev["confirm"],ok=False)
        prev=self.planner("assign","A","coder-python")
        self.policy.write_text('{"routing":{"enabled":false}}')
        self.planner("assign","A","coder-python","--apply","--confirm",prev["confirm"],ok=False)

    def test_workflow_and_dispatch_context(self):
        self.approved()
        w=self.planner("workflow")
        self.assertEqual([[t["id"] for t in wave] for wave in w["waves"]],[["A","B"],["C"]])
        self.assertEqual(w["choices"]["implementador"],[{"name":"coder-python","model":"sonnet"}])
        self.assign()
        r=self.planner("dispatch","A","B")
        a,b=r["packets"]
        self.assertEqual(a["task"]["agent"],"implementador")
        self.assertEqual(a["route"]["specialist"],"coder-python")
        self.assertEqual(a,self.planner("context","A"))
        self.assertNotIn("specialist",b["task"])
        self.assertEqual(self.read()[0]["history"][-1]["specialist"],"coder-python")
        self.planner("assign","C","default",ok=False)
        self.planner("finish-batch","--done",self.receipt("A"),self.receipt("B"))
        self.planner("assign","A","default",ok=False)
        self.assertEqual(self.planner("next")["next"],["C"])

    def test_route_floor_and_disabled(self):
        self.approved(modelo="opus")
        self.tasks[0]["complexity"]="fast";self.save()
        self.policy.write_text('{"routing":{"allow_fast_writes":true}}')
        self.assign()
        route=self.planner("route","A")
        self.assertEqual((route["base_recommended_model"],route["model"]),("haiku","opus"))
        self.policy.write_text('{"routing":{"enabled":false}}')
        route=self.planner("route","A")
        self.assertIsNone(route["model"]);self.assertEqual(route["declared_model"],"opus")

    def test_modified_definition_and_reregister_requires_reassign(self):
        p=self.approved();self.assign()
        p.write_text(p.read_text()+"\nChanged\n")
        n=self.planner("next");self.assertEqual(n["next"],["B"]);self.assertIn("A",n["specialist_issues"])
        self.planner("validate",ok=False);self.planner("dispatch","A",ok=False)
        prev=self.registry("register","coder-python","--role","implementador")
        self.registry("register","coder-python","--role","implementador","--apply","--confirm",prev["confirm"])
        self.assertIn("obsoleta",self.planner("next")["specialist_issues"]["A"])
        self.assign();self.assertEqual(self.planner("next")["next"],["A","B"])

    def test_unregister_and_revert_without_deleting_agent(self):
        p=self.approved();self.assign()
        prev=self.registry("unregister","coder-python")
        self.registry("unregister","coder-python","--apply","--confirm",prev["confirm"])
        self.assertTrue(p.exists())
        self.assertEqual(self.planner("next")["next"],["B"])
        self.assign(name="default")
        self.assertNotIn("specialist",self.read()[0])
        self.assertEqual(self.planner("next")["next"],["A","B"])

    def test_active_drift_recovery_or_finish_remain_possible(self):
        p=self.approved();self.assign();self.planner("dispatch","A")
        p.unlink()
        self.planner("context","A",ok=False)
        self.planner("finish","A","done","--receipt",self.receipt("A"))
        self.assertTrue(self.planner("validate")["valid"])
        self.assertEqual(self.read()[0]["status"],"DONE")
        self.assertEqual(self.planner("status")["tasks"][0]["specialist"],"coder-python")

    def test_verify_cannot_bypass_selected_tester(self):
        self.approved("qa-python","tester","qa")
        argv=["python","-c","print(1)"]
        self.tasks=[task("Q",role="tester",checks=[shlex.join(argv)])];self.save()
        self.policy.write_text(json.dumps({"direct_checks":[argv]}))
        self.assign("Q","qa-python")
        raw=self.ledger.read_bytes()
        self.planner("verify","Q",ok=False);self.assertEqual(raw,self.ledger.read_bytes())
        self.assign("Q","default")
        self.assertEqual(self.planner("verify","Q")["status"],"DONE")

    def test_panel_shows_pin_and_stale_issue_not_prompt(self):
        p=self.approved();self.assign()
        d=panel.snapshot(self.ledger,self.policy,self.root,include_git=False)
        row=d["tasks"][0];self.assertEqual(row["specialist"],"coder-python")
        self.assertEqual(row["agent"],"implementador");self.assertTrue(row["ready"])
        self.assertIsNone(d["elapsed"])
        self.assertTrue(d["specialists"][0]["valid"])
        self.assertNotIn("MISION_PRIVADA",json.dumps(d))
        self.assertNotIn("sha256",json.dumps(d["specialists"]))
        p.unlink()
        d=panel.snapshot(self.ledger,self.policy,self.root,include_git=False)
        self.assertFalse(d["tasks"][0]["ready"]);self.assertIn("Especialista",d["tasks"][0]["reason"])
        self.assertFalse(d["specialists"][0]["valid"])
        self.assertEqual(d["next"],["B"])


if __name__=="__main__":unittest.main()
