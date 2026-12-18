# Prueba P1 — Orchestra 2.5.0-rc.1
Candidata local, sin actualizar GitHub ni tu plugin instalado. Requiere Python 3.11+ y Claude Code solo para la prueba manual. Si ya hay otra copia de Orchestra activa, deshabilítala temporalmente para evitar confundir comandos, no borres personalizaciones.

## Prueba automatizada (no consume tokens)
Desde la carpeta del ZIP descomprimido:

    python3 -m unittest discover -s tests -q

Si tienes Node instalado:

    for f in tests/*.cjs; do node "$f"; done

## Prueba real pequeña (consume tu cuota habitual)
En Linux, si ambos ZIP se descomprimen en Descargas y conservas un laboratorio P0, no sobrescribas su estado. Crea un laboratorio nuevo con el generador incluido:

    cd ~/Descargas/Orchestra-2.5.0-rc.1
    python3 examples/preparar-p0.py --dest ../orchestra-p1-prueba
    cd ../orchestra-p1-prueba

Si Claude necesita el ejecutable "python" y solo tienes python3, prepara un alias temporal para esta shell:

    ORCHESTRA_BIN=$(mktemp -d)
    ln -s "$(command -v python3)" "$ORCHESTRA_BIN/python"
    export PATH="$ORCHESTRA_BIN:$PATH"

Arranca Claude Code con la copia local:

    claude --plugin-dir ../Orchestra-2.5.0-rc.1/global

En Claude Code:
1. /orchestra:crear-agente — especialista coder-python, perfil coder, misión implementación Python y unittest, modelo Sonnet. Revisa archivo y huella. Aprueba la creación y por separado el registro implementador. Comprueba que Claude detecta el agente; si necesita reinicio, reinicia con el mismo --plugin-dir.
2. /orchestra:flujo — comprueba que T001/T002 salen como primeras tareas con implementador y coder-python como alternativa.
3. /orchestra:flujo T001 coder-python — revisa y aprueba cambio. T002 debe seguir con implementador, sin cambios en dependencias/criterios. No debería empezar ningún agente.
4. /orchestra:panel — abre el monitor local. Comprueba que T001 muestra implementador → coder-python y que el catálogo indica Vigente.
5. /orchestra:orquestar — pide ejecutar el plan, confirma que el agente de T001 es el especialista (no el oficial), T002 conserva el oficial, las dependencias se respetan y los tests originales pasan. Si hay una discrepancia, no fuerces el despacho; conserva evidencia.
6. Fuera de Claude, ejecuta:

    python3 ../Orchestra-2.5.0-rc.1/global/skills/orquestar/planificar.py report
    python3 -m unittest discover -v

Guarda .ai/tareas.md y el resultado del test. El informe de Orchestra refleja asignación, no acredita por sí solo qué agente/modelo se invocó realmente. No publiques prompts ni datos privados.
