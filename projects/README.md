# Orchestra Projects Edition 1.1

A standalone, mobile-first adaptation for Claude Projects. It does **not** install
Claude Code plugins, start Python, use an external backend, or modify your
existing Orchestra installation (core 2.3.0).

## Instalación desde móvil (Español)

1. Crea o abre un proyecto en Claude.
2. Descarga [ORCHESTRA-PROJECTS.txt](ORCHESTRA-PROJECTS.txt) (en GitHub, pulsa Raw/Download).
   Añádelo a **Archivos / Files** del proyecto.
3. En **Instrucciones del proyecto**, añade este texto sin borrar tus reglas anteriores:
   > Usa ORCHESTRA-PROJECTS.txt como protocolo de trabajo cuando invoque Orchestra.
   > Conserva las reglas existentes, pregunta ante conflictos y no inventes estado.
4. Abre un chat del proyecto y escribe **Orchestra, inicia**. Aprueba el plan antes
   de ejecutar tareas. Escribe **Orchestra, abre el panel H** para pedir un artifact privado.

Si Claude no puede mostrar el artifact, pídele **Orchestra, guarda** y abre
[el panel Projects](https://nauj640.github.io/Orchestra/projects/) en Safari/Chrome.
Carga el archivo JSON o pega su contenido. Todo el procesamiento de los datos
del panel ocurre en el navegador; nunca se envían a GitHub ni a un servidor.
La página pública contiene únicamente los recursos del panel; no tu estado.
Solo se conserva la preferencia del tema en localStorage, cuando está disponible;
los datos importados se descartan al cerrar/recargar. No introduzcas secretos.
El tema predeterminado es H; también puedes seleccionar Claro u Oscuro.

| Petición | Resultado |
|---|---|
| Orchestra, planifica | Plan y criterios; espera aprobación |
| Orchestra, continúa | Siguiente tarea disponible |
| Orchestra, estado | Resumen verificable |
| Orchestra, actualiza el panel | Nueva vista de la revisión actual |
| Orchestra, guarda | Checkpoint JSON |
| Orchestra, retoma | Recuperación desde un checkpoint aportado |

Al cambiar de conversación, adjunta el último checkpoint o sustituye el archivo
de estado en Files del proyecto. No se presupone que los chats compartan memoria.
Si se trabaja desde dos chats, elige el estado autoritativo antes de seguir.

## English setup

Add the bundled TXT to project files and place this in project instructions:
"Use ORCHESTRA-PROJECTS.txt as the working protocol when I invoke Orchestra.
Preserve existing instructions, ask about conflicts, and do not invent state."
Start with "Orchestra, inicia" or "Orchestra, start". The protocol supports the
user's language. Ask for a private dashboard artifact, or use the mobile panel
with a checkpoint. State is not automatically shared across conversations.

## Control Center 1.1

The mobile panel now exposes Orchestration (dependency waves), Agents (role
allocation), Validation, Metrics, Memory, Git and Activity. The optional
`observations` object records only observed evidence; existing version 1
checkpoints remain compatible. Replace your old project protocol TXT with the
new one and ask Claude to update the existing artifact, preserving your state.
Unavailable telemetry is marked explicitly.

## Limitations

This edition uses roles as planning perspectives unless the session really
provides independent agents. It has no enforced model routing, native hooks,
real-time polling or measured token/cost statistics. Artifacts depend on the
Claude account and device; the read-only browser panel is an independent fallback.
The portable JSON schema is intentionally distinct from the native engine's
.ai/tareas.json; no automatic import or migration of existing plugin state is
performed. The two editions can coexist without changing any installed files.

Sample: [example-state.json](example-state.json) (synthetic data for testing only).
Canonical panel: [docs/projects/index.html](../docs/projects/index.html).

## Vista grafo (candidata local P2)

La pestaña Grafo del panel JSON muestra conexiones reales entre tareas, estados y detalles al tocar nodos; funciona sin red una vez abierto. Projects sigue siendo una instantánea privada: no instala ECC, no ejecuta agentes de Claude Code ni aplica borradores del escritorio. Para cambiar el plan, pide a Claude que revise dependencias y aprueba el nuevo checkpoint. La vista pública de GitHub Pages seguirá siendo la anterior hasta publicar voluntariamente esta candidata.

Se incluye también orchestra-projects/SKILL.md con invocación manual para clientes compatibles con skills. En Claude Projects móvil conserva el TXT y las instrucciones de proyecto. El archivo TXT no interpreta el frontmatter de Claude Code.
