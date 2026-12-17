# Validación 2.2.0

- 52 pruebas unittest superadas: 43 de V2.1 + 9 pruebas del dashboard.
- Pruebas nuevas: estados efectivos y recibos, oleadas/límites reales, dependencia inválida, exclusión de recibos antiguos en reintentos y recuperaciones, duración y métricas no instrumentadas, inventario de caché sin leer contenidos, escape de HTML y exportación no destructiva, servidor HTTP con actualización del estado y bloqueo de POST/hosts no permitidos/rutas privadas; respuestas explícitas para JSON inválido y archivo ausente.
- Migración probada desde los tres ZIP reales (V2.0, V2.1, V2.1.1), en instalación global y de proyecto: los seis casos actualizan los archivos originales, respaldan y conservan cambios personalizados.
- Sintaxis JavaScript comprobada con Node; generación de instantánea HTML verificada. Se intentó ejecutar prueba visual y de interacción con Chromium/Playwright, pero el binario del navegador no está disponible en este entorno. Por tanto falta comprobación visual en navegador real y en dispositivos, aunque se proporciona la demostración interactiva para revisión.
- No se ha modificado planificar.py ni los agentes de V2.1.1. El dashboard únicamente lee y usa las funciones existentes del planificador; Git se consulta sin operaciones mutantes. Los estados de reserva no garantizan que un agente real esté vivo.
- No se han ejecutado Claude Code, RTK ni modelos reales. No se envió código a servicios externos. Tokens/coste/ahorro RTK y aciertos acumulados de caché no instrumentados: aparecen como no disponibles.
- El servidor solo escucha en loopback, rechaza hosts ajenos y no expone archivos arbitrarios. Los datos pueden ser sensibles y cualquier proceso local con acceso al puerto podría leerlos; no publicar ni tunelizar el panel.
