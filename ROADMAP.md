# Roadmap de Orchestra

Este documento distingue las validaciones pendientes de las propuestas de mejora. Los candidatos no son compromisos de implementación ni una fecha de publicación.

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
