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
            self.assertEqual([r['cases'] for r in data['runs']],[15,15,17,17])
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
            self.assertEqual(len(d['runs']),1)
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
