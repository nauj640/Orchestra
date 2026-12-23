"""Read-only, offline reports. Time is measured from process events, never inferred from reservations."""
import csv
import html
import io
import json
import platform
import re
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

FIELDS=('inputTokens','outputTokens','cacheReadInputTokens','cacheCreationInputTokens')

def environment():
    plugin=Path(__file__).resolve().parents[2]
    root=plugin.parent
    try:
        version=(root/'VERSION').read_text(encoding='utf8').strip()
    except OSError:
        try:version=json.loads((plugin/'.claude-plugin/plugin.json').read_bytes())['version']
        except (OSError,ValueError,KeyError):version=None
    return dict(orchestra=version,system=platform.system(),release=platform.release(),python=platform.python_version())

def stamp(raw):
    value=datetime.fromisoformat(raw)
    if value.tzinfo is None:raise ValueError('Missing offset')
    return value.astimezone(timezone.utc)

def intervals(row):
    if not row.get('end') or not row.get('segments'):return []
    try:
        start,end=stamp(row['at']),stamp(row['end'])
        periods=[]
        for a,b in row['segments']:
            a,b=stamp(a),stamp(b)
            if not start<=a<b<=end:return []
            periods.append((a,b))
            start=b
        return periods
    except (ValueError,TypeError,KeyError,OverflowError):return []

def parallel(tasks):
    points=defaultdict(int)
    included=excluded=0
    for task in tasks:
        for r in task['attempts']:
            segments=intervals(r)
            if not segments:
                excluded+=1
                continue
            included+=1
            for a,b in segments:
                points[a]+=1
                points[b]-=1
    if not included:
        return dict(included=0,excluded=excluded,peak=None,active_s=None,process_s=None,overlap_s=None,reduction_pct=None)
    previous=min(points)
    count=peak=0
    total=active=overlap=0.0
    for when in sorted(points):
        span=(when-previous).total_seconds()
        total+=count*span
        if count:active+=span
        if count>=2:overlap+=span
        count+=points[when]
        peak=max(peak,count)
        previous=when
    return dict(included=included,excluded=excluded,peak=peak,active_s=round(active,6),
                process_s=round(total,6),overlap_s=round(overlap,6),reduction_pct=round(100*(total-active)/total,2))

def events(t,details=False):
    rows=[]
    reason=None
    row=None
    for event in t.get('history',[]):
        k=event.get('event')
        if k=='retry':reason=event.get('reason')
        if k=='start':
            row=dict(at=event.get('at'),attempt=event.get('attempt',len(rows)+1),segments=[],status='RUNNING',
                     engine=event.get('engine'),profile_pin=event.get('profile_pin'),
                     requested_model=event.get('requested_model'),usage={})
            if details:row['retry_reason']=reason
            reason=None
            rows.append(row)
        if row is None:continue
        if k in ('started','resume'):row['segments'].append([event.get('at'),None])
        if k not in ('pause','DONE','FAILED','recover'):continue
        if row['segments'] and row['segments'][-1][1] is None:row['segments'][-1][-1]=event.get('at')
        if k=='pause':continue
        r=event.get('receipt') or {}
        checks=r.get('checks',[])
        row.update(engine=r.get('engine',row.get('engine')),end=event.get('at'),status=k,usage=r.get('usage',{}),bytes=r.get('context_bytes'),
                   requested_model=r.get('requested_model') or row['requested_model'],verdict=r.get('verdict'),
                   cost_usd=r.get('cost_usd'),passed=sum(x.get('exit_code')==0 for x in checks),recorded=len(checks),
                   verification=r.get('verification'),issues_count=len(r.get('issues',[])))
        if details:
            row.update(summary=r.get('summary') or event.get('reason'),written=r.get('written'),changes=r.get('changes'),
                       checks=[{key:c.get(key) for key in ('name','exit_code','evidence')} for c in checks],
                       review=r.get('review',{}),issues=r.get('issues',[]))
        row=None
    return rows

def collect(tasks,stats,details=False):
    data=dict(schema=2,created=datetime.now(timezone.utc).isoformat(),environment=environment(),details=details,
              rtk=stats.get('rtk'),
              cli={k:stats.get(k) for k in ('cli_sessions','manual_samples','input_tokens','output_tokens',
                                            'cache_read_tokens','cache_write_tokens','cli_cost_usd')},tasks=[])
    for t in tasks.values():
        task=dict(id=t['id'],status=t['status'],agent=t['agent'],attempts=events(t,details),expected=len(t['checks']))
        from mission_state import digest
        task['workload']=digest({k:t.get(k) for k in ('title','agent','acceptance','reads','writes','checks','depends','references')})
        if details:task.update(references=t.get('references',[]),planned=t['checks'],correction=t.get('correction'))
        data['tasks'].append(task)
    data['parallel']=parallel(data['tasks'])
    return data

def show(v):
    if v is None:return 's/d'
    return html.escape(' '.join(str(v).split())).replace('[','&#91;').replace(']','&#93;').replace('|','&#124;').replace('`','&#96;')

def rtk_line(r):
    if not r or r.get('status')!='ok':
        return 'Ahorro RTK · s/d'
    return (f"Ahorro RTK estimado · ~{r['saved']} tokens de salida de comandos en {r['commands']} ejecuciones. "
            "Estimación de RTK (bytes/4) sobre su historial local, no consumo medido.")

def money(v):
    return 's/d' if v is None else f'{v:.6f} USD'

def cell(value):
    if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')):return "'"+value
    return value

def table(headers,rows):
    stream=io.StringIO(newline='')
    writer=csv.writer(stream,delimiter=';')
    writer.writerow(headers)
    for row in rows:writer.writerow([cell(x) for x in row])
    return '\ufeff'+stream.getvalue()

def qa_label(task,row):
    """Quote only an explicit historical verdict. Do not infer one from DONE."""
    if task['agent']!='code-reviewer':return None
    if row.get('verdict'):return row['verdict']
    summary=row.get('summary')
    if not summary:return None
    match=re.match(r'^(?:QA independiente\s*·\s*)?Veredicto:\s*([^.!?\n]{1,90})(?:[.!?\n]|$)',summary,re.I)
    return ('Texto histórico · '+match[1].strip()) if match else 'Ver QA.md'

def files(data):
    tasks=data['tasks']
    cli=data['cli']
    env=data.get('environment') or {}
    par=data.get('parallel') or parallel(tasks)
    rows=[(t,r) for t in tasks for r in t['attempts']]
    failed=sum(r.get('status')=='FAILED' for t,r in rows)
    retry=sum(r['attempt']>1 for t,r in rows)
    lines=['# Orchestra · auditoría de ejecución','',show(data.get('created'))+' · UTC',
           '','Entorno de exportación · Orchestra '+show(env.get('orchestra'))+' · '+show(env.get('system'))+
           ' '+show(env.get('release'))+' · Python '+show(env.get('python')),
           '',f"{len(tasks)} tareas · {len(rows)} intentos · Fallos · {failed} · Reintentos · {retry}",
           '','## Consumo acumulado','',f"Sesiones CLI · {show(cli.get('cli_sessions'))} · Muestras manuales · {show(cli.get('manual_samples'))}",
           '', 'Entrada / salida / caché leída / caché escrita · '+' / '.join(show(cli.get(k)) for k in
            ('input_tokens','output_tokens','cache_read_tokens','cache_write_tokens')),
           '', 'Coste estimado por la CLI · '+money(cli.get('cli_cost_usd')),
           '', rtk_line(data.get('rtk')),
           '', 'El acumulado de tokens puede incluir muestras manuales. El desglose por intento puede solaparse con el acumulado. El coste comunicado por la CLI es orientativo. s/d indica un dato ausente.',
           '', '## Paralelismo','',f"Intentos medidos · {par['included']} · Excluidos · {par['excluded']}",
           '',f"Pico · {show(par['peak'])} procesos · Tiempo activo conjunto · {show(par['active_s'])} s · Suma de procesos · {show(par['process_s'])} s",
           '',f"Tiempo con dos o más procesos · {show(par['overlap_s'])} s · Reducción frente a la suma de tiempos activos · {show(par['reduction_pct'])} %",
           '', 'Solo se incluyen intentos cerrados con intervalos válidos. Se excluyen pausas y huecos sin actividad. El solapamiento incluye la espera de respuesta.',
           '','## Tareas','', '|ID|Estado|Intentos|QA|','|---|---|---:|---|']
    checkrows=[]
    taskrows=[]
    models=[]
    qa=['# Revisiones independientes','']
    errors=['## Fallos y reintentos','']
    detail=['## Evidencias por intento','']
    for task in tasks:
        a=task['attempts']
        lines.append('|{}|{}|{}|{}|'.format(show(task['id']),show(task['status']),len(a),show(qa_label(task,a[-1])) if a and task['agent']=='code-reviewer' else '—'))
    lines+=['','## Tokens por modelo registrado','','|Modelo|Entrada|Salida|Caché leída|Caché escrita|','|---|---:|---:|---:|---:|']
    totals=defaultdict(list)
    for _,r in rows:
        for model,u in (r.get('usage') or {}).items():totals[model].append(u)
    for name,uses in sorted(totals.items()):
        numbers=[sum(u[k] for u in uses) if all(type(u.get(k)) is int for u in uses) else None for k in FIELDS]
        lines.append('|'+'|'.join(map(show,[name,*numbers]))+'|')
    if not totals:lines.append('|s/d|—|—|—|—|')
    lines+=['','## Intentos','','|ID|N.º|Estado|Solicitado|Registrado|Pruebas OK / registradas|Estimación CLI|','|---|---:|---|---|---|---|---|']
    for task,r in rows:
        ident=task['id']
        label=show(ident)+' · intento '+str(r['attempt'])
        usage=r.get('usage') or {}
        actual=', '.join(usage) or None
        requested=r.get('requested_model')
        status=r.get('status')
        cost=r.get('cost_usd')
        checks=r.get('checks',[])
        counts=show(r.get('passed'))+' / '+show(r.get('recorded'))
        lines.append('|'+'|'.join(map(show,[ident,r['attempt'],status,requested,actual,counts,money(cost)]))+'|')
        taskrows.append([ident,r['attempt'],r.get('at'),r.get('end'),status,qa_label(task,r),requested,actual,
            r.get('bytes'),cost,r.get('passed'),r.get('recorded'),r.get('verification')])
        for name,u in (usage or {'':{}}).items():
            models.append([ident,r['attempt'],r.get('at'),r.get('end'),status,qa_label(task,r),name,
                           *[u.get(k) for k in FIELDS],r.get('bytes')])
        if status in ('FAILED','recover') or r['attempt']>1:
            errors.append('- '+label+' · '+show(status)+' · '+show(r.get('summary')))
            if r.get('retry_reason'):errors.append('  - Motivo del reintento · '+show(r['retry_reason']))
        section=['### '+label+' · '+show(status),'',show(r.get('summary')),'']
        if r.get('changes') is not None:
            section+=['- '+show(x['path'])+' · '+show(x['action']) for x in r['changes']]
        elif r.get('written') is not None:
            section.append('Escrituras registradas · '+(', '.join(map(show,r['written'])) or 'ninguna'))
        if r.get('verification'):section.append('Validación · '+show(r['verification']))
        for c in checks:
            checkrows.append([ident,r['attempt'],c['name'],c['exit_code'],c['evidence']])
            section.append('- '+('OK' if c['exit_code']==0 else 'FALLO')+' · '+show(c['name'])+' · '+show(c['evidence']))
        if task['agent']=='code-reviewer':
            qa+=section+['','Veredicto registrado · '+show(qa_label(task,r)),'',
                         'Referencias · '+(', '.join(map(show,task.get('references',[]))) or 's/d'),'']
            for key,v in r.get('review',{}).items():qa.append('- '+show(key)+' · '+show(v))
            for x in r.get('issues',[]):qa.append('- '+show(x['level'])+' · '+show(x['id'])+' · '+show(x['text']))
            qa.append('')
        if data.get('details'):
            if task.get('planned'):
                missing=[name for name in task['planned'] if name not in {c['name'] for c in checks}]
                if missing:section.append('Sin evidencia individual en el recibo · '+', '.join(map(show,missing)))
            detail+=section+['']
    if len(errors)==2:errors.append('Sin fallos ni reintentos registrados.')
    if len(qa)==2:qa.append('Sin intentos de QA registrados.')
    lines+=['',*errors,'']
    if data.get('details'):lines+=detail
    else:lines.append('Resumen sin textos de recibos. Descarga la auditoría completa desde el proyecto para consultar evidencias disponibles.')
    out={'RESULTADOS.md':'\n'.join(lines)+'\n','metricas.json':json.dumps({**data,'parallel':par},ensure_ascii=False,indent=2),
         'intentos.csv':table(['ID','Intento','Reserva UTC','Fin UTC','Estado','Veredicto','Solicitado','Registrado','Bytes','Coste CLI USD','OK','Registradas','Validación'],taskrows),
         'tareas.csv':table(['ID','Intento','Reserva UTC','Fin UTC','Estado','Veredicto','Modelo',*FIELDS,'Bytes'],models),'QA.md':'\n'.join(qa)+'\n'}
    if data.get('details'):out['comprobaciones.csv']=table(['ID','Intento','Nombre','Código','Evidencia'],checkrows)
    return out

def archive(data):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for name,content in files(data).items():z.writestr(name,content)
    return buf.getvalue()
