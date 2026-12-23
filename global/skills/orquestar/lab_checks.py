"""Fixed lab contracts. No test commands, paths or permissions from the model."""
import ast
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

SUITES={
    '12755f4fac153acdc88db9c7673bb4e762ff84cafa33a541c733c8c9d0520137':
        {'T001':('vigentes',5),'T002':('comision',7),'T003':('agrupar',6)},
    '93f96d92c92f0a20adfa2cb39d56fae5ab1b629f38faeec8382147ab87c6263e':
        {'T001':('apilar',5),'T002':('retirar',5),'T003':('peso',5)},
    'f8c918f561d5e4e5dc679035ed1d623a3713a0f0a1c5151691a1245efbc3fd31':
        {'T001':('vigentes',5),'T002':('comision',7),'T003':('agrupar',5)}
}

def candidate(t):
    return t['checks']==['casos '+t['id']] and t['id'] in ('T001','T002','T003') and 'pruebas.py' in t['reads']

def contract(t,docs):
    if not candidate(t):return None
    suite=hashlib.sha256(docs['pruebas.py'].replace('\r\n','\n').encode()).hexdigest()
    rule=SUITES.get(suite,{}).get(t['id'])
    if not rule or t['writes']!=[rule[0]+'.py'] or t['agent']!='implementador':
        raise ValueError('Contrato del laboratorio modificado. No se ha llamado a Claude ni ejecutado el archivo.')
    return rule

CALLS={'ValueError','len','range','divmod','min','max','sum','list','dict','set','sorted',
       'enumerate','any','all','zip','int','bool','str','isinstance','abs','type','reversed'}
METHODS={'get','copy','items','keys','values','strip','append','extend','add','discard','remove','pop','setdefault','count','sort'}
def validate(text,name,extra=()):
    tree=text if isinstance(text,ast.Module) else ast.parse(text)
    nodes=[n for n in tree.body if not (isinstance(n,ast.Expr) and isinstance(n.value,ast.Constant) and isinstance(n.value.value,str))]
    if len(nodes)!=1 or not isinstance(nodes[0],ast.FunctionDef) or nodes[0].name!=name or nodes[0].decorator_list:
        raise ValueError('Se requiere una sola función sin decoradores: '+name)
    for n in ast.walk(tree):
        if isinstance(n,(ast.Import,ast.ImportFrom,ast.ClassDef,ast.Global,ast.Nonlocal,ast.Lambda,ast.AsyncFunctionDef,ast.While)):
            raise ValueError('Construcción no admitida en el laboratorio: '+type(n).__name__)
        if isinstance(n,ast.Name) and n.id.startswith('__'):
            raise ValueError('Nombre reservado')
        if isinstance(n,ast.Attribute) and n.attr not in METHODS:
            raise ValueError('Atributo fuera del contrato: '+n.attr)
        if isinstance(n,ast.Call) and not (isinstance(n.func,ast.Name) and (n.func.id in CALLS or n.func.id in extra) or
                isinstance(n.func,ast.Attribute) and n.func.attr in METHODS):
            raise ValueError('Llamada fuera del contrato de funciones puras')

# The harness and candidate are the only project files copied. This is not a VM.
RUNNER="""import sys,runpy
if sys.platform.startswith('linux'):
    import resource
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(4,4))
sys.path.append('.')
runpy.run_path('pruebas.py',run_name='__main__')
"""

def verify(t,docs,text):
    name,count=contract(t,docs)
    validate(text,name)
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        (base/(name+'.py')).write_bytes(text.encode())
        (base/'pruebas.py').write_bytes(docs['pruebas.py'].encode())
        env={k:os.environ[k] for k in ('SystemRoot','WINDIR','TEMP','TMP','LANG') if k in os.environ}
        try:
            run=subprocess.run([sys.executable,'-I','-S','-B','-X','utf8','-c',RUNNER,t['id']],
                cwd=tmp,env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=8)
        except subprocess.TimeoutExpired:
            raise ValueError('Tiempo agotado en las pruebas locales') from None
    expected=f"{t['id']} {count} casos OK"
    if run.returncode or run.stdout.decode('utf8','replace').strip()!=expected:
        detail=run.stderr.decode('utf8','replace').strip().splitlines()
        reason=detail[-1][:200] if detail else 'Salida inesperada'
        raise ValueError('Pruebas locales fallidas · '+reason)
    return expected
