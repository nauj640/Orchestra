---
name: panel
description: Muestra cómo abrir el Control Center local de Orchestra para el proyecto actual.
disable-model-invocation: true
---
Comprueba si existe .ai/tareas.json en la raíz del proyecto. Si falta, indica que primero debe inicializar y aprobar un plan o spec; no inventes estado. Entrega al usuario el comando resuelto para ejecutar en una terminal separada desde la raíz: `python "${CLAUDE_SKILL_DIR}/../orquestar/panel.py" --serve` (python3 o py -3 si procede). URL http://127.0.0.1:8765. No inicies procesos persistentes sin pedir permiso. No abras puertos externos. Para una instantánea fija, ofrece el mismo comando sin --serve; solicita aprobación antes de escribir.
