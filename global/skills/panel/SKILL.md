---
name: panel
description: Muestra cómo abrir el Control Center local de Orchestra para el proyecto actual.
disable-model-invocation: true
---
Comprueba si existe .ai/tareas.json en la raíz del proyecto. Sin plan, Doctor, Wiki y configuración de métricas funcionan igualmente en modo servidor; las oleadas requieren plan aprobado. No inventes estado. Entrega al usuario el comando resuelto para ejecutar en una terminal separada desde la raíz: `python "${CLAUDE_SKILL_DIR}/../orquestar/panel.py" --serve` (python3 o py -3 si procede). URL http://127.0.0.1:8765. No inicies procesos persistentes sin pedir permiso. No abras puertos externos. Para una instantánea fija, ofrece el mismo comando sin --serve; solicita aprobación antes de escribir.

El enlace Workflow Studio abre http://127.0.0.1:8765/studio. Edita el borrador local, exporta y da el archivo al coordinador con /orchestra:flujo importar ARCHIVO. El servidor mantiene tareas y agentes de solo lectura. Solo permite cambiar analytics.auto_transcript con confirmación del usuario, en la política canónica de un proyecto inicializado. Doctor y Wiki no ejecutan comandos ni modifican archivos. Para el catálogo de skills revisa ../orquestar/STUDIO.md.

Si pide Mission Control multiproyecto, ofrece `python "${CLAUDE_SKILL_DIR}/../orquestar/mission.py" serve` y http://127.0.0.1:8765/mission en lugar del servidor clásico. Consulta MISSION.md. Explica que esta modalidad admite escrituras locales y que los ejecutores se habilitan por separado. Nunca inicies un ejecutor sin autorización.
