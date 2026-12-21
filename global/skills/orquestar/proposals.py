"""Local proposal import. Preview has no side effects. Saving never reserves work."""
import json
import re
from pathlib import PurePosixPath
import planificar as plan
from planificar import require

LIMIT=40
FIELDS=('id','title','acceptance','agent','reads','writes','checks','depends','references')
HEAD=re.compile(r'^#{2,5}\s+(T[0-9]{1,6})\b[\s·:—–.-]+(.+)$',re.I)
LABEL=re.compile(r'^\s*(?:[-*]\s+)?\**(lectura|escritura|depende de|dependencias|agente|referencias|aceptación|criterios de aceptación|pruebas|comprobaciones):\**\s*(.*)$',re.I)

def unique(values):
    return list(dict.fromkeys(values))

def ids(text):
    out=[]
    for a,b in re.findall(r'\bT(\d{1,6})(?:\s*[-–—]\s*T?(\d{1,6}))?\b',text.upper()):
        if b:
            require(0<=int(b)-int(a)<LIMIT,'Rango de dependencias no válido')
            out.extend('T'+str(i).zfill(len(a)) for i in range(int(a),int(b)+1))
        else:out.append('T'+a)
    return unique(out)

def role(text):
    text=text.lower()
    if 'code-reviewer' in text or 'revisor' in text or text=='qa':return 'code-reviewer'
    return next((a for a in sorted(plan.AGENTS) if a in text),'implementador')

def paths(text):
    marked=re.findall(r'`([^`\n]+)`',text)
    if marked:return unique(marked)
    return unique(x.strip() for x in text.split(',') if re.fullmatch(r'[\w./ -]+\.\w+',x.strip()))

def parse(text):
    require(plan.string(text) and len(text)<=128000,'Pega una propuesta de hasta 128.000 caracteres')
    raw=text.strip()
    if raw.startswith('```json') and raw.endswith('```'):raw=raw[7:-3].strip()
    if raw.startswith(('{','[')):
        data=json.loads(raw)
        return data.get('tasks') if isinstance(data,dict) else data
    summary={}
    blocks=[]
    current=None
    fence=False
    for line in text.splitlines():
        if line.strip().startswith('```'):fence=not fence
        if not fence and line.strip().startswith('|'):
            cols=[v.strip() for v in line.strip().strip('|').split('|')]
            if len(cols)>=3 and re.match(r'^T\d+\b',cols[0]):
                summary[cols[0].split()[0]]=cols[1:3]
        match=None if fence else HEAD.match(line)
        if match:
            require(len(blocks)<LIMIT,'Demasiadas tareas')
            current=[]
            blocks.append((match[1].upper(),match[2].replace('`','').strip(),current))
        elif not fence and re.match(r'^#{1,5}\s',line):current=None
        elif current is not None:current.append(line)
    cards=[]
    for key,title,lines in blocks:
        dep,agent=summary.get(key,('',''))
        row=dict(id=key,title=title,agent=role(agent),reads=[],writes=[],depends=ids(dep),references=[],checks=[])
        notes=[]
        checks=False
        for line in lines:
            m=LABEL.match(line)
            if not m:
                if checks and line.strip().startswith('- '):row['checks'].append(line.strip()[2:])
                else:notes.append(line)
                continue
            field,value=m[1].lower(),m[2].strip()
            checks=field in ('pruebas','comprobaciones')
            if field=='lectura':row['reads']=paths(value)
            elif field=='escritura':row['writes']=paths(value)
            elif field=='agente':row['agent']=role(value)
            elif field=='referencias':row['references']=ids(value)
            elif field in ('depende de','dependencias'):row['depends']=ids(value)
            elif checks and value:row['checks'].append(value)
            elif value:notes.append(value)
        row['acceptance']='\n'.join(notes).strip()
        row['checks']=unique(row['checks']) or ['Verificar los criterios de aceptación de '+key]
        cards.append(row)
    return cards

def preview(text,tasks):
    rows=parse(text)
    require(isinstance(rows,list) and 0<len(rows)<=LIMIT,'Usa encabezados como ### T004 · Título o un JSON con tasks.')
    warnings=[]
    require(all(isinstance(t,dict) and plan.string(t.get('id')) for t in rows),'Cada tarea necesita un ID')
    require(len({t['id'] for t in rows})==len(rows),'Hay IDs repetidos en la propuesta')
    cards=[]
    for t in rows:
        key=t['id']
        require(plan.ID.fullmatch(key),'ID inválido en la propuesta')
        c={k:t.get(k,[] if k in ('reads','writes','references','depends','checks') else '') for k in FIELDS}
        require(all(plan.strings(c[k]) for k in ('reads','writes','references','depends','checks')) and
                all(isinstance(c[k],str) for k in ('agent','title','acceptance')),'Formato inválido en '+key)
        if c['agent'] not in plan.AGENTS:
            c['agent']='implementador'
            warnings.append(key+' · revisa el agente sugerido.')
        if not c['checks']:c['checks']=['Verificar los criterios de aceptación de '+key]
        cards.append(c)
    lookup={**tasks,**{t['id']:t for t in cards}}
    for c in cards.copy():
        title=c['title'].lower()
        if 'revisión' in title and 'documentación' in title and c['writes'] and re.fullmatch(r'T\d+',c['id']):
            key=c['id']
            qa='T'+str(int(key[1:])+1).zfill(len(key)-1)
            while qa in lookup:qa='T'+str(int(qa[1:])+1).zfill(len(key)-1)
            c['title']='Integración y documentación'
            c['agent']='implementador'
            remarks=[line for line in c['acceptance'].splitlines() if re.match(r'^\s*-\s*El revisor\b',line,re.I)]
            c['acceptance']='\n'.join(line for line in c['acceptance'].splitlines() if line not in remarks)
            refs=unique(c['depends']+[key])
            sources=unique([*c['reads'],*(p for i in c['depends'] for p in lookup.get(i,{}).get('reads',[])+lookup.get(i,{}).get('writes',[]))])
            c['reads']=sources
            review=dict(id=qa,title='QA conjunto · '+key,agent='code-reviewer',
                acceptance='Contrastar cada contrato, la integración y la documentación sin modificar archivos. Informar de defectos por tarea de origen.'+'\n'.join(['',*remarks]),
                references=refs,depends=refs,reads=unique(sources+c['writes']),writes=[],checks=['Revisión independiente'])
            cards.append(review)
            lookup[qa]=review
            warnings.append(key+' · se propone separar la revisión independiente en '+qa+'. Revisa las rutas deducidas.')
    require(len(cards)<=LIMIT,'Máximo 40 tarjetas')
    return dict(cards=cards,warnings=warnings)

def validate_scope(t):
    for k in ('reads','writes'):
        for name in t[k]:
            require(plan.safe_path(name) and name!='**' and not any(part.startswith('.') for part in PurePosixPath(name).parts)
                    and not any(ord(ch)<32 for ch in name),'Ruta de archivo no permitida en '+t['id']+': '+name)

def check_links(candidate,others):
    pending=list(candidate["depends"]+candidate["references"])
    visited=set()
    while pending:
        i=pending.pop()
        require(i!=candidate["id"],"La edición crea una referencia circular")
        if i not in visited:
            visited.add(i)
            pending.extend(others[i]["depends"]+others[i].get("references",[]))

def batch(rows,tasks,drafts,card):
    require(isinstance(rows,list) and 0<len(rows)<=LIMIT,'Selecciona entre 1 y 40 tareas')
    graph={**tasks,**drafts}
    pending={}
    for row in rows:
        require(isinstance(row,dict) and set(row)==set(FIELDS),'Campos de tarjeta no válidos')
        i=row['id']
        require(plan.string(i) and plan.ID.fullmatch(i),'Identificador inválido')
        require(i not in graph and i not in pending,'Ya existe '+i+'. No se sobrescribió ninguna tarea.')
        require(all(plan.strings(row[k]) for k in ('depends','references','reads','writes','checks')),i+': listas inválidas')
        validate_scope(row)
        pending[i]=row
    result={}
    while pending:
        for i,t in list(pending.items()):
            need=set(t['references']+t['depends'])
            missing=need-graph.keys()-pending.keys()
            require(not missing,i+' necesita '+', '.join(sorted(missing)))
            if need<=graph.keys():
                saved=card(t,graph,name=i,template=True)
                saved['proposal']=True
                result[i]=graph[i]=saved
                del pending[i]
                break
        else:raise ValueError('Dependencias o referencias circulares en la selección')
    return result
