---
name: doctor
description: Diagnostica la instalación y configuración local de Orchestra sin hacer cambios.
disable-model-invocation: true
---
Ejecuta `python "${CLAUDE_SKILL_DIR}/doctor.py" --project .` (python3 o py -3 si procede). Devuelve un resumen de comprobaciones y correcciones sugeridas; no instala programas, no lee secretos y no prueba proveedores remotos ni realiza llamadas de pago. Los puertos configurados no prueban que los proveedores estén disponibles.
