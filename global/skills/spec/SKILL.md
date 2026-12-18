---
name: spec
description: Prepara la ejecución de una especificación existente sin reescribirla.
disable-model-invocation: true
---
Entrada: $ARGUMENTS (ruta de spec). Si falta, pregunta. Lee la spec original, decisiones y contratos relacionados. Detecta contradicciones con código y dependencias; pregunta solo bloqueos reales, máximo cinco por ronda. Respeta las decisiones aprobadas y no edites la spec sin autorización.
Genera .ai/tareas.json según el formato de `${CLAUDE_SKILL_DIR}/../orquestar/FORMAT.md`, con spec como fuente y referencias a secciones/criterios. No crees un PLAN redundante. Si hay tareas activas de otra fuente, no las sobrescribas: pide archivarlas o elegir otro archivo de estado. Presenta resumen y espera aprobación para ejecutar.
Si el usuario quiere revisar agentes antes de ejecutar, ofrece /orchestra:flujo (o /flujo standalone), sin cambiar asignaciones ni comenzar ejecución automáticamente.
