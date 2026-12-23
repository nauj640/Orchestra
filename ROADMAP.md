# Roadmap de Orchestra

Este documento distingue las validaciones pendientes de las propuestas de mejora. Los candidatos no son compromisos de implementación ni una fecha de publicación.


## 2.9.0 · estable

[Validación](VALIDACION-2.9.0.md). Lo que sigue abierto en la lista inferior pasa a después de la 2.9.

- [x] Recorrido funcional con Claude Code real en Linux, incluida la pausa y cancelación en vivo y las rondas de aprobación.
- [x] Compatibilidad con Python 3.15.
- [ ] Probar en móvil real, Safari, Firefox y Windows a mano.
- [ ] Probar Codex, OpenCode, Ollama y local-api reales.
- [ ] Medir si conviene agrupar tareas compatibles, con una regla determinista y antes de incorporarlo.

## Estado tras 2.9.0-rc.8

[Evidencias y límites](VALIDACION-RC8.md). Sin marcar como aceptado lo que no se ha ejecutado.

- [x] Cambios por tarjeta en Mission Control (requisitos abajo), con pruebas y una ejecución real con Claude Code en Linux.
- [x] Repetir Energía de P2 con proveedores reales. Una muestra A/B completa.
- [x] Bucle real P1 del laboratorio: T003-R1, T004-R1 y T014-R1 aprobada, T015 en espera humana.
- [x] Capa 0 real con Groq y Gemini.
- [ ] Capa 0 y batería con OpenRouter: con `data_collection=deny` el modelo por defecto responde 404. Decidir otro modelo o documentar el ajuste de cuenta.
- [ ] P2 de MMO: tres intentos de la ruta B sin completar (servicio no disponible y dos entregas rechazadas por los casos).
- [ ] Windows, navegador móvil, Codex, OpenCode, Ollama y local-api reales.
- [ ] Reproducir el incidente de T003 con el plan original.
- [ ] Comparativa de tokens con repeticiones y condiciones controladas. `release-status.json` sigue en falso hasta que lo apruebe quien publica.

### Requisitos de Cambios por tarjeta · implementados en rc.8

Mostrar en la tarjeta el número y las rutas de archivos realmente modificados, incluido código. Al desplegar, mostrar el diff local del intento, independiente de HEAD y de cambios posteriores. Separar entradas, salidas previstas y cambios confirmados. Conservar T003 y T003-R1 por separado.

- Capturar la versión previa y la entrega aplicada por el ejecutor. No atribuir cambios concurrentes ni archivos previos. Si el motor no permite verificar autoría, señalarlo. No inventar historial para tarjetas antiguas.
- Guardar evidencias locales fuera de prompts, recibos enviados y exportación por defecto. Restringir rutas sensibles, tamaño y retención. No enviar código adicional ni realizar llamadas al modelo.
- Probar creación, edición, borrado, renombrado, binarios, fallos, reversión, reintentos, concurrencia y visualización después de un commit. Verificar que la captura no cambia solicitudes ni tokens.

## 2.9.0-rc.7 · 2026-12-23 · Correcciones de QA en P2

Nueva regresión de identificadores en Energía. Corrección dirigida por tarjeta, límites configurables y continuación de recorridos independientes. Pendiente repetir Energía con proveedores reales. Los resultados de la RC6 no son comparables directamente con los 18 casos de la RC7.

## 2.9.0-rc.6 · 2026-12-23 · Laboratorio P2

[Comparación con casos de MMO y Energía](P2.md). Piloto de historial local por tarjeta en el laboratorio. Queda pendiente ejecutar la comparación con cuentas reales.

## 2.9.0-rc.5 · Comparativa de proveedores

[Batería de 40 comprobaciones locales y 10 ejercicios por proveedor](BATERIA.md). Se corrige el rechazo de autorizaciones incompletas en oleadas y bucles. Quedan pendientes las mediciones reales y la aceptación del flujo de trabajo completo.

## 2.9.0-rc.4 · Implementación previa a la aceptación

La columna de implementación indica el código incluido en esta rama. La aceptación sigue abierta. Los resultados de la RC3 pertenecen a la RC3.

| Tramo | Implementación | Aceptación pendiente |
| --- | --- | --- |
| 2.8.1 · Historial | Revisión con ID, motivo, responsable y recibo independiente. Aviso de dependencias, agrupación y recuperación de borradores. | Reproducir el incidente de T003 con el plan original en chat, QA, Studio y reintento. Comparar recibos, archivos y solicitudes simultáneas. |
| 2.8.2 · Decisiones | Esperas y retornos en Studio, nuevas dependencias por ronda y reutilización de ramas externas. Aprobaciones intermedias renovadas y controles de tiempo, rondas, consumo y rechazo repetido. | Validar cero, una y varias rondas. Confirmar que no se publica ni se fusiona al aprobar. |
| 2.9 · Agentes | [Plantillas, registro revocable y skills opcionales](global/skills/orquestar/SPECIALISTS.md). Catálogo personal, proyecto, plugins habilitados e importaciones verificadas de Studio. | Probar el mismo coder con y sin skills, cambios de versión, colisiones y permisos incompatibles. |
| 2.9 · Motores | [Herencia por rol, proyecto, especialista y tarea](MOTORES.md). Autenticación delegada, consulta manual de catálogo y selección por tarjeta, oleada o tramo. | Validar cada adaptador real, incluido un arquitecto local y un tester remoto, sin Claude instalado cuando proceda. Comprobar pérdida de sesión y modelo ausente. |
| 2.9 · Privacidad y consumo | Perfiles clonables, revocación y recuperación. Privacidad web, autorización por alcance y huellas de instrucciones. Auditorías y comparación local. | Validar cancelación, rutas bloqueadas, consumo, caché y calidad con cargas equivalentes. |

### Orden de la siguiente fase

1. Revisar esta rama y congelar el alcance. No acreditar resultados de versiones previas como aceptación de la RC4.
2. Una vez iniciada la fase de pruebas, ejecutar regresión determinista, interfaz y [laboratorio](BUCLES.md) en perfiles aislados.
3. Con autorización de consumo, documentar la ejecución real con Claude Code y después los demás motores. Recoger evidencias reproducibles sin credenciales.
4. Comparar las auditorías y comprobar los archivos y criterios de calidad. Resolver incidencias antes de proponer la estable.

Los perfiles de coste son configuraciones del usuario. La recomendación usa rol, complejidad y política. No se ha medido ahorro para la RC4. Los contratos específicos de una tarea requieren autorización individual cuando se crea otra tarjeta.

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
- [x] Métricas RTK por carpeta, identificadas como estimación de RTK y sin número cuando faltan datos (rc.8).
- [ ] Coste automático fiable.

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
