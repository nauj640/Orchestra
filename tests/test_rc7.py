import os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'global/skills/orquestar'))
import web_checks as wc, web_claude as w, pause_control as pc

FILES={
'apilar.py':'''def apilar(cantidad,limite):
    if cantidad<0 or limite<=0:raise ValueError()
    n,r=divmod(cantidad,limite)
    return [limite]*n+([r] if r else [])''',
'retirar.py':'''def retirar(stock,pedido):
    out=stock.copy()
    for k,n in pedido.items():
        if k not in out or n<0 or out[k]<n:raise ValueError()
        out[k]-=n
    return out''',
'peso.py':'''def peso(stock,gramos):
    total=0
    for k,n in stock.items():
        if k not in gramos or n<0 or gramos[k]<0:raise ValueError()
        total+=n*gramos[k]
    return total''',
'casillas.py':'''from apilar import apilar
def casillas(stock,limites):
    total=0
    for k,n in stock.items():
        if k not in limites:raise ValueError()
        total+=len(apilar(n,limites[k]))
    return total''',
'validar_peso.py':'''from peso import peso
def validar_peso(stock,gramos,maximo):
    p=peso(stock,gramos)
    if p>maximo:raise ValueError()
    return p''',
'transferir.py':'''from retirar import retirar
from casillas import casillas
from validar_peso import validar_peso
def transferir(origen,destino,pedido,limites,capacidad,gramos,peso_maximo):
    a=retirar(origen,pedido)
    b=destino.copy()
    for k,n in pedido.items():b[k]=b.get(k,0)+n
    if casillas(b,limites)>capacidad:raise ValueError()
    validar_peso(b,gramos,peso_maximo)
    return a,b''',
'test_casillas.py':'from casillas import casillas\nassert casillas({},{})==0',
'test_validar_peso.py':'from validar_peso import validar_peso\nassert validar_peso({},{},0)==0',
'test_transferir.py':'from transferir import transferir\nassert transferir({},{},{},{},0,{},0)==({},{})',
'test_integracion_ampliacion.py':'''from transferir import transferir
assert transferir({'x':1},{},{'x':1},{'x':1},1,{'x':1},1)==({'x':0},{'x':1})''',
'README.md':'''```python
from transferir import transferir
from casillas import casillas
from validar_peso import validar_peso
assert casillas({},{})==0
assert validar_peso({},{},0)==0
assert transferir({},{},{},{},0,{},0)==({},{})
```''',
'pruebas.py':(Path(__file__).parent/'fixtures/MMO.txt').read_text(encoding='utf8')
}
class RC7(unittest.TestCase):
    def test_inventory(self):
        for writes in [*wc.TARGETS.values(),[]]:
            t=dict(agent='implementador' if writes else 'code-reviewer',writes=list(writes),checks=[],reads=list(FILES))
            wc.preflight(t,FILES)
            self.assertIn('OK',wc.verify(t,FILES))
        with self.assertRaises(ValueError):wc.verify(t,{**FILES,'test_transferir.py':'import os\nassert True'})
        with self.assertRaises(ValueError):wc.verify(t,{**FILES,'casillas.py':'def casillas(a,b):return 0'})
    def test_cases(self):
        t=dict(agent='implementador',writes=['doble.py'],checks=['caso {"funcion":"doble","args":[3],"esperado":6}'])
        wc.preflight(t,{})
        self.assertIn('OK',wc.verify(t,{'doble.py':'def doble(n):return 2*n'}))
        with self.assertRaises(ValueError):wc.verify(t,{'doble.py':'def doble(n):return n'})
    def test_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/'a.txt').write_bytes(b'old')
            real=os.replace
            def swap(src,dest):
                if dest.name=='b.txt':raise OSError()
                return real(src,dest)
            with patch.object(os,'replace',swap), self.assertRaises(OSError):
                w.save_group(root,{'a.txt':'new','b.txt':'new'},{'a.txt':'old'})
            self.assertEqual((root/'a.txt').read_bytes(),b'old')
            self.assertEqual(len(list(root.iterdir())),1)
    def test_pause(self):
        w=dict(phase='active',can_pause=True)
        with patch.object(pc,'frozen',return_value=True):pc.reconcile(w)
        self.assertEqual(w.pop('request'),'suspend')
        w['phase']='paused'
        with patch.object(pc,'frozen',return_value=False):
            pc.reconcile(w)
            self.assertEqual(w.pop('request'),'continue')
            pc.reconcile(w)
            self.assertNotIn('request',w)
