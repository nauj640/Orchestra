---
name: cierre
description: Guarda un punto de continuación verificable y un historial breve de sesión.
disable-model-invocation: true
---
Crea .ai/handoff.md con fecha, objetivo/fuente, rama y HEAD (si Git), estado del diff, tarea activa, archivos relevantes, validaciones con resultados reales, intentos fallidos y siguiente paso. No inventes. Si hay estado de tareas, referencia IDs sin duplicar la lista.
Guarda .ai/sesiones/<fecha-hora-única>.md con decisiones, resultado y propuestas de cambios permanentes, sin secretos. No sobrescribas historial. Solo hechos verificados, incertidumbres marcadas. Muestra resumen breve y rutas; no pegues archivos completos salvo solicitud. No hagas /clear ni modifiques CLAUDE.md automáticamente.
