"""Local project commands. No model calls, no Git hooks or shell."""
import base64,difflib,subprocess
import audit_report
import planificar as plan
from planificar import require
import web_claude as web

MODES=('Manual','Semiautomático','Automático')
MODELS=('auto','sonnet','opus','haiku','cli')

def model(t,policy):
    choice=t.get('web_model','auto')
    require(choice in MODELS,'Modelo desconocido')
    if choice=='auto':
        choice=plan.task_route(t,policy)['model'] or t.get('specialist_pin',{}).get('model') or ('sonnet' if t['agent']=='code-reviewer' else 'cli')
    if choice=='haiku' and t['writes']:
        require(plan.routing.configuration(policy)[1],'La política no permite escritura con Haiku')
    return choice

def issues(t):
    r=t.get('receipt',{})
    items=r.get('issues',[])
    if not items and 'verdict' not in r and t['agent']=='code-reviewer':
        items=[dict(id=k,text=v,level='nota') for k,v in r.get('review',{}).items() if k in t.get('references',[])]
    return items

def correction(cmd,t,tasks,meta,card):
    require(t['agent']=='code-reviewer' and t['status'] in ('DONE','FAILED'),'QA sin resultado')
    n=cmd.get('index')
    items=issues(t)
    require(type(n)==int and 0<=n<len(items),'Hallazgo inexistente')
    item=items[n]
    origin=item['id']
    require(origin in t['references'] and origin in tasks,'Origen no vinculado')
    key=[t['id'],t['attempts'],n]
    require(not any(x.get('correction')==key for x in [*tasks.values(),*meta['drafts'].values()]),'La corrección ya existe')
    source=tasks[origin]
    paths=cmd.get('paths',[])
    require(plan.strings(paths) and set(paths)<=set(source['writes']),'Selecciona archivos de la tarea de origen')
    ref=[origin,t['id']]
    draft=card(dict(title='Corregir '+origin+' · '+source['title'][:100],agent='implementador',
        acceptance='Revisar el hallazgo de '+t['id']+' en '+origin+'. '+item['text'],
        reads=list(dict.fromkeys(source['reads']+source['writes'])),writes=paths,
        depends=[origin],references=ref,checks=['Contrastar el cambio con el hallazgo de '+t['id']]),tasks)
    draft['correction']=key
    meta['drafts'][draft['id']]=draft
    return draft['id']

def git_changes(root,t):
    names=list(dict.fromkeys(t['writes']))
    require(0<len(names)<=8,'Sin alcance de escritura compatible')
    changes=[]
    def git(*args):
        return subprocess.run(['git','-C',str(root),'cat-file',*args],capture_output=True,timeout=4)
    for name in names:
        p=web.path(root,name)
        spec='HEAD:'+name
        size=git('-s',spec)
        old=''
        if size.returncode==0:
            require(int(size.stdout)<=web.LIMIT,'Archivo demasiado grande')
            data=git('blob',spec)
            require(data.returncode==0,'No se pudo leer HEAD')
            old=data.stdout.decode()
        new=web.attachments(root,[name])[name] if p.exists() else ''
        require('\0' not in old,'Archivo binario')
        # Bound the comparison for long or pathological text files.
        require(len(old.splitlines())+len(new.splitlines())<6000,'Demasiadas líneas para la vista local')
        lines=list(difflib.unified_diff(old.splitlines(True),new.splitlines(True),'HEAD/'+name,'actual/'+name))
        changes.append(dict(name=name,lines=[l.rstrip('\r\n') for l in lines[:500]],cut=len(lines)>500))
    return dict(changes=changes)


def metrics(root,tasks,details=False):
    stats=dict(plan.analytics.summary(root),rtk=plan.analytics.rtk_gain(root))
    return audit_report.collect(tasks,stats,details)

def export(root,tasks,details=False):
    return dict(zip=base64.b64encode(audit_report.archive(metrics(root,tasks,details))).decode())
