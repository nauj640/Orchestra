"""Finite replay of the dependency slice ending immediately before a decision."""
from datetime import datetime
import re

import engines
import pilot
import planificar as plan
import rounds
from mission_state import audit, digest, stale

check = plan.require


def segment(tasks, target):
    gate = target['gate']
    check(rounds.waiting(target) and gate.get('repeat') in ('segment','qa','auto')
          and target['status']=='PENDING' and not target.get('queued'), 'Bucle no disponible')
    ancestors = rounds.ancestors(tasks, target['id'])
    selected = {}
    for layer in plan.dependency_waves(tasks):
        for i in layer:
            t = tasks[i]
            if i in ancestors and (i == gate['back'] or selected.keys() & set(t['depends'])):
                check(not t.get('gate') or t['gate']['approved'] or t.get('revision'),
                      'Resuelve la aprobación en '+i)
                selected[i] = t
    check(0 < len(selected) <= 40, 'Selecciona un tramo de 1 a 40 tareas')
    return selected


def reviewer(target, selected):
    ends = [i for i in target['depends'] if i in selected]
    if len(ends)==1 and selected[ends[0]]['agent']=='code-reviewer':
        return selected[ends[0]]


def budget(gate, tasks, now, unknown):
    history = gate['rounds']
    if not history:
        return
    elapsed = datetime.fromisoformat(now)-datetime.fromisoformat(history[0]['at'])
    check(0 <= elapsed.total_seconds() < gate['minutes']*60, 'Tiempo de revisión agotado')
    used = 0
    for row in history:
        for i in row['members']:
            t = tasks[i]
            if t['status']=='PENDING' and not t['attempts']:
                continue
            entries = pilot.attempts(t)
            check(unknown or (entries and len(entries)==t['attempts'] and all('total' in e for e in entries)),
                  'Consumo desconocido. Se requiere autorización expresa.')
            used += sum(e.get('total',0) for e in entries)
    check(not gate['tokens'] or used < gate['tokens'], 'Presupuesto observado agotado')


def rejection(t):
    return t and t['status']=='FAILED' and t.get('receipt',{}).get('verdict')=='Rechazado'


def feedback(t):
    receipt = t['receipt']
    text = ' '.join(x['text'] for x in receipt.get('issues',[]) if x['level']=='blocking')
    return (text or receipt['summary']).strip()[:500]


def fingerprint(text):
    return digest(' '.join(re.sub(r'-R[0-9]+\b','',text).casefold().split()))


def validate_scope(root, tasks, target, selected, policy):
    qa = reviewer(target, selected)
    check(target['gate']['repeat']=='segment' or qa, 'Termina el tramo en una única revisión QA')
    for i in set(target['depends']) | set(selected):
        t = tasks[i]
        check(not t.get('worker') and not stale(t,tasks) and
              (t['status']=='DONE' or (t is qa and rejection(t))), 'Resultado pendiente o no vigente en '+i)
    for i,t in selected.items():
        check(not (t.get('specialist') or t.get('skills') or pilot.location(root,t).exists()
                   or engines.resolve(root,t)), 'Requiere autorización individual en '+i)
    return qa


def replay(root, doc, tasks, target, policy, reason, owner, now, unknown, card):
    gate = target['gate']
    history = gate['rounds']
    check(len(history)<gate['limit'], 'Límite de rondas alcanzado')
    budget(gate,tasks,now,unknown)
    selected = segment(tasks,target)
    qa = validate_scope(root,tasks,target,selected,policy)
    if rejection(qa):
        reason = feedback(qa)
    check(isinstance(reason,str) and not any(fingerprint(reason)==fingerprint(r['reason']) for r in history),
          'Solicitud repetida sin progreso')
    meta = doc.setdefault('mission',{})
    meta.setdefault('drafts',{})
    ids = {}
    for i,t in selected.items():
        def clone(data, existing, name):
            data['depends'] = [ids.get(j,j) for j in t['depends']]
            data['references'] = [ids.get(j,j) for j in t.get('references',[])]
            if t['agent']=='code-reviewer':
                data['checks'] = ['QA '+ids[c[3:]] if c.startswith('QA ') and c[3:] in ids else c
                                  for c in t['checks']]
            return card(data,existing,name,template=True)
        name = rounds.revision(t,tasks,meta,reason,clone,owner,now)
        new = meta['drafts'].pop(name)
        check(not engines.resolve(root,new) and not pilot.location(root,new).exists(),
              'La nueva tarea requiere confirmación individual')
        if t.get('gate'):
            # Every prior approval is consumed. Never transfer it to a new attempt.
            new['gate'] = dict(back=None,limit=0,minutes=60,tokens=0,approved=False,rounds=[])
        ids[i] = name
        tasks[name] = new
        doc['tasks'].append(new)
    target['depends'] = [ids.get(i,i) for i in target['depends']]
    target['references'] = [ids.get(i,i) for i in target.get('references',[])]
    if target['agent']=='code-reviewer':
        target['checks'] = ['QA '+ids[c[3:]] if c.startswith('QA ') and c[3:] in ids else c
                            for c in target['checks']]
    gate['back'] = ids[gate['back']]
    members = list(ids.values())
    history.append(dict(id=members[-1], members=members, reason=reason.strip(), at=now, owner=owner))
    audit(meta,'loop',members,owner,gate=target['id'],unknown=unknown)
    plan.validate(doc)
    return members


