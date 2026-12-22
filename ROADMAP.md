# Roadmap de Orchestra

Este documento distingue las validaciones pendientes de las propuestas de mejora. Los candidatos no son compromisos de implementación ni una fecha de publicación.


## Avance de la 2.9.0-rc.3

- [x] Repetición automática del tramo autorizado, con nuevas tarjetas y referencias por ronda. Reutilización de ramas externas.
- [x] Renovación de aprobaciones intermedias, rechazo de QA, parada por falta de progreso y aprobación final configurable.
- [x] [Laboratorio reproducible y pruebas sin IA](BUCLES.md) con T003, T004, T014 y T015.
- [ ] Aceptación real con Claude Code y comparación de tokens. Los motores alternativos continúan en ejecución individual.

## Avance de la 2.9.0-rc.2

[Guía de prueba y límites](MOTORES.md). Se integran los hitos intermedios en esta candidata. Las casillas del plan indican aceptación completa.

- [x] Solicitar cambios con otro ID, recuperar borradores y agrupar revisiones en Mission.
- [x] Definir una espera de aprobación con retorno a un antecesor en Studio. Comprobar límites entre rondas.
- [x] Elegir skills personales, del proyecto y de plugins habilitados para un agente Claude. Revisar la precarga antes de crear.
- [x] Configurar rutas individuales por rol, proyecto y tarea. Aplicar privacidad, validar la ruta al ejecutar y evitar sustituciones de motor.
- [ ] Reproducir el incidente original de T003 con el plan de origen. Verificar los resultados intermedios afectados y el historial de archivos.
- [ ] Validar varias rondas reales, presupuesto y cancelación con procesos externos. Extender los motores a secuencias y especialistas solo con permisos equivalentes.
- [ ] Validar autenticación y calidad con modelos reales, incluida la prueba de Claude Code necesaria para la estable. Medir consumo comparable por separado.

## Plan de entrega 2.8 y 2.9

La 2.8.0-rc.6 es la base visual. La estable requiere evidencia reproducible con Claude Code real. Las siguientes versiones son objetivos de trabajo.

### 2.8.1 · Conservar las revisiones

- [ ] Reproducir el caso T003 por separado en chat, QA, importación de Studio y reintento. Comparar plan, recibos y archivos antes y después. No dar por confirmada una pérdida sin reproducirla.
- [ ] Separar reintento de un fallo y solicitud de cambios. Crear una revisión con ID nuevo, origen, motivo, responsable y recibo propio. Conservar el original, avisar de dependencias afectadas y agrupar rondas en el histórico.
- [ ] Probar dos solicitudes simultáneas, ID duplicado, cancelación, restauración y apertura de planes antiguos.

### 2.8.2 · Decisiones y rondas en Workflow Studio

- [ ] Dibujar aprobación, espera, cambios y salida. T005 puede devolver el plan a T003. T012 espera autorización sin consumir tokens. T014 puede solicitar cambios o continuar a T015.
- [ ] Generar nuevas tareas por ronda manteniendo las dependencias acíclicas. Reutilizar resultados válidos. Esperar aprobación antes de publicar o fusionar.
- [ ] Configurar límites de rondas, consumo y tiempo. Parar ante falta de progreso, presupuesto agotado o coste desconocido sin autorización. Probar cero, una y varias rondas.

### 2.9 · Perfiles de agente y motores de ejecución

1. **Editor local de Claude Code**. Selección voluntaria de skills, rol, modelo recomendado, permisos visibles, estimación de precarga, vista previa y creación sin sobrescritura. Importar y exportar perfiles sin claves. Validar en un proyecto de prueba antes del uso real.
2. **Catálogo y políticas**. Ampliar descubrimiento a plugins habilitados y fuentes externas verificables. Resolver conflictos de nombre y cambios de versión. Distinguir disponibilidad, precarga y bloqueo efectivo. No presentar una exclusión como bloqueo si el motor no puede imponerlo.
3. **Herencia**. Combinar valores del agente, proyecto y tarea en ese orden. Aplicar siempre restricciones de privacidad, presupuesto y herramientas. Mostrar modelo y permisos efectivos antes de ejecutar. Permitir clonar, editar con copia recuperable y revocar perfiles.
4. **Adaptadores**. Claude Code, OpenCode, Codex y proveedores locales o remotos por API. Separar motor, proveedor y modelo. Comprobar capacidades, sesiones y modelos disponibles sin inferencia cuando sea posible. Usar la autenticación del motor o almacén seguro. No copiar secretos ni lanzar agentes para elegir motor.
5. **Coste y privacidad**. Perfiles económico, equilibrado, calidad, privado y personalizado. Interruptor general, bloqueo de salida a red y prohibición de sustitución de proveedor sin consentimiento. Avisar antes de una prueba de pago. Registrar consumo observado por tarea sin duplicar métricas.
6. **Aceptación**. Probar un coder con y sin skills, arquitecto local y tester remoto. Validar cancelación, pérdida de credenciales, herramientas incompatibles, ausencia de modelos, cambios de skill, colisiones y funcionamiento sin Claude instalado. Comparar calidad y tokens con cargas equivalentes.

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
