"""Opt-in single-task text adapters. Credentials never come from the project or profile."""
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

import mission_state as state
import model_manager
import planificar as plan

check = plan.require
ENGINES = ('claude','codex','opencode','ollama','local-api','openai')
LOCAL = ('ollama','local-api')
SCOPES = ('role','project','project-role','task')
PRESETS = ('personalizado','economico','equilibrado','calidad','privado')


def path():
    return state.home()/'routes29.json'


def settings():
    file=path()
    if not file.exists():
        return dict(active='personalizado',profiles={},mode='normal',undo=None)
    check(not file.is_symlink() and file.stat().st_size<=524288,'Configuración de motores inválida')
    return json.loads(file.read_text(encoding='utf8'))


def scopes(t):
    return (*SCOPES[:-1],'specialist','task') if t.get('specialist') else SCOPES


def keys(root,t):
    project=state.digest(str(root))
    keys=['role/'+t['agent'],project,project+'/'+t['agent']]
    if t.get('specialist'):
        keys.append(project+'/specialist/'+t['specialist'])
    return keys+[project+'/task/'+t['id']]


def validate(route):
    check(isinstance(route,dict) and set(route)=={'engine','model','port','limit','timeout'},'Ruta inválida')
    engine,model=route['engine'],route['model']
    check(engine in ENGINES and isinstance(model,str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}',model)
          and '..' not in model and '://' not in model,'Modelo inválido')
    check(not model.startswith(('sk-','ghp_','github_pat_')),'No introduzcas credenciales')
    if engine=='claude':check(model in ('cli','haiku','opus','sonnet','auto'),'Modelo Claude desconocido')
    if engine=='opencode':check('/' in model and all(model.split('/')),'Usa proveedor/modelo')
    if engine in LOCAL:check('cloud' not in model.lower(),'Modelo remoto en modo local')
    for k,low,high in [('port',1,65535),('limit',0,2000000),('timeout',5,900)]:
        check(type(route[k]) is int and low<=route[k]<=high,'Límite inválido · '+k)
    return route


def resolve(root,t,cfg=None):
    cfg=cfg or settings()
    name=cfg['active']
    routes=cfg['profiles'].get(name,{})
    order=keys(root,t)
    if t.get('revision'):
        order.insert(-1,keys(root,dict(t,id=t['revision']['origin']))[-1])
    for key in reversed(order):
        if key in routes:
            return validate(routes[key])
    check(name=='personalizado','Configura una ruta para el perfil activo antes de ejecutar')
    return None


def inspect(root,t,cmd):
    with state.lock(path()):
        cfg=settings()
        rev=state.digest(cfg)
        if cmd['op']=='route-save':
            check(cmd.get('revision')==rev,'Configuración modificada. Abre de nuevo el editor.')
            name=cmd['preset']
            check(name in PRESETS and cmd['mode'] in ('normal','local','off'),'Perfil inválido')
            if cmd.get('undo') is True:
                check(cfg.get('undo'),'Sin cambios para deshacer')
                cfg={**cfg['undo'],'undo':None}
            else:
                check(not cmd.get('revoke') or (cmd['revoke'] in PRESETS and cmd['revoke']==cfg['active']
                      and not cmd.get('scope') and not cmd.get('clone')), 'Revocación inválida')
                cfg['undo']=json.loads(json.dumps({k:v for k,v in cfg.items() if k!='undo'}))
                if cmd.get('revoke'):
                    cfg['profiles'].pop(cmd['revoke'],None)
                    name='personalizado'
                    cmd['mode']='off'
                cfg.update(active=name,mode=cmd['mode'])
                routes=cfg['profiles'].setdefault(name,{})
                if cmd.get('clone'):
                    check(cmd['clone'] in PRESETS and not routes,'Clona en un perfil vacío')
                    routes.update(cfg['profiles'].get(cmd['clone'],{}))
                if cmd.get('scope'):
                    check(cmd['scope'] in scopes(t),'Alcance incorrecto')
                    key=keys(root,t)[scopes(t).index(cmd['scope'])]
                    if cmd['route'] is None:routes.pop(key,None)
                    else:routes[key]=validate(cmd['route'])
            check(len(json.dumps(cfg).encode())<524288,'Demasiados perfiles')
            plan.atomic_json(path(),cfg)
            return {}
        routes=cfg['profiles'].get(cfg['active'],{})
        return dict(revision=rev,preset=cfg['active'],mode=cfg['mode'],undo=bool(cfg.get('undo')),
                    routes={s:routes.get(k) for s,k in zip(scopes(t),keys(root,t))},
                    engines=ENGINES,presets=PRESETS,available={k:bool(shutil.which(k)) for k in ENGINES[:3]},
                    privacy=model_manager.snapshot()['mode'])


def authorize(route,policy,cfg=None):
    cfg=cfg or settings()
    engine=route['engine'] if route else 'claude'
    modes={cfg['mode'],model_manager.snapshot()['mode'],policy.get('destilacion',{}).get('mode','normal')}
    if cfg['active']=='privado':modes.add('local')
    check(modes<=({'normal','local'} if engine in LOCAL else {'normal'}),'Motor bloqueado por privacidad')
    allowed=policy.get('mission_engines',list(ENGINES))
    check(isinstance(allowed,list) and policy.get('mission_claude',True) is True and engine in allowed,
          'Ejecución bloqueada por la política del proyecto')
    if engine in ENGINES[:3]:
        cli=shutil.which(engine)
        check(cli and Path(cli).is_absolute() and Path(cli).suffix.lower() not in ('.bat','.cmd'),
              'No se encuentra el ejecutable nativo de '+engine)
        return cli
    if engine=='openai':check(os.getenv('OPENAI_API_KEY'),'Falta OPENAI_API_KEY en el entorno del servidor')


def verify(root,t,route,policy):
    cfg=settings()
    check(resolve(root,t,cfg)==route,'El perfil cambió. Confirma la ruta actual.')
    return authorize(route,policy,cfg)


def api(route,prompt,metadata=None):
    engine=route['engine']
    headers={'Content-Type':'application/json'}
    endpoint='/v1/chat/completions'
    if engine=='openai':
        conn=http.client.HTTPSConnection('api.openai.com',timeout=route['timeout'])
        headers['Authorization']='Bearer '+os.environ['OPENAI_API_KEY']
    else:
        conn=http.client.HTTPConnection('127.0.0.1',route['port'],timeout=route['timeout'])
        if engine=='ollama':endpoint='/api/chat'
    body=dict(model=route['model'],stream=False,messages=[dict(role='user',content=prompt)])
    try:
        conn.request('POST',endpoint,json.dumps(body).encode(),headers)
        response=conn.getresponse()
        check(response.status==200,'El proveedor rechazó la petición · HTTP '+str(response.status))
        raw=response.read(2_000_001)
        check(len(raw)<=2_000_000,'Respuesta demasiado grande')
        data=json.loads(raw)
    finally:
        conn.close()
    if engine=='ollama':
        return data['message']['content'],data.get('prompt_eval_count'),data.get('eval_count')
    usage=data.get('usage') or {}
    if metadata is not None:
        cached=(usage.get('prompt_tokens_details') or {}).get('cached_tokens')
        if type(cached) is int and cached>=0:metadata['cacheReadInputTokens']=cached
    return data['choices'][0]['message']['content'],usage.get('prompt_tokens'),usage.get('completion_tokens')


def run_cli(cli,route,prompt,metadata=None):
    env=os.environ.copy()
    with tempfile.TemporaryDirectory() as tmp:
        if route['engine']=='codex':
            args=[cli,'exec','--ephemeral','--ignore-user-config','--sandbox','read-only',
                  '--skip-git-repo-check','--json','--model',route['model'],'-']
        else:
            args=[cli,'run','--pure','--format','json','--model',route['model']]
            env.update(OPENCODE_CONFIG_CONTENT=json.dumps({'permission':{'*':'deny'}}),
                       OPENCODE_DISABLE_AUTOUPDATE='1',OPENCODE_DISABLE_PROJECT_CONFIG='1')
        p=subprocess.run(args,input=prompt.encode(),cwd=tmp,capture_output=True,env=env,timeout=route['timeout'])
    check(p.returncode==0 and len(p.stdout)<=4000000,'CLI sin respuesta válida. Revisa acceso, modelo y versión.')
    parts=[]
    totals=[]
    for line in p.stdout.splitlines():
        if not line.strip():continue
        row=json.loads(line)
        kind=row.get('type')
        check(kind not in ('error','turn.failed','tool_use'),'El motor falló o intentó utilizar herramientas')
        if kind=='item.completed':
            item=row['item']
            check(item['type'] in ('agent_message','reasoning'),'Resultado no permitido')
            if item['type']=='agent_message':parts=[item['text']]
        if kind=='turn.completed':
            u=row['usage']
            totals.append((u.get('input_tokens'),u.get('output_tokens'),u.get('cached_input_tokens'),None))
        if kind=='text':parts.append(row['part']['text'])
        if kind=='step_finish':
            tokens=row['part'].get('tokens',{})
            cache=tokens.get('cache') or {}
            totals.append((tokens.get('input'),tokens.get('output'),cache.get('read'),cache.get('write')))
    def total(index):
        if totals and all(type(v[index]) is int and v[index]>=0 for v in totals):
            return sum(v[index] for v in totals)
    if metadata is not None:
        for index,key in [(2,'cacheReadInputTokens'),(3,'cacheCreationInputTokens')]:
            if total(index) is not None:metadata[key]=total(index)
    return ''.join(parts),total(0),total(1)


def ask(root,task,policy,route,prompt):
    cli=verify(root,task,route,policy)
    engine=route['engine']
    try:
        metadata={}
        answer,inp,out=run_cli(cli,route,prompt,metadata) if cli else api(route,prompt,metadata)
        check(plan.string(answer) and len(answer)<=128000,'Respuesta vacía o demasiado larga')
    except (subprocess.TimeoutExpired,TimeoutError):
        raise ValueError('Tiempo agotado. Comprueba el consumo del proveedor.') from None
    except (KeyError,IndexError,AttributeError,TypeError,OSError,json.JSONDecodeError,http.client.HTTPException):
        raise ValueError('Respuesta inválida o proveedor no disponible. No se ha cambiado de motor.') from None
    usage={}
    if plan.analytics.enabled(policy) and all(type(n) is int and n>=0 for n in (inp,out)):
        usage[engine+':'+route['model']]=dict(inputTokens=inp,outputTokens=out,**metadata)
    return dict(answer=answer,warning='',usage=usage,cost_usd=None)


def discover(cmd, policy):
    """Explicit, metadata-only checks. Never return credentials, account names or CLI output."""
    engine=cmd['engine']
    check(engine in ENGINES and cmd.get('confirm') is True,'Confirma la consulta del catálogo')
    route=validate(dict(engine=engine,model={'opencode':'provider/id','claude':'auto'}.get(engine,'catalog'),
                        port=cmd['port'],limit=0,timeout=10))
    cli=authorize(route,policy)
    models=[]
    status='Acceso al catálogo confirmado'
    try:
        if cli:
            args={'claude':['auth','status'],'codex':['login','status'],'opencode':['models']}[engine]
            with tempfile.TemporaryDirectory() as tmp:
                result=subprocess.run([cli,*args],cwd=tmp,capture_output=True,stdin=subprocess.DEVNULL,
                    env=dict(os.environ,OPENCODE_DISABLE_AUTOUPDATE='1',OPENCODE_DISABLE_PROJECT_CONFIG='1'),
                    timeout=10)
            check(result.returncode==0,'No se pudo confirmar el acceso. Revisa la sesión y la versión del motor.')
            if engine=='opencode':
                models=[v for v in result.stdout.decode().splitlines() if '/' in v]
                status='Catálogo de OpenCode. La sesión depende del proveedor.'
            else:
                status='Sesión detectada. El acceso a cada modelo depende de tu cuenta.'
                if engine=='claude':models=['auto','cli','haiku','sonnet','opus']
        else:
            headers={}
            if engine=='openai':
                conn=http.client.HTTPSConnection('api.openai.com',timeout=8)
                headers['Authorization']='Bearer '+os.environ['OPENAI_API_KEY']
            else:
                conn=http.client.HTTPConnection('127.0.0.1',route['port'],timeout=8)
            try:
                conn.request('GET','/api/tags' if engine=='ollama' else '/v1/models',headers=headers)
                res=conn.getresponse()
                check(res.status==200,'Catálogo no disponible · HTTP '+str(res.status))
                data=json.loads(res.read(2000001))
                models=([v['name'] for v in data['models']] if engine=='ollama'
                        else [v['id'] for v in data['data']])
            finally:
                conn.close()
    except (OSError,subprocess.TimeoutExpired,KeyError,TypeError,UnicodeError,json.JSONDecodeError,http.client.HTTPException):
        raise ValueError('Catálogo o sesión no disponibles. Revisa la configuración del motor.') from None
    ids=set()
    for model in models:
        try:
            validate(dict(route,model=model))
            ids.add(model)
        except ValueError:
            continue
    return dict(models=sorted(ids)[:512],status=status)
