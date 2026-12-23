"""No inference, no remote connections."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bateria as b


class Bench(unittest.TestCase):
    def test_exact(self):
        answers={k:v for k,(_,v) in b.CASES.items()}
        scores,strict=b.evaluate(json.dumps(answers))
        self.assertTrue(strict and all(scores.values()))
        answers['presupuesto']=0
        self.assertFalse(b.evaluate(json.dumps(answers))[0]['presupuesto'])

    def test_format(self):
        with self.assertRaises(ValueError):b.evaluate('{"qa":[],"qa":[]}')
        self.assertFalse(b.evaluate('```json\n{}\n```')[1])
        self.assertFalse(any(b.evaluate('{}')[0].values()))

    def test_privacy(self):
        with patch.object(b.engines,'settings',return_value={'mode':'local','active':'personalizado'}), \
             patch.object(b.model_manager,'snapshot',return_value={'mode':'normal'}), \
             patch.object(b,'external') as call, patch.object(b,'claude') as cli:
            for name in b.PROVIDERS:
                row=dict(provider=name)
                b.run_one(row,'fake')
                self.assertIn('privacidad',row['status'])
            call.assert_not_called()
            cli.assert_not_called()

    def test_same_fixture(self):
        payload=json.dumps({k:v for k,(_,v) in b.CASES.items()})
        with patch.object(b.http.client,'HTTPSConnection') as conn:
            res=conn.return_value.getresponse.return_value
            res.status=200
            res.read.return_value=json.dumps(dict(choices=[dict(message=dict(content=payload))],
                usage=dict(prompt_tokens=21,completion_tokens=17))).encode()
            for name in ('Gemini','Groq','OpenRouter'):
                answer,_,usage,_=b.external(name,'fake')
                body=json.loads(conn.return_value.request.call_args.args[2])
                self.assertEqual(body['messages'],[dict(role='user',content=b.PROMPT)])
                self.assertEqual(usage['inputTokens'],21)
                self.assertIsNone(usage['cacheReadInputTokens'])
                self.assertEqual(answer,payload)
            self.assertEqual(body['model'],'openrouter/free')

    def test_no_retry(self):
        with patch.object(b.http.client,'HTTPSConnection') as conn,patch.object(b,'setting',return_value=''):
            conn.return_value.getresponse.return_value.status=429
            row={'provider':'Gemini'}
            b.run_one(row,'never-save-this')
            conn.return_value.request.assert_called_once()
            self.assertIn('429',row['status'])
            self.assertNotIn('never-save-this',str(row))

    def test_anonymous_export(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(b,'setting',return_value=''), \
             patch.object(b,'claude',return_value=('{"private":"not-for-export"}','haiku',{},None)):
            row=dict(provider='Claude',requested='haiku')
            b.run_one(row,None)
            b.save(dict(version='dev',date='now',offline=dict(passed=True,cases={}),providers=[row]),Path(tmp))
            with zipfile.ZipFile(Path(tmp)/'resultados.zip') as archive:
                self.assertEqual(set(archive.namelist()),{'resultados.json','informe.html'})
                for entry in archive.namelist():
                    self.assertNotIn(b'not-for-export',archive.read(entry))
