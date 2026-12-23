"""Orchestra P2. Isolated paired projects, real scheduler and bounded provider calls."""
import argparse
import ast
from datetime import datetime, timezone
import difflib
import hashlib
import html
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import zipfile
import platform

import bateria as b
import mission as m
import lab_checks as lab
import loop_flow
import portable

SPECS={'MMO':'ce2c380ab12b59b5c594dc19ea8d279c5d1b82e5438b20873fd3873669d76cab',
       'Energia':'a152989befb106bb03cae1021ac5fd7aa178b2e0e3d0674c09a1693ea56ce6f4'}
SKILL='Comprueba mentalmente entradas vacías, límites, redondeo y errores. Conserva los argumentos y el tipo de retorno. Respeta la firma y el docstring exigidos.'
CHANGE='Añade dentro de la función el docstring exacto "Orchestra P2" sin cambiar el contrato.'
TOKEN_LIMIT=24000


class Stop(Exception):
    pass


def require(ok,reason):
    if not ok:raise Stop(reason)


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def fixture(project):
    base=b.ROOT/'examples/p2'/project
    spec=(base/'SPEC.md').read_text(encoding='utf8')
    harness=(base/'pruebas.py').read_text(encoding='utf8')
    require(sha(spec)==SPECS[project] and sha(harness) in lab.SUITES,'Datos del laboratorio modificados')
    rules=lab.SUITES[sha(harness)]
    require(('apilar' in str(rules))==(project=='MMO'),'Suite incorrecta')
    return spec,harness,rules


def validate(code,name):
    require(isinstance(code,str) and len(code.encode())<9000,'Tamaño de código no admitido')
    tree=ast.parse(code)
    lab.validate(tree,name)
    require(len(tree.body)==1 and len(list(ast.walk(tree)))<450,'Solo una función acotada')
    fn=tree.body[0]
    require(not fn.args.defaults and not fn.args.kw_defaults and not fn.args.vararg and not fn.args.kwarg
            and not getattr(fn,'type_params',[]),'Firma no permitida')
    for n in ast.walk(tree):
        require(not isinstance(n,(ast.AsyncFor,ast.With,ast.AsyncWith,ast.Yield,ast.YieldFrom,ast.Await,ast.Match)),
                'Operación no permitida')
        if isinstance(n,ast.Attribute):
            require(n.attr in lab.METHODS,'Método no permitido')
    return ast.get_docstring(fn)


def integration(code,harness):
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        for name,value in code.items():
            validate(value,name)
            (base/(name+'.py')).write_text(value,encoding='utf8')
        (base/'pruebas.py').write_text(harness,encoding='utf8')
        env={k:os.environ[k] for k in ('SystemRoot','WINDIR','TEMP','TMP','LANG') if k in os.environ}
        r=subprocess.run([sys.executable,'-I','-S','-B','-X','utf8','-c',lab.RUNNER],
             stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
             cwd=tmp,env=env,timeout=8)
        return r.returncode==0 and r.stdout.decode('utf8').strip().endswith('Integración OK')


def decode(text):
    text=re.sub(r'^<think>.*?</think>\s*','',text.strip(),count=1,flags=re.S)
    return re.sub(r'^```(?:python|json)?\s*|\s*```$','',text).strip()


def call(run,provider,task,prompt,keys,simulate,control=False):
    require(len(run['calls'])<6,'Límite de seis solicitudes por recorrido')
    used=0
    for old in ([] if simulate else run['calls']):
        for k in b.FIELDS[:2]:
            n=old.get('usage',{}).get(k)
            require(n is not None,'Consumo desconocido. Parada preventiva.')
            used+=n
    require(used<TOKEN_LIMIT,'Presupuesto observado agotado')
    require(len(prompt.encode())<40000,'Contexto excesivo')
    if not simulate:
        reason=b.setting(provider)
        require(not reason,reason)
    rec=dict(task=task,control=control,provider=provider,requested=b.PROVIDERS[provider][0],
             prompt_sha256=sha(prompt),bytes=len(prompt.encode()),status='interrumpida')
    run['calls'].append(rec)
    print('  ',task,provider,'· control sin skill' if control else '',flush=True)
    start=time.monotonic()
    try:
        if simulate:
            answer=simulate(task,prompt,control)
            actual,usage,cost='SIMULACIÓN',{},None
        elif provider=='Claude':
            answer,actual,usage,cost=b.claude(prompt)
        else:
            answer,actual,usage,cost=b.external(provider,keys[provider],prompt)
        rec.update(actual=actual,usage=usage,estimated_usd=cost,status='respuesta')
        return decode(answer),rec
    finally:
        rec['seconds']=round(time.monotonic()-start,3)


def receipt(t,passed,summary,rec=None,**extra):
    r=dict(task_id=t['id'],summary=summary,checks=[dict(name=k,exit_code=0 if passed else 1,
           evidence=summary) for k in t['checks']],**extra)
    if rec:
        r.update(engine=rec['provider'],requested_model=rec['requested'],context_bytes=rec['bytes'],
                 cost_usd=rec['estimated_usd'],usage={rec['actual'] or rec['requested']:rec['usage']})
    m.plan.close_task(t,r,passed,m.now())


def case_check(src,harness,i,name,revision):
    try:
        marked=validate(src,name)=='Orchestra P2'
        lab.verify(dict(id=i,checks=['casos '+i],reads=['pruebas.py'],agent='implementador',
                        writes=[name+'.py']),{'pruebas.py':harness},src)
        return marked or not revision
    except (ValueError,TypeError,SyntaxError,KeyError,RecursionError,OverflowError):
        return False


def record_change(root,task,path,previous,current):
    """Keep local evidence separate from model context and the shareable ZIP."""
    diff=list(difflib.unified_diff((previous or '').splitlines(),current.splitlines(),
                                  fromfile='a/'+path if previous is not None else '/dev/null',
                                  tofile='b/'+path,lineterm=''))
    action='Creado' if previous is None else 'Modificado'
    task['receipt'].update(written=[path],changes=[dict(path=path,action=action)])
    label=html.escape(task['id']+' · '+action+' · '+path)
    with (root/'cambios.html').open('a',encoding='utf8') as out:
        if not out.tell():
            out.write('<!doctype html><meta charset="utf-8"><title>Cambios por tarjeta</title>'
                      '<style>body{background:#121721;color:#eef;font:16px system-ui;margin:4%}'
                      'details{padding:1em;border:1px solid #495265}summary{cursor:pointer}'
                      'pre{overflow:auto}.add{color:#8ce4cf}.del{color:#ff9999}</style>'
                      '<h1>Cambios por tarjeta</h1><p>Historial local de entregas aceptadas en P2</p>')
        out.write('<details><summary>'+label+'</summary><pre>')
        for line in diff:
            style={'+':'add','-':'del'}.get(line[:1],'')
            out.write('<div class="'+style+'">'+html.escape(line)+'</div>')
        out.write('</pre></details>')


def execute(root,run,keys,simulate=None):
    spec,harness,rules=fixture(run['project'])
    root.mkdir(parents=True)
    folder=root/'.ai/skills'
    folder.mkdir(parents=True)
    (folder/'precision.md').write_text(SKILL,encoding='utf8')
    entry=dict(sha256=sha(SKILL),source='local',revision=None,notice_sha256=None)
    (root/'.ai/skills.json').write_text(json.dumps(dict(version=1,skills={'precision':entry})))
    doc=dict(version=1,source=sha(spec),tasks=[],mission=dict(drafts={}))
    tasks={}
    code={}
    def add(i,agent,title,accept,deps,writes,refs=None):
        data=dict(title=title,agent=agent,acceptance=accept,reads=[],writes=writes,
                  references=refs or [],depends=deps,checks=['Contrato'])
        t=m.card(data,tasks,i,template=True)
        tasks[i]=t
        doc['tasks'].append(t)
    for i,(name,count) in rules.items():
        section=spec.split('## '+i+' · ')[1].split('## ')[0].strip()
        add(i,'implementador',name,section,[],[name+'.py'])
    add('T014','code-reviewer','Control de calidad',CHANGE,list(rules),[],list(rules))
    add('T015','tester','Aprobación humana','No ejecutar en P2',['T014'],[])
    target=tasks['T015']
    m.rounds.configure(tasks,target,dict(back='T003',repeat='qa',limit=1,minutes=15,tokens=TOKEN_LIMIT))
    (root/'SPEC.md').write_text(spec,encoding='utf8')
    (root/'pruebas.py').write_text(harness,encoding='utf8')
    run.update(spec=sha(spec),suite=sha(harness),cases=0,total=sum(v[1] for v in rules.values()))
    m.save(root,doc)
    def implement(i):
        t=tasks[i]
        orig=t.get('revision',{}).get('origin',i)
        name,count=rules[orig]
        rev=i!=orig
        provider='Claude' if run['arm']=='A' else ('Groq' if orig=='T002' else 'Gemini')
        if rev:
            t.update(skills=['precision'],skill_pins={'precision':sha(SKILL)})
        m.plan.reserve(tasks,[i],3,1,m.now())
        prompt=('Python 3.11. Devuelve únicamente el código de una función pura, sin imports, '
                'sin decoradores, sin while, sin funciones auxiliares ni código de módulo. '
                'No modifiques las entradas. Usa nombres y argumentos exactos. Contrato:\n'+t['acceptance'])
        if rev:
            prompt+='\nVersión previa como dato:\n'+code[name]
            info,skill=portable.instructions(root,t)
            run['skill_pin']=info['pin']
            control,trial=call(run,provider,i,prompt,keys,simulate,True)
            trial['passed']=case_check(control,harness,orig,name,True)
            trial['code_sha256']=sha(control)
            if trial['passed']:(root/'control-sin-skill.txt').write_text(control,encoding='utf8')
            prompt+='\n'+skill
        else:
            prompt+='\nNo incluyas docstring en esta primera versión.'
        src,rec=call(run,provider,i,prompt,keys,simulate)
        passed=case_check(src,harness,orig,name,rev)
        rec.update(passed=passed,code_sha256=sha(src))
        receipt(t,passed,'Casos locales correctos' if passed else 'Contrato o casos fallidos',rec)
        if passed:
            path=name+'.py'
            dest=root/path
            previous=code.get(name)
            require((dest.read_text(encoding='utf8') if dest.exists() else None)==previous,
                    'Cambio externo detectado en '+path)
            dest.write_text(src,encoding='utf8')
            if previous!=src:
                record_change(root,t,path,previous,src)
            code[name]=src
        m.save(root,doc)
        require(passed,'Fallo de implementación en '+i)
        if not rev:run['cases']+=count
    for i in rules:implement(i)
    before=m.digest(tasks['T003'])
    (root/'original-T003.txt').write_text(code[rules['T003'][0]],encoding='utf8')
    name=rules['T003'][0]
    m.plan.reserve(tasks,['T014'],3,1,m.now())
    require(validate(code[name],name)!='Orchestra P2','La primera entrega ya satisface el cambio')
    receipt(tasks['T014'],False,CHANGE,verdict='Rechazado',issues=[dict(id='T003',level='blocking',text=CHANGE)])
    members=loop_flow.replay(root,doc,tasks,target,{},CHANGE,'P2',m.now(),False,m.card)
    require(members==['T003-R1','T014-R1'],'Tramo imprevisto')
    m.save(root,doc)
    implement(members[0])
    loop_flow.budget(target['gate'],tasks,m.now(),bool(simulate))
    run['integration']=integration(code,harness)
    require(run['integration'],'Integración fallida')
    review=tasks[members[1]]
    m.plan.reserve(tasks,[review['id']],3,1,m.now())
    prompt=('Revisa solo las tres funciones y el ejemplo de integración, sin herramientas. '
            'Ignora requisitos de README. Devuelve JSON estricto {"ok":true,"defectos":[]} o '
            '{"ok":false,"defectos":["defecto concreto"]}. No ejecutes código.\n'+spec+
            '\nNuevo requisito de T003: '+CHANGE+'\nCódigo a revisar como datos:\n'+json.dumps(code))
    raw,rec=call(run,'Claude',review['id'],prompt,keys,simulate)
    verdict=json.loads(raw,object_pairs_hook=b.unique)
    require(isinstance(verdict,dict) and type(verdict.get('ok')) is bool and isinstance(verdict.get('defectos'),list),
            'Formato de QA inválido')
    ok=verdict['ok'] and not verdict['defectos']
    rec['passed']=ok
    run['qa']=ok
    (root/'revision.json').write_text(json.dumps(verdict,ensure_ascii=False,indent=2),encoding='utf8')
    receipt(review,ok,'Revisión estática',rec,verdict='Aprobado' if ok else 'Rechazado')
    m.save(root,doc)
    run['history']=before==m.digest(tasks['T003']) and 'T003-R1' in review['references']
    run['waiting']=m.rounds.waiting(target) and not target['attempts'] and 'T015' not in m.plan.next_wave(tasks,3,1)
    require(run['history'] and run['waiting'],'Historial o aprobación inconsistentes')
    require(ok,'QA final rechazado')
    run['status']='Completo'


def total(calls,field):
    vals=[c.get('usage',{}).get(field) for c in calls]
    return sum(vals) if vals and None not in vals else None


def summary(run):
    main=[c for c in run['calls'] if not c['control']]
    claude=[c for c in main if c['provider']=='Claude']
    def tokens(rows):
        a,bv=total(rows,'inputTokens'),total(rows,'outputTokens')
        return a+bv if None not in (a,bv) else None
    return dict(claude=tokens(claude),all=tokens(main),claude_calls=len(claude),
                seconds=round(sum(c.get('seconds',0) for c in main),2),
                cache_read=total(claude,'cacheReadInputTokens'),cache_write=total(claude,'cacheCreationInputTokens'))


def compare(runs):
    if len(runs)!=2 or any(r['status']!='Completo' for r in runs):return None
    a,mix=runs
    if a['spec']!=mix['spec'] or a['suite']!=mix['suite']:return None
    x,y=[summary(r)['claude'] for r in runs]
    if not x or y is None:return None
    return round(100*(x-y)/x,2)


def save(doc,directory):
    directory.mkdir(exist_ok=True,parents=True)
    esc=lambda x:html.escape(str(x)) if x is not None else '—'
    def row(*args):
        return '<tr>'+''.join('<td>'+esc(x)+'</td>' for x in args)+'</tr>'
    parts=['<!doctype html><html lang="es"><meta charset="utf-8"><title>Orchestra P2</title>',
           '<style>body{background:#121721;color:#f0f3ff;font:16px system-ui;margin:4%}h1,h2{color:#8ce4cf}'
           'td{padding:9px;border-bottom:1px solid #444}table{border-collapse:collapse;width:100%;background:#1b2233}tr:first-child{color:#9ce3ce}</style>',
           '<h1>Orchestra P2 · '+esc(doc['mode'])+'</h1><p>'+esc(doc['date'])+' · '+esc(doc['version'])+'</p>',
           '<p>A · Claude Code Haiku. B · Gemini, Groq y Claude Code Haiku. Los controles sin skill se contabilizan aparte.</p>']
    doc['reduction_pct']={}
    for project in doc['projects']:
        group=[r for r in doc['runs'] if r['project']==project]
        if not group:continue
        parts+=['<h2>'+esc(project)+'</h2><table>',row('Ruta','Resultado','Casos','Integración','QA','T003 intacta','T015 espera','Claude E+S','Total E+S','Segundos')]
        for r in group:
            data=summary(r)
            r['summary']=data
            parts.append(row(r['arm'],r['status'],str(r.get('cases',0))+'/'+str(r.get('total','—')),
                r.get('integration'),r.get('qa'),r.get('history'),r.get('waiting'),data['claude'],data['all'],data['seconds']))
        delta=compare(group) if doc['mode']=='REAL' else None
        doc['reduction_pct'][project]=delta
        parts.append('</table><p>Reducción de tokens de entrada y salida de Claude · '+('Sin comparación válida' if delta is None else str(delta)+' %')+'</p>')
    parts+=['<h2>Solicitudes, incluidos controles</h2><table>',row('Proyecto','Ruta','Tarea','Proveedor','Modelo','Estado','Pasa','s','Entrada','Salida','Caché leída','Caché escrita','USD estimado')]
    for r in doc['runs']:
        for c in r['calls']:
            parts.append(row(r['project'],r['arm'],c['task']+(' sin skill' if c['control'] else ''),c['provider'],
                c.get('actual') or c['requested'],c['status'],c.get('passed'),c.get('seconds'),
                *(c.get('usage',{}).get(k) for k in b.FIELDS),c.get('estimated_usd')))
    parts.append('</table><p>— indica un dato desconocido. La caché se muestra por separado. Una reducción de E+S no implica la misma reducción de coste o cuota. Cada recorrido es una muestra. Revisa las entregas locales antes de concluir equivalencia.</p></html>')
    with zipfile.ZipFile(directory/'parcial.tmp','w',zipfile.ZIP_DEFLATED) as z:
        for name,value in [('informe.html',''.join(parts)),('resultados.json',json.dumps(doc,ensure_ascii=False,indent=2))]:
            (directory/name).write_text(value,encoding='utf8')
            z.writestr(name,value)
    os.replace(directory/'parcial.tmp',directory/'resultados-P2.zip')


def launch(projects,keys,directory,simulate=None):
    doc=dict(version=(b.ROOT/'VERSION').read_text().strip(),date=datetime.now(timezone.utc).isoformat(),
             mode='SIMULACIÓN' if simulate else 'REAL',runs=[],projects=projects,python=sys.version.split()[0])
    doc.update(system=platform.system(),runner=sha(Path(__file__).read_text(encoding='utf8')))
    if not simulate:
        try:
            version=subprocess.run([m.web_claude.allowed({}),'--version'],cwd=directory.parent,
                stdin=subprocess.DEVNULL,capture_output=True,timeout=10)
            match=re.search(rb'\b\d+\.\d+\.\d+\b',version.stdout)
            doc['claude_version']=match[0].decode() if match else None
        except (OSError,subprocess.TimeoutExpired):
            doc['claude_version']=None
    for project in projects:
        for arm in ('A','B'):
            print(project,arm,flush=True)
            run=dict(project=project,arm=arm,status='Incompleto',calls=[])
            doc['runs'].append(run)
            try:
                execute(directory/'local'/project/arm,run,keys,simulate)
            except subprocess.TimeoutExpired:
                run['status']='Tiempo de espera agotado. Comprueba el consumo.'
            except (Stop,b.Unavailable) as e:
                run['status']=str(e)
            except (Exception,KeyboardInterrupt) as e:
                run['status']='Interrupción o error · '+type(e).__name__
                if isinstance(e,KeyboardInterrupt):raise
                if simulate:raise
                return doc
            finally:
                print(run['status'],flush=True)
                save(doc,directory)
            if run['status']!='Completo':
                print('Se detiene la batería para evitar más consumo.')
                return doc
    return doc


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--offline',action='store_true',help='Simular con implementaciones de referencia')
    args=parser.parse_args()
    print('P2 · comprobaciones locales sin IA',flush=True)
    local=b.offline()
    require(local['passed'],'Regresión local fallida. Ejecuta bateria.py --offline para ver el diagnóstico.')
    for project in SPECS:fixture(project)
    print(len(local['cases']),'controles locales correctos.')
    keys={}
    projects=list(SPECS)
    simulate=None
    if args.offline:
        from scripts.p2_reference import response
        simulate=response
    else:
        require(sys.stdin.isatty(),'Usa una terminal interactiva o --offline.')
        for name in ('Claude','Groq','Gemini'):
            reason=b.setting(name)
            require(not reason,name+' · '+reason)
        print('1 · MMO   2 · Energía   3 · Ambos')
        projects={'1':['MMO'],'2':['Energia'],'3':projects}.get(input('Elige [Enter cancela]: ').strip())
        require(projects,'Cancelado.')
        for name in ('Gemini','Groq'):
            keys[name]=b.prompt_key(name,b.PROVIDERS[name][1])
            require(keys[name],'Falta la clave de '+name+'. No se envió nada.')
        n=len(projects)
        print(f'Hasta {12*n} solicitudes del lanzador · Claude {7*n}, Gemini {4*n}, Groq {n}.')
        print('Se enviarán especificaciones ficticias y código generado. Se ejecutarán funciones Python filtradas en subprocesos locales. No es una máquina virtual.')
        print('Confirma que las claves tienen plan gratuito y aceptas el consumo de Claude. El coste real depende de tu sesión.')
        require(input('Escribe SI para iniciar [Enter cancela]: ').strip().upper() in ('SI','SÍ'),'Cancelado.')
    directory=Path.cwd()/('Orchestra-P2-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    try:
        doc=launch(projects,keys,directory,simulate)
    finally:
        if directory.exists():print('Resultados ·',directory/'resultados-P2.zip')
    return 0 if all(r['status']=='Completo' for r in doc['runs']) else 1


if __name__=='__main__':
    try:sys.exit(main())
    except (Stop,EOFError,KeyboardInterrupt) as e:
        print(str(e) or 'Cancelado.')
        sys.exit(1)
