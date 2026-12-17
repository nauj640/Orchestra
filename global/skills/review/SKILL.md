---
name: review
description: Revisa diff actual sin cambiar código.
disable-model-invocation: true
---
Obtén el diff real y contexto necesario, incluidos archivos nuevos cuando proceda. Usa code-reviewer Sonnet (Opus para seguridad o arquitectura crítica); si no está disponible, revisa directamente. Devuelve hallazgos priorizados con archivo, línea, impacto y recomendación. Distingue comprobaciones ejecutadas y no ejecutadas; no edites sin petición.
