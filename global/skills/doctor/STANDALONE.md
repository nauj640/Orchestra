---
name: orchestra-doctor
description: Comprueba la integridad y configuración específica de Orchestra; remite la auditoría de instrucciones al Doctor nativo de Claude.
disable-model-invocation: true
---
Entrada: $ARGUMENTS. Sin argumentos ejecuta `python "${CLAUDE_SKILL_DIR}/../doctor/doctor.py" --project .` (python3 o py -3 si procede). Con `integrity` o el alias de compatibilidad `prompt-audit` añade `--audit`. Presenta la referencia local, integridad de registros, asignaciones y copias antiguas conocidas; no declares obsoletos los prompts personalizados por su edad o hash. El script no invoca modelos ni verifica versiones remotas.

Para análisis semántico (incluido el antiguo argumento `deep-audit`), remite al usuario al comando NATIVO `/doctor prompt-audit` en la sesión de Claude Code (v2.1.283+; skill integrada claude-api habilitada). Si solo quiere auditar un archivo o directorio, puede añadir su ruta, por ejemplo `/doctor prompt-audit .claude/agents`. No simules ni ejecutes automáticamente el comando slash, no implementes una segunda auditoría semántica. El usuario lo ejecuta directamente y revisa las propuestas antes de aplicar cambios. Puede consumir tokens. Para diagnóstico general usa el Doctor nativo `/doctor`. Documentación: https://code.claude.com/docs/en/memory#audit-your-instruction-files.
