"""Known-good fixtures for P2 only. Never used in real mode."""
def apilar(cantidad,limite):
    if cantidad<0 or limite<=0:raise ValueError()
    n,r=divmod(cantidad,limite)
    return [limite]*n+([r] if r else [])


def retirar(stock,pedido):
    out=stock.copy()
    for k,n in pedido.items():
        if k not in out or n<0 or n>out[k]:raise ValueError()
        out[k]-=n
    return out


def peso(stock,gramos):
    total=0
    for k,n in stock.items():
        if k not in gramos or n<0 or gramos[k]<0:raise ValueError()
        total+=n*gramos[k]
    return total


def vigentes(eventos):
    activos=set()
    for k,accion in eventos:
        if accion=='alta':activos.add(k)
        elif accion=='baja':activos.discard(k)
        else:raise ValueError()
    return sorted(activos)


def comision(centimos,puntos):
    if centimos<0 or not 0<=puntos<=10000:raise ValueError()
    return (centimos*puntos+5000)//10000


def agrupar(filas):
    out={}
    for k,n in filas:
        if not k.strip():raise ValueError()
        out[k]=out.get(k,0)+n
    return out


def response(task,prompt,control):
    import inspect
    if task.startswith('T014-R'):return '{"ok":true,"defectos":[]}'
    for fn in (apilar,retirar,peso,vigentes,comision,agrupar):
        if fn.__name__+'(' in prompt:
            src=inspect.getsource(fn)
            if task.startswith('T003-R'):src=src.replace('\n','\n    """Orchestra P2"""\n',1)
            return src
    raise ValueError('Missing reference')
