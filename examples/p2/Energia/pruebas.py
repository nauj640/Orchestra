import copy, importlib, sys
CASOS = {'T001': ('vigentes', [(([('B', 'alta'), ('A', 'alta'), ('B', 'alta')],), ['A', 'B']), (([('A', 'baja')],), []), (([('A', 'alta'), ('A', 'baja'), ('A', 'alta')],), ['A']), (([('A', 'otra')],), None), (([],), [])]), 'T002': ('comision', [((1, 5000), 1), ((398, 250), 10), ((0, 10000), 0), ((1000000000000000005, 1000), 100000000000000001), ((-5, 0), None), ((1, 10001), None), ((10, -1), None)]), 'T003': ('agrupar', [(([('Ana', 10), ('Ana', -10), ('Sol', 3)],), {'Ana': 0, 'Sol': 3}), (([],), {}), (([('Ana', -3)],), {'Ana': -3}), (([(' Sol ', 50), ('Sol', 100), (' Sol ', -10)],), {' Sol ': 40, 'Sol': 100}), (([(' ', 1)],), None), (([('', 3)],), None)])}

def prueba(i):
    nombre, casos = CASOS[i]
    fn = getattr(importlib.import_module(nombre), nombre)
    for args, esperado in casos:
        copia = copy.deepcopy(args)
        try:
            actual = fn(*args)
        except ValueError:
            if esperado is not None:
                raise
        else:
            assert esperado is not None and type(actual)==type(esperado) and actual==esperado, (i,args,actual,esperado)
        assert args==copia, "Mutación inesperada"
    print(i, len(casos), "casos OK")

if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Desactiva Python -O")
    if len(sys.argv)>1:
        prueba(sys.argv[1])
    else:
        for i in CASOS:
            prueba(i)
        from vigentes import vigentes
        from comision import comision
        from agrupar import agrupar
        ids=vigentes([('A','alta'),('B','alta'),('A','baja')])
        assert agrupar([('Sol',comision({'A':10,'B':150}[i],100)) for i in ids])=={'Sol':2}
        print("Integración OK")
