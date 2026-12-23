# Comisiones de contratos ficticios

Contrato aprobado. Python 3.11+ y biblioteca estándar. Entradas del tipo indicado. No mutar entradas. Un módulo por función.

## T001 · vigentes(eventos)

Procesa en orden una lista de tuplas (id_contrato,accion). alta activa el ID, baja lo desactiva. Repeticiones idempotentes, bajas desconocidas se ignoran, otra acción lanza ValueError. Devuelve la lista de IDs activos ordenada.

## T002 · comision(centimos, puntos)

Importes y puntos básicos enteros. Devuelve céntimos enteros redondeados al más cercano, empate hacia arriba, sin coma flotante. 10000 puntos representan el 100 %. Rechaza importes negativos y puntos fuera de 0..10000 con ValueError.

## T003 · agrupar(filas)

Suma importes enteros con signo por comercial a partir de tuplas (comercial,centimos). Devuelve diccionario incluyendo totales cero. Conserva cada identificador exactamente como llega. " Sol " y "Sol" son claves distintas. Identificador vacío o solo espacios lanza ValueError.

## Integración

ids=vigentes([('A','alta'),('B','alta'),('A','baja')])
assert agrupar([('Sol',comision({'A':10,'B':150}[i],100)) for i in ids])=={'Sol':2}

La documentación debe incluir las tres firmas, un ejemplo por función y un error de dominio por función. El revisor debe contrastar cada contrato y la integración.
