# Inventario de aldea

Contrato aprobado. Python 3.11+ y biblioteca estándar. Entradas del tipo indicado. No mutar entradas. Un módulo por función.

## T001 · apilar(cantidad, limite)

Devuelve una lista con pilas completas y, al final, el resto si lo hay. Cero da []. Cantidad negativa o límite no positivo lanza ValueError.

## T002 · retirar(stock, pedido)

Recibe dos diccionarios de objetos y cantidades enteras no negativas. Devuelve una copia de stock descontando todo el pedido, conserva ceros. Si falta un objeto o stock, o se pide una cantidad negativa, lanza ValueError sin mutar nada.

## T003 · peso(stock, gramos)

Suma el peso en gramos de las unidades de stock con pesos unitarios enteros. Vacío da 0. Si falta un peso o hay cantidades o pesos usados negativos, lanza ValueError.

## Integración

s=retirar({'pan':8},{'pan':3})
assert apilar(s['pan'],2)==[2,2,1] and peso(s,{'pan':120})==600

La documentación debe incluir las tres firmas, un ejemplo por función y un error de dominio por función. El revisor debe contrastar cada contrato y la integración.
