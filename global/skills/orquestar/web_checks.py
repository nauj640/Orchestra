"""Approved pure Python test profiles. No subprocess arguments from a proposal."""
import ast, hashlib, json, os, re, subprocess, sys, tempfile
from pathlib import Path
import lab_checks as lab
from planificar import require

MODS=['apilar','retirar','peso','casillas','validar_peso','transferir']
TESTS=['test_'+x for x in MODS[3:]]+['test_integracion_ampliacion']
TARGETS={x:{x+'.py','test_'+x+'.py'} for x in MODS[3:]}
TARGETS['integración']={TESTS[-1]+'.py','README.md'}

def verification(t):
    if t['agent']=='code-reviewer':
        return 'QA inventario' if TESTS[-1]+'.py' in t['reads'] else 'QA independiente'
    if any(c.startswith('caso ') for c in t['checks']):return 'casos JSON'
    for k,v in TARGETS.items():
        if set(t['writes'])==v:return k
    return 'multiarchivo estático' if len(t['writes'])>1 else ''

def extra_reads(t):
    return [x for x in ('apilar.py','peso.py') if verification(t)=='transferir' and x not in t['reads']]

def cases(t):
    out=[]
    for c in t['checks']:
        require(c.startswith('caso '),'Usa solo casos JSON en esta tarjeta')
        d=json.loads(c[5:])
        require(isinstance(d,dict) and re.fullmatch('[a-z][a-z0-9_]{0,62}',str(d.get('funcion',''))) and
                isinstance(d.get('args'),list) and (set(d)=={'funcion','args','esperado'} or
                (set(d)=={'funcion','args','error'} and d['error']=='ValueError')),'Caso JSON inválido')
        require(d['funcion'] not in sys.stdlib_module_names,'Nombre de módulo reservado')
        out.append(d)
    return out

def preflight(t,docs):
    mode=verification(t)
    if mode.startswith('QA'):require(not t['writes'],'El revisor requiere solo lectura')
    if mode=='casos JSON':
        require({c['funcion']+'.py' for c in cases(t)}==set(t['writes']),'Un módulo por función y casos para cada archivo')
    if mode in ('integración','QA inventario'):
        key=hashlib.sha256(docs.get('pruebas.py','').replace('\r\n','\n').encode()).hexdigest()
        require(lab.SUITES.get(key,{}).get('T001')==('apilar',5),'Se requiere pruebas.py original de MMO')
    for name in sources(t):
        require(name+'.py' in docs or name+'.py' in t['writes'],'Falta lectura de '+name+'.py')

def sources(t):
    mode=verification(t)
    if mode=='casos JSON':return sorted({d['funcion'] for d in cases(t)})
    return {'casillas':['apilar','casillas',TESTS[0]],'validar_peso':['peso','validar_peso',TESTS[1]],
        'transferir':MODS+[TESTS[2]],'integración':MODS+TESTS,'QA inventario':MODS+TESTS}.get(mode,[])

def validate(text,name,names,test):
    tree=ast.parse(text)
    allowed=set()
    while tree.body and isinstance(tree.body[0],ast.ImportFrom):
        n=tree.body.pop(0)
        require(not n.level and n.module in MODS and n.module in names and len(n.names)==1 and
                n.names[0].name==n.module and not n.names[0].asname,'Importación no autorizada')
        allowed.add(n.module)
    if test:
        require(any(isinstance(n,ast.Assert) for n in tree.body),'Se requiere assert directo en '+name)
        body=ast.parse('def pruebas(): pass')
        body.body[0].body=tree.body
        tree=body
        name='pruebas'
    lab.validate(tree,name,allowed)

HARNESS=lab.RUNNER.split('runpy.run_path')[0]+"""
import copy,json,importlib
mode,modules,custom,examples=json.load(sys.stdin)
def check(name,args,expected=None,error=False):
    old=copy.deepcopy(args)
    fn=getattr(importlib.import_module(name),name)
    try: result=fn(*args)
    except ValueError:
        assert error, name
    else:
        assert not error and type(result)==type(expected) and result==expected,name
        if name=='transferir':
            assert all(x is not y for x in result for y in args[:2])
    assert old==args,'Mutación de entradas'
for c in custom:
    check(c['funcion'],c['args'],c.get('esperado'),'error' in c)
if not custom:
    if 'casillas' in modules:
        check('casillas',[{'pan':5,'espada':2},{'pan':2,'espada':1}],5)
        check('casillas',[{},{}],0)
        for q,l in [(0,{}),(-1,{'a':2}),(1,{'a':0})]:check('casillas',[{'a':q},l],error=True)
    if 'validar_peso' in modules:
        check('validar_peso',[{'pan':5},{'pan':120},600],600)
        for args in [[{'pan':5},{'pan':120},599],[{}, {},-1],[{'pan':1},{},2]]:
            check('validar_peso',args,error=True)
    if 'transferir' in modules:
        a=[{'pan':8,'espada':1},{'pan':1},{'pan':3,'espada':1},{'pan':2,'espada':1},3,{'pan':120,'espada':1500},1980]
        check('transferir',a,({'pan':5,'espada':0},{'pan':4,'espada':1}))
        for i,v in [(4,2),(6,1979),(2,{'pan':9}),(4,-1)]:
            check('transferir',a[:i]+[v]+a[i+1:],error=True)
        check('transferir',[{}, {'pan':1},{},{'pan':2},0,{'pan':1},2],error=True)
    if examples:
        runpy.run_path('pruebas.py',run_name='__main__')
        exec(examples,{})
    for n in modules:
        if n.startswith('test_'):runpy.run_path(n+'.py',run_name='__main__')
print('OK')
"""

def verify(t,docs):
    mode=verification(t)
    names=sources(t)
    custom=cases(t) if mode=='casos JSON' else []
    examples=''
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        for n in names:
            text=docs[n+'.py']
            validate(text,n,names,not custom and n in TESTS)
            (base/(n+'.py')).write_bytes(text.encode())
        if mode in ('integración','QA inventario'):
            (base/'pruebas.py').write_bytes(docs['pruebas.py'].encode())
            blocks=re.findall(r'```python\s*\n(.*?)\n```',docs.get('README.md',''),re.S)
            require(blocks,'Falta bloque python en README.md')
            examples='\n'.join(blocks)
            validate(examples,'ejemplos',names,True)
            require(all(x+'(' in examples for x in MODS[3:]),'Faltan ejemplos en README.md')
        env={k:os.environ[k] for k in ('SystemRoot','WINDIR','TEMP','TMP','LANG') if k in os.environ}
        try:
            r=subprocess.run([sys.executable,'-I','-S','-B','-X','utf8','-c',HARNESS],
                cwd=tmp,env=env,input=json.dumps([mode,names,custom,examples]).encode(),capture_output=True,timeout=8)
        except subprocess.TimeoutExpired:raise ValueError('Pruebas agotadas') from None
        if r.returncode or r.stdout.strip().splitlines()[-1:]!=[b'OK']:
            raise ValueError('Prueba fallida · '+r.stderr.decode('utf8','replace')[-250:])
    return 'OK · '+mode+' · '+(str(len(custom))+' casos' if custom else ', '.join(n for n in names if n in TESTS))
