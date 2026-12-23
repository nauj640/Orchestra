"""Offline regression tests. Never call a user-installed CLI."""
import json, os, sys, tempfile, subprocess, threading, time, unittest, urllib.request, urllib.error, uuid
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'global/skills/orquestar'))
import mission as m
import web_claude as w

class Web(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve()
        self.root=base/'Ejemplo 1'
        env=patch.dict(os.environ,ORCHESTRA_HOME=str(base/'home'))
        env.start()
        self.addCleanup(env.stop)
        m.home().mkdir()
        subprocess.run(['git','init','-q',str(self.root)],check=True)
        (self.root/'Mi guía.md').write_text('Documento de prueba',encoding='utf8')
        (self.root/'.env').write_text('never')
        m.change(dict(op='register',root=str(self.root),name='Uno',request='1'))
        self.id=m.board()['projects'][0]['id']
        self.card=dict(title='Manual',agent='implementador',acceptance='Resumir',checks=['Resumen'],
            references=[],depends=[],reads=['Mi guía.md'],writes=['salida.md'])
    def cmd(self,op,**kw):
        return dict(project=self.id,op=op,rev=m.snapshot(self.root)['rev'],request=uuid.uuid4().hex,**kw)
    def test_scoped_files(self):
        self.assertEqual(m.web_action(self.cmd('files',query='guía')),dict(files=['Mi guía.md']))
        for p in ['../otro','.env','.git/config','/etc/passwd','**','a/../../b','C:/test','id_rsa','archivo.key']:
            with self.assertRaises((ValueError,OSError)):w.attachments(self.root,[p])
        if os.name!='nt':
            (self.root/'alias').symlink_to(self.root/'.env')
            with self.assertRaises(ValueError):w.attachments(self.root,['alias'])
    def test_packet_names_the_files_still_to_be_created(self):
        packet=dict(task=dict(writes=['salida.md','Mi guía.md']))
        sent=json.loads(w.compact(packet,{'Mi guía.md':'Documento de prueba'}))
        self.assertEqual(sent['new_files'],['salida.md'])
        self.assertNotIn('new_files',json.loads(w.compact(dict(task=dict(writes=[])),{})))
    def test_reserved_names_are_a_windows_rule(self):
        self.assertEqual(w.reserved('CON'),os.name=='nt')
        self.assertFalse(w.reserved('salida.md'))
    def test_board_says_whether_the_start_folder_has_a_plan(self):
        start=Path.cwd()
        self.addCleanup(os.chdir,start)
        os.chdir(self.root)
        self.assertFalse(m.board()['home_plan'])
        (self.root/'.ai').mkdir(exist_ok=True)
        (self.root/'.ai/tareas.json').write_text('{}',encoding='utf8')
        self.assertTrue(m.board()['home_plan'])
        os.chdir(start)
    def test_all_commands_preview(self):
        with patch.object(w,'allowed',return_value='claude'),patch.object(w,'ask',return_value=dict(answer='ok')) as ask:
            for c in w.COMMANDS:
                self.assertEqual(m.web_action(self.cmd('chat',confirm=True,command=c,message='Hola',files=['Mi guía.md']))['answer'],'ok')
                self.assertIn('Documento de prueba',ask.call_args.args[2])
            self.assertFalse(m.ledger(self.root).exists())
            with self.assertRaises(ValueError):m.web_action(self.cmd('chat',confirm=True,command='/terminal',message='x',files=[]))
    def test_privacy_and_confirmation(self):
        with patch.object(w,'ask') as ask:
            with self.assertRaises(ValueError):m.web_action(self.cmd('chat'))
            for mode in ('off','local'):
                with patch.object(w.model_manager,'snapshot',return_value={'mode':mode}):
                    with self.assertRaisesRegex(ValueError,'privacidad'):m.web_action(self.cmd('chat',confirm=True))
            ask.assert_not_called()
    def test_cli_detached_and_usage(self):
        data=dict(type='result',session_id=str(uuid.uuid4()),result='OK',total_cost_usd=0.004,modelUsage={'test':dict(inputTokens=3,outputTokens=5)})
        with patch.object(w,'allowed',return_value='claude'),patch.object(w.subprocess,'run',return_value=subprocess.CompletedProcess([],0,json.dumps(data).encode())) as proc:
            for _ in range(2):
                response=w.ask(self.root,{},'--help')
                self.assertEqual(response['answer'],'OK')
                self.assertEqual(response['cost_usd'],.004)
            self.assertNotIn('--help',proc.call_args.args[0])
            self.assertEqual(proc.call_args.kwargs['input'],b'--help')
            self.assertNotEqual(proc.call_args.kwargs['cwd'],self.root)
        self.assertEqual(w.plan.analytics.summary(self.root)['cli_sessions'],1)
    def test_task(self):
        m.change(self.cmd('new',card=self.card))
        ident=m.snapshot(self.root)['tasks'][0]['id']
        with patch.object(w,'allowed',return_value='claude'):
            with self.assertRaises((KeyError,ValueError)):m.web_action(self.cmd('run',confirm=True,task=ident))
            m.change(self.cmd('approve',ids=[ident]))
            cmd=self.cmd('run',confirm=True,task=ident)
            with patch.object(m,'execute') as job:
                m.web_action(cmd)
                for _ in range(50):
                    if job.called:break
                    time.sleep(.01)
                packet=job.call_args.args[1][3]
                with self.assertRaises(ValueError):m.web_action(cmd)
                example=dict(summary='Listo',content='Texto',ok=True,evidence={'Resumen':'Contiene texto'})
                with patch.object(w,'ask',return_value=dict(answer=json.dumps(example),warning='')):
                    ok,receipt=w.worker(self.root,packet)
                self.assertTrue(ok)
                self.assertEqual((self.root/'salida.md').read_text(),'Texto')
                self.assertEqual(receipt['task_id'],ident)
                self.assertEqual(receipt['changes'],[dict(path='salida.md',action='Creado')])
    def run_packet(self,**card):
        m.change(self.cmd('new',card=dict(self.card,**card)))
        ident=m.snapshot(self.root)['tasks'][0]['id']
        m.change(self.cmd('approve',ids=[ident]))
        with patch.object(w,'allowed',return_value='claude'),patch.object(m,'execute') as job:
            m.web_action(self.cmd('run',confirm=True,task=ident))
            for _ in range(50):
                if job.called:break
                time.sleep(.01)
        return job.call_args.args[1][3]
    def deliver(self,packet,**answer):
        example=dict(dict(summary='Listo',ok=True,evidence={'Resumen':'Cambiado'}),**answer)
        with patch.object(w,'allowed',return_value='claude'), \
             patch.object(w,'ask',return_value=dict(answer=json.dumps(example),warning='')) as ask:
            ok,receipt=w.worker(self.root,packet)
        return ok,receipt,ask.call_args
    def long_file(self,newline='\n'):
        text=newline.join(['def total():','    return 1','']+['# línea %d'%n for n in range(600)])+newline
        (self.root/'largo.py').write_bytes(text.encode())
        return text
    def test_long_file_is_changed_by_replacement(self):
        for newline in ('\n','\r\n'):
            with self.subTest(newline=newline):
                self.setUp()
                before=self.long_file(newline)
                packet=self.run_packet(writes=['largo.py'])
                ok,receipt,sent=self.deliver(packet,edits=[dict(old='def total():\n    return 1',new='def total():\n    return 2')])
                self.assertTrue(ok,receipt['summary'])
                self.assertIn('"edit_files":["largo.py"]',sent.args[2].replace(' ',''))
                self.assertIn(w.EDITS,sent.args[2])
                self.assertEqual((self.root/'largo.py').read_bytes(),before.replace('return 1','return 2').encode())
                self.assertEqual(receipt['changes'],[dict(path='largo.py',action='Modificado')])
    def test_replacement_that_does_not_match_writes_nothing(self):
        before=self.long_file()
        packet=self.run_packet(writes=['largo.py'])
        ok,receipt,_=self.deliver(packet,edits=[dict(old='return 1',new='return 2'),dict(old='no está',new='x')])
        self.assertFalse(ok)
        self.assertIn('exactamente una vez',receipt['summary'])
        self.assertEqual((self.root/'largo.py').read_text(encoding='utf8'),before)
    def test_short_file_and_new_file_are_sent_whole(self):
        packet=self.run_packet()
        _,_,sent=self.deliver(packet,content='Texto')
        self.assertNotIn(w.EDITS,sent.args[2])
        self.assertNotIn('edit_files',sent.args[2])
    def test_replacement_rules(self):
        self.assertEqual(w.apply_edits('a b c',[dict(old='b',new='B'),dict(old='B c',new='d')],'x'),'a d')
        self.assertEqual(w.apply_edits('igual',[],'x'),'igual')
        for text,edits in (('aaa',[dict(old='aa',new='b')]),('a a',[dict(old='a',new='b')]),
                           (None,[dict(old='a',new='b')]),('a',[dict(old='',new='b')]),('a',['a'])):
            with self.assertRaises(ValueError):w.apply_edits(text,edits,'x')
        docs={'largo':'x'*w.EDIT_FROM,'corto':'x'}
        task=dict(writes=['largo','corto','nuevo'],attempts=1)
        self.assertEqual(w.replaceable(task,docs),['largo'])
        self.assertEqual(w.replaceable(dict(task,attempts=2),docs),[])
    def test_requests_drop_the_agent_prompt_and_lower_effort_only_when_asked(self):
        data=dict(type='result',session_id=str(uuid.uuid4()),result='OK',modelUsage={})
        with patch.object(w,'allowed',return_value='claude'), \
             patch.object(w.subprocess,'run',return_value=subprocess.CompletedProcess([],0,json.dumps(data).encode())) as proc:
            w.ask(self.root,{'analytics':{'enabled':False}},'x')
            args=proc.call_args.args[0]
            self.assertEqual(args[args.index('--system-prompt')+1],w.SYSTEM)
            self.assertNotIn('--effort',args)
            w.ask(self.root,{'analytics':{'enabled':False}},'x',effort='low')
            args=proc.call_args.args[0]
            self.assertEqual(args[args.index('--effort')+1],'low')
            with self.assertRaises(ValueError):w.ask(self.root,{},'x',effort='max')
    def test_schema_leaves_free_text_names_open(self):
        for kind in ('content','files','review','local'):
            schema=w.answer_schema(kind,['A'],True)
            self.assertTrue(all(name.isidentifier() for name in schema['properties']),kind)
            self.assertTrue(schema['properties']['ok']['description'],kind)
        self.assertIn('edits',w.answer_schema('content',large=True)['properties'])
        self.assertNotIn('edits',w.answer_schema('content')['properties'])
        issue=w.answer_schema('review',['A','B'])['properties']['issues']['items']['properties']
        self.assertEqual(issue['id']['enum'],['A','B'])
        self.assertEqual(w.answer_schema('review',['A','B'])['properties']['findings']['required'],['A','B'])
        self.assertNotIn('enum',w.answer_schema('review')['properties']['issues']['items']['properties']['id'])
    def test_schema_answer_is_preferred_and_retries_are_capped(self):
        data=dict(type='result',session_id=str(uuid.uuid4()),result='texto',structured_output={'ok':True},modelUsage={})
        policy={'analytics':{'enabled':False}}
        done=subprocess.CompletedProcess([],0,json.dumps(data).encode())
        with patch.object(w,'allowed',return_value='claude'),patch.object(w.subprocess,'run',return_value=done) as proc:
            self.assertEqual(json.loads(w.ask(self.root,policy,'x',schema=w.answer_schema('content'))['answer']),{'ok':True})
            self.assertIn('--json-schema',proc.call_args.args[0])
            self.assertEqual(proc.call_args.kwargs['env']['MAX_STRUCTURED_OUTPUT_RETRIES'],'2')
            self.assertEqual(proc.call_args.kwargs['input'],('x'+w.SUBMIT).encode())
            w.ask(self.root,policy,'x')
            self.assertNotIn('--json-schema',proc.call_args.args[0])
            self.assertEqual(proc.call_args.kwargs['input'],b'x')
        failed=subprocess.CompletedProcess([],1,b'{"subtype":"error_max_structured_output_retries"}')
        with patch.object(w,'allowed',return_value='claude'),patch.object(w.subprocess,'run',return_value=failed):
            with self.assertRaisesRegex(ValueError,'formato'):w.ask(self.root,policy,'x',schema={'type':'object'})
    def test_worker_forwards_effort_for_fast_work(self):
        packet=self.run_packet()
        with patch.object(w.plan.routing,'effort',return_value='low'):
            _,_,sent=self.deliver(packet,content='Texto')
        self.assertEqual(sent.kwargs['effort'],'low')
        self.assertEqual(sent.kwargs['schema'],w.answer_schema('content'))
    def test_chat_does_not_inherit_the_default_model(self):
        cmd=dict(command='/mensaje',message='Hola',files=[])
        with patch.object(w,'ask',return_value=dict(answer='ok')) as ask:
            w.chat(self.root,{},cmd)
            self.assertEqual(ask.call_args.kwargs['model'],'sonnet')
            w.chat(self.root,{'routing':{'enabled':False}},cmd)
            self.assertEqual(ask.call_args.kwargs['model'],'cli')
    def test_return_navigation_and_token(self):
        m.save(self.root,json.loads((Path(__file__).resolve().parents[1]/'examples/tareas.json').read_text(encoding='utf8')))
        self.addCleanup(os.chdir,os.getcwd())
        os.chdir(self.root)
        with m.ThreadingHTTPServer(('127.0.0.1',0),m.handler()) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            base=f'http://127.0.0.1:{server.server_port}'
            try:
                for url in ('/','/studio',f'/mission/project/{self.id}/monitor',f'/mission/project/{self.id}/studio'):
                    with urllib.request.urlopen(base+url) as r:
                        self.assertIn('href="/mission'+('#'+self.id if 'project' in url else '')+'"',r.read().decode())
                with self.assertRaises(urllib.error.HTTPError) as err:urllib.request.urlopen(base+'/api/web',data=b'{}')
                self.assertEqual(err.exception.code,403)
            finally:server.shutdown()
