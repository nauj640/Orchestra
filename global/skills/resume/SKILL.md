---
name: resume
description: Retoma el trabajo verificando estado, Git y tareas pendientes.
disable-model-invocation: true
---
Lee .ai/handoff.md, fuente aprobada y .ai/tareas.json si existen; si solo hay handoff.md antiguo, léelo y ofrece migrarlo. Contrasta rama/HEAD, diff, archivos y checks. Si algo no coincide, informa antes de editar. Nunca relances tareas RUNNING sin verificar que no hay un agente vivo; coordina recuperación con /orchestra:orquestar (plugin) o /orquestar (standalone). No repitas intentos fallidos sin una estrategia diferente. Pregunta antes de aplicar cambios permanentes propuestos y continúa el paso autorizado.
