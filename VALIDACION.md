# Validación 2.2.0

- 52 pruebas unittest superadas: 43 de V2.1 + 9 pruebas del dashboard.
- Pruebas nuevas: estados efectivos y recibos, oleadas/límites reales, dependencia inválida, exclusión de recibos antiguos en reintentos y recuperaciones, duración y métricas no instrumentadas, inventario de caché sin leer contenidos, escape de HTML y exportación no destructiva, servidor HTTP con actualización del estado y bloqueo de POST/hosts no permitidos/rutas privadas; respuestas explícitas para JSON inválido y archivo ausente.
- Migración probada desde los tres ZIP reales (V2.0, V2.1, V2.1.1), en instalación global y de proyecto: los seis casos actualizan los archivos originales, respaldan y conservan cambios personalizados.
- Sintaxis JavaScript comprobada con Node; generación de instantánea HTML verificada. Se intentó ejecutar prueba visual y de interacción con Chromium/Playwright, pero el binario del navegador no está disponible en este entorno. Por tanto falta comprobación visual en navegador real y en dispositivos, aunque se proporciona la demostración interactiva para revisión.
- No se ha modificado planificar.py ni los agentes de V2.1.1. El dashboard únicamente lee y usa las funciones existentes del planificador; Git se consulta sin operaciones mutantes. Los estados de reserva no garantizan que un agente real esté vivo.
- No se han ejecutado Claude Code, RTK ni modelos reales. No se envió código a servicios externos. Tokens/coste/ahorro RTK y aciertos acumulados de caché no instrumentados: aparecen como no disponibles.
- El servidor solo escucha en loopback, rechaza hosts ajenos y no expone archivos arbitrarios. Los datos pueden ser sensibles y cualquier proceso local con acceso al puerto podría leerlos; no publicar ni tunelizar el panel.

## 2.4.0-rc.1 (17 diciembre 2026; experimental, no publicado)

- 78 pruebas Python superadas en entorno Linux, incluyendo compatibilidad v2.2/v2.3, graph scale, contextos dirigidos, selección conservadora, agregación SQLite concurrente, privacidad, mantenimiento y deduplicación.
- JavaScript: sintaxis, temas, Projects Edition 1.1 e indexación/refresh del panel superados.
- El generador P0 crea el laboratorio sintético con cinco tareas, valida el ledger y calcula la primera oleada T001/T002. Los tests del laboratorio fallan al inicio porque el código está incompleto intencionadamente.
- **Pendiente de usuario:** validación en Claude Code real (plugin/runtime, modelos invocados, calidad de resultados, carga de extremo a extremo, tokens y Windows). No se ejecutó Claude Code, no hubo llamadas reales de modelos. Los recuentos de tokens no se inventan.
- El ZIP es una candidatura local; no es una actualización de GitHub ni de las instalaciones.

## 2.4.0-rc.2 — candidata pública
- Publicación en main autorizada sin completar la prueba comparativa real de RC2. No es una versión estable.
- 87 pruebas unittest locales (incluyendo las 78 anteriores y 9 nuevas de RC2).
- Node: sintaxis, temas, Projects Edition, rendimiento del dashboard.
- Pruebas de dispatch y cierre atómico, rollback lógico de recibo inválido, conflictos y validación de logging; verify de ejecución real local, fallo, opt-in, restricciones y rechazo de enlaces; routing y migración de SQLite/deduplicación CLI.
- Comparativo RC2 validado con CLI simulado, incluidas las seis configuraciones y carga ampliada, sin contactar Claude ni gastar cuota.
- Pendiente: plugin real RC2, permisos/flags efectivos de la CLI del usuario, tiempos y coste reales; no se ha probado Windows ni la captura de sesiones interactivas.

## 2.5.0-rc.1 — P1, candidata local no publicada (17 diciembre 2026)

- 115 pruebas Python superadas en Linux: 87 RC2, 12 generador y 16 nuevas P1. Cubren creación, registro por rol, confirmación vinculada al contenido/ruta, selección compatible, estado PENDING, pausa con RUNNING, dispatch y contexto fijado, retirada y recuperación, revalidación de archivo cambiado, corrupción de registro, rechazo de colisiones/enlaces, modelo mínimo, verify sin bypass, panel y compatibilidad v1.
- Cuatro suites Node superadas: temas, Projects Edition, rendimiento del dashboard y render de especialistas (DOM simulado); sintaxis del JavaScript comprobada. No es validación visual en navegador real.
- Migración local desde el código exacto RC2, instalación de proyecto y global, con verificación de hashes de archivos de origen. Actualiza archivos estándar, crea backups y preserva política personalizada y agentes de usuario.
- P1 introduce dos skills adicionales respecto de RC2 (12 en total); los seis agentes oficiales y Projects Edition se conservan. Registro y selección opt-in; el panel permanece de solo lectura.
- No se ejecutó Claude Code real, no se invocaron modelos ni se gastó cuota. Falta validar que Claude Code resuelve el agente efectivo, las herramientas y el modelo, así como tiempos/costes reales y la interfaz en navegador. No se garantiza ahorro de tokens.
- El procedimiento manual reproducible está en PRUEBAS-P1.md.

## 2.5.0-rc.2 — P1 + P2, candidata local no publicada (17 diciembre 2026)

- 127 pruebas Python superadas en Linux: 115 P1 y 12 P2; prueban aplicación atómica, documento obsoleto, ciclos, conservación del contrato, tareas activas, rechazo de demo, skills no aprobadas/modificadas, imports confirmados, no sobrescritura, Git object pin y origen oficial simulado, recetas, panel HTTP GET y rechazo de POST.
- Siete suites Node superadas (incluido grafo móvil, lógica Studio y DOM simulado), más validación de sintaxis JavaScript. Se probó migración standalone desde RC2 2.4 y candidata RC1 2.5 en instalación de proyecto/global, preservando política y agente personalizado.
- Se intentó Chromium/Playwright para screenshot y gestos reales: el ejecutable wrapper existe, pero falta el binario /usr/lib/chromium/chromium. No se afirma prueba visual en navegador real. La demo HTML es autocontenida, con datos ficticios; revisar en escritorio y móvil antes de publicar.
- No se ejecutó Claude Code real, no se instalaron ECC ni skills externas; el índice procede de la revisión oficial fijada. No se realizaron llamadas de modelos ni se gastó cuota. Falta validar resolución efectiva de agentes, permisos y uso de skills en runtime.
- Diferencia deliberada: el editor trabaja sobre un borrador local, no muta estado a través de HTTP. Aplicación por CLI/coordinador y aprobación humana. Projects es vista del checkpoint, no editor del ledger de escritorio.

## RC3 (local)
- Python: 130 pruebas OK; Node: 7 suites OK, incluida regresión DOM de scroll y deduplicación de métricas sintéticas.
- Claude Code real, navegador real y medición comparativa pendientes; el ejecutable Chromium no estaba disponible.

## RC4 local
- 134 pruebas Python superadas (auditoría de referencia, personalización, versión anterior, links, API sin plan, origen/token, rechazo de cambios no autorizados y política intacta).
- 8 suites Node superadas; búsqueda ES/EN, copia, plugin/standalone, activación y cancelación probadas con DOM/transporte simulados.
- Los datos de demo son de ejemplo; el HTML estático no escribe configuración.
- Pendientes: verificación real en navegador y Claude Code, compatibilidad del esquema de transcript y consulta de versiones remotas. Deep Audit es un flujo asistido, no un motor semántico autónomo.

## RC5 — candidata pública (pruebas locales anteriores a publicación)
- 137 pruebas Python y 8 suites Node superadas. Pruebas adicionales: nombre standalone distinto del Doctor nativo, migración de copia exacta antigua, preservación de personalizaciones.
- El panel muestra y copia `/doctor prompt-audit`; no ejecuta ni importa automáticamente resultados de Claude.
- La auditoría de integridad no sustituye al diagnóstico semántico nativo. Verificación real en Claude Code y navegador pendiente.
