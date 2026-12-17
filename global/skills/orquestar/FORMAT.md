# Formato y comandos

Fuente canónica de estado: .ai/tareas.json; tareas.md es un informe generado, no editable. Version 1 del esquema, no del framework.
Ejemplo mínimo (ver examples/tareas.json del paquete):
```json
{"version":1,"source":"specs/024.md","tasks":[
{"id":"T001","title":"Analizar contrato","agent":"explorador","depends":[],"reads":["src/contracts.py"],"writes":[],"acceptance":"Identificar contrato y referencias","checks":["contrato localizado"],"status":"PENDING","attempts":0,"history":[]}
]}
```
IDs únicos, rutas relativas POSIX, directorio o archivo exacto; "**" significa alcance desconocido y ejecución exclusiva. Declara también recursos compartidos mediante una misma ruta lógica de coordinación (p. ej. ".ai/resources/test-db"). Los checks son nombres acordados (comando o evidencia de revisión), no comandos que el script ejecute. Una dependencia SKIPPED no libera dependientes; desbloquear requiere revisar y aprobar el plan.

Desde raíz, reemplaza PY por `python "/ruta/a/orquestar/planificar.py"`:
- PY validate / status / next / report (cada uno es un subcomando).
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
Para comprobaciones manuales, 0 significa comprobación satisfactoria documentada; no simules un comando. Para fallos, incluye evidencia y checks ejecutados (pueden faltar checks). El script verifica estructura y cobertura, no la veracidad: el coordinador inspecciona el código y ejecuta comandos autorizados. No hay bloqueo multi-proceso: un único coordinador debe escribir el estado. No modifica código ni ejecuta tareas por sí mismo.

## Destilación opcional (V2.1)
Consulta `DESTILACION.md` junto a este archivo. Desde raíz: `python "/ruta/a/orquestar/destilar-gratis.py" --file ruta1.py --file ruta2.log`. Selecciona solo archivos autorizados; no recursión ni truncación. Se comprueba caché local, después se prueban los proveedores permitidos por política. Nunca autorices servicios externos automáticamente; `--allow-external` solo se utiliza después de consentimiento explícito para las rutas concretas y con política corporativa aplicable. La salida JSON indica ruta, proveedor y cache_hit. Si falla, usa RTK/filtrado determinista, lee directamente o invoca Haiku solo si está autorizado. El resumen no sustituye fuentes originales.

## Panel visual
Desde raíz, `python "/ruta/a/orquestar/panel.py" --serve --port 8765` inicia el monitor local. Abrir http://127.0.0.1:8765; actualizará el estado cada 3 segundos sin alterar las tareas. Ejecutar en terminal propia. Instantánea estática: `python "/ruta/a/orquestar/panel.py" .ai/tareas.json .ai/panel.html`. No se recarga sola. El panel calcula estado efectivo y próximas reservas con las funciones del planificador. No considera RUNNING una prueba de proceso vivo y no estima tokens. No exponer fuera de localhost.
