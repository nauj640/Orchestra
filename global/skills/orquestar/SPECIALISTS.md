# Especialistas de proyecto — P1
Los seis roles oficiales siguen siendo el contrato de las tareas. Un especialista es una definición local de Claude Code aprobada para uno de esos roles: no se añade un séptimo rol, no se cambia el modelo del coordinador y no se modifica Projects Edition.

## Flujo recomendado
1. En Claude Code, llama `/orchestra:crear-agente` y pide, por ejemplo, "coder-python para Flask y SQLAlchemy". Revisa contenido, alcance y modelo. Tras confirmar, el archivo queda en `.claude/agents/coder-python.md`. Elige registro si lo quieres usar en Orchestra.
2. Ejecuta `/orchestra:flujo` (o `/flujo` standalone) o pide el flujo del plan: "Muéstrame las oleadas y los agentes disponibles antes de ejecutar". El coordinador ejecuta `workflow`, que lista las capas y opciones compatibles. Las capas representan dependencias, no garantizan ejecución simultánea.
3. Usa `/orchestra:flujo T001 coder-python` o pide "En T001 usa coder-python en vez del implementador". El coordinador presenta la asignación y su modelo, espera aprobación explícita y aplica el cambio. Las otras tareas conservan su asignación.
4. Ejecuta las oleadas de forma habitual. El paquete de dispatch incluye el rol, el nombre del especialista y su modelo declarado, además de la recomendación. El coordinador debe comprobar el agente efectivo en Claude Code y usar el nombre exacto; si no puede hacerlo, recupera la reserva y solicita otra selección.
5. El panel local muestra rol → especialista, catálogo, modelo declarado/recomendado y los problemas de registro. Sigue siendo de solo lectura; edición gráfica se reserva para P2.

## CLI (alternativa al chat)
Desde la raíz del proyecto, sustituye ORQ por la ruta absoluta a global/skills/orquestar. En Linux/Mac usa python3 si no tienes python.

    python3 "$ORQ/specialists.py" list
    python3 "$ORQ/specialists.py" register coder-python --role implementador
    python3 "$ORQ/specialists.py" register coder-python --role implementador --apply --confirm HUELLA
    python3 "$ORQ/planificar.py" workflow
    python3 "$ORQ/planificar.py" assign T001 coder-python
    python3 "$ORQ/planificar.py" assign T001 coder-python --apply --confirm HUELLA
    python3 "$ORQ/planificar.py" validate
    python3 "$ORQ/planificar.py" next

La huella es diferente para cada operación; sustituye HUELLA por el confirm de su vista previa. El registro no asigna tareas. Para revertir, preview de assign T001 default, revisa y aplica. Para retirar registro, preview de unregister coder-python y luego apply confirmado. Retirar el registro no borra el agente ni reescribe tareas. Los cambios se hacen con un solo coordinador, sin tareas RUNNING para asignaciones.

## Seguridad y alcance
- Registro opcional en .ai/agentes.json (v1), no se crea en instalaciones sin especialistas. Los planes v1 sin campos nuevos funcionan con roles habituales.
- Solo agentes de proyecto en .claude/agents/NOMBRE.md. Se rechazan nombres reservados, duplicados locales, enlaces, campos de frontmatter no permitidos, herramientas incompatibles y modelos por debajo del mínimo. El formato aceptado es el del generador: name, description, model, tools.
- Registrar o reasignar requiere revisión explícita y confirmación de la vista. Se vincula la selección a la huella de la definición aprobada; si el archivo desaparece/cambia o se retira el registro, la tarea pendiente no se reserva. No hay fallback silencioso. Tras revisar y volver a registrar una definición nueva, debe reasignarse cada tarea pendiente afectada. Recibos e historial antiguos permanecen.
- No se edita la política, las dependencias, los criterios de aceptación ni las rutas. No hay adjudicación automática semántica. Los modelos respetan el mínimo de cada rol y la declaración; una recomendación superior requiere aprobación del coste. Con routing desactivado se usa el modelo declarado.
- Los permisos reales pertenecen a Claude Code. La huella no es una firma de seguridad, ni el registro es sandbox ni sustituye la revisión del contenido. Una colisión de nombres de usuario, plugin o configuración administrada fuera del proyecto no puede verificarse solo con Python; comprueba el agente efectivo en Claude Code. No confundir asignación con proceso en ejecución ni con modelo efectivo.
- Solo local. No se envían prompts a servicios ni se inicia un agente adicional para selección. No se mide ahorro de tokens por esta función.

## Crear desde Mission Control · rama experimental 2.9

Selecciona un proyecto gestionado y abre **Más → Agentes y skills**. Escribe un nombre nuevo, elige el rol y revisa el modelo recomendado y las herramientas. Los mínimos actuales del rol se mantienen. La pantalla muestra hasta ocho asignaciones por agente y admite crear sin ninguna.

| Modo | Efecto al crear el agente |
| --- | --- |
| Sin asignar | No se añade esa skill al archivo. Esto no bloquea el acceso nativo que Claude ya tenga. |
| Bajo demanda | Añade una indicación de lectura de SKILL.md, sujeta a permisos. El agente decide si procede consultarla. |
| Siempre | Añade el nombre al campo nativo skills. Claude puede cargar el contenido completo en cada inicio. |

El catálogo examina directorios directos de .claude/skills del proyecto y del usuario, o CLAUDE_CONFIG_DIR para el perfil personal. Utiliza nombres sencillos que coincidan con el directorio. Revisa los avisos sobre duplicados, enlaces o instrucciones de invocación restringida. También se buscan skills de plugins habilitados explícitamente en la caché local de Claude Code. Confirma la versión y el origen antes de crear el agente. El catálogo no instala plugins.

**Vista previa** no escribe nada. El coste de precarga es una aproximación de bytes divididos entre cuatro y excluye las instrucciones del agente, herramientas y lecturas posteriores. Examina el origen y contenido real de cada skill antes de confiar en ella. Si cambia entre la vista previa y la creación se requiere revisar de nuevo. La resolución durante la ejecución depende de Claude Code y puede cambiar si modificas la instalación.

**Crear agente en el proyecto** crea un archivo nuevo en .claude/agents tras confirmación. No sobrescribe ni registra agentes. Para usarlo en Orchestra, revisa el registro desde el panel o sigue la sección CLI anterior. Las skills aprobadas por tarea en Studio siguen teniendo un registro distinto.

El perfil JSON incluye versión, motor, nombre, rol, modelo y modos por nombre de skill. No contiene rutas, claves ni cuerpos de skills. Al importarlo se resuelve contra el catálogo local y no se escribe un agente. Compara los contenidos en ambos equipos aunque coincidan los nombres.

### Plantillas, registro y motores en la RC4

En **Agentes y skills**, guarda una plantilla local por proyecto. Selecciona una plantilla para editarla o ponle otro nombre para clonarla. Puedes deshacer el último cambio. Quitar una plantilla mantiene los archivos del agente y su registro.

El editor permite revisar la definición antes de registrar un agente creado o existente. El alta requiere confirmar la versión exacta. Revocar elimina la autorización en Orchestra y conserva el archivo del proyecto. Las tareas vinculadas a una definición antigua requieren nueva asignación desde Studio.

Para usar un arquitecto con un modelo local, crea o registra el agente con su rol nativo, asígnalo a una tarea desde Studio y elige **Motor y modelo → Especialista** en la tarjeta. El modelo del archivo sigue siendo la referencia nativa para Claude. La asignación web puede usar otro motor compatible.

El panel transmite instrucciones como texto. Comprueba el origen de cada skill antes de autorizar su envío. Los complementos locales con el mismo identificador se excluyen si hay ambigüedad. Para resolverla, deshabilita la copia que no quieres o renómbrala y recarga el catálogo. Las fuentes externas pasan por el registro de Studio y su verificación de contenido. Puedes asociarlas a una tarea desde Studio. En las plantillas nativas se ofrecen bajo demanda.

Las instrucciones bajo demanda requieren que el entorno nativo admita su lectura. El ejecutor de texto no abre automáticamente esas rutas. Las precargas de los nuevos agentes llevan huellas de contenido. Si cambia una skill, revisa la definición y crea una nueva versión antes de ejecutarla. Se rechazan instrucciones dinámicas incompatibles. Los permisos de un agente nativo no se transfieren al motor de texto.
