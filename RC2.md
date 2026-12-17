# Orchestra 2.4.0-rc.2 — candidata pública
Publicado en main como candidata experimental, no como estable. Actualizar el marketplace puede instalar RC2; publicar el código no modifica por sí mismo los archivos de proyectos existentes. Conserva el esquema v1 y todas las operaciones históricas. Projects Edition 1.1 y los temas Claro/Oscuro/H no cambian funcionalmente.

## Qué ha cambiado
| Flujo | RC1 | RC2 |
|---|---|---|
| Reservar N tareas y preparar N contextos | start + N context | dispatch ID... |
| Cerrar N recibos ya verificados | N finish + next | finish-batch --done recibos... |
| Check global de un comando elegible | reserva, ejecución, recibo y cierre manual | verify ID (previa autorización específica) |
| Uso CLI | registro manual | import-cli automático en el comparativo; opcional fuera de él |

Las reducciones son de operaciones del planificador, no mediciones de tokens. Se conservan dependencias, concurrencia, intentos, evidencias originales y revisión independiente. El agente no puede escribir el ledger directamente. La salida de verify indica DONE o FAILED; un código de salida 0 del planificador indica que guardó un resultado, no que las pruebas pasen. Lee el estado/recibo y log.

## Probar
El banco comparativo independiente Orchestra-P0-Comparativo-RC2 se distribuyó aparte y no forma parte del repositorio. Con él no necesitas instalar nada para comparar. Por defecto compara 2.3 y RC2 ambas con Sonnet; incluye cargas básica (5 tareas, 15 tests) y ampliada (8 tareas, 26 tests). El fichero de resultados se actualiza al terminar cada ejecución. Ninguna llamada real se realiza hasta confirmar SI.

Para probar manualmente abre una terminal en un proyecto de prueba y usa:
```bash
claude --model sonnet --plugin-dir /ruta/a/Orchestra/global
```
Si existe una copia pública habilitada, evita cargar ambas en la misma sesión. Comprueba qué plugin está activo. Mantén el modelo que el usuario haya elegido; Sonnet es una recomendación, no una mutación global.

Para standalone, install.py --upgrade-v2 (preview) reconoce manifest de RC1. Al añadir --apply respalda y sustituye únicamente archivos de fábrica reconocidos, preserva modificaciones personales. Lee el listado antes. No lo ejecutes sobre un plan activo. El hook SessionStart continúa siendo de solo lectura.
 
## Seguridad
Direct checks desactivados por defecto. El usuario debe aprobar el argv exacto por política y permisos, revisando qué código ejecutará. No sustituir permisos de Claude por el wrapper. Si no está autorizado, el coordinador conserva start/finish y el check permitido. No hay ejecución automática de texto del ledger ni shell. La evidencia puede contener datos privados del test; no publicarla.

Las métricas CLI importan exclusivamente el resultado final de una sesión nueva; si falta session_id, modelUsage o los tokens necesarios, no se inventan datos. Coste estimado, no factura. Las sesiones interactivas continúan dependiendo de la captura manual; no se instrumentó Stop ni se lee ~/.claude. No mezcles un registro manual con la importación de la misma sesión.

## Límites
El rendimiento real debe medirse con Claude Code. La prueba anterior P0 RC1 superó 5/5 tareas y 9/9 tests, pero el comparativo previo tuvo denegaciones. Los ensayos nuevos incluyen más casos de aceptación y no deben compararse directamente con esos valores históricos. La comparación de 2.3 Sonnet con RC2 Sonnet controla el modelo coordinador; RC1 Sonnet es opcional para aislar el cambio RC1→RC2. No se garantiza equivalencia de caché ni de enrutamiento real. La publicación de esta RC mantiene pendiente la validación real y no asegura una mejora de rendimiento.
