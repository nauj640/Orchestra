# Ampliación del inventario · MMO

Python 3.11 o posterior, biblioteca estándar, sin mutar las entradas. T001–T003 mantienen su contrato. Propuesta para revisar, sin autorización de ejecución.

## Resumen

| Tarea | Depende de | Agente recomendado |
|---|---|---|
| T004 `casillas` | T001 | Implementador |
| T005 `validar_peso` | T003 | Implementador |
| T006 `transferir` | T002, T004, T005 | Implementador |
| T007 Integración y revisión | T004-T006 | Documentador y revisor independiente |

## Tareas

### T004 · `casillas(stock, limites)`
- **Lectura:** `SPEC.md`, `apilar.py`
- **Escritura:** `casillas.py`, `test_casillas.py`
- **Aceptación:**
  - Sumar las pilas de cada objeto mediante apilar. Cada pila ocupa una casilla. Un límite de 1 impide apilar.
  - Un inventario vacío o una cantidad cero ocupa cero casillas.
  - Una cantidad negativa, un límite no positivo o un límite ausente, incluso con cantidad cero, lanza ValueError.
  - No modificar las entradas.
- **Pruebas:**
  - casillas({'pan': 5, 'espada': 2}, {'pan': 2, 'espada': 1}) == 5
  - Cubrir vacío, pila parcial, cantidad negativa, límite ausente e inválido.

### T005 · `validar_peso(stock, gramos, maximo)`
- **Lectura:** `SPEC.md`, `peso.py`
- **Escritura:** `validar_peso.py`, `test_validar_peso.py`
- **Aceptación:**
  - Devolver el total calculado con peso cuando sea menor o igual al máximo.
  - Lanzar ValueError si se excede el máximo o si es negativo. Propagar los errores de peso.
  - No modificar las entradas.
- **Pruebas:**
  - validar_peso({'pan': 5}, {'pan': 120}, 600) == 600
  - Con máximo 599 debe fallar. Cubrir máximo negativo y peso ausente.

### T006 · `transferir(origen, destino, pedido, limites, capacidad, gramos, peso_maximo)`
- **Lectura:** `SPEC.md`, `retirar.py`, `casillas.py`, `validar_peso.py`
- **Escritura:** `transferir.py`, `test_transferir.py`
- **Aceptación:**
  - Transferir todo o nada. Devolver copias nuevas y conservar el total de cada objeto.
  - Descontar mediante retirar conservando los ceros. Añadir los objetos nuevos al destino.
  - Validar capacidad y peso del destino final, incluso con pedido vacío.
  - Lanzar ValueError ante stock insuficiente, capacidad negativa o exceso de cualquier máximo. No mutar entradas.
  - El llamante debe impedir transferencias al mismo inventario. Persistencia y concurrencia quedan fuera.

```python
assert transferir(
    {'pan': 8, 'espada': 1}, {'pan': 1}, {'pan': 3, 'espada': 1},
    {'pan': 2, 'espada': 1}, 3,
    {'pan': 120, 'espada': 1500}, 1980,
) == ({'pan': 5, 'espada': 0}, {'pan': 4, 'espada': 1})
```

- **Pruebas:**
  - Verificar ambos límites exactos y el resultado del caso de referencia.
  - Con capacidad 2 o peso máximo 1979 debe fallar. Comprobar que no cambian las entradas.

### T007 · Integración, documentación y revisión
- **Lectura:** `SPEC.md`, `apilar.py`, `retirar.py`, `peso.py`, `pruebas.py`, los módulos y pruebas de T004 a T006.
- **Escritura:** `test_integracion_ampliacion.py`, `README.md` (solo el documentador)
- **Aceptación:**
  - Mantener la integración original y las pruebas de T001 a T003.
  - Probar una transferencia con objetos apilables y no apilables.
  - Documentar firma, ejemplo y error de dominio de cada función nueva.
  - El revisor contrasta cada contrato sin modificar archivos y comunica los defectos a la tarea de origen.
- **Pruebas:**
  - Regresión de T001 a T003 e integración del nuevo inventario.
  - Comprobar los ejemplos de README.md.
