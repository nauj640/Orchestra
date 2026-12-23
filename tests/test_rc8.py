"""Offline flow and QA checks with a temporary local repository."""
import base64,io,json,os,subprocess,sys,tempfile,unittest,uuid,zipfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'global/skills/orquestar'))
import mission as m
import web_claude as web

class RC8(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve()
        self.root=base/'project'
        env=patch.dict(os.environ,ORCHESTRA_HOME=str(base/'home'))
        env.start()
        self.addCleanup(env.stop)
        m.home().mkdir()
        self.addCleanup(m.flows.clear)
        subprocess.run(['git','init','-q',str(self.root)],check=True)
        a=m.card(dict(title='First',agent='implementador',acceptance='Test',checks=['ok'],reads=[],writes=['a.md'],references=[],depends=[]),{},'A')
        b=m.card(dict(title='Next',agent='implementador',acceptance='Test',checks=['ok'],reads=['a.md'],writes=['b.md'],references=[],depends=['A']),{'A':a},'B')
        m.save(self.root,dict(version=1,source='SPEC.md',tasks=[a,b]))
        m.change(dict(op='register',root=str(self.root),name='Test',request='1'))
        self.id=m.board()['projects'][0]['id']
    def cmd(self,op,**kw):
        return dict(project=self.id,op=op,rev=m.snapshot(self.root)['rev'],request=uuid.uuid4().hex,**kw)
    def wave(self,mode='Automático'):
        m.change(self.cmd('autonomy',mode=mode))
        return m.web_action(self.cmd('wave',mode=mode,ids=['A','B'],models={'A':'sonnet','B':'sonnet'},confirm=True))
    def close(self,passed):
        doc,ts,_=m.load(self.root)
        t=ts['A']
        del t['worker']
        (self.root/'a.md').write_text('example')
        m.plan.close_task(t,dict(task_id='A',summary='ok',checks=[dict(name='ok',exit_code=0,evidence='test')]),passed,m.now())
        m.save(self.root,doc)
    @patch.object(m.threading,'Thread')
    @patch.object(web,'allowed',return_value='claude')
    def test_auto(self,allowed,thread):
        self.wave()
        self.close(True)
        m.change(self.cmd('pause'))
        m.poll_flows()
        self.assertEqual(m.load(self.root)[1]['B']['status'],'PENDING')
        m.change(self.cmd('resume'))
        m.poll_flows()
        self.assertEqual(m.load(self.root)[1]['B']['status'],'RUNNING')
    @patch.object(m.threading,'Thread')
    @patch.object(web,'allowed',return_value='claude')
    def test_stop_on_failure(self,allowed,thread):
        self.wave()
        self.close(False)
        m.poll_flows()
        self.assertFalse(m.flows[self.root]['active'])
        self.assertEqual(m.load(self.root)[1]['B']['status'],'PENDING')
    @patch.object(web,'allowed',return_value='claude')
    def test_manual_and_semi(self,allowed):
        for mode in ('Manual','Semiautomático'):
            with self.assertRaises(ValueError):self.wave(mode)
    def test_model_and_metrics(self):
        (self.root/'.ai/politica.json').write_text('{"routing":{"allow_fast_writes":false}}')
        with self.assertRaises(ValueError):m.change(self.cmd('model',ids=['A'],model='haiku'))
        m.change(self.cmd('model',ids=['A'],model='opus'))
        self.assertEqual(m.snapshot(self.root)['tasks'][0]['model'],'opus')
        report=m.web_action(self.cmd('export'))
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(report['zip']))) as f:
            self.assertEqual(len(json.loads(f.read('metricas.json'))['tasks']),2)
        (self.root/'a.md').write_text('local edit')
        self.assertIn('+local edit',m.web_action(self.cmd('changes',task='A'))['changes'][0]['lines'])
    def test_verdict_and_correction(self):
        doc,ts,_=m.load(self.root)
        a=ts['A']
        m.plan.reserve(ts,['A'],2,2,m.now())
        m.plan.close_task(a,dict(task_id='A',summary='ok',checks=[dict(name='ok',exit_code=0,evidence='ok')]),True,m.now())
        q=m.card(dict(title='Review',agent='code-reviewer',acceptance='Review',checks=['review'],reads=['a.md'],writes=[],references=['A'],depends=['A']),ts,'Q')
        doc['tasks'].append(q)
        ts['Q']=q
        m.plan.reserve(ts,['Q'],2,2,m.now())
        issue=dict(id='A',level='minor',text='Typo')
        answer=dict(ok=True,issues=[issue])
        self.assertEqual(web.verdict(answer,q)[0],'Con observaciones')
        issue['level']='blocking'
        verdict,items=web.verdict(answer,q)
        self.assertEqual(verdict,'Rechazado')
        m.plan.close_task(q,dict(task_id='Q',summary='Fail',verdict=verdict,issues=items,checks=[]),False,m.now())
        m.save(self.root,doc)
        def fix(paths):m.change(self.cmd('correction',ids=['Q'],index=0,paths=paths))
        with self.assertRaises(ValueError):fix(['else.md'])
        fix(['a.md'])
        draft=m.snapshot(self.root)['tasks'][-1]
        self.assertEqual((draft['status'],draft['references']),('DRAFT',['A','Q']))
        with self.assertRaises(ValueError):fix(['a.md'])
    def test_compact(self):
        compact=json.loads(web.compact(dict(task={},dependencies=[]),{'a':'abc','b':'abc'}))
        self.assertEqual(compact['same_content_as'],{'b':'a'})
