---
name: resume
description: Retoma el trabajo verificando estado, Git y tareas pendientes.
disable-model-invocation: true
---
Lee .ai/handoff.md y la fuente aprobada si existen. Si existe .ai/tareas.json, desde raíz ejecuta `python "${CLAUDE_SKILL_DIR}/../orquestar/planificar.py" --file .ai/tareas.json status --brief` para ver totales e incidencias sin cargar todo el historial; consulta los registros originales de las tareas pertinentes cuando necesites detalles, dependencias o evidencia. Si no puedes ejecutar el planificador o devuelve error, inspecciona el estado original y aclara el problema; si solo hay handoff.md antiguo, léelo y ofrece migrarlo. Contrasta rama/HEAD, diff, archivos y checks. Si algo no coincide, informa antes de editar. Nunca relances tareas RUNNING sin verificar que no hay un agente vivo; coordina recuperación con /orchestra:orquestar (plugin) o /orquestar (standalone). No repitas intentos fallidos sin una estrategia diferente. Pregunta antes de aplicar cambios permanentes propuestos y continúa el paso autorizado.
