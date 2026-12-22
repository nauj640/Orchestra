"""Offline loop acceptance. Never dispatch a real model or run project code."""
import unittest
from unittest.mock import patch
import test_mission
import mission as m


class Loop(unittest.TestCase):
    add=test_mission.Mission.add
    command=test_mission.Mission.command
    send=test_mission.Mission.send
    finish=test_mission.Mission.finish

    def setUp(self):
        test_mission.Mission.setUp(self)
        self.addCleanup(m.flows.pop,self.root,None)
        self.send('autonomy',mode='Automático')
        self.enterContext(patch.object(m.web_claude,'allowed',return_value='claude'))
        self.enterContext(patch.object(m,'execute',side_effect=AssertionError('No real execution')))
        self.thread=self.enterContext(patch.object(m.threading,'Thread'))
        self.calls=[]
        self.thread.side_effect=lambda **kw: self.fake(kw['args'][1][0])

    def fake(self,task):
        self.calls.append(task)
        return type('Stub',(),{'start':lambda self:None})()

    def setup_plan(self,repeat='qa',limit=3,tokens=200,failed=False):
        doc,tasks,policy=m.load(self.root)
        def add(i,deps,qa=False):
            data=dict(self.item,depends=deps,writes=[] if qa else [i+'.md'],references=deps if qa else [],
                      agent='code-reviewer' if qa else 'implementador')
            t=m.card(data,tasks,i,template=True)
            tasks[i]=t
            doc['tasks'].append(t)
        add('T001',[])
        add('T003',['T001'])
        add('Side',['T001'])
        add('T004',['T003','Side'])
        add('T009',['T003'])
        add('T014',['T004','T009'],True)
        add('T015',['T014'])
        m.save(self.root,doc)
        for i in ('T001','T003','Side','T004','T009','T014'):
            self.finish(i)
        if failed:
            doc,tasks,_=m.load(self.root)
            tasks['T014']['status']='FAILED'
            tasks['T014']['receipt'].update(verdict='Rechazado',summary='error inicial')
            m.save(self.root,doc)
        self.send('gate','T015',gate=dict(back='T003',repeat=repeat,minutes=60,tokens=tokens,limit=limit))
        self.original=self.tasks()

    def tasks(self):
        return m.load(self.root)[1]

    def run_loop(self,**params):
        tasks=self.tasks()
        row=next(t for t in m.snapshot(self.root)['tasks'] if t['id']=='T015')
        cmd=self.command('loop',task='T015',confirm=True,reason='Actualizar requisitos',owner='QA',
                         models={i:m.tools.model(tasks[i],{}) for i in row['segment']})
        m.web_action(dict(cmd,**params))

    def close(self,verdict=None,reason='incidencia',usage=True):
        doc,tasks,_=m.load(self.root)
        t=tasks[self.calls[-1]]
        t.pop('worker')
        ok=verdict not in ('Rechazado','error')
        receipt=dict(task_id=t['id'],summary=reason,checks=[dict(name=k,exit_code=0 if ok else 1,evidence='lab') for k in t['checks']])
        if verdict and verdict!='error':receipt['verdict']=verdict
        if usage:receipt['usage']={'mock':dict(inputTokens=3,outputTokens=2)}
        m.plan.close_task(t,receipt,ok,m.now())
        m.save(self.root,doc)
        m.poll_flows()

    def complete(self,verdict,reason='incidencia'):
        for _ in range(3):self.close()
        self.close(verdict,reason)

    def test_two_rounds_and_reuse(self):
        self.setup_plan(failed=True)
        self.run_loop()
        self.complete('Rechazado')
        self.complete('Aprobado')
        tasks=self.tasks()
        for i,t in self.original.items():
            if i!='T015':self.assertEqual(tasks[i],t)
        self.assertEqual(self.calls,[f'{i}-R{n}' for n in (1,2) for i in ('T003','T004','T009','T014')])
        self.assertEqual(tasks['T004-R2']['depends'],['T003-R2','Side'])
        self.assertEqual(tasks['T014-R2']['references'],['T004-R2','T009-R2'])
        self.assertIn('QA T004-R2',tasks['T014-R2']['checks'])
        self.assertNotIn('QA T004',tasks['T014-R2']['checks'])
        self.assertEqual(tasks['T015']['depends'],['T014-R2'])
        self.assertTrue(m.rounds.waiting(tasks['T015']))
        self.send('accept-gate','T015',confirm=True)
        self.finish('T015')

    def test_auto_clean(self):
        self.setup_plan('auto')
        self.run_loop()
        self.complete('Aprobado')
        self.assertFalse(m.rounds.waiting(self.tasks()['T015']))
        self.assertEqual(self.tasks()['T015']['attempts'],0)

    def test_observations(self):
        self.setup_plan('auto')
        self.run_loop()
        self.complete('Con observaciones')
        self.assertTrue(m.rounds.waiting(self.tasks()['T015']))

    def test_once(self):
        self.setup_plan('segment')
        self.run_loop()
        self.complete('Rechazado')
        self.assertEqual(len(self.calls),4)

    def test_no_progress(self):
        self.setup_plan()
        self.run_loop()
        self.complete('Rechazado','T003-R1 mal')
        self.complete('Rechazado','T003-R2 MAL')
        self.stopped('sin progreso',8)

    def stopped(self,msg,n):
        self.assertFalse(m.flows[self.root]['active'])
        self.assertIn(msg,m.flows[self.root]['message'])
        self.assertEqual(len(self.calls),n)

    def test_limit(self):
        self.setup_plan(limit=1)
        self.run_loop()
        self.complete('Rechazado')
        self.stopped('Límite',4)

    def test_zero(self):
        self.setup_plan(limit=0)
        with self.assertRaises(ValueError):self.run_loop()
        self.send('accept-gate','T015',confirm=True)
        self.assertFalse(self.calls)

    def test_budget(self):
        self.setup_plan(tokens=5)
        self.run_loop()
        self.close()
        self.stopped('Presupuesto',1)

    def test_unknown(self):
        self.setup_plan()
        self.run_loop()
        self.close(usage=False)
        self.stopped('desconocido',1)

    def test_allow_unknown(self):
        self.setup_plan()
        self.run_loop(unknown=True)
        self.close(usage=False)
        self.assertEqual(len(self.calls),2)

    def test_timeout(self):
        self.setup_plan()
        self.run_loop()
        with patch.object(m,'now',return_value='2099-01-01T10:00:00+00:00'):
            self.close()
        self.stopped('Tiempo',1)

    def test_cancel(self):
        self.setup_plan()
        self.run_loop()
        m.web_action(self.command('cancel-wave'))
        self.close()
        self.stopped('Sin nuevos',1)

    def test_error(self):
        self.setup_plan()
        self.run_loop()
        self.close('error')
        self.stopped('fallida',1)

    def test_consent(self):
        self.setup_plan()
        for args in (dict(confirm=False),dict(models={}),dict(owner='')):
            with self.assertRaises(ValueError):self.run_loop(**args)
        self.assertEqual(self.tasks(),self.original)
        self.assertFalse(self.calls)

    def test_changed_scope(self):
        self.setup_plan()
        self.run_loop()
        doc,tasks,_=m.load(self.root)
        tasks['T004-R1']['writes']=['otro.md']
        m.save(self.root,doc)
        self.close()
        self.stopped('alcance',1)

    def test_intermediate_approval(self):
        self.setup_plan()
        doc,tasks,_=m.load(self.root)
        tasks['T004']['gate']=dict(back=None,limit=0,minutes=60,tokens=0,approved=True,rounds=[])
        m.save(self.root,doc)
        self.run_loop()
        self.close()
        for _ in range(2):m.poll_flows()
        self.assertEqual(self.calls,['T003-R1'])
        self.assertTrue(m.rounds.waiting(self.tasks()['T004-R1']))
        self.send('accept-gate','T004-R1',confirm=True)
        m.poll_flows()
        self.assertEqual(self.calls[-1],'T004-R1')
        self.close()
        self.close()
        self.close('Aprobado')
        self.assertTrue(m.rounds.waiting(self.tasks()['T015']))

    def test_manual_mode(self):
        self.setup_plan()
        self.send('autonomy',mode='Manual')
        with self.assertRaisesRegex(ValueError,'Automático'):self.run_loop()
        self.assertFalse(self.calls)

    def test_privacy(self):
        self.setup_plan()
        with patch.object(m.web_claude,'allowed',side_effect=ValueError('Privacidad')):
            with self.assertRaisesRegex(ValueError,'Privacidad'):self.run_loop()
        self.assertEqual(self.tasks(),self.original)

    def test_pause_resume(self):
        self.setup_plan()
        self.run_loop()
        with patch.object(m.state,'paused',return_value=True):
            self.close()
            self.assertEqual(len(self.calls),1)
        m.poll_flows()
        self.assertEqual(self.calls[-1],'T004-R1')

    def test_studio(self):
        import test_studio
        s=test_studio.StudioTest()
        s.setUp()
        self.addCleanup(s.doCleanups)
        gate=dict(back='A',repeat='segment',minutes=30,tokens=250,limit=2)
        s.edit(lambda d:d['tasks'][2].update(gate=gate))
        s.apply()
        self.assertEqual(s.read()['tasks'][2]['gate']['repeat'],'segment')
