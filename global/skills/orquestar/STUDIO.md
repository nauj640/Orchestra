# Orchestra Workflow Studio (P2)

El panel clásico sigue funcionando. Desde la raíz del proyecto (ORQ es la ruta de global/skills/orquestar):

    python3 "$ORQ/panel.py" --serve

Abre http://127.0.0.1:8765/studio o pulsa Workflow Studio dentro del monitor. Todo se sirve en loopback y no hay rutas de escritura HTTP. No expongas el puerto. Un proceso local con acceso puede leer información del proyecto.

## Grafo y edición
- Contempla nodos, conexiones, estados del ledger, agentes elegidos, modelo declarado, skills y comprobaciones. Los cables son dependencias reales; el color refleja el estado de la tarea de origen; no demuestra que un agente esté vivo. En vista limpia refresca cada 8 s, al editar congela la instantánea. Restablecer descarta cambios y carga estado actual.
- Arrastra la cabecera de un nodo; arrastra su puerto de salida a la entrada de otro, o toca/clica ambos. El inspector también permite añadir/quitar dependencias. Zoom, ordenar, ajustar y minimapa. Claro, Oscuro y H.
- Los cambios solo son borradores en memoria. Studio rechaza ciclos al conectar, y en backend comprueba de nuevo todas las dependencias, IDs y huellas. No ejecuta ni reserva.
- Puedes cambiar dependencias, especialista compatible y hasta ocho skills aprobadas únicamente en tareas PENDING y sin tareas RUNNING. Los títulos, roles base, alcance, criterios, checks y estados del ledger se conservan. Puedes mover los nodos; la posición es metadato visual. Hasta 500 nodos en Studio, monitor de oleadas para planes mayores.
- Exporta el borrador JSON. En Claude Code pide `/orchestra:flujo importar ARCHIVO` (standalone: /flujo). Alternativa:

    python3 "$ORQ/studio.py" --draft /ruta/orchestra-workflow.json
    python3 "$ORQ/studio.py" --draft /ruta/orchestra-workflow.json --apply --confirm HUELLA

Revisa todos los cambios, sus rutas de modelo y las nuevas oleadas. La huella se vincula al ledger exacto, política, asignaciones y layout; si cambia, repite preview. El coordinador único aplica el cambio de forma atómica; no modifica código ni ejecuta trabajo. El estado mantiene versión 1. Para revertir, exporta y aprueba otro borrador; consulta historial. Los ZIP/Pages de demo no admiten borradores de producción.

## Plantillas
Siete recetas iniciales: Feature Development, Bug Fix, Refactoring, Security Audit, Data Engineering, Game Development y MVP Builder. En Biblioteca → Flujos elige una, o crea una receta, añade/borra nodos, edita título/rol y conecta. Exporta e importa JSON con nombre, nodos y layout. Las recetas son esquemas de dependencias, no planes ejecutables; no arrastran especialistas privados ni credenciales. Para revisar una receta:

    python3 "$ORQ/studio.py" --template /ruta/orchestra-template.json

No existe --apply para una receta. Construye el ledger solo desde una spec aprobada que concrete rutas, criterios y checks; conserva la aprobación humana antes de ejecutar.

## Skills externas (sin instalación)
El índice incorporado contiene nombres y hashes Git de 328 directorios de skills de [ECC](https://github.com/affaan-m/ECC), revisión 9e53ecea6400ec3ded1c1dfeaff1a88ed7b50b79. No incluye prompts ni scripts de ECC, ni requiere ECC instalado. Licencia principal [MIT](https://github.com/affaan-m/ECC/blob/9e53ecea6400ec3ded1c1dfeaff1a88ed7b50b79/LICENSE), atribución Affaan Mustafa; cada definición puede tener condiciones adicionales. Revisa licencias y contenido.
    
    python3 "$ORQ/skills_catalog.py" catalog
    python3 "$ORQ/skills_catalog.py" list

Para importar ECC, obtén por tus medios un clon completo del origen oficial, con la revisión incluida en el catálogo. Orchestra no hace descargas ni ejecuta scripts de ECC. Lee el blob Git exacto de la revisión fijada (no la copia de trabajo), exige URL oficial y hash del árbol, limita tamaño y presenta el texto completo y avisos de licencia. Ejemplo:

    python3 "$ORQ/skills_catalog.py" import python-patterns --ecc-checkout /ruta/ECC
    python3 "$ORQ/skills_catalog.py" import python-patterns --ecc-checkout /ruta/ECC --apply --confirm HUELLA

Si la revisión ya no está disponible localmente, no se acepta una variante de main/fork; actualiza conscientemente el catálogo en una nueva versión. También se aceptan skills propias en Markdown (revisa que son tuyas o tienes permiso, sin secretos):

    python3 "$ORQ/skills_catalog.py" import mi-skill --local-file /ruta/SKILL.md

Repite con apply y huella tras aprobar. Las definiciones se copian sin ejecutar a .ai/skills/NOMBRE.md; ECC conserva sus avisos de licencia. El registro .ai/skills.json guarda fuente/revisión/huella. No se sobrescriben archivos diferentes; para una nueva versión usa un nombre local distinto (ECC exige el nombre fijado) o revisa manualmente el archivo anterior tras retirar su registro. No incluyas .ai/skills ni registro con datos privados en repositorios públicos.

Selección en Studio: recarga la vista tras importar y marca las skills del nodo. El dispatch solo pasa nombre, ruta y huella; el coordinador entrega las referencias exactas al agente. Son orientación subordinada al contrato, no nuevos permisos, no activación automática de skills de Claude, no sandbox. Nunca ejecutes comandos ni scripts sugeridos sin autorización. La selección queda fijada a la huella; cambios o retirada bloquean los despachos afectados sin fallback. Los independientes continúan. Para retirar registro usa unregister NOMBRE con previa confirmación; conserva el archivo y los recibos históricos. Un tester con skills seleccionadas no usa verify como atajo.

## Mobile
La vista Grafo de Projects Edition muestra la misma idea con cables verticales y acceso táctil a detalles a partir de un checkpoint. No modifica estado ni comparte datos con el escritorio. El artefacto privado de Claude Projects y el dashboard estático conservan los temas Claro/Oscuro/H. La edición de tareas en Projects se hace desde el chat y se aprueba con un nuevo checkpoint.

## Validación pendiente
La prueba real de resolución de agentes, modelo, skills y flujos en Claude Code permanece pendiente. El panel no cuenta tokens de skills por sí solo ni estima ahorro. La demo genera datos ficticios aislados y no puede aplicarse a un ledger real.
