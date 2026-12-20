# Formato y comandos

Fuente canónica de estado: .ai/tareas.json; tareas.md es un informe generado, no editable. Version 1 del esquema, no del framework.
Ejemplo mínimo (ver examples/tareas.json del paquete):
```json
{"version":1,"source":"specs/024.md","tasks":[
{"id":"T001","title":"Analizar contrato","agent":"explorador","depends":[],"reads":["src/contracts.py"],"writes":[],"acceptance":"Identificar contrato y referencias","checks":["contrato localizado"],"status":"PENDING","attempts":0,"history":[]}
]}
```
Campo opcional complexity: fast, standard o complex; ausente equivale a standard. Consulta EFFICIENCY.md para política, analytics y mantenimiento. IDs únicos, rutas relativas POSIX, directorio o archivo exacto; "**" significa alcance desconocido y ejecución exclusiva. Declara también recursos compartidos mediante una misma ruta lógica de coordinación (p. ej. ".ai/resources/test-db"). Los checks son nombres acordados (comando o evidencia de revisión), no comandos que el script ejecute. Una dependencia SKIPPED no libera dependientes; desbloquear requiere revisar y aprobar el plan.

Desde raíz, reemplaza PY por `python "/ruta/a/orquestar/planificar.py"`:
- PY validate / status / next / report (cada uno es un subcomando).
- PY route T001 (recomendación de modelo); PY context T001 (solo tarea RUNNING, paquete dirigido, sin historial completo); PY evidence T001 (recibo original).
- PY start T001 T002 (reserva una parte de la oleada calculada).
- PY finish T001 done --receipt .ai/receipt-T001.json.
- PY finish T001 failed --receipt .ai/receipt-T001.json.
- PY retry T001 --reason "Nueva estrategia..."
- PY recover T001 --reason "Agente ya no existe; diff revisado".
- PY skip T001 --reason "Decisión aprobada..."
- Opciones globales --file y --policy antes del subcomando.

Recibo:
```json
{"task_id":"T001","summary":"Contrato localizado y comprobado","checks":[{"name":"contrato localizado","exit_code":0,"evidence":"src/contracts.py:12-40; inspección directa del coordinador"}]}
```
Para comprobaciones manuales, 0 significa comprobación satisfactoria documentada; no simules un comando. Para fallos, incluye evidencia y checks ejecutados (pueden faltar checks). El script verifica estructura y cobertura, no la veracidad: el coordinador inspecciona el código y ejecuta comandos autorizados. La CLI, Studio y Mission Control serializan las transiciones por archivo. Mantén un coordinador para el proyecto. No modifica código. Los comandos de ledger no ejecutan checks salvo verify, opt-in específico.

## Selección de especialistas (P1)
Campo opcional `specialist` (nombre registrado) y `specialist_pin` (modelo declarado y sha256 del archivo aprobado) aparecen juntos. `agent` sigue siendo el rol base oficial. Los planes previos no requieren cambios. Usa `PY workflow` y `PY assign T001 coder-python` para previsualizar; aplica únicamente tras aprobación con `--apply --confirm HUELLA`. `PY assign T001 default` elimina la selección con la misma aprobación. No edites a mano la huella ni el registro. Solo PENDING y sin tareas RUNNING; un especialista elegido no se puede saltar mediante verify. Consulta SPECIALISTS.md.

## Operaciones agrupadas (RC2)
- `PY dispatch T001 T002`: misma reserva que start, con paquetes dirigidos para los dos IDs; los contadores se registran después de guardar. No hace falta repetir context.
- `PY finish-batch --done .ai/receipts/T001.json .ai/receipts/T002.json`: valida todos los recibos y escribe el ledger una vez; devuelve next. Puede incluir --failed con otros recibos. Si uno es inválido, no cierra ninguno. No sustituye inspección ni permite omitir checks.
- `PY verify T004`: opt-in. Solo tarea tester PENDING de un único comando, no compleja, sin escrituras y cuya aceptación sea ejecutar ese check. El usuario debe aprobar el comando exacto y los permisos. En .ai/politica.json debe figurar, por ejemplo, `"direct_checks": [["python","-m","unittest","discover","-v"]]`; la cadena de checks debe coincidir con el argv (shlex.join). Por defecto lista vacía. No modifiques policy desde una sesión para conseguir permiso. Sin shell, usa el Python activo; 120 s de timeout, stdout/stderr completos en .ai/contexto/checks, recibo automático con resultado y next. No es sandbox; el código de los tests se ejecuta con permisos locales. Si falla queda FAILED (timeout 124, arranque 127, explícitos en evidencia); interrupción deja RUNNING para recovery. No usa verify para revisión independiente, aceptación manual, cambios de código ni checks no autorizados. En tales casos conserva start/finish.
- Los comandos históricos siguen válidos. El ledger sigue siendo v1; no requiere migración ni cambiar permisos.

## Destilación opcional (V2.1)
Consulta `DESTILACION.md` junto a este archivo. Desde raíz: `python "/ruta/a/orquestar/destilar-gratis.py" --file ruta1.py --file ruta2.log`. Selecciona solo archivos autorizados; no recursión ni truncación. Se comprueba caché local, después se prueban los proveedores permitidos por política. Nunca autorices servicios externos automáticamente; `--allow-external` solo se utiliza después de consentimiento explícito para las rutas concretas y con política corporativa aplicable. La salida JSON indica ruta, proveedor y cache_hit. Si falla, usa RTK/filtrado determinista, lee directamente o invoca Haiku solo si está autorizado. El resumen no sustituye fuentes originales.

## Panel visual
Desde raíz, `python "/ruta/a/orquestar/panel.py" --serve --port 8765` inicia el monitor local. Abrir http://127.0.0.1:8765; actualizará el estado cada 3 segundos sin alterar las tareas. Los metadatos de Git, modelos e inventario de memoria se reutilizan hasta 15 segundos; /api/state?refresh=1 los fuerza. El historial visible conserva los 100 eventos más recientes; la fuente completa no se modifica. Ejecutar en terminal propia. Instantánea estática: `python "/ruta/a/orquestar/panel.py" .ai/tareas.json .ai/panel.html`. No se recarga sola. El panel calcula estado efectivo y próximas reservas con las funciones del planificador. No considera RUNNING una prueba de proceso vivo y distingue métricas registradas de mediciones manuales; no estima tokens. No exponer fuera de localhost.

## Studio P2
El campo opcional skills contiene 1–8 nombres aprobados y skill_pins las huellas SHA-256 de cada texto. Un task sin skills no necesita esos campos. studio_layout es metadato visual opcional de coordenadas enteras x/y por ID. No modifica dependencias ni permisos sin preview/apply. Consulta STUDIO.md.

## Salida reducida
ready valida la estructura y muestra la siguiente oleada, roles, asignaciones e incidencias. verify_candidates indica elegibilidad técnica, no otorga permisos. status --brief y report --brief devuelven conteos y hasta 12 incidencias, more indica las restantes. Sin --brief conservan el esquema completo. Se mantiene el Markdown íntegro. La política opcional context_limits admite dependency_chars (2400 en total para resúmenes directos, reparto equitativo y máximo de 1200 por dependencia) y skill_bytes (aviso por encima de 16384 bytes acumulados, sin omitir referencias). Ambos son enteros positivos. Recupera los originales con evidence ID cuando falte información. Los bytes de paquetes miden JSON compacto UTF-8 sin envoltorio, no tokens.

## Ejecución selectiva
ready, finish, finish-batch y verify incluyen execution para la siguiente oleada. Es una recomendación para el coordinador. No concede permisos ni ejecuta código. La política execution_mode acepta auto (predeterminado experimental), eco o full. En auto se propone ejecución directa al primer intento de implementación no compleja con una escritura, un check y hasta seis rutas conocidas distintas. Eco eleva el umbral a ocho. Full delega implementaciones. Los umbrales son heurísticos. Se mantienen revisión independiente, asignaciones explícitas y validación de comandos autorizados. Un cambio de riesgo o alcance exige reevaluar la decisión. La lectura previa es una instrucción de los agentes, no una barrera del sistema de archivos.

### Cierre determinista opcional

En .ai/politica.json, el propietario puede autorizar por ID un único comando suficiente para comprobar la aceptación mecánica. Ejemplo de fragmento JSON:

    "complete_checks": {"T001": ["python", "-m", "unittest", "test_normalize"]}

Solo en proyectos de confianza. Los tests ejecutan código local con los permisos del proceso. No se conceden permisos nuevos al adaptador. No añadir reglas desde el plan ni autorizar comprobaciones que requieran juicio humano. El coordinador inspecciona el cambio antes del cierre. Mantener un solo escritor del ledger y no modificar el proyecto durante la comprobación.

ready y los cierres muestran complete_batch si hay candidatos. Tras start e implementación, complete-batch T001 T002 acepta solo reservas directas del primer intento. Antes de ejecutar se comprueban todos los ID, comandos y la huella de definición y política. Cada comando tiene 120 s. Se guarda un log por tarea y un recibo en el ledger, consultable con evidence ID. Un fallo marca FAILED únicamente en esa tarea. Consultar closed incluso con salida CLI 0. Un error de integridad interrumpe el cierre del lote. Revisar logs y estado antes de recover. next sugiere la oleada, sin reservar ni ejecutar tareas siguientes. verify y la revisión independiente siguen separados.

### Cierre final opcional

Para una última revisión independiente aprobada y reservada mediante dispatch, usa finalize --review archivo.json con el recibo habitual y el campo adicional "verdict":"approved". El valor 0 para un dictamen estático significa aprobación, no ejecución de tests. Registra el alcance, limitaciones y evidencia real del revisor. El programa comprueba el recibo y la reserva, sin autenticar por sí solo la identidad del revisor. Para incidencias o rechazo usa el flujo normal de fallo. No inventes aprobaciones. Si el cierre se guardó y falló el informe, regenera con report --brief.

### Flujo optativo RC6

Solo el propietario activa auto_flow=true en la política para un proyecto de confianza. Mantén un único coordinador. prepare reserva la primera oleada compatible con complete_checks, sin ejecutar modelos. Tras editar, leer el diff y confirmar criterios, advance ID... procesa la reserva completa. Si procede ejecuta hasta 17 verificaciones de direct_checks ya autorizadas y devuelve la siguiente reserva directa o el paquete final de revisión. Si no puede continuar devuelve next y execution para usar los comandos normales. Ante error consulta el estado antes de reintentar. Las transiciones ya confirmadas se conservan. Nunca se aprueba una revisión automáticamente. No utilizar auto_flow cuando la verificación exige juicio humano.
