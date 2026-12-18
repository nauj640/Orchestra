---
name: borrador
description: Convierte una idea en un plan ejecutable, resolviendo solo ambigüedades relevantes.
disable-model-invocation: true
---
Entrada: $ARGUMENTS o borrador indicado. Lee código y contratos relevantes. Clasifica en claro, ambiguo o contradictorio. Pregunta solo por diferencias que cambien el resultado, hasta cinco por ronda, con recomendación y efecto. Repite si quedan bloqueos; no inventes decisiones.
Tras aprobación, crea PLAN.md (o un plan con nombre propio si hay otro activo): objetivo, alcance, decisiones, criterios de aceptación, riesgos y tareas. La extensión depende de la complejidad. No dupliques specs existentes; usa /orchestra:spec (plugin) o /spec (standalone) si existe una aprobada.
Deriva tareas según el formato de `${CLAUDE_SKILL_DIR}/../orquestar/FORMAT.md`, cita la fuente y no sobrescribas estado activo. No implementes hasta que el usuario apruebe ejecutar.
Si el usuario quiere revisar agentes antes de ejecutar, ofrece /orchestra:flujo (o /flujo standalone), sin cambiar asignaciones ni comenzar ejecución automáticamente.
