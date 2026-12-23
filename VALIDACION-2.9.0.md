# Validación de 2.9.0 · 23 de diciembre de 2026

Linux, Claude Code 2.1.357 (modelo Haiku), Chromium y proyectos desechables con datos inventados. Cada caso se ejecutó una vez.

## Claude Code real

| Función | Resultado |
| --- | --- |
| Actualizar desde la estable 2.7.0 conservando proyectos y tareas | Correcto |
| Ejecutar una tarea y ver su diff | Correcto |
| Revisión independiente, pedir cambios y reintentar | Correcto |
| Crear archivos nuevos | Falló, corregido y repetido |
| Pausar, reanudar y detener un proceso en marcha | Correcto |
| Oleada en paralelo, secuencia automática y regla que crea un borrador | Correcto |
| Comprobaciones por casos sobre código Python | Correcto |
| Aprobación sin rondas y con dos rondas; aprobar no hace commit ni publica | Correcto |
| Chat, importar propuesta, informe y ZIP, archivos, filtros, archivar, Monitor y Studio por proyecto | Correcto |
| Plugin: `doctor`, `bootstrap` (previsualización), `flujo`, `orquestar`, `panel`, `handoff`, `resume` | Correcto |

Las 17 peticiones de la web sumaron 34 tokens de entrada, 24.729 de salida, 37.209 de caché leída y 38.268 de caché escrita; la CLI estimó 0,032 USD. Las órdenes del plugin no están en esa suma.

Instalación sin modelos: gestor (instalar, actualizar, volver), instalador independiente con actualización desde 2.7.0 y `claude plugin validate`.

## Fallos encontrados y corregidos

- Python 3.15: el ejecutor web no podía leer ni escribir archivos.
- El modelo rechazaba crear archivos que aún no existían.
- Una tarea fallida sin reintentos no ofrecía ninguna acción.
- «Monitor de inicio» y «Studio» daban una página vacía o un error con el gestor.
- El resumen del proyecto se aplastaba en pantallas estrechas.

## Sin verificar

- Windows: solo las pruebas automáticas de CI. Móvil real, Safari y Firefox: sin probar.
- Codex, OpenCode, Ollama y modelos locales contra una instalación real.
- Especialistas y skills en vivo, y las órdenes `review`, `spec`, `crear-agente`, `cierre` y `borrador`.
- Detener justo después de Reanudar puede rechazarse porque el tablero aún no se ha actualizado; al repetirlo funciona.
- La comparativa de tokens de [VALIDACION-RC8.md](VALIDACION-RC8.md) es una sola muestra, no una medición controlada.
