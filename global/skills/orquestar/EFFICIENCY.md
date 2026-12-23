# Eficiencia y métricas (2.4 RC2)

## Routing y contexto
Los planes versión 1 siguen válidos. El campo opcional `complexity` por tarea admite fast, standard y complex. Por defecto standard mantiene los modelos habituales. Arquitectura usa Opus; tareas complejas escalan implementación/pruebas/revisión a Opus y exploración/destilación a Sonnet. Reintentos o alcance desconocido no se reducen. Solo tareas de escritura fast explícitas de alcance pequeño usan Haiku, salvo `routing.allow_fast_writes=false` (por defecto true); las correcciones cuentan como reintento y los criterios y pruebas siguen intactos. En Mission Control esas tareas fast se piden además con `--effort low`, los archivos existentes de 4.000 bytes o más se cambian con reemplazos exactos (un reintento vuelve al archivo completo) y el chat usa Sonnet. Una tarea fast no implica que todo el plan sea fast. `routing.enabled=false` respeta modelos declarados. La recomendación usa los alias de Claude Code en el parámetro model del Agent cuando existe; el proceso real lo decide Claude Code, la configuración, disponibilidad y presupuesto. Comprueba el modelo efectivo en /tasks si está disponible; no simules que coincide.

Desde raíz del proyecto:
```bash
python "/ruta/orquestar/planificar.py" route T001
python "/ruta/orquestar/planificar.py" start T001
python "/ruta/orquestar/planificar.py" context T001
python "/ruta/orquestar/planificar.py" evidence T001
```
El paquete preserva fuente, alcance, aceptación y checks, solamente resúmenes de dependencias directas (máximo 1.200 caracteres por resumen con bandera de truncación) y resultados de sus checks, sin historial o evidencia voluminosa. El agente debe leer las fuentes originales necesarias; context no sustituye evidencia. No recopila archivos ni ejecuta pruebas. No se debe entregar contenido sensible a agentes o servicios no autorizados. El coordinador sigue siendo el único escritor del ledger.

## Analytics
Base SQLite local en .ai/contexto/analytics.sqlite3 (ya ignorado por la plantilla). No hay dependencias instaladas ni red. Se registran contadores agregados de llamadas finalizadas al destilador (éxito/error, por proveedor), reutilizaciones de caché y paquetes de contexto preparados (bytes JSON, agrupados por modelo recomendado). No se registran prompts, rutas, código, resúmenes, claves ni IDs de tareas. No mide procesos vivos, tokens de proveedores ni modelos realmente ejecutados. Contadores best effort: si el almacenamiento falla, no se repite la llamada y puede faltar el evento. Una llamada interrumpida antes de finalizar tampoco se cuenta. `analytics.enabled=false` detiene nuevos registros, conserva los anteriores. El panel no escribe nada.
```bash
python "/ruta/orquestar/analytics.py" report
```
Tokens: registro manual o importación de un resultado final CLI. Usa exclusivamente mediciones reales, por modelo, sin duplicar una sesión ya medida. UUID único por muestra; repetirlo con los mismos valores no suma y cambiarlo con datos distintos bajo el mismo UUID falla. No contabilices estimaciones, porcentajes de suscripción ni tokens de contexto estático como consumo observado. Entrada/salida y lectura/escritura de caché se presentan separados: si falta una medición de caché, la cifra agregada de ese tipo queda desconocida.
```bash
python "/ruta/orquestar/analytics.py" usage --sample UUID --model sonnet --input ENTERO --output ENTERO --cache-read ENTERO --cache-write ENTERO
```
Sustituye los marcadores por valores observados; omite las dos opciones de caché si no se conocen. Los valores redondeados de Claude se anotan como tales en el informe P0; no inventes enteros exactos. El informe, el Control Center y la auditoría muestran lo que `rtk gain --project` registró en la carpeta. Es una estimación de RTK (bytes/4) sobre la salida de comandos: no es consumo medido ni se suma a las demás cifras. Sin RTK o sin historial no se muestra número. Para resultados de Claude Code no interactivo con `session_id` y `modelUsage` completos:
```bash
python "/ruta/orquestar/analytics.py" import-cli --file resultado.jsonl
```
Importa un único resultado final de una sesión nueva, JSON o stream-json; el comparativo RC2 lo hace al terminar automáticamente. Deduplica por hash del UUID de sesión y rechaza totales distintos bajo el mismo ID. No almacena mensajes, prompts, rutas, UUID en claro ni credenciales. Presenta entrada/salida/caché y coste estimado CLI (solo sesiones importadas); valores ausentes quedan N/D. No importes la misma sesión por vía manual y CLI; no mezcles resultados de sesiones reanudadas. Las importaciones no leen el historial privado de Claude. El panel no calcula tarifas.

### Captura automática opcional (2.5 RC3)
Con el plugin actualizado, desde la raíz de un proyecto inicializado, activa una sola vez:
```bash
python3 "/ruta/orquestar/analytics.py" auto --enable
```
Equivale a fijar analytics.auto_transcript=true en .ai/politica.json; auto --disable detiene la captura y conserva los datos previos. Los hooks Stop, SubagentStop y SessionEnd leen únicamente el tramo final (hasta 8 MiB) del transcript que Claude identifica en el evento, dentro de su almacén projects. No enumeran otros proyectos, no invocan modelos ni envían datos. Guardan solo hashes de IDs de mensajes, nombre del modelo y contadores numéricos. Deduplican mensajes repetidos, incluyendo fragmentos de streaming. Pueden incluir mensajes anteriores de la misma sesión, y perder registros no escritos aún, demasiado grandes o incompatibles. Es una medición parcial experimental, separada de importaciones para evitar sumar fuentes solapadas. No mide la cuota, la factura ni el ahorro RTK. Requiere el plugin cargado y reiniciar Claude si estaba abierto con la versión anterior; el instalador independiente no registra estos hooks. Formato JSONL interno no garantizado: verificación real pendiente. Referencia de eventos: https://code.claude.com/docs/en/hooks.

## Mantenimiento
Solo cuando no se ejecuten agentes o versiones anteriores del destilador y tras revisar vista previa. Desde raíz:
```bash
python "/ruta/orquestar/maintenance.py"
python "/ruta/orquestar/maintenance.py" --session-days 30 --apply
python "/ruta/orquestar/maintenance.py" --archive-plan
```
Por defecto no modifica nada. Con --apply borra exclusivamente entradas de caché válidas expiradas según TTL vigente, comprobadas de nuevo bajo bloqueo compartido con escrituras de esta versión, y archiva notas .ai/sesiones/*.md antiguas por hash SHA-256 en .ai/contexto/archive/sesiones. Conserva el contenido verificado antes de retirar originales. No toca archivos desconocidos, entradas corruptas, locks, resúmenes sueltos ni telemetría. No borrar archivos .lock activos ni en espera. --archive-plan exige todas las tareas DONE/SKIPPED, copia el ledger íntegro a archive/planes y no lo modifica. El historial canónico nunca se recorta: mantiene auditoría, intentos y duraciones. La política y los archivos personalizados no se modifican. Para restaurar una nota archivada, identifica su hash y copia el contenido a un nombre nuevo; nunca sobrescribas el original.
