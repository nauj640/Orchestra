"""Append-only revisions and human decisions. No executor, model or filesystem calls."""
from copy import deepcopy
from datetime import datetime, timezone


def check(ok, why):
    if not ok:
        raise ValueError(why)


def ancestors(tasks, key):
    todo = list(tasks[key]['depends'])
    found = set()
    while todo:
        i = todo.pop()
        if i not in found:
            check(i in tasks, "Dependencia desconocida")
            found.add(i)
            todo.extend(tasks[i]['depends'])
    return found


def configure(tasks, task, config):
    check(task['status']=='PENDING' and not task.get('queued') and not task.get('worker'),
          'Solo pendientes fuera de cola')
    check(not task.get('gate',{}).get('rounds'), 'Resuelve primero la ronda en curso')
    if config is None:
        task.pop('gate',None)
        return
    check(isinstance(config,dict) and set(config)-{'repeat'}=={'back','limit','minutes','tokens'},'Decisión inválida')
    for key, low, high in [('limit',0,20),('minutes',1,43200),('tokens',0,10000000)]:
        check(type(config[key]) is int and low<=config[key]<=high,'Límite inválido · '+key)
    check(config['back'] is None or config['back'] in ancestors(tasks,task['id']),
          'El retorno debe apuntar a un antecesor')
    check(config.get('repeat','single') in ('single','segment','qa','auto') and
          (config.get('repeat','single')=='single' or config['back']), 'Tipo de bucle inválido')
    task['gate']=dict(config,rounds=[],approved=False)


def waiting(t):
    return 'gate' in t and t['gate'].get('approved') is not True


def revision(source, tasks, meta, reason, card, actor, now):
    check(source['status'] in ('DONE','FAILED') and not source.get('worker'),'Se necesita un resultado anterior')
    check(isinstance(reason,str) and 0<len(reason.strip())<=500,'Indica el cambio solicitado')
    check(isinstance(actor,str) and 0<len(actor.strip())<=80,'Indica el responsable')
    origin=source.get('revision',{}).get('origin',source['id'])
    check(origin in tasks,'Origen de revisión desconocido')
    drafts=meta['drafts']
    seq=meta.setdefault('revision_seq',{})
    number=seq.get(origin,0)+1
    occupied = tasks.keys() | drafts.keys() | meta.get('cancelled_revisions',{}).keys()
    def identifier(n):
        suffix='-R'+str(n)
        return origin[:64-len(suffix)]+suffix
    while identifier(number) in occupied:
        number+=1
    name=identifier(number)
    original=tasks[origin]
    data=deepcopy(source)
    data['references']=source.get('references',[])[:]
    data['title']=original['title']+' · R'+str(number)
    data['acceptance']=original['acceptance']+'\nCambio solicitado: '+reason.strip()
    if source['status']=='DONE' and source['agent']!='code-reviewer':
        data['references']=list(dict.fromkeys(data['references']+[source['id']]))
    new=card(data,tasks,name)
    for k in ('specialist','specialist_pin','skills','skill_pins','complexity','web_model'):
        if k in source:new[k]=deepcopy(source[k])
    new['revision']=dict(origin=origin,parent=source['id'],number=number,reason=reason.strip(),
                         owner=actor.strip(),at=now)
    seq[origin]=number
    drafts[name]=new
    return name


def decision(t,tasks,meta,cmd,card,now):
    check(waiting(t) and t['status']=='PENDING' and not t.get('queued'),'Sin decisión pendiente')
    check(all(tasks[d]['status']=='DONE' for d in t['depends']),'Primero termina las dependencias')
    gate=t['gate']
    history=gate['rounds']
    last=history[-1]['id'] if history else gate['back']
    if history:
        check(not history[-1].get('cancelled'),'Recupera el borrador de la ronda para continuar')
        check(last in tasks and (tasks[last]['status']=='DONE' or
              (cmd['op']=='return-gate' and tasks[last]['status']=='FAILED')),
              'Completa la última revisión antes de aprobar')
    if cmd['op']=='accept-gate':
        check(cmd.get('confirm') is True,'Falta confirmar la aprobación')
        if history and last not in t['depends']:t['depends'].append(last)
        gate.update(approved=True,at=now)
        t['history'].append(dict(event='approval',at=now,revision=last))
        return [t['id']]
    check(gate.get('repeat','single')=='single','Usa el bucle del tramo')
    check(last and last in tasks and len(history)<gate['limit'],'Límite de rondas o retorno no definido')
    reason=cmd['reason']
    check(isinstance(reason,str) and all(r['reason'].casefold()!=reason.strip().casefold() for r in history),
          'Solicitud repetida sin progreso')
    if history:
        elapsed=datetime.fromisoformat(now)-datetime.fromisoformat(history[0]['at'])
        check(elapsed.total_seconds()<60*gate['minutes'],'Tiempo de revisión agotado')
        from pilot import attempts
        used=0
        for row in history:
            entries=attempts(tasks[row['id']])
            if not entries or any('total' not in e for e in entries):
                check(cmd.get('unknown') is True,'Consumo desconocido. Autoriza expresamente otra ronda.')
            used+=sum(e.get('total',0) for e in entries)
        check(not gate['tokens'] or used<gate['tokens'],'Presupuesto observado agotado')
    name=revision(tasks[last],tasks,meta,reason,card,cmd['owner'],now)
    history.append(dict(id=name,reason=reason.strip(),at=now))
    return [t['id'],name]
