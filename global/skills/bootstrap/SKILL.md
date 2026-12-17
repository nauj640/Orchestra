---
name: bootstrap
description: Configura un proyecto nuevo o existente sin sobrescribir instrucciones ni permisos.
disable-model-invocation: true
---
Ejecuta `python "${CLAUDE_SKILL_DIR}/detectar.py" .` (python3 o py -3 si procede). Usa la salida como inventario, no como verdad absoluta. Lee README y manifiestos de cada componente; confirma comandos antes de recomendarlos o autorizarlos. No ejecutes scripts del repo durante la detección. Localiza CI, contratos y configuración existente.
Conserva CLAUDE.md, reglas, hooks y permisos vigentes. Propón cambios concretos y pide aprobación antes de modificar instrucciones persistentes o permisos. Máximo tres preguntas por ronda: objetivo, zonas intocables y convenciones invisibles. No autorices automáticamente tests o scripts detectados: pueden ejecutar código. Marca inferencias pendientes; no inventes stack, comandos ni endpoints.

Si se invocó /orchestra:bootstrap, ejecuta primero la previsualización `python "${CLAUDE_SKILL_DIR}/init_project.py" --project .` (python3 o py -3 si procede). Presenta archivos nuevos y conflictos. Solo con aprobación explícita repite con --apply. El asistente no modifica permisos existentes, no instala agentes duplicados y no escribe en el directorio del plugin. En standalone omite este paso: install.py ya gestiona las plantillas.
