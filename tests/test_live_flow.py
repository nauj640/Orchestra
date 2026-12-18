from pathlib import Path
import tempfile,threading,unittest,sys,subprocess,json,urllib.request
from http.server import ThreadingHTTPServer
ROOT=Path(__file__).resolve().parents[1]
SKILL=ROOT/"global/skills/orquestar"
sys.path.insert(0,str(SKILL))
import panel

class Live(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        ai=self.root/".ai";ai.mkdir()
        self.source=ai/"tareas.json"
        self.policy=ai/"politica.json"
        self.rule={"auto_flow":True,"complete_checks":{"A":["python","-c","pass"]},
                   "direct_checks":[["python","-c","pass"]]}
        self.policy.write_text(json.dumps(self.rule))
        task=dict(id="A",agent="implementador",status="PENDING",history=[],attempts=0,
                  reads=["spec"],writes=["code"],checks=["python -c pass"],title="code",depends=[],acceptance="pass")
        self.tasks=[task,dict(task,id="B",agent="tester",writes=[],depends=["A"]),
                    dict(task,id="R",agent="code-reviewer",writes=[],depends=["B"],checks=["review"])]
        self.write()

    def write(self):
        self.source.write_text(json.dumps(dict(version=1,source="spec",tasks=self.tasks)))

    def cli(self,*args,ok=True):
        p=subprocess.run([sys.executable,str(SKILL/"planificar.py"),*args],cwd=self.root,capture_output=True,text=True)
        self.assertEqual(p.returncode,0 if ok else 1,p.stdout+p.stderr)
        return json.loads(p.stdout if ok else p.stderr)

    def signal(self,event):
        before=self.source.read_bytes()
        e=dict(hook_event_name=event,agent_id="private-agent",agent_type="orchestra:code-reviewer",cwd=str(self.root),session_id="private-session")
        subprocess.run([sys.executable,str(ROOT/"global/hooks/activity.py")],input=json.dumps(e),text=True,check=True)
        self.assertEqual(self.source.read_bytes(),before)

    def test_http_lifecycle(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),panel.make_handler(self.source,self.policy,self.root,False))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def state():
            with opener.open(f"http://127.0.0.1:{server.server_port}/api/state",timeout=4) as res:return json.load(res)
        self.assertEqual(state()["counts"],{"PENDING":3})
        self.assertEqual(self.cli("prepare")["reserved"],["A"])
        self.assertEqual(state()["tasks"][0]["state"],"RUNNING")
        self.cli("prepare",ok=False)
        r=self.cli("advance","A")
        self.assertEqual(r["closed"],{"A":"DONE","B":"DONE"})
        self.assertEqual(r["reserved"],["R"])
        self.assertIn("Delegada",state()["tasks"][2]["reason"])
        self.signal("SubagentStart")
        observed=state()
        self.assertIn("Inicio observado",observed["tasks"][2]["reason"])
        self.assertNotIn("private",json.dumps(observed))
        self.signal("SubagentStop")
        self.assertIn("Fin observado",state()["tasks"][2]["reason"])
        self.assertEqual(state()["counts"]["RUNNING"],1)
        rec=dict(task_id="R",verdict="approved",summary="reviewed",checks=[dict(name="review",exit_code=0,evidence="test")])
        (self.root/"receipt.json").write_text(json.dumps(rec))
        self.cli("finalize","--review","receipt.json")
        self.assertEqual(state()["counts"],{"DONE":3})

    def test_opt_in_and_no_implicit_authority(self):
        self.policy.write_text("{}")
        self.cli("prepare",ok=False)
        self.policy.write_text('{"auto_flow":true}')
        self.assertNotIn("reserved",self.cli("prepare"))
        self.assertEqual(self.cli("ready")["running"],[])

    def test_failed_check_stops(self):
        self.tasks[0]["checks"]=["python -c 'exit(1)'"]
        self.rule["complete_checks"]["A"]=["python","-c","exit(1)"]
        self.policy.write_text(json.dumps(self.rule))
        self.write()
        self.cli("prepare")
        result=self.cli("advance","A")
        self.assertEqual(result["closed"],{"A":"FAILED"})
        self.assertNotIn("reserved",result)

    def test_missing_dispatch(self):
        self.signal("SubagentStart")
        observed=panel.snapshot(self.source,self.policy,self.root,False)
        self.assertEqual(observed["counts"],{"PENDING":3})
        self.assertEqual(observed["agent_signals"][0]["role"],"code-reviewer")
