import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
SKILL=ROOT/"global/skills/orquestar"
sys.path.insert(0,str(SKILL))
import mission as m


class Mission(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve()
        env=patch.dict(os.environ,ORCHESTRA_HOME=str(base/"home"))
        env.start()
        self.addCleanup(env.stop)
        m.home().mkdir()
        self.root=base/"MMO"
        self.add(self.root)
        self.project=m.board()["projects"][0]["id"]
        self.item=dict(title="Guía",acceptance="Documentar",agent="implementador",references=[],
                       depends=[],reads=[],writes=["docs/items.md"],checks=["ejemplos"])

    def add(self,path):
        subprocess.run(["git","init","-q",str(path)],check=True)
        m.change(dict(op="register",root=str(path),name=path.name,request="register"))

    def command(self,op,*ids,**kw):
        return dict(op=op,ids=list(ids),request=m.secrets.token_hex(8),project=self.project,
                    rev=m.snapshot(self.root)["rev"],**kw)

    def send(self,*args,**kw):
        m.change(self.command(*args,**kw))

    def create(self,**kw):
        self.send("new",card=dict(self.item,**kw))
        i=m.snapshot(self.root)["tasks"][-1]["id"]
        self.send("approve",i)
        return i

    def finish(self,i):
        doc,tasks,_=m.load(self.root)
        t=tasks[i]
        m.plan.reserve(tasks,[i],3,2,m.now())
        m.plan.close_task(t,dict(task_id=i,summary="OK",checks=[
            dict(name=n,exit_code=0,evidence="test") for n in t["checks"]]),True,m.now())
        m.save(self.root,doc)

    def test_registration_collision_disconnect(self):
        other=self.root.parent/"Sharon"
        self.add(other)
        self.assertRaises(ValueError,self.add,self.root)
        for root in (self.root,other):
            m.save(root,json.loads((ROOT/"examples/tareas.json").read_text()))
        row=m.snapshot(self.root)["tasks"][0]
        self.assertIsNone(row["worker"])
        self.assertIs(row["queued"],False)
        self.assertIs(row["priority"],False)
        self.assertEqual(row["references"],[])
        self.send("priority","T001")
        self.assertNotIn("priority",m.load(other)[1]["T001"])
        other.rename(other.with_name("moved"))
        self.assertIn("error",m.board()["projects"][1])
        self.assertEqual(len(m.board()["projects"][0]["tasks"]),4)

    def test_links_and_qa(self):
        refs=[self.create(writes=[]) for _ in range(3)]
        self.finish(refs[0])
        self.finish(refs[1])
        qa=dict(self.item,agent="code-reviewer",writes=[],references=refs)
        self.assertRaises(ValueError,self.send,"new",card=qa)
        doc=self.create(references=refs,depends=refs)
        self.assertNotIn(doc,m.ready(self.root,m.load(self.root)[1],{}))
        self.finish(refs[2])
        review=self.create(**qa)
        tasks=m.load(self.root)[1]
        self.assertEqual(tasks[review]["depends"],refs)
        self.assertIn("QA conjunto",tasks[review]["checks"])
        self.assertEqual(tasks[doc]["writes"],["docs/items.md"])
        self.finish(doc)
        tasks=m.load(self.root)[1]
        tasks[refs[0]]["receipt"]["summary"]="changed"
        self.assertTrue(m.stale(tasks[doc],tasks))
        self.assertRaises(ValueError,self.send,"new",card=dict(qa,writes=["src"]))

    def test_queue_revision_and_pause(self):
        i=self.create()
        cmd=self.command("launch",i)
        old=self.command("priority",i)
        m.change(cmd)
        m.change(cmd)
        self.assertRaises(ValueError,m.change,old)
        self.send("pause-all")
        self.assertIsNone(m.claim(self.root,m.digest({}),"fake"))
        self.send("resume-all")
        self.send("withdraw",i)
        self.assertFalse(m.load(self.root)[1][i].get("queued"))

    def test_rule_modes(self):
        i=self.create()
        policy=dict(auto_flow=True,mission_auto_agents=["tester"])
        m.plan.atomic_json(self.root/".ai/politica.json",policy)
        for auto in (False,True):
            self.send("rule",card=dict(self.item,title=str(auto),agent="tester",references=[i],
                      writes=[]),trigger=i,when="DONE",auto=auto)
        self.finish(i)
        doc,tasks,policy=m.load(self.root)
        self.assertTrue(m.generate(doc,tasks,policy))
        self.assertFalse(m.generate(doc,tasks,policy))
        m.save(self.root,doc)
        self.assertEqual(len(tasks),2)
        self.assertTrue(doc["tasks"][-1]["queued"])
        draft=next(iter(doc["mission"]["drafts"]))
        self.send("mode",rule=doc["mission"]["rules"][0]["id"],auto=True)
        self.assertNotIn(draft,m.load(self.root)[1])
        self.send("discard",draft)
        self.assertFalse(m.load(self.root)[0]["mission"]["drafts"])

    def direct(self,script):
        argv=["python","-c",script]
        self.root.joinpath(".ai").mkdir(exist_ok=True)
        policy={"direct_checks":[argv]}
        m.plan.atomic_json(self.root/".ai/politica.json",policy)
        i=self.create(agent="tester",writes=[],checks=[shlex.join(argv)])
        self.send("launch",i)
        return i,m.digest(policy)

    def test_direct(self):
        i,key=self.direct("print(123)")
        m.execute(self.root,m.claim(self.root,key,None),key)
        self.assertEqual(m.load(self.root)[1][i]["status"],"DONE")

    @unittest.skipUnless(os.name=="nt" or sys.platform.startswith("linux"),"Windows or Linux")
    def test_isolated_control(self):
        # Create a real child per attempt. Its counter must stop independently
        # of both the parent's state label and the neighbouring process.
        child = ("import os,time; f=open(str(os.getppid())+'.ticks','ab',buffering=0); "
                 "exec('for _ in range(600): f.write(bytes(1)); time.sleep(.04)')")
        script = ("import sys,subprocess;"
                  f"subprocess.run([sys.executable,'-c',{child!r}],check=True)")
        ids=[self.direct(script)[0] for _ in range(2)]
        files=[]
        def wait_for(predicate):
            for _ in range(100):
                if predicate():
                    return
                time.sleep(.05)
            self.fail("No progress from child")

        key=m.digest(m.load(self.root)[2])
        threads=[]

        def stop_remaining():
            # A failed assertion must not leave the sibling holding its log
            # when TemporaryDirectory starts removing the test workspace.
            if any(thread.is_alive() for thread in threads):
                try:
                    self.send("stop-all")
                finally:
                    for thread in threads:
                        thread.join(5)
                    self.assertFalse(any(thread.is_alive() for thread in threads))

        self.addCleanup(stop_remaining)

        def wait(i,phase):
            for _ in range(100):
                # Windows readers can prevent os.replace while the file is open.
                # Share the worker's ledger lock only for the snapshot.
                with m.lock(m.ledger(self.root)):
                    t=m.load(self.root)[1][i]
                if t.get("worker",{}).get("phase")==phase:
                    return
                time.sleep(.04)
            self.fail(str(t))
        for i in ids:
            th=threading.Thread(target=m.execute,args=(self.root,m.claim(self.root,key,None),key))
            th.start()
            threads.append(th)
            wait(i,"active")
            wait_for(lambda:len(list(self.root.glob("*.ticks")))==len(threads))
            files.extend(f for f in self.root.glob("*.ticks") if f not in files)
            wait_for(lambda:files[-1].stat().st_size>1)
        a,b=ids
        def size(index):
            return files[index].stat().st_size
        self.send("suspend",a)
        wait(a,"paused")
        wait(b,"active")
        count,neighbour=size(0),size(1)
        wait_for(lambda:size(1)>neighbour+5)
        self.assertEqual(size(0),count)
        self.send("continue",a)
        wait(a,"active")
        wait_for(lambda:size(0)>count+2)
        self.send("suspend",a)
        wait(a,"paused")
        self.send("stop",a)
        threads[0].join(3)
        wait(b,"active")
        count,neighbour=size(0),size(1)
        wait_for(lambda:size(1)>neighbour+5)
        self.assertEqual(size(0),count)
        self.send("stop-all")
        threads[1].join(3)
        neighbour=size(1)
        time.sleep(.25)
        self.assertEqual(size(1),neighbour)
        self.assertTrue(all(t["status"]=="FAILED" for t in m.load(self.root)[1].values()))

    def test_api(self):
        import http.client
        import re
        m.save(self.root,json.loads((ROOT/"examples/tareas.json").read_text()))
        with m.ThreadingHTTPServer(("127.0.0.1",0),m.handler()) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                http=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=5)
                def request(method,path,headers=None,body=None,expected=200):
                    http.request(method,path,body,headers or {})
                    response=http.getresponse()
                    raw=response.read().decode()
                    self.assertEqual(response.status,expected,raw[:100])
                    return raw
                html=request("GET","/mission")
                token=re.search(r"'X-Orchestra-Token': '([^']+)'",html)[1]
                api="/api/mission"
                request("GET",api,expected=403)
                headers={"Content-Type":"application/json","X-Orchestra-Token":token}
                self.assertEqual(json.loads(request("GET",api,headers))["projects"][0]["name"],"MMO")
                cmd=json.dumps(self.command("new",card=self.item))
                request("POST",api,headers,cmd,403)
                headers["Origin"]=f"http://127.0.0.1:{server.server_port}"
                request("POST",api,headers,cmd)
                request("POST",api,headers,cmd)
                self.assertEqual(len(m.load(self.root)[0]["mission"]["drafts"]),1)
                for view in ("monitor","studio"):
                    request("GET",f"/mission/project/{self.project}/{view}")
            finally:
                server.shutdown()

    def test_coordinator_take(self):
        i=self.create()
        self.send("launch",i)
        cli=[sys.executable,str(SKILL/"mission.py"),"take"]
        result=subprocess.run(cli,cwd=self.root,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)["reserved"],[i])
        self.assertNotEqual(subprocess.run(cli,cwd=self.root,capture_output=True).returncode,0)

    def test_browser_if_available(self):
        import shutil
        chrome=shutil.which("google-chrome") or shutil.which("chromium")
        if os.name=="nt":
            chrome=next((str(p) for key in ("ProgramFiles","ProgramFiles(x86)","LOCALAPPDATA")
                         if key in os.environ
                         for p in [Path(os.environ[key])/"Google/Chrome/Application/chrome.exe"]
                         if p.is_file()),None)
        if not chrome or (os.name!="nt" and subprocess.run([chrome,"--version"],capture_output=True).returncode):
            self.skipTest("Chrome unavailable")
        m.save(self.root,json.loads((ROOT/"examples/tareas.json").read_text()))
        scenario="""
        window.addEventListener('load',async()=>{
          await refresh(true);
          document.querySelectorAll('#projects button')[1].click();
          // Grouped views can sort blocked cards before their prerequisites.
          const mode=document.getElementById('groupBy');
          if(mode.value!=='recent')throw Error('default activity grouping');
          mode.value='project';
          mode.dispatchEvent(new Event('change'));
          const toggle=()=>document.querySelector('#cards .groupTitle').click();
          toggle();
          if(document.querySelector('#cards article'))throw Error('collapse');
          toggle();
          for(const id of ['T001','T002'])
            document.querySelector('#cards article input[aria-label="Seleccionar '+id+'"]').click();
          const buttons=Array.from(document.querySelectorAll('#bulk button'));
          if(!buttons.find(b=>b.textContent==='Crear revisión').disabled) throw Error('QA');
          buttons.find(b=>b.textContent==='Crear tarea con la selección').click();
          for(const [k,v] of Object.entries({title:'Manual',acceptance:'Documentar',checks:'Ejemplo'}))
            document.querySelector('[name="'+k+'"]').value=v;
          if(document.querySelector('[name=references]').value!=='T001, T002')throw Error('references');
          document.getElementById('form').requestSubmit();
        });
        """
        class Browser(m.handler()):
            def respond(self,code,content,kind):
                if self.path=="/mission":
                    content=content.replace("</script>",scenario+"</script>")
                super().respond(code,content,kind)
        with m.ThreadingHTTPServer(("127.0.0.1",0),Browser) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                subprocess.run([chrome,"--headless","--disable-gpu","--disable-background-networking",
                    "--user-data-dir="+str(self.root.parent/"browser"),"--dump-dom",
                    "--virtual-time-budget=5000",f"http://127.0.0.1:{server.server_port}/mission"],
                    check=True,capture_output=True,timeout=35)
                draft=next(iter(m.load(self.root)[0]["mission"]["drafts"].values()))
                self.assertEqual(draft["references"],["T001","T002"])
            finally:
                server.shutdown()

    def test_documentation_and_qa_adapter(self):
        adapter=self.root.parent/"fixture.py"
        adapter.write_text("""#!/usr/bin/env python3
import json,sys,pathlib
packet=json.load(sys.stdin)
t=packet["task"]
assert len(packet["references"])==3
if t["agent"]=="implementador":
    assert t["writes"]==["docs/items.md"]
    path=pathlib.Path(t["writes"][0])
    path.parent.mkdir()
    path.write_text(" ".join(r["id"] for r in packet["references"]))
else:
    assert t["agent"]=="code-reviewer" and t["writes"]==[]
print(json.dumps(dict(task_id=t["id"],summary="simulated",checks=[
    dict(name=k,exit_code=0,evidence="fixture") for k in t["checks"]])))
""")
        adapter.chmod(0o700)
        refs=[self.create(writes=[]) for _ in range(3)]
        for i in refs:
            self.finish(i)
        policy={"mission_adapter_agents":["implementador","code-reviewer"]}
        m.plan.atomic_json(self.root/".ai/politica.json",policy)
        for role in policy["mission_adapter_agents"]:
            i=self.create(agent=role,references=refs,depends=refs,
                          writes=self.item["writes"] if role=="implementador" else [])
            self.send("launch",i)
            subprocess.run([sys.executable,str(SKILL/"mission.py"),"work","--adapter",
                            str(adapter),"--once"],check=True,cwd=self.root,capture_output=True)
            task=m.load(self.root)[1][i]
            self.assertEqual(task["status"],"DONE",task)
            self.assertEqual((self.root/"docs/items.md").read_text().split(),refs)
        self.assertEqual(len(task["receipt"]["checks"]),5)

    def test_future_qa_and_policy_downgrade(self):
        i=self.create()
        self.send("rule",card=dict(self.item,references=[i],agent="code-reviewer",writes=[]),
                  trigger=i,when="DONE",auto=True)
        doc,tasks,policy=m.load(self.root)
        self.assertFalse(m.generate(doc,tasks,policy))
        self.finish(i)
        doc,tasks,policy=m.load(self.root)
        self.assertTrue(m.generate(doc,tasks,policy))
        self.assertEqual(len(doc["mission"]["drafts"]),1)
        self.assertEqual(len(tasks),1)
        self.assertFalse(m.generate(doc,tasks,policy))

    def test_worker_stop(self):
        i,key=self.direct("import time;time.sleep(15)")
        job=m.claim(self.root,key,None)
        th=threading.Thread(target=m.execute,args=(self.root,job,key))
        th.start()
        for _ in range(100):
            if m.load(self.root)[1][i]["worker"]["phase"]=="active":
                break
            time.sleep(.05)
        self.send("stop",i)
        th.join(6)
        self.assertFalse(th.is_alive())
        task=m.load(self.root)[1][i]
        self.assertEqual(task["status"],"FAILED")
        self.assertNotIn("worker",task)
        self.assertIn("Cancelada",task["receipt"]["summary"])

class AtomicLedger(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "tareas.json"
        self.path.write_bytes(b'{"old":true}')

    def test_transient_windows_errors_reuse_one_temp(self):
        replace = os.replace
        for code in (5, 32, 33):
            with self.subTest(code=code):
                attempts = []

                def transient(src, dst):
                    attempts.append(src)
                    if len(attempts) == 1:
                        error = PermissionError("locked")
                        error.winerror = code
                        raise error
                    replace(src, dst)

                with patch.object(os, "replace", transient), patch.object(time, "sleep") as pause:
                    m.plan.atomic_json(self.path, {"code": code})
                pause.assert_called_once()
                self.assertEqual(len(attempts), 2)
                self.assertEqual(attempts[0], attempts[1])
                self.assertEqual(json.loads(self.path.read_bytes()), {"code": code})

    def test_persistent_and_unrelated_errors_leave_original_intact(self):
        for code, calls in ((5, 7), (112, 1), (None, 1)):
            with self.subTest(code=code):
                error = PermissionError("write denied")
                if code is not None:
                    error.winerror = code
                with patch.object(os, "replace", side_effect=error) as replace, patch.object(time, "sleep") as pause:
                    with self.assertRaises(PermissionError) as raised:
                        m.plan.atomic_json(self.path, {"new": True})
                self.assertIs(raised.exception, error)
                self.assertEqual(replace.call_count, calls)
                self.assertEqual(pause.call_count, calls - 1)
                self.assertEqual(self.path.read_bytes(), b'{"old":true}')
                self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    @unittest.skipUnless(os.name == "nt", "Windows file sharing")
    def test_real_windows_reader_releases_ledger(self):
        # Release on the first backoff, with no scheduler timing assumptions.
        with self.path.open("rb") as reader:
            with patch.object(time, "sleep", side_effect=lambda _: reader.close()):
                m.plan.atomic_json(self.path, {"new": True})
        self.assertEqual(json.loads(self.path.read_bytes()), {"new": True})
