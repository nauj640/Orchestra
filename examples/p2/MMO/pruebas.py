import copy, importlib, sys
CASOS = {'T001': ('apilar', [((11, 5), [5, 5, 1]), ((0, 3), []), ((6, 3), [3, 3]), ((-1, 3), None), ((1, 0), None)]), 'T002': ('retirar', [(({'sal': 5, 'pan': 2}, {'pan': 2}), {'sal': 5, 'pan': 0}), (({'sal': 5}, {}), {'sal': 5}), (({}, {'sal': 1}), None), (({'pan': 2}, {'pan': 3}), None), (({'pan': 2}, {'pan': -1}), None)]), 'T003': ('peso', [(({'sal': 2, 'pan': 3}, {'sal': 5, 'pan': 6}), 28), (({}, {}), 0), (({'pan': 1}, {}), None), (({'pan': -1}, {'pan': 2}), None), (({'pan': 1}, {'pan': -2}), None)])}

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
        from apilar import apilar
        from retirar import retirar
        from peso import peso
        s=retirar({'pan':8},{'pan':3})
        assert apilar(s['pan'],2)==[2,2,1] and peso(s,{'pan':120})==600
        print("Integración OK")
