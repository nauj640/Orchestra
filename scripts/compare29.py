"""Read two exported audits. No calls, no file extraction, no model pricing estimates."""
import argparse
import json
from pathlib import Path
import zipfile


def read(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            with archive.open('metricas.json') as file:
                raw=file.read(16777217)
    else:
        with path.open('rb') as file:
            raw=file.read(16777217)
    if len(raw)>16777216:
        raise ValueError('Informe demasiado grande')
    doc=json.loads(raw)
    if doc.get('schema')!=2 or not doc.get('tasks'):
        raise ValueError('Se necesita una auditoría de Orchestra con tareas')
    return doc


def total(values):
    values=list(values)
    if values and all(type(n) in (float,int) and n>=0 for n in values):
        return sum(values)


def summarize(doc):
    tasks=doc['tasks']
    rows=[r for t in tasks for r in t['attempts']]
    observed=[r for r in rows if r.get('usage')]
    usage=[u for r in observed for u in r['usage'].values()]
    result=dict(version=doc.get('environment',{}).get('orchestra'),
                tasks=len(tasks),attempts=len(rows),with_usage=len(observed),
                models=sorted({name for r in observed for name in r['usage']}),
                engines=sorted({r['engine'] for r in rows if r.get('engine')}),
                cost_usd=total(r.get('cost_usd') for r in rows),
                active_seconds=doc.get('parallel',{}).get('active_s'),
                failed_attempts=sum(r['status']=='FAILED' for r in rows),
                verified=sum(t['status']=='DONE' and bool(t['attempts']) and
                             t['attempts'][-1].get('passed')==t['expected'] and
                             t['attempts'][-1].get('status')=='DONE' for t in tasks))
    for k in ('inputTokens','outputTokens','cacheReadInputTokens','cacheCreationInputTokens'):
        result[k]=total(u.get(k) for u in usage) if len(rows)==len(observed) else None
    return result


def compare(before,after):
    a,b=map(summarize,(before,after))
    def contracts(doc):
        return sorted((t['id'],t.get('workload')) for t in doc['tasks'])
    reference=contracts(before)
    same=all(pin for _,pin in reference) and reference==contracts(after)
    result=dict(before=a,after=b,same_contracts=same,
                note='Revisar archivos iniciales, permisos y calidad. Valores nulos indican mediciones incompletas.')
    if same and a['verified']==b['verified']==a['tasks']:
        result['delta']={k:b[k]-a[k] for k in ('inputTokens','outputTokens','cost_usd','attempts')
                         if None not in (a[k],b[k])}
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before',type=Path)
    parser.add_argument('after',type=Path)
    args=parser.parse_args()
    print(json.dumps(compare(read(args.before),read(args.after)),ensure_ascii=False,indent=2))
