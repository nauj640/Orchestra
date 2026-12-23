"""Per-attempt change evidence. Offline, no model or installed CLI is called."""
import base64, io, json, os, subprocess, sys, tempfile, threading, time, unittest, uuid, zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'global/skills/orquestar'))
import evidence as ev
import mission as m
import web_claude as w

USAGE={'haiku':dict(inputTokens=7,outputTokens=3)}


class Base(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve()
        self.root=base/'repo'
        env=patch.dict(os.environ,ORCHESTRA_HOME=str(base/'home'))
        env.start()
        self.addCleanup(env.stop)
        m.home().mkdir()
        subprocess.run(['git','init','-q',str(self.root)],check=True)

    def ticket(self):
        return uuid.uuid4().hex

    def task(self,name='T003',attempt=1,start='2026-01-01T00:00:00+00:00'):
        return dict(id=name,attempts=attempt,history=[dict(event='start',attempt=attempt,at=start)])


class Capture(Base):
    def files(self,before,after):
        return {f['path']:f for f in ev.compare(before,after)}

    def test_create_edit_delete_and_unchanged(self):
        got=self.files({'a.py':None,'b.py':b'x = 1\n','c.py':b'gone\n','d.py':b'same'},
                       {'a.py':b'new\n','b.py':b'x = 2\n','c.py':None,'d.py':b'same'})
        self.assertEqual({k:v['action'] for k,v in got.items()},{'a.py':'Creado','b.py':'Modificado','c.py':'Borrado'})
        self.assertIn('-x = 1',got['b.py']['diff'])
        self.assertIn('+x = 2',got['b.py']['diff'])

    def test_rename_binary_and_line_endings(self):
        got=self.files({'old.py':b'body\n','img.bin':b'\0\1','crlf.txt':b'a\nb\n'},
                       {'new.py':b'body\n','img.bin':b'\0\2\3','crlf.txt':b'a\r\nb\r\n'})
        self.assertEqual((got['new.py']['action'],got['new.py']['from']),('Renombrado','old.py'))
        self.assertNotIn('old.py',got)
        self.assertEqual(got['img.bin']['diff'],[])
        self.assertIn('2 bytes → 3 bytes',got['img.bin']['note'])
        self.assertIn('finales de línea',got['crlf.txt']['note'])

    def test_protected_large_and_secrets(self):
        (self.root/'.env').write_text('TOKEN=never-stored')
        (self.root/'big.txt').write_text('x'*(ev.MAX_FILE+1))
        before=ev.observe(self.root,['.env','big.txt'])
        self.assertEqual({v['skip'] for v in before.values()},{'protegido','grande'})
        (self.root/'.env').write_text('TOKEN=never-stored-2')
        got=self.files(before,ev.observe(self.root,['.env','big.txt']))
        self.assertEqual(list(got),['.env'])
        self.assertNotIn('never-stored',json.dumps(got))
        fake='gsk_'+'A1'*20
        got=self.files({'a.py':None},{'a.py':('KEY="'+fake+'"\n').encode()})
        self.assertNotIn(fake,json.dumps(got))
        self.assertIn('credencial omitida',json.dumps(got))
        got=self.files({'a.txt':None},{'a.txt':b'-----BEGIN PRIVATE KEY-----\nabc\n'})
        self.assertEqual(got['a.txt']['diff'],[])

    def test_revisions_retries_and_old_cards_stay_separate(self):
        first=self.task('T003')
        rev=self.task('T003-R1')
        ev.capture(self.root,first,self.ticket(),'ejecutor',{'a':None},{'a':b'1\n'},'aplicado')
        ev.capture(self.root,rev,self.ticket(),'ejecutor',{'a':b'1\n'},{'a':b'2\n'},'aplicado')
        first['attempts']=2
        first['history'].append(dict(event='start',attempt=2,at='2026-01-02T00:00:00+00:00'))
        ev.capture(self.root,first,self.ticket(),'ejecutor',{'a':b'2\n'},{'a':b'3\n'},'aplicado')
        rows=ev.attempts(self.root,first)
        self.assertEqual([r['files'][0]['action'] for r in rows],['Creado','Modificado'])
        self.assertIn('+1',rows[0]['files'][0]['diff'])
        self.assertIn('+3',rows[1]['files'][0]['diff'])
        self.assertIn('+2',ev.attempts(self.root,rev)[0]['files'][0]['diff'])
        # Same ID and attempt from a different plan start must not inherit history.
        self.assertFalse(ev.attempts(self.root,self.task('T003',1,'2027-01-01'))[0]['captured'])
        self.assertEqual(ev.attempts(self.root,dict(id='T001',attempts=0,history=[])),[])

    def test_concurrent_writers_and_retention(self):
        jobs=[threading.Thread(target=ev.capture,args=(self.root,self.task('T%03d'%i),self.ticket(),'ejecutor',
              {'a':None},{'a':b'x\n'},'aplicado')) for i in range(20)]
        for j in jobs:j.start()
        for j in jobs:j.join()
        self.assertEqual(len(ev.summaries(self.root)),20)
        with patch.object(ev,'MAX_RECORDS',3):
            ev.capture(self.root,self.task('T900'),self.ticket(),'ejecutor',{'a':None},{'a':b'x\n'},'aplicado')
        self.assertEqual(len(ev.summaries(self.root)),3)
        self.assertEqual(len(list(ev.folder(self.root).glob('*.json'))),4)
        self.assertFalse((self.root/'changes').exists())
        if os.name!='nt':
            for f in ev.folder(self.root).glob('*.json'):
                self.assertEqual(f.stat().st_mode&0o077,0)

    def test_expired_records_are_dropped(self):
        ev.capture(self.root,self.task('T001'),self.ticket(),'ejecutor',{},{},'aplicado')
        with patch.object(ev.time,'time',return_value=time.time()+(ev.MAX_DAYS+1)*86400):
            ev.capture(self.root,self.task('T002'),self.ticket(),'ejecutor',{},{},'aplicado')
        self.assertEqual([k[0] for k in ev.summaries(self.root)],['T002'])

    def test_failure_never_raises(self):
        self.assertIsNone(ev.capture(self.root,self.task(),'../escape','ejecutor',{},{},'aplicado'))
        with patch.object(ev,'store',side_effect=OSError('disk full')):
            self.assertIsNone(ev.capture(self.root,self.task(),self.ticket(),'ejecutor',{},{},'aplicado'))


class Executor(Base):
    def setUp(self):
        super().setUp()
        (self.root/'salida.py').write_text('valor = 1\n')
        m.change(dict(op='register',root=str(self.root),name='Uno',request='1'))
        self.id=m.board()['projects'][0]['id']
        self.card=dict(title='Manual',agent='implementador',acceptance='Cambiar',checks=['Resumen'],
                       references=[],depends=[],reads=[],writes=['salida.py'])

    def cmd(self,op,**kw):
        return dict(project=self.id,op=op,rev=m.snapshot(self.root)['rev'],request=uuid.uuid4().hex,**kw)

    def reserve(self):
        m.change(self.cmd('new',card=self.card))
        ident=m.snapshot(self.root)['tasks'][0]['id']
        m.change(self.cmd('approve',ids=[ident]))
        with patch.object(w,'allowed',return_value='claude'),patch.object(m,'execute') as job:
            m.web_action(self.cmd('run',confirm=True,task=ident))
            for _ in range(100):
                if job.called:break
                time.sleep(.01)
        return ident,job.call_args.args[1][3]

    def reply(self,content):
        answer=dict(summary='Listo',content=content,ok=True,evidence={'Resumen':'Hecho'})
        return patch.object(w,'ask',return_value=dict(answer=json.dumps(answer),warning='',usage=USAGE))

    def row(self,ident):
        return next(t for t in m.snapshot(self.root)['tasks'] if t['id']==ident)

    def test_applied_diff_survives_commit_and_later_edits(self):
        ident,packet=self.reserve()
        with patch.object(w,'allowed',return_value='claude'),self.reply('valor = 2\n'):
            ok,receipt=w.worker(self.root,packet)
        self.assertTrue(ok)
        git=['git','-C',str(self.root),'-c','user.name=t','-c','user.email=t@example.invalid']
        subprocess.run([*git,'add','-A'],check=True,capture_output=True)
        subprocess.run([*git,'commit','-qm','x'],check=True,capture_output=True)
        (self.root/'salida.py').write_text('edicion ajena\n')
        data=m.web_action(dict(op='evidence',project=self.id,task=ident))['attempts']
        self.assertEqual((data[0]['source'],data[0]['state']),('ejecutor','aplicado'))
        diff=data[0]['files'][0]['diff']
        self.assertIn('-valor = 1',diff)
        self.assertIn('+valor = 2',diff)
        self.assertNotIn('ajena',json.dumps(data))
        self.assertEqual(self.row(ident)['captured']['files'],[dict(path='salida.py',action='Modificado')])
        # Evidence stays out of receipts and exports.
        self.assertNotIn('+valor = 2',json.dumps(receipt))
        blob=base64.b64decode(m.web_action(dict(op='export',project=self.id,details=True))['zip'])
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            self.assertNotIn('+valor = 2',''.join(z.read(n).decode('utf8') for n in z.namelist()))

    def test_capture_does_not_change_requests_or_usage(self):
        seen=[]
        ident,packet=self.reserve()
        for enabled in (True,False):
            (self.root/'salida.py').write_text('valor = 1\n')
            blocked=patch.object(w.change_log,'store',side_effect=OSError('off'))
            with patch.object(w,'allowed',return_value='claude'),self.reply('valor = 2\n') as ask:
                if not enabled:blocked.start()
                try:ok,receipt=w.worker(self.root,json.loads(json.dumps(packet)))
                finally:
                    if not enabled:blocked.stop()
            self.assertTrue(ok)
            seen.append((ask.call_count,ask.call_args.args,receipt))
        self.assertEqual(seen[0],seen[1])
        self.assertEqual(seen[0][0],1)

    def test_role_guide_file_list_is_accepted_only_for_the_exact_scope(self):
        for listed,expected in ((['salida.py'],True),(['otro.py'],False)):
            (self.root/'salida.py').write_text('valor = 1\n')
            ident,packet=self.reserve()
            answer=dict(summary='Listo',content='valor = 2\n',files=listed,ok=True,evidence={'Resumen':'Hecho'})
            with patch.object(w,'allowed',return_value='claude'),patch.object(w,'ask',
                    return_value=dict(answer=json.dumps(answer),warning='')) as ask:
                ok,_=w.worker(self.root,packet)
            self.assertEqual(ok,expected)
            self.assertIn(w.DELIVERY,ask.call_args.args[2])
            self.assertEqual((self.root/'salida.py').read_text(),'valor = 2\n' if expected else 'valor = 1\n')
            (self.root/'.ai/tareas.json').unlink()

    def test_independent_review_without_writes_can_approve(self):
        ident,packet=self.reserve()
        with patch.object(w,'allowed',return_value='claude'),self.reply('valor = 2\n'):
            ok,receipt=w.worker(self.root,packet)
        with m.lock(m.ledger(self.root)):
            doc,tasks,_=m.load(self.root)
            del tasks[ident]['worker']
            m.plan.close_task(tasks[ident],receipt,ok,m.now())
            m.save(self.root,doc)
        for extra in ({},{'files':[]},{'files':{}}):
            m.change(self.cmd('new',card=dict(self.card,title='QA',agent='code-reviewer',references=[ident],
                writes=[],reads=['salida.py'],checks=['Revisión'])))
            qa=next(t['id'] for t in m.snapshot(self.root)['tasks'] if t['status']=='DRAFT')
            m.change(self.cmd('approve',ids=[qa]))
            row=self.row(qa)
            with patch.object(w,'allowed',return_value='claude'),patch.object(m,'execute') as job:
                m.web_action(self.cmd('run',confirm=True,task=qa,verify_mode=row['verification']))
                for _ in range(100):
                    if job.called:break
                    time.sleep(.01)
            packet=job.call_args.args[1][3]
            answer=dict(summary='Correcto',ok=True,issues=[],findings={ident:'Cumple'},
                        evidence={k:'Leído' for k in packet['task']['checks']},**extra)
            with patch.object(w,'allowed',return_value='claude'),patch.object(w,'ask',
                    return_value=dict(answer=json.dumps(answer),warning='')) as ask:
                ok,receipt=w.worker(self.root,packet)
            self.assertTrue(ok,receipt['summary'])
            self.assertEqual(receipt['verdict'],'Aprobado')
            prompt=ask.call_args.args[2]
            self.assertIn('uno de '+json.dumps([ident]),prompt)
            self.assertNotIn('"tests"',prompt)
            with m.lock(m.ledger(self.root)):
                doc,tasks,_=m.load(self.root)
                del tasks[qa]['worker']
                m.plan.close_task(tasks[qa],receipt,True,m.now())
                m.save(self.root,doc)

    def test_rejected_proposal_attributes_nothing(self):
        ident,packet=self.reserve()
        (self.root/'ajeno.py').write_text('cambio concurrente\n')
        with patch.object(w,'allowed',return_value='claude'),patch.object(w,'ask',
                return_value=dict(answer='{"ok":false,"summary":"No"}',warning='')):
            ok,_=w.worker(self.root,packet)
        self.assertFalse(ok)
        self.assertFalse(m.web_action(dict(op='evidence',project=self.id,task=ident))['attempts'][0]['captured'])

    def test_reverted_and_unconfirmed_writes_are_flagged(self):
        real=w.save_group
        def partial(root,files,docs):
            (root/'salida.py').write_text('a medias')
            raise OSError('fallo')
        for failing,state in ((OSError('fallo'),'revertido'),(partial,'sin confirmar')):
            (self.root/'salida.py').write_text('valor = 1\n')
            ident,packet=self.reserve()
            with patch.object(w,'allowed',return_value='claude'),self.reply('valor = 2\n'),\
                    patch.object(w,'save_group',side_effect=failing):
                ok,_=w.worker(self.root,packet)
            self.assertFalse(ok)
            rows=m.web_action(dict(op='evidence',project=self.id,task=ident))['attempts']
            self.assertEqual(rows[0]['state'],state)
            (self.root/'.ai/tareas.json').unlink()
        self.assertIs(w.save_group,real)

    def test_queue_adapter_changes_are_observed_not_attributed(self):
        adapter=self.root.parent/'adapter.py'
        adapter.write_text('import json,sys\npacket=json.load(sys.stdin)\n'
            "open('salida.py','w').write('valor = 9\\n')\n"
            "print(json.dumps(dict(task_id=packet['task']['id'],summary='ok',"
            "checks=[dict(name='Resumen',exit_code=0,evidence='ok')])))\n")
        (self.root/'.ai').mkdir()
        (self.root/'.ai/politica.json').write_text(json.dumps(dict(mission_adapter_agents=['implementador'])))
        m.change(self.cmd('new',card=self.card))
        ident=m.snapshot(self.root)['tasks'][0]['id']
        m.change(self.cmd('approve',ids=[ident]))
        m.change(self.cmd('launch',ids=[ident]))
        m.work(self.root,str(adapter),True)
        self.assertEqual(self.row(ident)['status'],'DONE')
        got=self.row(ident)['captured']
        self.assertEqual((got['source'],got['state']),('observado','observado'))
        self.assertEqual(got['files'],[dict(path='salida.py',action='Modificado')])


if __name__=='__main__':
    unittest.main()
