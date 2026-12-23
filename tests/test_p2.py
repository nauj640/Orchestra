"""Offline regression for the paired experiment. No model session needed."""
import json
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import p2
from scripts.p2_reference import response


class Paired(unittest.TestCase):
    def test_isolated(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(p2.b,'external') as external, patch.object(p2.b,'claude') as cli:
            root=Path(tmp)
            data=p2.launch(list(p2.SPECS),{},root,response)
            external.assert_not_called()
            cli.assert_not_called()
            self.assertEqual(len(data['runs']),4)
            self.assertEqual([r['cases'] for r in data['runs']],[15,15,18,18])
            for r in data['runs']:
                self.assertEqual(r['status'],'Completo')
                self.assertTrue(r['integration'] and r['qa'] and r['history'] and r['waiting'])
                self.assertEqual(len(r['calls']),6)
                self.assertIsNone(r['summary']['claude'])
                folder=root/'local'/r['project']/r['arm']
                view=(folder/'cambios.html').read_text(encoding='utf8')
                self.assertIn('T003 · Creado',view)
                self.assertIn('T003-R1 · Modificado',view)
                self.assertEqual(view.count('<details>'),4)
                self.assertNotIn('T014',view)
            for start in [0,2]:
                a,b=data['runs'][start:start+2]
                self.assertEqual([r['prompt_sha256'] for r in a['calls']],[r['prompt_sha256'] for r in b['calls']])
            with zipfile.ZipFile(root/'resultados-P2.zip') as archive:
                self.assertEqual(set(archive.namelist()),{'informe.html','resultados.json'})
                self.assertEqual(json.loads(archive.read('resultados.json'))['mode'],'SIMULACIÓN')

    def test_unknown_stops(self):
        with patch.object(p2.b,'claude') as cli:
            with self.assertRaises(p2.Stop):
                p2.call(dict(calls=[{}]),'Claude','T002','test',{},None)
            cli.assert_not_called()

    def test_code_filter(self):
        for src in ('import os','def test():\n    return open("file")','def test():\n    while True: pass'):
            with self.assertRaises((ValueError,p2.Stop)):p2.validate(src,'test')

    def test_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=p2.launch(['MMO'],{},Path(tmp),lambda *a:'def apilar(cantidad, limite): return []')
            self.assertEqual(len(d["runs"]),2)
            self.assertEqual(len(d['runs'][0]['calls']),1)
            self.assertIsNone(d['reduction_pct']['MMO'])

    def test_reduction(self):
        def sample(n):
            return dict(status='Completo',spec='x',suite='y',calls=[
                dict(provider='Claude',usage=dict(inputTokens=n,outputTokens=n),control=False),
                dict(provider='Claude',usage=dict(inputTokens=200,outputTokens=200),control=True)])
        self.assertEqual(p2.compare([sample(100),sample(60)]),40)
        self.assertIsNone(p2.compare([sample(100),dict(sample(60),status='Fallido')]))

    def test_external_formats(self):
        with patch.object(p2.b.http.client,'HTTPSConnection') as conn:
            reply=conn.return_value.getresponse.return_value
            reply.status=200
            reply.read.return_value=b'{"choices":[{"message":{"content":[{"text":"ok"}]}}]}'
            self.assertEqual(p2.b.external('OpenRouter','secret')[0],'ok')
            for payload in [b'{}',b'{"choices":[{"message":{}}]}',b'{"choices":[{"finish_reason":"length"}]}']:
                reply.read.return_value=payload
                with self.assertRaises(p2.b.Unavailable):p2.b.external('OpenRouter','secret')

    def test_spaces(self):
        _,suite,_=p2.fixture('Energia')
        src=response('T003','agrupar(',False)
        self.assertTrue(p2.case_check(src,suite,'T003','agrupar',False))
        self.assertFalse(p2.case_check(src.replace('out[k]=','out[k.strip()]='),suite,'T003','agrupar',False))

    def replay(self,defects,extra=1):
        def simulate(task,prompt,control):
            if task.startswith('T014-R') and int(task.split('-R')[1])<=len(defects):
                return json.dumps(dict(ok=False,defectos=defects[int(task.split('-R')[1])-1]))
            if task=='T003-R2':self.assertIn(p2.CHANGE,prompt)
            return response(task,prompt,control)
        with tempfile.TemporaryDirectory() as tmp:
            d=p2.launch(['Energia'],{},Path(tmp),simulate,extra)
            self.assertEqual(len(d['runs']),2)
            for run in d['runs']:
                self.assertTrue(run['history'] and run['waiting'])
                self.assertEqual(sum(c['control'] for c in run['calls']),1)
                self.assertTrue((Path(tmp)/'local'/'Energia'/run['arm']/'T014-R1.json').exists())
            return d['runs'][-1]

    def test_revision(self):
        r=self.replay([[dict(tarea='T003',motivo='Conservar espacios')]])
        self.assertEqual(r['status'],'Completo')
        self.assertEqual([x['task'] for x in r['calls'][6:]],['T003-R2','T014-R2'])

    def test_redirect(self):
        r=self.replay([[dict(tarea='T002',motivo='Revisar precisión')]])
        self.assertEqual(r['status'],'Completo')
        self.assertEqual(r['calls'][6]['provider'],'Groq')
        self.assertEqual(r['calls'][6]['task'],'T002-R1')

    def test_stops(self):
        reason=[dict(tarea='T003',motivo='Conservar espacios')]
        for defects,k,msg,n in [([reason],0,'límite',6),([reason,reason],2,'repetido',8),
                                 ([['indeterminado']],1,'manual',6)]:
            r=self.replay(defects,k)
            self.assertIn(msg,r['status'])
            self.assertEqual(len(r['calls']),n)

    def test_budget(self):
        with patch.object(p2.b,'claude') as cli:
            with self.assertRaises(p2.Stop):
                p2.call(dict(budget=5,calls=[dict(usage=dict(inputTokens=3,outputTokens=2))]),'Claude','T002','x',{},None)
            cli.assert_not_called()

    def test_metered_adapters(self):
        sequence=iter(['T001','T002','T003','T003-R1','T003-R1','T014-R1','T003-R2','T014-R2']*2)
        def provider(*args):
            key=next(sequence)
            answer=('{"ok":false,"defectos":[{"tarea":"T003","motivo":"conservar espacios"}]}'
                    if key=='T014-R1' else response(key,args[-1],False))
            return answer,'test',dict(inputTokens=20,outputTokens=10),None
        with tempfile.TemporaryDirectory() as tmp, patch.object(p2.b,'setting',return_value=''), \
             patch.object(p2.m.web_claude,'allowed',side_effect=OSError), \
             patch.object(p2.b,'claude',provider), patch.object(p2.b,'external',provider):
            x=p2.launch(['Energia'],dict(Gemini='mock',Groq='mock'),Path(tmp))
            self.assertEqual([(r['status'],len(r['calls']),r['summary']['all']) for r in x['runs']],
                             [('Completo',8,210)]*2)
