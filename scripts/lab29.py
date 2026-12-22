"""Orchestra 2.9 lab. Separate disposable profile. No inference by default."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'global/skills/orquestar'))


def scaffold(base, real):
    os.environ['ORCHESTRA_HOME']=str(base/'profile')
    import mission as m
    m.home().mkdir(mode=0o700)
    repo=base/'Proyecto'
    subprocess.run(['git','init','-q',str(repo)],check=True)
    label='REAL · consume cuota' if real else 'SIMULACIÓN · sin IA'
    key=m.change(dict(op='register',root=str(repo),name=label,request='lab'))
    doc,tasks,_=m.load(repo)
    doc.setdefault('mission',{})['autonomy']='Automático'
    for i,title,agent,refs,reads,writes in [
        ('T003','Definir el requisito de saludo','implementador',[],[],['requisito.md']),
        ('T004','Redactar el saludo','implementador',['T003'],['requisito.md'],['saludo.md']),
        ('T014','Comprobar el saludo','code-reviewer',['T004'],['requisito.md','saludo.md'],[]),
        ('T015','Registrar aprobación local','tester',['T014'],['saludo.md'],[])]:
        data=dict(title=title,agent=agent,reads=reads,writes=writes,depends=refs,
                  references=refs if agent=='code-reviewer' else [],checks=['Saludo'],
                  acceptance='El saludo debe corresponder al requisito. Usar una única frase en español.')
        t=m.card(data,tasks,i)
        doc['tasks'].append(t)
        tasks[i]=t
        if i=='T015':
            m.rounds.configure(tasks,t,dict(back='T003',repeat='qa',limit=2,minutes=15,tokens=12000))
            break
        for path in writes:(repo/path).write_text('Hola.',encoding='utf8')
        m.plan.reserve(tasks,[i],3,2,m.now())
        m.plan.close_task(t,dict(task_id=i,summary='Ejemplo inicial simulado',checks=[
            dict(name=n,exit_code=0,evidence='Fixture local') for n in t['checks']]),True,m.now())
    m.save(repo,doc)
    return repo,key


def simulated_worker():
    import web_claude as w
    packet=json.load(sys.stdin)
    t=packet['task']
    def response(*args,**kwargs):
        retry=t['id']=='T014-R1'
        result=dict(ok=not retry,summary='SIMULACIÓN · '+('Falta el nombre' if retry else 'Verificado'),
                    evidence={n:'Ejemplo simulado' for n in t['checks']},
                    findings={c['id']:'Ejemplo simulado' for c in packet.get('contracts',[])},
                    files={p:('Hola, Ana.' if '-R2' in t['id'] else 'Buenos días.') for p in t['writes']})
        if retry:result['issues']=[dict(id='T004-R1',level='blocking',text='Falta el nombre Ana')]
        return dict(answer=json.dumps(result),warning='',usage={'simulated':dict(inputTokens=10,outputTokens=5)})
    if '_route29' in packet:raise ValueError('Solo simulación')
    with patch.object(w,'allowed',return_value='simulation'),patch.object(w,'ask',response):
        ok,receipt=w.worker(Path.cwd(),packet)
    sys.stdout.buffer.write(json.dumps(receipt).encode())
    return 0 if ok else 1


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['tests','panel','real','worker'],default='tests',nargs='?')
    parser.add_argument('--port',type=int,default=8793)
    args=parser.parse_args()
    if args.mode=='tests':
        return subprocess.call([sys.executable,'-B','-m','unittest','discover','-s','tests','-p','test_loops29.py','-v'],cwd=ROOT)
    if args.mode=='worker':return simulated_worker()
    real=args.mode=='real'
    base=Path(tempfile.mkdtemp(prefix='Orchestra29-')).resolve()
    repo,key=scaffold(base,real)
    import mission as m
    os.chdir(repo)
    print('Laboratorio',base,flush=True)
    if real:
        print('Claude real. Autorizar el tramo puede gastar cuota en hasta seis ejecuciones.',flush=True)
        return m.serve(args.port,m.handler())
    original=m.execute
    def simulate(root,job,policy):
        i,ticket,argv,packet,check=job
        if root!=repo or not packet or '_route29' in packet:raise ValueError('Solo laboratorio')
        return original(root,(i,ticket,[sys.executable,'-B',str(Path(__file__).resolve()),'worker'],packet,check),policy)
    action=m.web_action
    def offline(cmd):
        if cmd.get('project')!=key or cmd['op'] not in ('loop','cancel-wave'):
            raise ValueError('Panel de simulación. Usa Repetir tramo en T015.')
        return action(cmd)
    print('Sin IA. Abre T015 y elige Repetir tramo.',flush=True)
    with patch.object(m,'web_action',offline),patch.object(m,'execute',simulate),patch.object(m.web_claude,'allowed',return_value='simulation'):
        return m.serve(args.port,m.handler())


if __name__=='__main__':
    sys.exit(main())
