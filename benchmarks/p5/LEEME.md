# Orchestra P5 · Comparativa RC2

El ZIP contiene los tres plugins. Descomprime y abre una terminal en Orchestra-P5-RC2. Necesitas Python 3 y, para las pruebas reales, Claude Code autenticado.

## Sin consumir cuota

```bash
python3 medir.py
python3 -m unittest test_runner
```

El primer comando compara bytes y comprueba la equivalencia del JSON y del informe completo. El segundo simula Claude.

## Prueba real

Ejecuta una de las dos alternativas y escribe SI solo si aceptas el consumo. Se ejecuta código generado en un directorio temporal sin aislamiento del sistema operativo.

- `python3 comparar.py` ejecuta A, B, C y D con un presupuesto orientativo agregado de 6 USD.
- `python3 comparar.py --caso rapido` ejecuta A y C con un presupuesto orientativo de 3 USD.

Los límites pueden superarse. A y B usan implementación directa con RC6 de 2.5 y RC1 de 2.6, respectivamente. C mide la decisión automática de RC2 y D fuerza delegación en RC2. Se mantiene la revisión independiente. Comprueba en C qué estrategia se observó antes de atribuir diferencias a la versión. El comparador observa solicitudes de herramientas, sin certificar la comprensión del archivo. Para compensar el orden usa --repeticiones 2, que duplica el presupuesto. La opción --carga ampliada añade complejidad.

Revisa resultados/RESULTADOS_ORCHESTRA.md. Las trazas locales pueden contener datos sensibles. Comparte únicamente el resumen tras revisarlo. Una sola ronda es exploratoria.

## Reconstrucción desde Git

Solo para el repositorio, desde su raíz en el commit de esta RC2, con historial de la rama y etiqueta de RC6 disponibles.

```bash
mkdir -p benchmarks/p5/plugins/{base,p5,rc2}
git archive v2.5.0-rc.6:global | tar -x -C benchmarks/p5/plugins/base
git archive 966da516d14301ac9c78c3366478884e3ab3b138:global | tar -x -C benchmarks/p5/plugins/p5
git archive HEAD:global | tar -x -C benchmarks/p5/plugins/rc2
cd benchmarks/p5
```
