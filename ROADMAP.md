# Roadmap de Orchestra

Este documento distingue las validaciones pendientes de las propuestas de mejora. Los candidatos no son compromisos de implementación ni una fecha de publicación.


## Criterios de aceptación transversales

Aplicables a todas las fases y mejoras, incluida cualquier integración futura. El objetivo principal de optimización es ahorrar tokens sin perder fiabilidad ni valor de usuario.

- [ ] **Reutilización:** comprobar primero las capacidades nativas y herramientas existentes; documentar qué necesidad específica de Orchestra queda sin resolver.
- [ ] **Coste incremental:** identificar llamadas, agentes, contextos y tokens adicionales; eliminar duplicación, usar procesamiento determinista y limitar el alcance por defecto. Las funciones semánticas nuevas deben ejecutarse bajo demanda salvo justificación y aprobación explícitas.
- [ ] **Routing:** seleccionar el modelo de menor coste compatible con complejidad, riesgo y aceptación; conservar escalado y recuperación cuando sean necesarios.
- [ ] **Reutilización segura:** utilizar resultados válidos y compatibles; no propagar caché o memoria obsoletas.
- [ ] **Comparativa reproducible:** comparar una carga equivalente antes y después, con iguales criterios de aceptación y condiciones documentadas (modelo, configuración, tamaño de contexto y herramientas). Registrar tokens de entrada/salida, lectura/escritura de caché, llamadas, coste estimado y duración cuando estén disponibles. No sumar registros solapados ni simular datos faltantes.
- [ ] **Calidad y seguridad:** superar las comprobaciones y conservar los permisos, privacidad, trazabilidad y revisión requeridos. Una reducción de consumo con degradación de calidad no es aceptable.
- [ ] **Decisión:** aprobar únicamente si el ahorro observado o el valor diferencial justifica el coste adicional. Si faltan mediciones reales, marcar la mejora como experimental, no prometer ahorro y dejar la validación pendiente.

Los límites de ahorro y criterios cuantitativos se fijarán por caso tras medir la línea base; no se impone un porcentaje arbitrario. La validación funcional y la medición comparativa se registran por separado.

## 2.4 — validación y estabilización

- Pendiente: validar RC2 con Claude Code real, incluidos permisos, modelos efectivos, consumo y rendimiento bajo una carga equivalente.
- Corregir mediante parches los defectos reproducibles que aparezcan durante el uso.

## Candidatos a mejora (sin compromiso de versión)

### Orchestra Learning — aprendizaje continuo (candidato a 2.5)

**Estado:** candidato, pendiente de evaluación.  
**Referencia:** [Task Observer](https://github.com/rebelytics/one-skill-to-rule-them-all), de rebelytics/Eoghan Henn. La idea es evaluar una solución nativa ligera, no incorporar automáticamente su código ni instalar una dependencia.

**Objetivo:** convertir errores recurrentes, correcciones del usuario, reintentos, operaciones repetitivas y problemas de coordinación en propuestas de mejora reutilizables para skills, agentes, reglas y procedimientos.

**Enfoque propuesto:**
- Aprovechar los recibos, historial de tareas, métricas y cierre de sesiones existentes; Python para registro local, agregación y deduplicación.
- Análisis semántico opcional, bajo demanda (posible comando `/orchestra:learn`) o al cierre autorizado de una sesión. Sin agente observador permanente.
- Cada propuesta debe incluir evidencia, causa, alcance, cambio sugerido y estado; separar aprendizajes del proyecto de mejoras generalizables del framework.
- Revisión y aprobación humana antes de modificar instrucciones persistentes, skills o agentes. No aplicar cambios, publicar datos ni activar servicios externos automáticamente.
- Privacidad por defecto, sin secretos, código o datos de clientes en observaciones exportadas. No mezclar automáticamente aprendizajes entre proyectos.
- Diseñar medidas de retención y compatibilidad con instalaciones existentes; desactivado por defecto.

**Condiciones antes de aprobar la implementación:**
1. Confirmar valor frente al flujo actual de cierre y memoria, sin duplicar registros.
2. Probar que detecta patrones reales y evita propuestas repetidas o sin evidencia.
3. Medir el coste adicional de contexto, turnos y tiempo frente a una sesión equivalente. No prometer ahorro sin mediciones.
4. Preservar permisos, criterios, recibos y revisión independiente; ninguna modificación automática del framework.
5. Evaluar la licencia y atribución si se reutiliza material de terceros.

### Panel móvil (Projects Edition)

Candidato pospuesto: rediseño visual y ergonomía móvil, preservando funcionalidad y temas Claro, Oscuro y H.

## 2.5 — Especialistas y control del flujo

- **P1 (integrado en candidata pública 2.5.0-rc.5, validación real pendiente):** generador opt-in, registro de especialistas por rol, revisión del flujo por oleadas y selección explícita por tarea, historial y visibilidad en panel. Publicado como candidata.
- **P2 (implementado en candidata pública 2.5.0-rc.5; validación en navegador y runtime pendientes):** grafo de nodos/cables, edición de borrador, exportación y confirmación de cambios, catálogo ECC fijado e importación opt-in de texto, skills por tarea, siete recetas e importación/exportación, vista móvil de Projects. Publicado como candidata.
- **P3 (publicado en candidata RC5):** Doctor de integridad, auditoría nativa, wiki bilingüe y control de métricas. Orchestra Learning sigue siendo un candidato independiente pendiente de evaluación.

### RC3 — correcciones del monitor
- [x] Conservar posición horizontal durante las actualizaciones de oleadas (regresión DOM).
- [x] Captura local, opcional y parcial de tokens por modelo, aislada de importaciones.
- [ ] Validar captura con Claude Code real (formatos/eventos y cobertura).
- [ ] Validar desplazamiento en navegador real y móvil.
- [ ] Coste automático fiable y métricas RTK, sin estimar datos ausentes.

### P3 — Doctor y mantenimiento (RC4)
- [x] Auditoría local de referencia, versiones conocidas, registros y asignaciones.
- [x] Vista Doctor y wiki bilingüe ES/EN.
- [x] Activación/desactivación de captura local en el panel.
- [x] Auditoría semántica delegada al Doctor nativo de Claude, bajo demanda y sin aplicar cambios (RC5).
- [ ] Comprobación remota de actualizaciones con origen verificado y consentimiento.
- [ ] Validación real en Claude Code de hooks y navegador.

### P4 — Ingeniería de releases (RC6)
- [x] Preparación determinista de versión, manifiestos históricos y baseline Doctor.
- [x] CI reutilizable: Python 3.11/3.12, todas las suites JS y validación nativa del plugin.
- [x] Workflow de release por tag o ejecución manual, ZIP y checksum, prerelease y guardas de publicación.
- [x] Dependabot mensual de GitHub Actions y guía de mantenimiento.
- [ ] Primera ejecución remota de Release y verificación de tag/artefactos.
- [ ] Validación real y comparativa antes de la versión estable.
