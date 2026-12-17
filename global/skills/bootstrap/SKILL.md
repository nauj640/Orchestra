---
name: bootstrap
description: Configura un proyecto nuevo o existente sin sobrescribir instrucciones ni permisos.
disable-model-invocation: true
---
Ejecuta `python "${CLAUDE_SKILL_DIR}/detectar.py" .` (python3 o py -3 si procede). Usa la salida como inventario, no como verdad absoluta. Lee README y manifiestos de cada componente; confirma comandos antes de recomendarlos o autorizarlos. No ejecutes scripts del repo durante la detección. Localiza CI, contratos y configuración existente.
Conserva CLAUDE.md, reglas, hooks y permisos vigentes. Propón cambios concretos y pide aprobación antes de modificar instrucciones persistentes o permisos. Máximo tres preguntas por ronda: objetivo, zonas intocables y convenciones invisibles. No autorices automáticamente tests o scripts detectados: pueden ejecutar código. Marca inferencias pendientes; no inventes stack, comandos ni endpoints.
