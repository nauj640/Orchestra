import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

HERE=Path(__file__).resolve().parents[1]/'global/skills/orquestar'
sys.path.insert(0,str(HERE))
import mission as m

class Proposals(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve()
        src=base/'MMO'
        self.root=src
        env=patch.dict(os.environ,ORCHESTRA_HOME=str(base/'home'))
        env.start()
        self.addCleanup(env.stop)
        m.home().mkdir()
        subprocess.run(['git','init','-q',str(src)],check=True)
        doc=dict(version=1,source='SPEC.md',tasks=[
            dict(id=i,title=i,acceptance='OK',agent='implementador',reads=[],writes=[i+'.py'],checks=['test'],
                 status='PENDING',attempts=0,history=[],depends=[]) for i in ('T001','T002','T003')])
        m.save(src,doc)
        m.change(dict(op='register',root=str(src),name='MMO',request='start'))
        self.key=m.board()['projects'][0]['id']
        with patch.object(m.web_claude,'allowed',side_effect=AssertionError('No CLI')):
            source=m.web_action(self.cmd('example'))['text']
            self.cards=m.web_action(self.cmd('preview',text=source))['cards']
    def cmd(self,op,ids=None,**kw):
        return dict(project=self.key,rev=m.snapshot(self.root)['rev'],op=op,ids=ids or [],request=uuid4().hex,**kw)
    def send(self,*a,**kw):
        m.change(self.cmd(*a,**kw))
    def test_inventory(self):
        cards=self.cards
        self.assertEqual([x['id'] for x in cards],['T004','T005','T006','T007','T008'])
        self.assertEqual(cards[2]['depends'],['T002','T004','T005'])
        self.assertIn('1980',cards[2]['acceptance'])
        self.assertEqual(cards[3]['depends'],['T004','T005','T006'])
        self.assertEqual(cards[4]['writes'],[])
        self.assertIn('README.md',cards[4]['reads'])
        self.assertEqual(cards[4]['references'],['T004','T005','T006','T007'])
        cmd=self.cmd('draft-batch',cards=cards[::-1])
        m.change(cmd)
        m.change(cmd)
        rows=m.snapshot(self.root)['tasks'][3:]
        self.assertEqual(len(rows),5)
        self.assertTrue(all(x['status']=='DRAFT' and not x['queued'] and not x['worker'] for x in rows))
        with self.assertRaises(ValueError):self.send('draft-batch',cards=cards)
        with self.assertRaises(ValueError):self.send('approve',['T006'])
        with self.assertRaises(ValueError):self.send('discard',['T004'])
        with self.assertRaises(ValueError):self.send('approve',[x['id'] for x in cards])
        self.assertEqual(len(m.load(self.root)[1]),3)
        self.send('approve',['T007','T006','T005','T004'])
        with self.assertRaises(ValueError):self.send('approve',['T008'])
        for i in ('T001','T002','T003','T004','T005','T006','T007'):
            doc,tasks,policy=m.load(self.root)
            m.plan.reserve(tasks,[i],3,2,m.now())
            m.plan.close_task(tasks[i],dict(task_id=i,summary='ok',checks=[
                dict(name=k,exit_code=0,evidence='test') for k in tasks[i]['checks']]),True,m.now())
            m.save(self.root,doc)
        self.send('approve',['T008'])
        self.assertEqual(m.load(self.root)[1]['T008']['status'],'PENDING')
    def test_invalid_is_atomic(self):
        baseline=m.ledger(self.root).read_bytes()
        for bad in [dict(depends=['T100']),dict(depends=['T006']),dict(writes=['.ai/tareas.json']),
                    dict(writes=['../archivo']),dict(agent='code-reviewer'),dict(queued=True),dict(id='T001')]:
            cards=copy.deepcopy(self.cards)
            cards[0].update(bad)
            with self.assertRaises(ValueError):self.send('draft-batch',cards=cards)
            self.assertEqual(m.ledger(self.root).read_bytes(),baseline)
    def test_partial_and_edit(self):
        self.send('draft-batch',cards=self.cards[:2])
        self.send('draft-batch',cards=self.cards[2:])
        c={k:self.cards[0][k] for k in m.FIELDS}
        self.send('edit',['T004'],card=dict(c,title='Nuevo título'))
        self.assertEqual(m.load(self.root)[0]['mission']['drafts']['T004']['title'],'Nuevo título')
        with self.assertRaises(ValueError):self.send('edit',['T004'],card=dict(c,depends=['T006']))
    def test_json_and_stale(self):
        rows=m.proposals.preview(json.dumps(dict(tasks=self.cards)),{})['cards']
        self.assertEqual(rows,self.cards)
        cmd=self.cmd('draft-batch',cards=self.cards)
        self.send('priority',['T001'])
        with self.assertRaises(ValueError):m.change(cmd)
    def test_missing_and_cycle(self):
        for text in ('No hay propuesta','### T004 · Uno\n### T004 · Dos','### T007 · Demo\n- Depende de: T001-T999999'):
            with self.assertRaises(ValueError):m.proposals.preview(text,{})
        with self.assertRaises(ValueError):self.send('draft-batch',cards=self.cards[2:])
