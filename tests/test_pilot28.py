"""Contract, accounting and local browsing regressions. Offline only."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'global/skills/orquestar'))
import desktop
import mission as m
import pilot
import web_claude as web


class TestPilot(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home=Path(tmp.name).resolve()
        self.root=home/'prueba'
        env=patch.dict(os.environ,ORCHESTRA_HOME=str(home/'profile'))
        env.start()
        self.addCleanup(env.stop)
        m.home().mkdir()
        subprocess.run(['git','init','-q',str(self.root)],check=True)
        (self.root/'base.md').write_text('v1')
        m.change(dict(op='register',root=str(self.root),name='Caso',request='1'))
        self.project=m.board()['projects'][0]['id']
        card=dict(title='Manual',agent='implementador',acceptance='Resumir',checks=['Resumen'],
                  references=[],depends=[],reads=['base.md'],writes=['salida.md'])
        m.change(self.cmd('new',card=card))
        self.i=m.snapshot(self.root)['tasks'][0]['id']
        m.change(self.cmd('approve',ids=[self.i]))
        self.task=m.load(self.root)[1][self.i]

    def cmd(self,op,**kw):
        return dict(project=self.project,op=op,rev=m.snapshot(self.root)['rev'],request='a'+op,**kw)

    def pin(self):
        clauses=[dict(phase='after',op='contains',path='salida.md',value='aprobado')]
        v=m.web_action(self.cmd('contract28',task=self.i,clauses=clauses))
        m.web_action(self.cmd('approve28',task=self.i,clauses=clauses,pin=v['pin'],confirm=True))

    def reserve(self):
        with patch.object(web,'allowed',return_value='no-cli'),patch.object(m.threading,'Thread') as thread:
            m.web_action(self.cmd('run',confirm=True,task=self.i))
            return thread.call_args.kwargs['args'][1][3]

    def worker(self,packet,**extra):
        value=dict(summary='Listo',content='aprobado',ok=True,evidence={'Resumen':'Contiene texto'})
        value.update(extra)
        with patch.object(web,'ask',return_value=dict(answer=json.dumps(value),warning='')) as ask,patch.object(web,'allowed',return_value='no-cli'):
            out=web.worker(self.root,packet)
            self.assertNotIn('_control28',ask.call_args.args[2])
            self.assertNotIn('aprobado',ask.call_args.args[2])
            return out

    def test_contract_success(self):
        self.pin()
        ok,r=self.worker(self.reserve())
        self.assertTrue(ok,r)
        self.assertTrue(r['pilot']['clauses'][0]['ok'])
        self.assertEqual(r['written'],['salida.md'])
        self.assertEqual(r['pilot']['output'],m.digest(web.bundle(self.root,self.task)))

    def test_no_write_on_failure(self):
        self.pin()
        ok,r=self.worker(self.reserve(),content='fallo')
        self.assertFalse(ok)
        self.assertFalse(r['pilot']['clauses'][0]['ok'])
        self.assertFalse((self.root/'salida.md').exists())

    def test_outdated(self):
        self.pin()
        (self.root/'base.md').write_text('otra revisión')
        with self.assertRaisesRegex(ValueError,'obsoleto'):
            self.reserve()

    def test_ticket(self):
        p=self.reserve()
        p['_control28']['ticket']='otra'
        with patch.object(web,'ask',side_effect=AssertionError), self.assertRaises(ValueError):
            web.worker(self.root,p)

    def test_wrong_id(self):
        self.assertFalse(self.worker(self.reserve(),task_id='otra')[0])

    def test_incomplete(self):
        self.assertFalse(self.worker(self.reserve(),evidence={})[0])

    def test_disallow_shell(self):
        with self.assertRaises(ValueError):
            m.web_action(self.cmd('contract28',task=self.i,clauses=[dict(phase='after',op='command',path='salida.md',value='echo')]))

    def test_usage(self):
        t=self.task
        r=dict(task_id=self.i,usage={'m':dict(inputTokens=20,outputTokens=5,cacheReadInputTokens=70)})
        t['history']=[dict(event='start',attempt=1),dict(event='FAILED',receipt=r),
                      dict(event='start',attempt=2),dict(event='DONE',receipt=dict(r,task_id='otro'))]
        a=pilot.simulate(pilot.attempts(t),25)
        self.assertEqual((a['total'],a['coverage'],a['first']['attempt']),(25,1,1))
        self.assertIsNone(pilot.simulate([],0)['total'])

    def test_scope(self):
        t=self.task
        for path in ['CLAUDE.md','specs/a.md','static/a.js','templates/x.py','../test.md']:
            t.update(writes=[path],complexity='fast')
            self.assertNotEqual(pilot.lane(t,{},[path])[0],'fast')
        self.assertIn('base.md',pilot.delta(self.root))
        self.assertEqual(pilot.lane(t,{'routing':{'enabled':False}},None)[0],'off')

    def test_order(self):
        a=dict(task={'id':'t','reads':['z','a']},rules=['ok'])
        b=dict(rules=['ok'],task={'reads':['z','a'],'id':'t'})
        self.assertEqual(web.compact(a,{'z':'x','a':'x'}),web.compact(b,{'a':'x','z':'x'}))
        self.assertTrue(web.compact(a,{}).startswith('{"packet":{"rules":'))
        self.assertNotEqual(web.compact(a,{}),web.compact(dict(a,rules=['no']),{}))

    def test_files(self):
        def read(name):
            return desktop.action(dict(op='file',project='p',path=name),{'p':dict(root=str(self.root))})
        self.assertEqual(base64.b64decode(read('base.md')['content']),b'v1')
        for path in ['../otro.txt','.env','/etc/passwd','C:/x.md','.git/config','secret.json','..\\a.md']:
            with self.assertRaises((ValueError,OSError)):
                read(path)
        if os.name!='nt':
            (self.root/'otro.md').symlink_to(self.root/'base.md')
            with self.assertRaises(ValueError):
                read('otro.md')

    def test_readonly_plain_folder(self):
        path=self.root.parent/'Solo lectura'
        path.mkdir()
        (path/'hola.md').write_text('Hola')
        key=m.change(dict(op='register',request='otro',root=str(path),readonly=True))
        self.assertTrue(next(x for x in m.board()['projects'] if x['id']==key)['readonly'])
        with self.assertRaises(ValueError):
            m.change(dict(op='pause',request='no',project=key))
        for op in ('run','chat','metrics','approve28'):
            with self.assertRaises(ValueError):
                m.web_action(dict(project=key,op=op))
        entries=m.read(m.registry(),{})
        self.assertFalse(desktop.action(dict(project=key,op='doctor'),entries)['repo'])
        self.assertEqual(desktop.action(dict(project=key,op='tree'),entries)['rows'][0]['name'],'hola.md')
        m.change(dict(op='unlink',project=key,request='remove'))
        self.assertEqual(list(path.iterdir()),[path/'hola.md'])

    def test_nested_picker(self):
        folder=self.root/'Subcarpeta'
        folder.mkdir()
        info=desktop.directories(str(folder))
        self.assertEqual(info['root'],str(self.root))
        self.assertEqual(info['parent'],str(self.root))
        self.assertIn('Subcarpeta',[x['name'] for x in desktop.directories(str(self.root))['rows']])

    def test_tree_sizes(self):
        (self.root/'carpeta').mkdir()
        rows={x['name']:x for x in desktop.action(dict(op='tree',project='p'),{'p':dict(root=str(self.root))})['rows']}
        self.assertEqual((rows['base.md']['size'],rows['carpeta']['size']),(2,None))

    def test_system_folder_dialog(self):
        def run(stdout=b'',code=0,command=(['dialogo'],1)):
            done=subprocess.CompletedProcess(['dialogo'],code,stdout,b'')
            with patch.object(desktop,'dialog_command',return_value=command),\
                    patch.object(desktop.subprocess,'run',return_value=done):
                return desktop.action(dict(op='pick-folder',path=''),{})
        self.assertEqual(run((str(self.root)+os.sep+'\n').encode()),dict(available=True,path=str(self.root)))
        self.assertEqual(run(code=1),dict(available=True,path=None))
        self.assertEqual(run(code=3),dict(available=False))
        self.assertEqual(run(command=None),dict(available=False))
        with desktop.PICKER:
            with self.assertRaises(ValueError):
                run()

    def test_dialog_start_folder_is_never_code(self):
        start="/tmp/x'); import os; ('"
        with patch.object(desktop.sys,'platform','win32'),patch.object(desktop.os,'name','nt'):
            argv,_=desktop.dialog_command(start)
        self.assertEqual(argv[1:3],['-I','-c'])
        self.assertNotIn(start,argv[3])
        self.assertEqual(argv[4],start)

    def test_readonly_git(self):
        other=self.root.parent/'Copia'
        subprocess.run(['git','init','-q',str(other)],check=True)
        key=m.change(dict(op='register',root=str(other),request='repo',readonly=True))
        with self.assertRaises(ValueError):
            m.change(dict(op='new',project=key,request='no'))
        self.assertFalse((other/'.ai').exists())
