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
