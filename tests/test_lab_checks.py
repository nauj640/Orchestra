import os,sys,unittest,subprocess,tempfile
from pathlib import Path
from unittest.mock import patch
import json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'global/skills/orquestar'))
import mission as m
import web_claude as w
import lab_checks as lab

def setup_case(project='MMO',i='T001',name='apilar'):
    docs={'pruebas.py':(Path(__file__).parent/'fixtures'/(project+'.txt')).read_text(encoding='utf8')}
    t=dict(id=i,agent='implementador',checks=['casos '+i],reads=['pruebas.py'],writes=[name+'.py'])
    return t,docs

GOOD="""def apilar(cantidad, limite):
    if cantidad < 0 or limite <= 0:
        raise ValueError()
    n, rest = divmod(cantidad, limite)
    return [limite]*n + ([rest] if rest else [])
"""

class Lab(unittest.TestCase):
    def test_six_contracts(self):
        cases=[
            ('MMO','T001','apilar',GOOD),
            ('MMO','T002','retirar',"""def retirar(stock,pedido):
    out=stock.copy()
    for k,n in pedido.items():
        if k not in out or n<0 or out[k]<n:raise ValueError()
        out[k]-=n
    return out"""),
            ('MMO','T003','peso',"""def peso(stock,gramos):
    total=0
    for k,n in stock.items():
        if k not in gramos or n<0 or gramos[k]<0:raise ValueError()
        total+=n*gramos[k]
    return total"""),
            ('Energia','T001','vigentes',"""def vigentes(eventos):
    ids=set()
    for k,a in eventos:
        if a=='alta':ids.add(k)
        elif a=='baja':ids.discard(k)
        else:raise ValueError()
    return sorted(ids)"""),
            ('Energia','T002','comision',"""def comision(c,p):
    if c<0 or not 0<=p<=10000:raise ValueError()
    return (c*p+5000)//10000"""),
            ('Energia','T003','agrupar',"""def agrupar(filas):
    out={}
    for k,n in filas:
        if not k.strip():raise ValueError()
        out[k]=out.get(k,0)+n
    return out""")]
        for project,i,name,text in cases:
            self.assertIn('casos OK',lab.verify(*setup_case(project,i,name),text))
    def test_refuse_modified_tests_and_imports(self):
        t,docs=setup_case()
        with self.assertRaises(ValueError):lab.verify(t,docs,'import os\n'+GOOD)
        with self.assertRaises(ValueError):lab.verify(t,{'pruebas.py':'print(1)'},GOOD)
    def test_worker_validation(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(w,'allowed',return_value='claude'):
            root=Path(tmp).resolve()
            subprocess.run(['git','init','-q',str(root)],check=True)
            task,docs=setup_case()
            task.update(title='Apilar',acceptance='Casos',depends=[],attempts=1,status='RUNNING',
                        history=[],worker=dict(ticket='test'))
            m.save(root,dict(version=1,source='SPEC.md',tasks=[task]))
            (root/'pruebas.py').write_bytes(docs['pruebas.py'].encode())
            target=root/'apilar.py'
            target.write_bytes(b'original')
            for code,expected in [('def apilar(a,b):return []',False),(GOOD,True)]:
                data=dict(task=task,input_digest=m.digest(w.bundle(root,task)),verify_lab=True)
                answer=dict(ok=True,content=code,summary='Propuesta',evidence={'casos T001':'Sin verificar'})
                with patch.object(w,'ask',return_value=dict(answer=json.dumps(answer),warning='')):
                    passed,receipt=w.worker(root,data)
                self.assertEqual(passed,expected)
                self.assertEqual(receipt['checks'][0]['exit_code'],0 if expected else 1)
                self.assertEqual(target.read_bytes(),GOOD.encode() if expected else b'original')
