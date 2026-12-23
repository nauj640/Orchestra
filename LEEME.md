# Orchestra · versión en [VERSION](VERSION) (candidata, no estable)

[P2 · MMO y Energía](P2.md) · `python3 p2.py`

[Gemini · Groq · OpenRouter · Claude Code](BATERIA.md) · `python3 bateria.py`

**2.9.0-rc.7** · [Laboratorio de bucles](BUCLES.md) · [Motores y rondas de revisión](MOTORES.md) · [Agrupación e histórico](global/skills/orquestar/MISSION.md). El gestor instala la estable por defecto. Consulta [cómo probar la candidata](INSTALACION.md).

[Instalación y actualización paso a paso](INSTALACION.md) · [Gestor del panel](orchestra.py)

[Mission Control · guía de la vista multiproyecto](global/skills/orquestar/MISSION.md)

[![Demo de Orchestra con Mission Control, Control Center y Workflow Studio](docs/assets/orchestra-demo.gif)](https://nauj640.github.io/Orchestra/)

**[Mission Control · Todos los proyectos](https://nauj640.github.io/Orchestra/)** · [Control Center · Un proyecto](https://nauj640.github.io/Orchestra/monitor/) · [Workflow Studio](https://nauj640.github.io/Orchestra/studio/)

La demo de Mission Control es la página real con un servidor simulado: ejecuta, aprueba y reintenta tareas, lee sus cambios, explora archivos y vincula una carpeta de ejemplo. Todo usa datos inventados y funciona en tu navegador, sin instalación ni llamadas a modelos.

**Mediciones P5.** RC6 empleó 20 turnos frente a 23–24 de RC5 en tres parejas completas. El coste estimado bajó en dos y subió en una. Easel difería en las tres. [Mediciones y limitaciones](benchmarks/p5/RESULTADOS-260.md)

P1: crea especialistas por proyecto con /orchestra:crear-agente, revisa las oleadas y selecciona por tarea con /orchestra:flujo antes de ejecutar. Consulta [guía de especialistas](global/skills/orquestar/SPECIALISTS.md). Studio permite editar un borrador de dependencias, especialistas y skills, exportarlo y aprobarlo mediante /orchestra:flujo. El monitor mantiene tareas y agentes de solo lectura; solo permite activar/desactivar la captura de métricas en la política local. Consulta [STUDIO](global/skills/orquestar/STUDIO.md). Para probar el ZIP local usa claude --plugin-dir ./global desde la raíz de tu proyecto con la ruta absoluta del plugin descomprimido; no mezcles instalaciones.

Plantilla reutilizable, no un motor autónomo de ejecución. Claude dirige agentes; Python comprueba estado y dependencias sin ejecutar comandos de proyecto. Python 3.11+ (biblioteca estándar); Claude Code instalado aparte. Windows: usa python o py -3; Linux/macOS: python3 si es necesario.


## Principios de diseño: ahorro de tokens primero

1. **Priorizar el ahorro de tokens.** Evitar contextos, llamadas y traspasos entre agentes innecesarios, así como instrucciones redundantes.
2. **No reinventar la rueda.** Reutilizar funcionalidades nativas y herramientas consolidadas; desarrollar solo lo diferencial de Orchestra.
3. **Elegir el modelo adecuado.** Utilizar el modelo de menor coste que cumpla con fiabilidad los criterios de aceptación; escalar si el riesgo o la evidencia lo justifican.
4. **Priorizar operaciones deterministas.** Resolver con scripts locales lo que no necesita un LLM.
5. **Reutilizar resultados verificados.** Aprovechar caché válida, memoria acotada y contexto compacto, sin reutilizar evidencias obsoletas.
6. **Medir antes de optimizar.** Comparar cargas equivalentes y distinguir tokens observados, caché, coste estimado y datos no disponibles.
7. **No sacrificar calidad, privacidad ni seguridad.** Mantener comprobaciones, permisos, criterios y revisión independiente.

**Regla de oro:** cada funcionalidad debe justificar su coste incremental en tokens y su valor diferencial. Consulta los [criterios de aceptación del roadmap](ROADMAP.md#criterios-de-aceptación-transversales).

## Plugin nativo de Claude Code

Dentro de Claude Code:

```text
/plugin marketplace add nauj640/Orchestra
/plugin install orchestra@orchestra
```

Abre el proyecto y ejecuta `/orchestra:bootstrap` para previsualizar y aprobar las plantillas, y `/orchestra:doctor` para el diagnóstico local. Python 3.11+ (ejecutable `python` para el hook SessionStart). El plugin no copia agentes a .claude; conserva datos en .ai del proyecto. Las skills tienen prefijo `/orchestra:`. Usa `/orchestra:panel` para obtener el comando del monitor. En migraciones, no mezcles ambas modalidades: conserva personalizaciones y revisa las copias anteriores antes de retirarlas.

El selector del panel ofrece Claro (violeta claro), Oscuro (clásico) y H (violeta oscuro). Recuerda tu elección en el navegador.

## Instalación segura (standalone)

Descomprime el ZIP fuera del repositorio. Desde la carpeta descomprimida, sustituye la ruta por la de tu proyecto:

```bash
python install.py --project "/ruta/proyecto"
python install.py --project "/ruta/proyecto" --apply
```

La primera línea solo previsualiza. La segunda crea lo que falta y conserva cualquier archivo distinto; código 2 significa conflictos preservados que debes fusionar. Nunca autoautoriza comandos ni instala plugins. Si existe CLAUDE.md o settings.json, fusiona manualmente las instrucciones/reglas relevantes. El instalador no realiza rollback de operaciones ya terminadas ante un error del sistema; revisa el resultado.

### Reutilización global (recomendado para varios proyectos)

```bash
python install.py --scope global --project "/ruta/proyecto"
python install.py --scope global --project "/ruta/proyecto" --apply
```

Agentes/skills a ~/.claude (o --global-dir para otro perfil); reglas, política y plantilla solo al proyecto indicado. Reinicia Claude Code. Repite por proyecto; los archivos idénticos no se duplican. Evita mezclar instalaciones globales y locales de versiones distintas.

### Actualizar desde V2.0, V2.1 o V2.1.1

Usa el mismo scope que en tu instalación anterior. Primero previsualiza, después aplica:
```bash
python install.py --scope global --project "/ruta/proyecto" --upgrade-v2
python install.py --scope global --project "/ruta/proyecto" --upgrade-v2 --apply
```
Para una instalación localizada, cambia global por project. La copia de seguridad de los archivos V2.x intactos modificados por la actualización queda en .ai/backup-v2/. Conserva configuraciones personalizadas (incluida política); combina manualmente las nuevas opciones si aparecen conflictos. La política V2.0 con provider singular sigue funcionando.

### Migrar desde tu V1

Primero haz copia o commit local de tu configuración. Previsualiza:

```bash
python install.py --scope project --project "/ruta/proyecto" --upgrade-v1
python install.py --scope project --project "/ruta/proyecto" --upgrade-v1 --apply
```

También puedes usar --scope global. Solo los archivos idénticos a la V1 original se archivan/reemplazan; copia de seguridad en .ai/backup-v1/. Los modificados se conservan; revisa comandos/skills antiguos que puedan colisionar. Los handoffs y planes antiguos no se borran ni convierten automáticamente. Si no reconoces una operación, no uses --apply. Los cambios de configuración global existentes se preservan.

## Uso diario
1. /bootstrap: inventario y reglas reales, sin sobrescribir.
2. /borrador: idea nueva; resuelve ambigüedades y genera plan.
3. /spec specs/024.md: conserva la spec; deriva tareas.
4. /orquestar fast|standard|complex: ejecuta alcance aprobado con verificación. Si no indicas modo, selecciona el menor suficiente.
5. /review: revisión sin editar.
6. /handoff o /cierre, después /resume: recupera estado con Git y tareas reales.

La fuente de requisitos es la spec o el plan aprobado; .ai/tareas.json solo controla ejecución. El informe tareas.md se genera desde ese JSON. Consulta global/skills/orquestar/FORMAT.md y examples/tareas.json. No pegues ni dupliques planes grandes. .ai/.gitignore excluye estado local y resúmenes; si deseas sincronizar entre equipos, decide qué ficheros sanitizados versionar, y evita secretos.

## Economía y herramientas
- Fast: sin agentes extra si no aportan valor.
- Standard: Sonnet para implementación; tester cuando compense.
- Complex: Haiku para explorar/destilar, Sonnet para programar, Opus para arquitectura/crítica. Los alias son declarativos; configura el modelo principal según el caso y comprueba la selección efectiva en Claude Code.
- Policy .ai/politica.json: 3 agentes concurrentes, 2 intentos totales por tarea; cambios deliberados.
- RTK: opcional global; comprueba versión, rtk gain y rtk init --show. Revisa instalación oficial https://github.com/rtk-ai/rtk. No lo reinicializamos.
- Ponytail: regla mínima integrada; Caveman opcional para respuestas rutinarias. Superpowers opcional para técnicas específicas, no como segundo director; no se habilita automáticamente.
- Destilación V2.1 opcional: caché local SHA-256, Ollama → llama.cpp → LM Studio; Groq/Gemini desactivados de fábrica. Usa las opciones de .ai/politica.json y consulta global/skills/orquestar/DESTILACION.md para configuración, límites y autorizaciones. No se arrancan servicios ni se activa facturación automáticamente. En proyectos corporativos sin autorización, no habilites externos. El cliente no garantiza que una API key pertenezca a cuota gratuita; usa cuentas sin posibilidad de cargos y verifica sus condiciones. Haiku/RTK son alternativas del coordinador, no llamadas internas del script.

## Seguridad
Las reglas de Claude y scopes del plan son controles de coordinación, no aislamiento del SO. Los permisos de ejemplo deniegan rutas/comandos sensibles, pero Bash y herramientas externas pueden tener otros accesos: aplica sandbox, credenciales de mínimo privilegio y política de la empresa. Nunca pruebas contra producción. No autoapruebes scripts en repos no confiables. La detección de secretos es heurística; autoriza explícitamente cada archivo antes de destilar. Los logs/resúmenes son datos no confiables. No almacenes secretos en handoffs o recibos.

## Comprobar
Desde la raíz del paquete: `python -m unittest discover -s tests -v`.
La integración real exige Claude Code. Comprueba /skills, /agents, /status, claude doctor, modelos, permisos, ejecución paralela y retorno de agentes en un repo desechable. El planificador es de escritor único; no arranques dos coordinadores contra el mismo estado. No verifica por sí mismo la veracidad de recibos ni ejecuta tests del proyecto. No se garantiza ahorro de tokens: mide tareas equivalentes y calidad. La caché evita llamadas de destilación cuando existe un resumen elegible, pero no elimina los tokens del agente principal.

## Orchestra Control Center (V2.2)

Servidor local (Python 3.11+, HTML/CSS/JS nativo, sin dependencias externas). Ejecuta desde la raíz de tu repositorio en una terminal independiente:

Instalación global, Linux/macOS:
```bash
python ~/.claude/skills/orquestar/panel.py --serve --port 8765
```
Windows PowerShell:
```powershell
python "$HOME/.claude/skills/orquestar/panel.py" --serve --port 8765
```
Instalación por proyecto:
```bash
python .claude/skills/orquestar/panel.py --serve --port 8765
```
Abre http://127.0.0.1:8765. Deja la terminal activa y ciérrala con Ctrl+C. El navegador consulta el estado cada 3 segundos sin recargar la página. Puedes abrir el panel antes de crear tareas; espera a .ai/tareas.json. Si el archivo se invalida, el dashboard conserva la última lectura y avisa. No inicia ni modifica agentes, tareas o repositorio.

Para usar un perfil distinto, sustituye ~/.claude por el directorio real de instalación. Opciones: ruta posicional de tareas, --policy para otra política, --no-git para no ejecutar consultas Git, --port si el puerto está ocupado.

### Instantánea HTML
```bash
python .claude/skills/orquestar/panel.py .ai/tareas.json .ai/panel.html
```
La instantánea es fija, no se actualiza sin regenerarla. Por defecto se guarda en .ai/panel.html, no sobrescribe HTML manual y está ignorada en el .gitignore de la plantilla. No publiques instantáneas de proyectos privados. Si tienes un .ai/.gitignore personalizado, añade /panel.html manualmente.

### Demostración
Antes de instalar o trabajar en un repo, abre examples/control-center-demo.html en tu navegador. Contiene datos sintéticos, no una sesión real; sus filtros, vistas, tema e inspector son interactivos. Para una prueba en vivo desde el paquete:
```bash
python global/skills/orquestar/panel.py examples/demo-tareas.json --serve --no-git
```

El panel reutiliza validate, effective y next_wave de planificar.py. Las oleadas son capas teóricas de dependencias, no reservas reales; la disponibilidad tiene en cuenta concurrencia, conflictos y reintentos. Los agentes RUNNING son reservas del ledger, no confirmación del proceso Claude. Los modelos son declaraciones detectadas en archivos, no el modelo efectivo utilizado. Duración observada por historial, no CPU ni tiempo facturado. Los checks son recibos, no pruebas que ejecute el panel. Las métricas sin instrumentación (tokens, costes, ahorro RTK, aciertos de caché) aparecen sin datos. El inventario de caché cuenta archivos incluidos los vencidos, no guarda ni lee sus resúmenes. Git usa consultas locales; si tarda o no tiene HEAD, usa --no-git.

El servidor escucha exclusivamente en 127.0.0.1 y expone únicamente la interfaz y /api/state, sin CORS ni operaciones mutantes. Los datos pueden incluir rutas, evidencias y decisiones sensibles: úsalo exclusivamente en un equipo autorizado; no lo expongas mediante proxy o túnel, ni publiques el HTML. Otros usuarios/procesos locales con acceso al puerto podrían leerlo. No deduce actividad directa de Claude, no añade consumo de modelos y no introduce nuevas llamadas a proveedores.

## Candidato experimental 2.4.0-rc.2
RC2 fue una candidata pública anterior. Consulta VERSION para la candidata vigente. La validación en Claude Code real está pendiente. Las actualizaciones del marketplace pueden instalar esta candidata. También puedes probarla temporalmente con `claude --model sonnet --plugin-dir /ruta/Orchestra/global` siguiendo [RC2.md](RC2.md). La [versión 2.3.0 anterior](https://github.com/nauj640/Orchestra/tree/42dd4702a8449ff1eebcbce478f8ab5365a5e3fb) sigue disponible en el historial. Consulta [EFFICIENCY.md](global/skills/orquestar/EFFICIENCY.md) para routing, paquetes de contexto, analytics y mantenimiento. Projects Edition 1.1 permanece sin cambios funcionales.

### RC3: métricas automáticas opcionales
Con el plugin RC3 cargado, desde la raíz del proyecto inicializado:
```bash
python3 /ruta/a/Orchestra/global/skills/orquestar/analytics.py auto --enable
```
Sustituye la ruta por la real. El panel se actualiza al terminar los turnos y subagentes si existen observaciones compatibles. Captura parcial de tokens, sin red ni llamadas a modelos. Para desactivarla usa `auto --disable`. Más detalles en global/skills/orquestar/EFFICIENCY.md.

### RC5 — Doctor y Wiki
Abre el panel local; Doctor y Wiki funcionan incluso sin plan de tareas. La Wiki incluye búsqueda, copia, selector Español/English y modo plugin/standalone. En Métricas activa/desactiva la captura automática con el botón; requiere proyecto inicializado, política general analytics.enabled y plugin RC5 cargado. La instantánea HTML no puede modificar la política. Doctor compara hashes de prompts empaquetados con una referencia RC5 y versiones anteriores conocidas, distingue personalizaciones, verifica registros y asignaciones: no confirma la última versión de GitHub. La auditoría semántica se delega al comando nativo `/doctor prompt-audit` (Claude Code v2.1.283+, claude-api habilitada; usa tokens). En standalone, usa `/orchestra-doctor integrity` para la integridad local. Las antiguas copias personalizadas de /doctor se conservan para revisión y pueden entrar en conflicto. Sin aplicación automática de cambios.


Maintenance / Mantenimiento: [MANTENIMIENTO.md](MANTENIMIENTO.md).
