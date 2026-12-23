# Orchestra 2.9.0-rc.7 · Guía de prueba

## Instalar sin cambiar la versión estable del marketplace

Extrae el ZIP de la candidata. Desde la carpeta donde está orchestra.py, con Python 3.11 o 3.12, ejecuta los comandos siguientes. En Windows puedes sustituir python3 por py -3.12. Si ya tienes el gestor instalado, usa actualizar en lugar de instalar. Cierra el servidor anterior antes de reiniciar el panel. El gestor cambia la versión activa del panel local.

```sh
python3 orchestra.py instalar --desde .
python3 orchestra.py estado
python3 orchestra.py panel
```

Prueba primero en un proyecto desechable con un plan. Crear borradores y configurar modelos no llama a la IA. Aprobar, modificar el plan o crear archivos de agente sí escribe en el proyecto. Ejecutar una tarea puede modificar archivos y consumir cuota.

## Elegir motor

En Mission, selecciona un proyecto con tareas y abre **Más → Modelo del proyecto**. Desde una tarjeta usa **… → Motor y modelo**. La asignación más específica gana en este orden, de mayor a menor prioridad.

1. Tarea individual.
2. Tarea original si es una revisión.
3. Especialista registrado en ese proyecto.
4. Rol en el proyecto.
5. Proyecto.
6. Rol global.

**Heredar** retira la asignación del ámbito elegido. Personalizado conserva el comportamiento anterior de Claude cuando no hay asignación. Los demás perfiles son conjuntos configurables que requieren asignación. Cambia de perfil y guarda antes de editar sus rutas. Puedes copiar a un perfil vacío o deshacer el último cambio. El perfil activo y la privacidad se comparten entre proyectos del panel. Revisa el motor y modelo de la tarjeta antes de confirmar.

| Motor | Configuración en el equipo del servidor |
| --- | --- |
| Claude Code | Sesión del ejecutable claude. Usa auto, cli, haiku, sonnet u opus. |
| OpenCode | Sesión de opencode con su proveedor y un identificador proveedor/modelo. Requiere run con soporte para --pure y salida JSON. |
| Codex | Sesión del ejecutable codex y modelo admitido por esa cuenta. Requiere exec con --ephemeral y --ignore-user-config. |
| Ollama | Servicio de confianza en 127.0.0.1, puerto habitual 11434, ruta /api/chat y nombre del modelo instalado. |
| local-api | Servicio sin clave en 127.0.0.1 que admita /v1/chat/completions. Indica puerto e ID. |
| OpenAI | OPENAI_API_KEY en el entorno del servidor. Se envía a api.openai.com para chat completions. Puede facturarse por separado. |

No pegues claves en el modelo. En Windows los lanzadores .cmd y .bat no sirven como ejecutable nativo. Detectar el ejecutable no garantiza que haya una sesión o que el modelo exista. Si falla, revisa el acceso en el motor original. Nunca se reintenta con otro proveedor automáticamente.

**Privacidad**. Usa off para bloquear nuevas ejecuciones web o local para permitir únicamente las dos rutas de bucle local. Privado exige también ese límite. Se aplican las restricciones del nivel 0 y del proyecto. Esto no corta procesos en curso ni controla otras terminales. Un servidor local podría reenviar datos. Verifica su configuración. Usa solo ejecutables y servicios de confianza. El directorio temporal y los permisos solicitados a las CLI no sustituyen el aislamiento del sistema operativo.

**Alcance**. Puedes combinar motores en una oleada o bucle. Cada tarea conserva su ruta. Si el motor, los permisos o las instrucciones cambian antes de empezar otra tarea, revisa y vuelve a autorizar. Un contrato individual no se transfiere automáticamente a otra tarjeta. Si revocas un perfil se eliminan sus rutas y se desactiva la ejecución web hasta que elijas un modo. Puedes deshacer el último cambio.

**Sesiones y catálogo**. La consulta manual usa el estado de sesión de Claude Code o Codex, la lista de modelos de OpenCode o el catálogo HTTP del servicio elegido. No envía archivos del proyecto ni pide inferencia. Puede contactar con el proveedor. En OpenCode la lista no confirma el acceso a cada proveedor. En Claude se ofrecen alias y en Codex puedes escribir el modelo. Si una herramienta no admite la consulta, comprueba la sesión en su entorno original.

**Instrucciones adicionales**. Para las skills opcionales de un agente Claude consulta [la guía de agentes](global/skills/orquestar/SPECIALISTS.md). La precarga puede aumentar tokens en cada invocación. Ningún perfil garantiza ahorro. El límite de entrada cuenta bytes y el tiempo máximo limita la espera. Ninguno garantiza un máximo de facturación.

## Revisar sin sustituir T003

1. Desde una tarea terminada o fallida, elige **Solicitar revisión**. Escribe el motivo y responsable. Revisa el borrador T003-R1 y apruébalo cuando proceda. El original conserva su recibo. Los archivos de trabajo siguen siendo compartidos. Usa Git para conservar sus versiones.
2. Agrupa por revisiones. Si descartas un borrador de una ronda, recupéralo antes de continuar. Reintentar un fallo sobre la misma tarjeta es una acción diferente.
3. En Studio configura **Antes de ejecutar** sobre la tarea que debe esperar. Por ejemplo, antes de T005 permite regresar a T003 si es antecesora. Para T012 exige aprobación sin retorno. Para detener la fusión configura la espera antes de T015 y elige T003 como retorno.
4. En Mission, pide cambios o aprueba el paso. Cada retorno crea otro borrador. Completa la revisión antes de aprobar. El modo de una sola tarjeta conserva el flujo manual. Para repetir todo el tramo, consulta [Bucles y laboratorio](BUCLES.md).
5. Los límites de tiempo y consumo observado se comprueban entre rondas. Un presupuesto de cero desactiva el límite de tokens. Si faltan métricas, otra ronda requiere autorización expresa. Esperar no invoca un agente.

## Antes de la estable

Con autorización de gasto, usa un repositorio de prueba sin secretos y un commit fijo. Registra versión de Orchestra, versión de CLI, fecha, modelo y política. Ejecuta una tarea con Claude Code real, conserva el recibo sin secretos, comprueba los cambios y repite desde el mismo estado. Compara un agente con y sin una skill, prueba un modelo local y otro remoto, y verifica que una credencial ausente produce error sin sustitución. Registra por separado entrada, salida, caché y resultado de pruebas. Nunca adjuntes credenciales ni prompts privados. La aceptación y la comparación de tokens siguen pendientes.


## Comparar sin enviar datos

Exporta dos auditorías de Mission y conserva los archivos iniciales y la política empleados. Desde la carpeta del código completo puedes ejecutar la siguiente orden.

```sh
python3 scripts/compare29.py antes.zip despues.zip
```

La comparación usa los recibos de cada intento y mantiene separados los totales de sesión. Identifica contratos por su contenido y muestra diferencias solo cuando coinciden y las tareas tienen verificaciones finales satisfactorias. Las cifras ausentes se conservan como desconocidas. El número de intentos no equivale necesariamente al de llamadas internas del proveedor. Verifica los archivos iniciales, las condiciones de ejecución y el resultado funcional antes de interpretar una diferencia.
