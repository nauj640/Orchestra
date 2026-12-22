"""Offline measurements and explicitly approved, declarative web contracts."""
import json
import subprocess
import re
from mission_state import digest, home
import planificar as plan
from planificar import require
import routing


def serialize(data):
    def canonical(v):
        if isinstance(v,list):
            return [canonical(item) for item in v]
        if isinstance(v,dict):
            return {k:canonical(v[k]) for k in sorted(v,key=lambda k:(k not in ('rules','packet'),k))}
        return v
    return json.dumps(canonical(data),ensure_ascii=False,separators=(',',':'))


def attempts(t):
    rows=[]
    number=None
    for event in t.get('history',[]):
        if not isinstance(event,dict):
            continue
        if event.get('event')=='start':
            number=event.get('attempt')
            continue
        if event.get('event') not in ('DONE','FAILED','recover'):
            continue
        receipt=event.get('receipt') or {}
        u=receipt.get('usage')
        row=dict(at=event.get('at'),attempt=number,status=event['event'],source='sin atribución')
        number=None
        if (receipt.get('task_id')==t['id'] and isinstance(u,dict) and u and
                all(isinstance(v,dict) for v in u.values())):
            row.update(source='recibo',models=list(u))
            for key in plan.analytics.CLI_FIELDS:
                values=[v.get(key) for v in u.values()]
                if all(type(n) is int and n>=0 for n in values):
                    row[key]=sum(values)
            if 'inputTokens' in row and 'outputTokens' in row:
                row['total']=row['inputTokens']+row['outputTokens']
        rows.append(row)
    return rows


def simulate(rows,limit):
    require(type(limit) is int and limit>=0,'Umbral inválido')
    known=[x for x in rows if 'total' in x]
    total=0
    hit=None
    for x in known:
        total+=x['total']
        if limit and hit is None and total>=limit:
            hit=dict(attempt=x['attempt'],status=x['status'])
    return dict(total=total if known else None,coverage=len(known),events=len(rows),first=hit)


def delta(root):
    # Both sides of a rename are visible as deletion and addition.
    try:
        proc=subprocess.run(['git','-C',str(root),'--no-optional-locks','-c','core.fsmonitor=false',
                  'status','--porcelain=v1','--no-renames','-z','--untracked-files=all'],
                  capture_output=True,timeout=4,check=True)
        if len(proc.stdout)>512000:
            return None
        return sorted({v[3:].decode() for v in proc.stdout.split(b'\0') if v})
    except (OSError,ValueError,subprocess.SubprocessError):
        return None


def lane(t,policy,changes):
    enabled,_=routing.configuration(policy)
    if not enabled:
        return 'off','Routing desactivado'
    scope=set(t['writes'])
    if changes is None:
        return 'complex','No se conoce el estado de Git'
    if set(changes)-scope:
        return 'complex','Cambios fuera del alcance o de otra tarea'
    names=scope
    if any(not plan.safe_path(n) or n=='**' or '\\' in n or ':' in n or
           re.search(r'(^|/)[.]|claude|agents\.md|spec|auth|security|migrat|contrat|contract|config|depend|package|requirements|lock|billing|payment|precio|permiso|schema|\.sql$',n,re.I) for n in names):
        return 'complex','Reglas, contrato, configuración o alcance sensible'
    if any(not plan.safe_path(n) or n=='**' for n in t['reads']):
        return 'complex','Lecturas sin acotar'
    if t.get('complexity')=='complex' or t.get('specialist') or t.get('agent') in ('arquitecto','code-reviewer'):
        return 'complex','Revisión especializada'
    if (t.get('complexity')=='fast' and len(scope)==1 and t['attempts']<=1
            and t.get('status')=='DONE' and set(changes)==scope
            and re.fullmatch(r'docs/[a-zA-Z0-9_/-]+\.(txt|md)',next(iter(scope)))
            and t.get('receipt',{}).get('pilot',{}).get('verified') is True):
        return 'fast','Documentación acotada y comprobada, solo observación'
    return 'standard','Mantener verificaciones y revisión habitual'


def location(root,t):
    return home()/'contracts28'/(digest([str(root),t['id']])+'.json')


def draft(t,doc,policy,docs,clauses):
    require(isinstance(clauses,list) and len(clauses)<=32,'Hasta 32 cláusulas')
    for c in clauses:
        require(isinstance(c,dict) and set(c)=={'phase','path','op','value'} and
                c['phase'] in ('before','after','both') and c['op'] in ('exists','contains','absent','key') and
                c['path'] in docs.keys()|set(t['writes']) and isinstance(c['value'],str) and
                len(c['value'])<=500 and (c['op']=='exists' or c['value'].strip()),'Cláusula inválida')
    return dict(task={k:t.get(k) for k in ('id','title','agent','acceptance','reads','writes','checks','depends','references')},
                source=doc['source'],policy=digest(policy),inputs=digest(docs),clauses=clauses)


def evaluate(contract,docs,phase):
    out=[]
    for i,c in enumerate(contract['clauses']):
        if c['phase'] not in (phase,'both'):
            continue
        value=docs.get(c['path'])
        op=c['op']
        needle=c['value']
        ok=isinstance(value,str)
        if ok and op=='contains':
            ok=needle in value
        if ok and op=='absent':
            ok=needle not in value
        if ok and op=='key':
            try:
                obj=json.loads(value)
                ok=isinstance(obj,dict) and needle in obj
            except (ValueError,RecursionError):
                ok=False
        out.append(dict(index=i+1,phase=phase,ok=ok))
    return out


def enforce(rows):
    failed=[str(x['index']) for x in rows if not x['ok']]
    require(not failed,'Contrato incumplido en cláusula(s) '+', '.join(failed))


def approved(root,t,doc,policy,docs):
    path=location(root,t)
    if not path.exists():
        return None
    saved=json.loads(path.read_text(encoding='utf8'))
    contract=draft(t,doc,policy,docs,saved['clauses'])
    require(contract==saved,'Contrato obsoleto. Revisa y aprueba de nuevo antes de ejecutar.')
    return contract


def inspect(root,doc,tasks,policy,cmd):
    import web_claude
    t=tasks[cmd['task']]
    target=location(root,t)
    if cmd['op'] in ('approve28','remove28'):
        require(t['status']=='PENDING' and not t.get('worker') and not t.get('queued') and
                cmd.get('confirm') is True and cmd['rev']==digest([doc,policy]),'Reabre la tarjeta pendiente y sin cola')
        if cmd['op']=='remove28':
            target.unlink(missing_ok=True)
            return {}
    docs=web_claude.bundle(root,t)
    original=json.loads(target.read_text(encoding='utf8')) if target.exists() else None
    clauses=cmd.get('clauses',original['clauses'] if original else [
        dict(phase='before',op='exists',path=n,value='') for n in t['reads']]+[
        dict(phase='after',op='exists',path=n,value='') for n in t['writes']])
    contract=draft(t,doc,policy,docs,clauses)
    checks=evaluate(contract,docs,'before')
    if cmd['op']=='approve28':
        require(clauses and cmd.get('pin')==digest(contract),'Revisa la vista previa actualizada')
        enforce(checks)
        target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        plan.atomic_json(target,contract)
    return dict(pin=digest(contract),clauses=clauses,pre=checks,
                state='Aprobado' if contract==original else 'Revisar' if original else 'Borrador')


def report(root,tasks,policy,limit):
    changes=delta(root)
    rows=[]
    for t in tasks.values():
        log=attempts(t)
        rows.append(dict(id=t['id'],lane=lane(t,policy,changes),attempts=log,
                         budget=simulate(log,limit),count=t['attempts'],
                         hint='Revisar fallos repetidos antes de reintentar' if
                         sum(x['status']=='FAILED' for x in log)>=2 else None))
    return dict(rows=rows,changed=len(changes) if changes is not None else None)
