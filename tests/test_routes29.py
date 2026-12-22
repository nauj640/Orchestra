import os, json, sys, tempfile, subprocess, threading, unittest
from unittest.mock import patch
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
import test_mission
import test_studio
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'global/skills/orquestar'))
import mission as m
import engines as e


class Reviews(unittest.TestCase):
    setUp=test_mission.Mission.setUp
    add=test_mission.Mission.add
    command=test_mission.Mission.command
    send=test_mission.Mission.send
    create=test_mission.Mission.create
    finish=test_mission.Mission.finish

    def test_return(self):
        a=self.create()
        b=self.create(depends=[a])
        self.finish(a)
        before=m.load(self.root)[1][a]
        self.send('gate',b,gate=dict(back=a,limit=1,minutes=60,tokens=100))
        with self.assertRaises(ValueError):self.send('launch',b)
        self.send('return-gate',b,owner='QA',reason='Añadir casos')
        rev=a+'-R1'
        with self.assertRaises(ValueError):self.send('accept-gate',b,confirm=True)
        self.send('discard',rev)
        with self.assertRaises(ValueError):self.send('accept-gate',b,confirm=True)
        self.send('restore-revision',rev)
        self.send('approve',rev)
        self.finish(rev)
        with self.assertRaises(ValueError):self.send('return-gate',b,owner='QA',reason='Otra ronda')
        self.send('accept-gate',b,confirm=True)
        self.finish(b)
        tasks=m.load(self.root)[1]
        self.assertEqual(tasks[a],before)
        self.assertIn(rev,tasks[b]['depends'])

    def test_stale_and_recover(self):
        a=self.create()
        self.finish(a)
        first=self.command('revision',a,reason='Prueba',owner='QA')
        other=self.command('revision',a,reason='Otra',owner='QA')
        m.change(first)
        m.change(first)
        with self.assertRaises(ValueError):m.change(other)
        self.send('discard',a+'-R1')
        self.send('revision',a,reason='Otra',owner='QA')
        self.send('restore-revision',a+'-R1')
        self.assertEqual(set(m.load(self.root)[0]['mission']['drafts']),{a+'-R1',a+'-R2'})

    def test_studio(self):
        s=test_studio.StudioTest()
        s.setUp()
        self.addCleanup(s.doCleanups)
        gate=dict(back='B',minutes=60,tokens=3000,limit=2)
        s.edit(lambda d:d['tasks'][2].update(gate=gate))
        s.cmd('studio.py','--draft',s.draft,ok=False)
        gate['back']='A'
        s.edit(lambda d:d['tasks'][2].update(gate=gate))
        s.apply()
        self.assertFalse(s.read()['tasks'][2]['gate']['approved'])

    def route(self,engine='local-api',model='abc',port=1234):
        return dict(engine=engine,model=model,port=port,timeout=10,limit=96000)

    def store(self,t,route,scope='task',mode='normal'):
        v=e.inspect(self.root,t,dict(op='route-list'))
        e.inspect(self.root,t,dict(op='route-save',revision=v['revision'],mode=mode,preset='personalizado',route=route,scope=scope))

    def test_inheritance(self):
        t=dict(id='T003',agent='tester')
        for s in e.SCOPES:
            self.store(t,self.route(model=s),s)
            self.assertEqual(e.resolve(self.root,t)['model'],s)
        self.store(t,None)
        self.assertEqual(e.resolve(self.root,t)['model'],'project-role')
        other=Path(str(self.root)+'2')
        self.assertEqual(e.resolve(other,t)['model'],'role')
        with self.assertRaises(ValueError):e.verify(self.root,t,self.route(),{})
        self.store(t,self.route(),'task','local')
        with self.assertRaises(ValueError):e.authorize(self.route('openai'),{})
        self.store(t,self.route(),'task','off')
        with self.assertRaises(ValueError):e.authorize(self.route(),{})

    def test_local(self):
        requests=[]
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append(self.path)
                self.rfile.read(int(self.headers['content-length']))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"choices":[{"message":{"content":"OK"}}],"usage":{"prompt_tokens":5,"completion_tokens":2}}')
        with HTTPServer(('127.0.0.1',0),Handler) as server:
            threading.Thread(target=server.handle_request,daemon=True).start()
            result=e.api(self.route(port=server.server_port),'test')
        self.assertEqual(result,('OK',5,2))
        self.assertEqual(requests,['/v1/chat/completions'])

    def test_cli(self):
        for engine,msg in [('opencode',dict(type='text',part=dict(text='yes'))),
                           ('codex',dict(type='item.completed',item=dict(type='agent_message',text='yes')))]:
            with patch.object(subprocess,'run',return_value=subprocess.CompletedProcess([],0,json.dumps(msg).encode())) as proc:
                self.assertEqual(e.run_cli(engine,self.route(engine,'provider/test'),'sample')[0],'yes')
                self.assertNotIn('sample',proc.call_args.args[0])
                self.assertEqual(proc.call_args.kwargs['input'],b'sample')
                self.assertFalse(Path(proc.call_args.kwargs['cwd']).exists())
        with self.assertRaises(ValueError):e.validate(self.route('opencode','--bad'))


import test_web_claude


class WebRoute(unittest.TestCase):
    setUp=test_web_claude.Web.setUp
    cmd=test_web_claude.Web.cmd
    store=Reviews.store
    route=Reviews.route

    def test_local_worker(self):
        import web_claude as w
        m.change(self.cmd('new',card=self.card))
        ident=m.snapshot(self.root)['tasks'][0]['id']
        m.change(self.cmd('approve',ids=[ident]))
        task=m.load(self.root)[1][ident]
        route=self.route()
        self.store(task,route,mode='local')
        packets=[]
        ready=threading.Event()
        def capture(root,job,policy):
            packets.append(job[3])
            ready.set()
        with patch.object(m,'execute',capture),patch.object(w,'ask',side_effect=AssertionError):
            m.web_action(self.cmd('run',confirm=True,task=ident,route29=route))
            self.assertTrue(ready.wait(5))
            example=dict(summary='Listo',content='Texto',ok=True,evidence={'Resumen':'Contiene texto'})
            with patch.object(e,'api',return_value=(json.dumps(example),10,2)) as api:
                ok,receipt=w.worker(self.root,packets[0])
                self.assertTrue(ok)
                self.assertEqual(receipt['engine'],'local-api')
                self.assertEqual(receipt['requested_model'],'abc')
                self.assertNotIn('_route29',api.call_args.args[1])
                self.assertEqual((self.root/'salida.md').read_text(),'Texto')

    def test_default_policy(self):
        with patch.object(e.shutil,'which',return_value=str(self.root/'claude')):
            with self.assertRaises(ValueError):
                test_web_claude.w.allowed({'mission_engines':['local-api']})
