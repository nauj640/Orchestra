# Mission Control · 2.9

Panel local para un usuario. Usa una copia de prueba de tus repositorios antes de activar la automatización. No mezcles coordinadores de versiones anteriores. El panel clásico se conserva.

## Cambios por tarjeta · 2.9 RC8

La tarjeta indica cuántos archivos cambió el último intento y sus rutas. **Ver cambios** despliega el diff de cada intento; **Detalle** separa entradas, salidas previstas y cambios confirmados. El diff compara la versión previa con la entrega aplicada, así que no cambia al hacer commit ni con ediciones posteriores. T003 y T003-R1 conservan historiales separados. Consultarlo no llama a ningún modelo.

| Ejecutor | Qué se muestra |
| --- | --- |
| Web (Claude y otros motores) | Cambios confirmados. Una escritura revertida o sin confirmar se indica como tal. |
| Cola o adaptador propio | Cambios observados en las rutas declaradas, con autoría sin verificar. No ve archivos fuera de ese alcance. |
| Coordinador externo y tarjetas anteriores | Sin captura. No se reconstruye el historial. |

Las copias se guardan en `ORCHESTRA_HOME/changes`, fuera del repositorio, con permisos solo para tu usuario en Linux y macOS. No entran en prompts, recibos ni informes. No se guarda contenido de rutas protegidas, binarios, claves privadas ni archivos de más de 96 000 bytes, y se omiten los patrones de credencial reconocidos (el filtro no garantiza detectarlos todos). Se conservan como máximo 200 intentos, 20 MB y 30 días por proyecto. Para borrarlas, elimina esa carpeta con el panel cerrado.

## Agrupar tarjetas e histórico · RC6

En Tareas, **Agrupar por → Actividad** pliega las completadas anteriores a hoy y las que no tienen fecha. Pulsa una cabecera para abrirla. Los recuentos corresponden a los filtros actuales. Buscar por ID, título, grupo o Spec despliega temporalmente las coincidencias, también en el histórico.

- Elige proyecto, especificación, oleada, estado, agente, fecha de cierre, grupo personalizado o sin agrupar. La fecha usa la hora local del navegador. Se usan metadatos de Spec o referencias numeradas en título, lecturas o fuente. Si faltan, usa un grupo personalizado.
- Marca tarjetas del mismo proyecto y pulsa **Agrupar o mover**. Puedes renombrar el grupo y desagrupar las tarjetas seleccionadas. Para QA selecciona tareas terminadas y vigentes del mismo proyecto. Crear revisión abre el formulario. Ejecutar una revisión con IA puede consumir cuota.
- **Archivar** aparta las completadas vigentes. **Histórico → Recuperar** las devuelve a la vista. Las tareas reabiertas o pendientes de revisión se muestran de nuevo. Los grupos y el archivo se guardan en el navegador por proyecto, ID y título. Cambiar el título, borrar los datos del sitio o cambiar de puerto puede hacer que dejes de ver la asociación. No se modifica el plan al organizar.
- Elige la vista del proyecto para recordar su agrupación. Todos tiene preferencias independientes. La gestión de tarjetas requiere un proyecto activo. Las carpetas de solo lectura conservan el monitor individual.

## Abrir la web

Desde una carpeta de confianza, usa la ruta absoluta de la copia de Orchestra.

```bash
ORQ=/ruta/a/Orchestra/global/skills/orquestar
python3 "$ORQ/mission.py" serve
```

En PowerShell usa `py -3 C:\ruta\Orchestra\global\skills\orquestar\mission.py serve`. Abre http://127.0.0.1:8765/mission. Para cambiar el puerto añade `--port 8766`. El monitor clásico y Studio de inicio corresponden al directorio desde el que arrancaste el servidor. Selecciona un proyecto para consultar sus propias capturas.

1. Vincula cada raíz Git por ruta absoluta. El registro queda en ~/.orchestra/projects.json. ORCHESTRA_HOME permite aislar perfiles. No compartas el puerto ni registres proyectos ajenos o sin revisar.
2. En MMO selecciona tres tarjetas aprobadas. Pulsa **Crear tarea con la selección**, elige implementador, indica el encargo y limita la escritura a docs/inventario.md. Declara por separado las lecturas necesarias. Selecciona las referencias del proyecto y revisa sus dependencias.
3. Al guardar se crea un único borrador en la sección mission del registro .ai/tareas.json del proyecto. Si no había plan, la primera escritura inicializa ese registro. No se asignan agentes al guardar. Revisa el detalle, edita y aprueba. Seleccionar varias tareas y pulsar **Lanzar por separado** solicita ejecuciones distintas.
4. references enlaza tarjetas del mismo plan. depends impone precedencia. Una referencia jamás concede acceso a archivos. Cada intento registra huellas de los campos y recibos referenciados. Los cambios de ficheros sin cambios de recibo requieren inspección del coordinador.
5. QA exige todas las fuentes terminadas y vigentes. No admite escrituras. El recibo de una revisión satisfactoria incluye una comprobación por ID y otra conjunta. Un informe rechazado se devuelve como failed con hallazgos. Desde él se puede solicitar otra tarjeta de corrección.

## Ejecución y coste

**Poner en cola** delega la tarea en un consumidor autorizado. Organizar tarjetas y consultar el tablero son operaciones locales.

**Ejecutar con Claude**, el chat y las oleadas autorizadas envían el contexto indicado a Claude Code y consumen cuota. Revisa los archivos, permisos y comprobaciones antes de confirmar. Usa solo proyectos de confianza. Las pruebas locales ejecutan código y una carpeta temporal no garantiza aislamiento.

En modo manual eliges una tarea. En semiautomático confirmas cada oleada. En automático autorizas las tareas aprobadas seleccionadas al inicio. Un fallo detiene los nuevos inicios y las tareas activas pueden terminar. Al cerrar el servidor caduca la autorización. Consulta **Consumo e informe** para revisar intentos y exportar evidencias. Revisa su contenido antes de compartirlo.
 El planificador habitual sigue pudiendo gestionar las tareas aprobadas con independencia de la cola manual.

- Desde el repositorio elegido, `python3 "$ORQ/mission.py" take` entrega una única reserva delegada y su contexto al coordinador. En Claude Code pide a orquestar que recoja una tarjeta de la cola. Cerrar mediante planificar.py finish con recibo real. Una reserva externa carece de controles de proceso.
- Para comprobaciones locales, revisa los argv exactos de direct_checks en .ai/politica.json y ejecuta `python3 "$ORQ/mission.py" work` desde esa raíz. Con --once consume como máximo un trabajo. Solo se admiten comprobaciones directas de tester compatibles con planificar.py. No hay intérprete de comandos en la API.
- Un ejecutor externo propio se habilita con `work --adapter /ruta/absoluta/ejecutable` y una lista explícita mission_adapter_agents en la política. Recibe un único JSON de contexto por stdin hasta EOF. Debe devolver únicamente el recibo de FORMAT.md por stdout y salir con 0 para éxito. Cualquier otro resultado requiere inspección. No se incluye un adaptador Claude con credenciales. Los adaptadores con extensión .py usan el intérprete Python del trabajador. El ejecutor debe imponer el aislamiento, el ámbito de lectura/escritura y los permisos del agente. El planificador coordina conflictos, no proporciona un sandbox. Usa exclusivamente ejecutores y políticas de confianza. Una modificación de la política requiere revisar y reiniciar el trabajador.
- La CLI `mission.py list` devuelve el tablero. `mission.py command` recibe por stdin el mismo JSON de la web. Ejemplo de campos para lanzar una tarea: op=launch, ids=[T001], project=ID, rev=huella de list, request=UUID nuevo. Para repetir la misma orden conserva request.

## Reglas y supervisión

Una regla asocia un evento DONE o FAILED de una fuente concreta a una plantilla. Si la fuente ya terminó se procesa su último intento. El servidor evalúa las reglas cada dos segundos. Al reiniciar considera el estado actual. No reconstruye estados intermedios que ya hayan cambiado. El modo Draft exige aprobación. Para habilitar Automático por regla, el proyecto además debe permitir auto_flow, incluir el rol en mission_auto_agents y enumerar cada ruta de escritura autorizada en mission_auto_writes. Un cambio de política o de fuente del plan fuerza Draft. Las reglas no se encadenan desde tarjetas generadas. Una plantilla QA espera todas las fuentes terminadas antes de crear la solicitud.

Activar un modo nuevo no modifica los borradores existentes. Cada evento se deduplica por regla, origen, intento y resultado. El límite max_attempts controla reintentos. Las tareas automáticas y los reintentos que activen un agente pueden consumir cuota. La gestión web no estima ni certifica ahorro.

| Ejecución | Pausar cola | Detener intento | Pausa y reanudación individual |
|---|---|---|---|
| Proceso propio en Linux | Sí | Grupo de procesos | Señales al grupo y confirmación del proceso principal por /proc |
| Proceso propio en Windows | Sí | Job Object del intento, incluidos sus hijos asociados | Pausa del grupo con confirmación de Windows si la prueba de capacidad tiene éxito |
| Reserva delegada o sesión externa | Sí, nuevos lanzamientos | Desde el coordinador externo | No disponible en la web |

La pausa de cola no interrumpe procesos. Parada global también pausa cada proyecto. Reanuda ambos niveles de forma explícita. Los plazos de 120 segundos para checks y una hora para adaptadores excluyen el tiempo de pausa individual confirmada. Detener no revierte cambios y queda como intento fallido. Un proceso separado de su grupo puede sobrevivir. Comprueba los archivos y procesos antes de reintentar.

Si se pierde la señal, no se relanza la tarea. Revisa PID, descendientes y cambios del proyecto. Solo tras confirmar que el intento terminó, usa desde esa raíz `mission.py recover --ticket ID --reason "motivo"` con el identificador de Detalle. Los registros de procesos se guardan en ORCHESTRA_HOME/logs. Protege esa carpeta y los recibos del proyecto, que pueden contener datos privados.

En Windows, cada intento usa un Job Object distinto. Antes de iniciar la tarea se comprueba la capacidad de congelar y reanudar mediante la clase nativa JobObjectFreezeInformation. Es una interfaz privada que puede variar entre versiones. Si la comprobación falla, el panel oculta la pausa individual y mantiene la parada del grupo. Si no puede asociarse el proceso al grupo, el encargo no arranca. Al cerrarse el último identificador del grupo, Windows finaliza sus procesos asociados.

## Validación

Desde la raíz de Orchestra ejecuta `python3 -m unittest discover -s tests -p test_mission.py -v`. Se utilizan repositorios temporales, procesos locales y comprobaciones HTTP. La prueba de navegador requiere Chrome o Chromium. La prueba de aislamiento crea dos procesos con hijos que escriben contadores. Comprueba en Linux y Windows que solo se congela el contador elegido, que se recupera al reanudar y que el hijo se detiene al cancelar incluso desde pausa. Los runners Windows Server no sustituyen una prueba específica en Windows 10 y 11. Las sesiones reales de Claude Code de esta versión se probaron en Linux.
