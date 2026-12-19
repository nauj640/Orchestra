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

### Panel móvil (Projects Edition)

Candidato pospuesto: rediseño visual y ergonomía móvil, preservando funcionalidad y temas Claro, Oscuro y H.

## 2.5 — Especialistas y control del flujo

- **P1 (integrado en candidata pública 2.5.0-rc.5, validación real pendiente):** generador opt-in, registro de especialistas por rol, revisión del flujo por oleadas y selección explícita por tarea, historial y visibilidad en panel. Publicado como candidata.
- **P2 (implementado en candidata pública 2.5.0-rc.5; validación en navegador y runtime pendientes):** grafo de nodos/cables, edición de borrador, exportación y confirmación de cambios, catálogo ECC fijado e importación opt-in de texto, skills por tarea, siete recetas e importación/exportación, vista móvil de Projects. Publicado como candidata.
- **P3 (publicado en candidata RC5):** Doctor de integridad, auditoría nativa, wiki bilingüe y control de métricas.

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
- [x] Primera ejecución remota de Release y verificación de tag/artefactos (v2.5.0-rc.6).
- [ ] Validación real y comparativa antes de la versión estable.

### P5 — Eficiencia de tokens (2.6)
- [x] RC1 experimental: JSON compacto, informes breves, carga progresiva, recibos alineados, límites de contexto y ready.
- [x] Comparativa inicial: 6 ejecuciones funcionales; el coste observado aumentó y las estrategias de delegación difirieron. No publicar RC1.
- [x] RC2 (P5.1 y P5.2): corregir el comparador y hacer explícita la ejecución directa para tareas sencillas; preservar especialistas aprobados y revisión independiente.
- [x] Comprobar solicitudes de lectura previa por editor en las trazas del comparador.
- [ ] Medir agrupación de tareas compatibles.
- [ ] Comparativa controlada contra RC6 con igual modelo, herramientas, permisos y estrategia de ejecución; medir también el impacto de delegar.
- [ ] Publicar solo tras validar calidad y eficiencia.
