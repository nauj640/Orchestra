# Orchestra 2.6.0 · mediciones de Claude Code

El 18 de diciembre de 2026 se ejecutó el plan sintético básico con Claude Code 2.1.351, claude-sonnet-5-5 y esfuerzo medio. G corresponde a 2.6.0-rc.5 y H a 2.6.0-rc.6. Cada ejecución completa terminó 5 tareas y pasó 15 pruebas con revisión independiente. El plugin H es la base de 2.6.0. No se midió una actualización en producción ni se comparó con la versión estable 2.3.

| Pareja | Orden | Versión | Easel | Entrada nueva | Salida | Caché leída | Caché escrita | Turnos | Herramientas | Segundos | USD estimados |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | G | sí | 28 | 6124 | 243864 | 34421 | 23 | 30 | 41,57 | 0,2126039 |
| 1 | 2 | H | no | 28 | 5585 | 262117 | 22653 | 20 | 26 | 38,25 | 0,1678202 |
| 2 | 1 | H | sí | 30 | 6359 | 268389 | 25971 | 20 | 28 | 43,73 | 0,1826219 |
| 2 | 2 | G | no | 32 | 6168 | 321636 | 22282 | 24 | 31 | 43,33 | 0,1768766 |
| 3 | 1 | G | no | 32 | 6493 | 310234 | 25477 | 23 | 30 | 43,28 | 0,1866454 |
| 3 | 2 | H | sí | 28 | 5572 | 270192 | 20620 | 20 | 26 | 37,44 | 0,1604152 |

En cada pareja cambió la presencia de cc-plugin-easel. No se detectaron invocaciones explícitas. El contexto inicial de H fue un 0,79 %, 1,25 % y 0,89 % mayor. La variación de coste estimado fue −21,06 %, +3,25 % y −14,05 %. El volumen con caché varió +2,09 %, −14,10 % y −13,39 %. Las lecturas reutilizan contexto. La facturación y la cuota pueden diferir de las estimaciones. Las tres parejas son condicionadas y no prueban ahorro atribuible a Orchestra.

Antes de la pareja 3 se ejecutó una inicialización independiente de 1,77 s con Easel. Consumió 2 tokens de entrada, 4 de salida, 649 de lectura y 2458 de escritura de caché, con coste estimado de 0,0099409 USD. Se excluye de la comparación. El [registro inicial](LEEME.md) conserva la pareja interrumpida por cuota y la primera pareja completa de esta tabla. No sumar esta última dos veces. Otro registro aislado de G sin H tampoco entra en las comparaciones.

## Siguiente ensayo

Ejecutar en laboratorios nuevos G, H, H, G con los mismos ajustes y carga básica. Dentro de cada grupo con igual presencia de Easel emparejar la primera G con la primera H y después la segunda G con la segunda H, sin reutilizar sesiones ni seleccionar por resultados. Exigir los controles de trazas, modelo, herramientas, MCP, plugins, permisos, carga y estrategia. Conservar también fallos y casos sin pareja. Informar el orden y la posible influencia de la caché. No extrapolar a cargas mayores.
