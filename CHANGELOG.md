# Changelog

## Unreleased

### Novedades
- Orchestra para Windows: un instalador, un icono y un asistente para conectar Claude y crear tu primer proyecto, sin terminal.
- Botón para actualizar. Si la versión nueva no arranca, vuelve la anterior con tus datos como estaban.
- Packs por sector: instala Marketing o Constructora y elige el tipo al crear un proyecto. Cada encargo llega como tarjetas que revisas antes de ejecutar. Los packs todavía no los ha revisado nadie del sector y no generan vídeo.

### Detalle
- Sector packs are text only, downloaded from `pack-<id>-<version>` tags of this repository and shown in full before installing. Their agents cannot declare `Bash`; a specialist may now omit `Bash` from its role's tools.
- The panel's profile now has a format version (`schema.json`). Before changing the format it copies the configuration to `backups/`, restores it if the change fails, and refuses data written by a newer version. Project folders are not touched.
- Mission Control shows the branches of a project as a commit graph, read only: files of each commit, difference with the default branch, unsaved files, and the cards of branches open in another `git worktree`. An optional switch fetches from the remote every two minutes.

## 2.10.0-rc.1 — 2026-12-23
Token use. Measured with real models on small synthetic tasks only; method, numbers and limits are in `VALIDACION-2.10.0.md`.

- Mission Control requests replace Claude Code's agent prompt with a short one. In a capture with Claude Code 2.1.357 this alone took the fixed text around a request from about 11,000 to 1,500 characters.
- Existing files of 4,000 bytes or more are changed with exact replacements instead of being returned whole. A replacement that does not appear exactly once writes nothing, and a retry asks for the whole file.
- Web task answers are requested with `--json-schema`, with at most one automatic correction. Review findings can only name the tasks under review.
- Models, effort and routing defaults are the same as in 2.9.0.

## 2.9.0 — 2026-12-23
First stable release of the 2.9 line. It gathers the 2.8 and 2.9 candidates published after 2.7.0.

### New since 2.7.0
- Mission Control is a list grouped by what needs you, what is running and what is waiting, with grouping, filters, bulk actions, a local archive, custom colors and themes.
- Each attempt shows the files it really changed and their local diff.
- Link folders with the system dialog, including read-only ones, and browse them folder by folder.
- Choose the engine and model per task, role or project (Claude Code, Codex, OpenCode, Ollama, local and OpenAI adapters), with project specialists and pinned skills.
- Waves, automatic sequences, review rounds with human approval and rules that draft follow-up tasks.
- Activity report with audit export and, when RTK is installed, what RTK recorded as its own estimate.
- A public demo built from the real page.

### Fixed in the final functional pass
- Fix the web executor on Python 3.15, where it could not read or write any file.
- Tell the model which authorised files do not exist yet, so it creates them instead of refusing.
- Offer «Pedir cambios» on a failed task with no attempts left.
- Hide «Monitor de inicio» and «Studio» when the panel was not started inside a project, as with the manager.
- Keep the project summary readable on narrow screens, show engine names instead of ids and ignore `.ai/receipts/` in new projects.
- Show what RTK recorded for each folder in the activity report, Control Center and audit export, labelled as its bytes/4 estimate and left blank without data. Orchestra never installs or configures RTK.

### Not verified
- Windows is covered only by the automated tests. Real mobile devices, Safari and Firefox were not tried.
- Codex, OpenCode, Ollama and other local engines were not run against a real installation: treat them as experimental.
- The token comparison is a single sample, not a controlled measurement.

## 2.9.0-rc.8 — 2026-12-23
- Mission Control has a new layout: tasks are a list grouped by what needs you, what is running and what is waiting; occasional tools move to "Más"; each row says why it failed, what it waits for or what it may change.
- New task: the writable files are part of the main form. The detail window shows the next action.
- The public demo is now built from the real page with a simulated backend (scripts/build_demo.py); a test fails when it falls behind.
- Linking a folder now opens this computer's own folder dialog; the in-page folder list remains only where there is no dialog.
- The file tree is now a folder-at-a-time explorer with a path trail, file sizes and a filter for the current folder.
- Mission Control shows the files each attempt really changed and their local diff, independent of HEAD. Queue and adapter attempts are marked as unverified authorship. No extra model calls; evidence stays out of prompts, receipts and exports.
- Fix web executor failures seen with real Claude Code Haiku: refusals to write, a changed-file list instead of content, QA findings with the reviewer's own ID, invented missing test output and unescaped quotes.
- Fix Level 0 Groq requests rejected with HTTP 403 for the default Python user agent. Explain OpenRouter 404 caused by the data_collection=deny privacy rule.

## 2.9.0-rc.7 — 2026-12-23
- Preserve exact commercial IDs in the Energia specification and add a whitespace regression while retaining the legacy fixture.
- Add bounded, targeted QA corrections and per-round verdicts to P2. Continue independent runs after quality failures.

## 2.9.0-rc.6 — 2026-12-23
- Add paired MMO and Energia runs with optional live providers, bounded revision, skill control and local per-task code diffs.
- Handle segmented provider responses and distinguish truncated, empty and missing outputs.

## 2.9.0-rc.5 — 2026-12-23
- Add a one-command Python benchmark with local regression checks, explicit opt-in for Gemini, Groq, OpenRouter and Claude Code, and portable HTML and JSON reports.
- Reject incomplete model grants before reserving any work. No live provider results are claimed.

## 2.9.0-rc.4 — 2026-12-23
- Add per-specialist routes, confirmed mixed-engine waves and loops, pinned text instructions, reusable agent templates and registry controls.
- Add metadata-only provider discovery, profile revocation, per-attempt engine attribution and an offline audit comparison utility.
- Development build. Acceptance tests, real Claude Code validation and comparative token measurements are pending.

## 2.9.0-rc.3 — 2026-12-22
- Replay a bounded dependency segment in Mission Control with fresh revision IDs, remapped QA references and renewed intermediate approvals. Configure the return policy in Workflow Studio.
- Add an isolated loop lab with simulated QA rejection and recovery, offline regression tests and an optional live Claude mode. Real provider acceptance and comparative usage remain pending.

## 2.9.0-rc.2 — 2026-12-22
- Mission Control now keeps separate revision cards, with recovery and grouping. Studio supports bounded manual approval and return decisions.
- Add optional local profiles for individual web tasks with Claude Code, OpenCode, Codex, Ollama, loopback chat and OpenAI adapters. Detect enabled Claude plugin skills.
- Experimental. Live provider validation and token comparison are pending. See MOTORES.md for scope and costs.

## 2.9.0-rc.1 — 2026-12-22
- Experimental Claude Code agent editor in Mission Control with optional personal and project skills, portable profiles, explicit previews and guarded creation. No automatic registration. Other execution engines are on the roadmap.

## 2.8.0-rc.6 — 2026-12-22
- Group Mission Control cards by activity, project, specification, wave, status, agent, completion date or custom group. Collapse earlier completions and search the local archive.
- Select cards for bulk organization and QA drafts. Browser preferences and grouping do not invoke models or change task files.
- Customize colors and layout in the sidebar. Reorder projects, browse local folders without Tk, link read-only folders and inspect the file tree.
- Review global activity, multiple filters, task contracts and simulated budget thresholds. AI execution remains a separate action that can consume quota.
- Includes the Windows task ledger fix from 2.7.1-rc.1. Real Claude Code validation and comparative token measurements remain pending.
- The marketplace follows main. For the standalone dashboard, extract the candidate ZIP and use orchestra.py with --desde as described in INSTALACION.md.

## 2.7.1-rc.1 — 2026-12-22
- Retry short Windows sharing conflicts during atomic task ledger saves. Preserve the previous file and report persistent errors.

## 2.7.0 — 2026-12-21
- Manage multiple Git projects from Mission Control. Import proposals as drafts, link tasks, approve dependencies and request independent QA.
- Run individual tasks or approved waves through Claude Code. Review context, model and write permissions before authorizing quota use.
- Pause queues, control supported local processes, inspect changes and export project reports.
- Choose light violet, classic dark or dark violet H across views.
- Real Claude Code runs were verified on Linux during the release cycle. Windows process controls depend on host capabilities. No comparative token savings claim.
- [Getting started](https://github.com/nauj640/Orchestra/blob/v2.7.0/global/skills/orquestar/MISSION.md)

## 2.7.0-rc.12 — 2026-12-21
- Align light and H violet themes across Mission Control, Monitor, Studio and Projects. Keep classic dark unchanged.

## 2.7.0-rc.11 — 2026-12-21
- Correct audit version discovery and identify explicit historical QA text separately from structured verdicts.

## 2.7.0-rc.10 — 2026-12-21
- Offline project audits record attempts, file changes, model selection, CLI cost estimates, QA evidence and measured process overlap. A reduced export omits receipt text.

## 2.7.0-rc.9 — 2026-12-21
- Mission Control separates global controls, project settings and task actions, with a responsive project rail and live progress.

## 2.7.0-rc.8 — 2026-12-21
- Web model choices, confirmed waves, structured QA findings and correction drafts, local Git comparisons and project analytics exports.

## 2.7.0-rc.7 — 2026-12-21
- Mission Control supports grouped writes, approved Python cases, independent QA, process controls and per-attempt analytics.

## 2.7.0-rc.6 — 2026-12-21
- Web runner: explicit local verification of pinned MMO and Energia lab cases before replacing the module. Live task receipts and technical details.

## 2.7.0-rc.5 — 2026-12-21
- Mission Control: local Markdown and JSON proposal previews, editable selection, atomic linked drafts and independent QA with explicit approval.

## 2.7.0-rc.4 — 2026-12-21
- Mission Control: dismiss task and file results on selection, keep visible turns and preserve unsent input on errors and delayed replies.

## 2.7.0-rc.3 — 2026-12-21
- Mission Control: navigation, project-scoped task and document pickers, explicit static Claude jobs, proposal commands, alternate port and privacy checks. Candidate for offline validation.

## 2.7.0-rc.2 — 2026-12-21
- Experimental Level 0 Model Manager in Mission Control: editable source links, registry, ordering, enable/disable, mode-only privacy switch, per-project consent and supported provider adapters. Offline tests; no production provider validation.

## 2.7.0-rc.1 — 2026-12-20
- Mission Control preview: opt-in local multi-project board, linked drafts, approval rules and per-project workers.

## 2.6.0 — 2026-12-18
- Added opt-in task preparation, deterministic checks and independent review handoff, plus dashboard polling recovery, agent activity notices and a manual Projects skill.
- Three completed RC5/RC6 pairs passed 15/15 tests per run. RC6 used 20 turns versus 23–24. Estimated cost changed by −21.06%, +3.25% and −14.05%. Easel differed in every pair. No controlled savings estimate is available. See benchmarks/p5/RESULTADOS-260.md.

## 2.6.0-rc.6 — 2026-12-18
- Opt-in prepare and advance, dashboard polling recovery, agent role notices and portable manual project skill.

**P5 RC6 · Exploratory results.** Both candidates passed 15/15 tests in the only completed pair. RC5 → RC6 used 6,152 → 5,613 fresh input plus output tokens, 34,421 → 22,653 cache writes and 243,864 → 262,117 cache reads (tokens). Estimated cost fell from $0.2126 to $0.1678. The plugin sets differed and the first pair was interrupted by a usage limit. No controlled savings estimate is available.

## 2.6.0-rc.5 — 2026-12-18
- Final reviewer receipt and report in one operation, with anonymous Read diagnostics.

## 2.6.0-rc.4 — 2026-12-18
- Opt-in complete-batch for direct implementations, per-task evidence and next wave.

## 2.6.0-rc.3 — 2026-12-18
- Experimental direct batch hints and per-agent read diagnostics for P5.

## 2.6.0-rc.2 — 2026-12-18
- Experimental selective execution for bounded tasks, pre-edit inspection instructions and controlled four-case benchmark.

## 2.6.0-rc.1 — 2026-12-18
- Experimental token efficiency: compact CLI, brief reports, ready, bounded dependency summaries, skill size warnings, aligned receipts and progressive instructions. Real comparative validation pending.

## 2.5.0-rc.6 — 2026-12-18
- P4: reproducible release gate, stock manifest generation, Git tag and GitHub Release workflow, full JS/Python CI, Dependabot actions updates and maintenance guide.
- Standalone upgrade discovers validated historical manifests and recognizes the Doctor alias.
- No new model calls or background AI tasks.

## 2.5.0-rc.5 — candidata pública
- Doctor nativo bajo demanda, sin aplicar cambios automáticamente; prioridad al ahorro de tokens.
- Integración de Doctor, auditoría, wiki ES/EN y captura de métricas opcional en panel.
- Validación real de Claude Code y comparativa de tokens pendientes.

## 2.5.0-rc.4 — candidata local
- Doctor de integridad, wiki bilingüe y control local de captura de métricas.

## 2.5.0-rc.3 — candidata local
- Corrección de desplazamiento horizontal y captura local opcional de métricas.

## 2.5.0-rc.2 — candidata local P1 + P2 (no publicada)
- Workflow Studio con dependencias renderizadas como cables, drag, conectar/desconectar, inspector, zoom/minimapa y temas.
- Exportación de borrador y aprobación atómica vinculada a estado, política y huellas. Mantiene el planificador y monitor HTTP de solo lectura.
- Catálogo de referencia ECC de 328 skills (revisión fijada), importación opt-in de texto oficial/local, sin hooks/scripts ni dependencia de ECC. Selección de hasta ocho skills por tarea.
- Siete recetas de flujos y edición/importación/exportación de recetas no ejecutables. Vista Grafo móvil en Projects Edition.
- Migración standalone desde P1 RC1; no modificación GitHub hasta revisión y aprobación del usuario.

## 2.5.0-rc.1 — candidata local P1 (no publicada)
- Generador de especialistas de proyecto con seis plantillas compatibles y una genérica manual.
- Registro opt-in con huella de definición, previsualización, confirmación y comprobación de rol, herramientas, modelo y colisiones.
- Workflow y assign por tarea pendiente: conserva contrato de rol, dependencias, checks y permisos. Sin selección automática ni fallback silencioso.
- Paquetes, historial, informe y panel muestran el especialista elegido; el panel permanece de solo lectura.
- Marketplace/Projects Edition sin cambios; migración standalone desde RC2 preserva archivos personalizados. Validación Claude Code real pendiente.

## 2.4.0-rc.2 — public release candidate (experimental)
- Dispatch en lote con paquetes dirigidos; cierre atómico de recibos múltiples con siguiente oleada.
- Verify opt-in para tester de un check, ejecución local sin shell y evidencia real; política vacía por defecto.
- Explicación fiel de routing fast con Haiku deshabilitado; Sonnet recomendado como coordinador por defecto de uso, no cambia el modelo seleccionado.
- Importación local de un resultado final CLI con deduplicación por sesión, tokens y coste estimado; panel actualizado. Sin captura automática de sesiones interactivas ni red.
- Upgrade standalone desde RC1 con hashes y backup de archivos originales; sin cambios en Projects Edition.


## 2.4.0-rc.1 (experimental, unpublished)
- Linear dependency traversal, cached dashboard metadata, bounded recent history and coalesced identical distillation requests.
- Conservative per-task routing, compact context packets, local aggregate analytics and explicit maintenance.
- v2.3 standalone migration manifest; preserved custom files.
- P0 real Claude Code validation pending.

# 2.3.0
- Marketplace GitHub y plugin nativo con seis agentes, diez skills y rutas relativas.
- Bootstrap con previsualización, inicialización no destructiva, diagnóstico local y comando del panel.
- Hook SessionStart de solo lectura para proyectos inicializados; no reanuda automáticamente.
- Tema H rosa, selector Claro/Oscuro/H y preferencia local; demo y Pages actualizadas.
- Standalone conservado con manifiesto de migración v2.2 y plantillas compartidas.

# 2.2.0
- Orchestra Control Center: dashboard local en vivo y exportación HTML fija segura.
- Vistas de orquestación, agentes, métricas, memoria, validaciones y Git; inspector, búsqueda, filtro, tema claro/oscuro y actividad.
- Reutiliza el planificador para estados efectivos y disponibilidad, muestra errores de estado inválido y no modifica tareas ni ejecuta tests o agentes.
- Conserva manifiestos por versión; migración desde V2.0, V2.1 y V2.1.1 sin sobrescribir personalizaciones.
- Demostración sintética y pruebas de HTTP, seguridad, estado y exportación.

# 2.1.1
- Panel visual de orquestación (panel.py): oleadas, estados y progreso desde .ai/tareas.json, con recarga automática. Solo lectura.

# 2.1.0
- Caché de resúmenes local con SHA-256, TTL e invalidación por cambios de configuración.
- Proveedores locales Ollama, llama.cpp y LM Studio; externos Groq y Gemini opcionales con triple condición de autorización.
- Presupuestos de entrada y timeout por proveedor, diagnóstico seguro y fallback ante errores o cuota; sin cambio automático a pago.
- Actualización V2.0 no destructiva mediante --upgrade-v2; compatibilidad con política anterior.
- Pruebas simuladas de proveedores, cache, permisos y migración.

# 2.0.0
- Seis agentes con modelos explícitos; exploración, destilación, arquitectura y revisión de solo lectura.
- Skills manuales sin comandos duplicados; /spec y modos Fast, Standard, Complex.
- Estado JSON validado, dependencias, alcance, concurrencia, recibos, recuperación y reintentos.
- Bootstrap por componentes y comandos candidatos; no ejecuta código de proyectos.
- Destilación estrictamente local y explícita, sin fallback externo.
- Instalación global o de proyecto, previsualización, preservación de archivos y migración V1 con copia de seguridad.
- Memoria .ai independiente del historial, pruebas unitarias y CLI.

## 2.5.0-rc.3 — candidata privada
- Oleadas: conserva el contenedor y su posición de desplazamiento al actualizar el estado.
- Captura local experimental de uso de Claude al finalizar turnos, subagentes y sesiones (opt-in por proyecto). Deduplicación por mensaje y separación de importaciones.
- Panel: intentos y resultados de comprobaciones; estado de captura y desglose de tokens observados por modelo.
- Sin cambios en la ejecución de tareas ni llamadas adicionales a modelos. Costes automáticos y RTK siguen sin instrumentar.

## 2.5.0-rc.4 — candidata privada (P3)
- Doctor Prompt Audit: referencia local de 18 prompts oficiales, versiones anteriores, registros, asignaciones y comprobaciones estáticas. Avisos acotados al iniciar Claude; sin cambios automáticos. Deep Audit asistido bajo demanda.
- Sección Doctor y wiki de comandos con ES/EN, búsqueda bilingüe, modo plugin/standalone y copia.
- Activación/desactivación explícita de métricas automáticas en la política local desde Métricas. POST dedicado, origen local exacto y token por instancia; resto de rutas de solo lectura.
- Doctor y Wiki disponibles aunque no exista plan. No se consulta la última versión remota ni se ejecutan comandos desde la wiki.

## 2.5.0-rc.5 — candidata pública (no estable)
- Se elimina la auditoría semántica propia: Doctor de Orchestra verifica integridad, hashes históricos, registros y asignaciones; el análisis de prompts corresponde al comando nativo `/doctor prompt-audit` de Claude Code (v2.1.283+).
- Doctor y wiki ofrecen el comando nativo exacto (sin prefijo Orchestra), con copia y alcance opcional. No ejecutan Claude desde el panel.
- Standalone instala `/orchestra-doctor` para evitar competir con `/doctor`. En upgrade, archiva solo la definición antigua que coincida con una referencia conocida; conserva personalizaciones y señala el conflicto.

- Documentación: siete principios de diseño con prioridad explícita al ahorro de tokens, y criterios transversales de aceptación y medición comparativa en el roadmap. Sin cambios funcionales.
