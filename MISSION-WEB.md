# Orchestra Lab 2.7.0 · Mission Control

## Prueba desde Mission Control

Este recorrido usa los repositorios de ejemplo del laboratorio independiente. Para empezar con tus propios proyectos, consulta [Mission Control](global/skills/orquestar/MISSION.md).

Selecciona Energía. Elige **Autonomía → Semiautomático**, guarda y pulsa **Ejecutar oleada**. Comprueba las tareas, modelos, rutas de lectura y escritura y las pruebas antes de autorizar. Cada envío a Claude consume cuota. Las consultas locales de Git y métricas funcionan sin Claude.

- Manual permite el lanzamiento individual. Semiautomático ejecuta una tanda disponible por confirmación. Automático avanza por las oleadas aprobadas y seleccionadas al inicio, hasta 40 tarjetas. No aprueba borradores ni reintenta fallos. Si falla una tarea, las que ya se iniciaron pueden acabar. Cancelar próximos inicios conserva los procesos activos. La autorización se pierde al salir del servidor. Mantén un único servidor por perfil.
- El botón de modelo de cada tarjeta permite escoger Auto, Sonnet, Opus, Haiku o el valor predeterminado de la CLI. Auto usa las recomendaciones de rol y complejidad. Se respeta la restricción de escritura con Haiku. El modelo real figura en el recibo si la CLI lo comunica.
- En T001–T003 se envían los casos pertinentes de la batería original identificada por su huella. La prueba local conserva la batería completa. Los bytes de petición miden texto enviado y no equivalen a tokens facturados.
- En Detalle, Ver cambios Git compara las rutas autorizadas de escritura con HEAD. Puede incluir ediciones manuales. La vista está limitada a texto UTF-8 y 500 líneas por archivo.
- Los QA nuevos admiten Aprobado, Con observaciones y Rechazado. Un fallo técnico queda como Fallida. Cada hallazgo vinculado permite crear un borrador de corrección y seleccionar sus archivos. Las notas históricas se conservan sin reinterpretarlas. La corrección no cierra un QA rechazado. Tras corregir, crea una nueva revisión con las fuentes actualizadas.
- Abre **Más → Informe de actividad** para consultar la cronología y descargar el ZIP del proyecto con Markdown, CSV y JSON. Las métricas por intento forman parte de los totales CLI. Para el informe completo del laboratorio con ambos proyectos y pruebas de Orchestra usa python3 suite.py completa.


## Recorrido del inventario
1. Pulsa **Prueba 60 s · sin tokens**. Pausa las ejecuciones, comprueba el contador, reanuda y prueba a detener. Pausar colas solo bloquea nuevos inicios. Pausar ejecuciones bloquea también el arranque y suspende los procesos locales compatibles. Respeta las pausas individuales. Una solicitud remota enviada puede seguir consumiendo cuota. Las sesiones externas quedan fuera.
2. En MMO con T001 a T003 completadas, aprueba T004 y T005. Usa **Ejecutar con Claude** en ambas y revisa sus recibos. Cada petición consume cuota. Evita ponerlas en cola si vas a ejecutarlas con el botón.
3. Tras los dos éxitos, continúa con T006 y después T007. T006 requiere apilar.py y peso.py para las pruebas. Comprueba los permisos del diálogo. La integración ejecuta la batería original identificada por su huella y los ejemplos de README.md.
4. Aprueba T008 al finalizar T007. El QA del inventario repite las pruebas y usa una nueva petición de solo lectura con el modelo elegido. Comprueba las evidencias en Detalle. Las revisiones genéricas son estáticas.
5. Con python3 suite.py informe puedes comparar intentos y procesos en la cronología. Los recibos anteriores conservan sus datos originales. La medición por modelo requiere analítica habilitada y datos de la CLI.

### Pruebas personalizadas
Para generar doble.py, indica esa ruta en escritura y en comprobaciones usa una línea por caso.

```text
caso {"funcion":"doble","args":[3],"esperado":6}
caso {"funcion":"doble","args":[-1],"error":"ValueError"}
```

Solo funciones puras con el nombre del módulo. Sin comandos de consola. El filtro limita la sintaxis y el proceso temporal tiene tiempo máximo. No ofrece el aislamiento de una máquina virtual. Usa solo proyectos y código de confianza. El guardado intenta revertir errores de escritura y no garantiza recuperación frente a cortes de alimentación.


Extrae todo en una carpeta nueva. El laboratorio incluye dos repositorios Git sintéticos y una copia de Orchestra. Conserva tus ensayos anteriores por separado.

## Prueba de la web sin cuota

1. En Linux abre la terminal dentro de esta carpeta y ejecuta `python3 suite.py abrir`. En Windows abre `02-Panel.cmd`. Se necesitan Git y Python 3.11 o posterior. Si el navegador no se abre, usa la dirección que aparece en la terminal. Si el puerto 8765 está ocupado se elige otro libre.
2. Entra en Monitor de inicio o en Studio. Pulsa **Mission Control** para volver. El monitor de inicio pertenece a MMO. Las capturas que se abren desde la ficha de cada proyecto conservan el proyecto en el enlace de vuelta.
3. Pulsa **Nueva tarea** en Todos y elige MMO. Pon un título, por ejemplo «Explicar el inventario». Elige el agente y describe qué debe entregar.
4. En **Tareas relacionadas**, busca «apilar» y «retirar». Pulsa cada título. La × elimina una selección. Deja marcada la espera si el encargo depende de que esas dos tareas terminen. El QA requiere tareas terminadas y vigentes.
5. En **Archivos que puede leer**, busca SPEC.md o pega la ruta relativa al repositorio y pulsa el resultado. Puedes elegir varios archivos. Comprueba los criterios y guarda el borrador. El área Más opciones permite añadir dependencias y permisos de escritura. Sin escritura autorizada el agente solo informa.
6. Alternativa rápida. Marca varias tarjetas del mismo proyecto y pulsa **Crear tarea con la selección** o **Crear revisión**.

## Probar Claude desde la web

Necesitas el ejecutable nativo de Claude Code en PATH y una sesión autenticada. Estos envíos consumen cuota. No hace falta abrir las terminales de MMO y Energía para usar esta función.

- Pulsa **Claude · /comandos**. Elige el proyecto y escribe `/borrador Propón dos mejoras para el inventario`. Selecciona SPEC.md. También puedes insertar el texto de un archivo externo de hasta 15 KB. Revisa el contenido antes de pulsar **Enviar a Claude**. El documento externo se incorpora al mensaje, no se copia al repositorio.
- Los accesos /spec, /borrador, /review y /handoff aplican las instrucciones de Orchestra en una consulta de texto aislada. Puedes incluir la respuesta anterior marcando la casilla. No continúan tu terminal, no ejecutan comandos de shell y no escriben el plan. Pulsa **Crear tarea con esta respuesta**, revisa los campos y guarda el borrador. Si la propuesta incluye datos privados, elimínalos antes de guardarla.
- Para ensayar el ejecutor crea una tarjeta nueva sin dependencias, agente explorador, lectura SPEC.md y criterio «Identificar tres restricciones del contrato». Apruébala. Si no entra en la oleada, pulsa **Priorizar**. Pulsa **Ejecutar con Claude** y comprueba el alcance. Al confirmar, el servidor reserva solo esa tarea. Abre **Detalle** para ver el recibo. Una tarjeta ya en cola debe retirarse antes de usar este ejecutor.
- Para T001, T002 y T003 de MMO y Energía, confirma en la web la ejecución de pruebas.py con el ID de la tarea. Claude propone la función y Orchestra la prueba en una carpeta temporal con Python y la batería original identificada por su huella. El filtro restringe el código a funciones simples. El proceso temporal no es una máquina virtual. Usa el laboratorio solo con código de confianza. Solo si pasan los casos y siguen vigentes los permisos se reemplaza el módulo. Si falló en RC5, pulsa Reintentar, acepta el motivo y ejecuta con Claude una sola vez. No se repite automáticamente.
- Las demás tarjetas usan revisión estática, con evidencias declaradas por el modelo.
- Las consultas se ejecutan sin herramientas en una carpeta temporal con texto explícito, hasta 96 KB de archivos UTF-8 del proyecto. No adjuntes secretos. En Configuración · Nivel 0, Privacidad local y Deshabilitar todos bloquean nuevos envíos web a Claude. Una petición ya enviada puede terminar.
- `python3 suite.py informe` y `python3 suite.py estado` recuperan los contadores de las sesiones interactivas locales desde el inicio del laboratorio si la política lo permite. Solo se inspecciona el tramo final de cada historial de estos dos proyectos. Las llamadas web se contabilizan aparte a partir del resultado CLI. Si no hay datos de uso, no se presupone consumo cero.

## Crear varios borradores sin enviar mensajes a Claude

1. Selecciona **MMO → Más → Importar propuesta → Cargar ejemplo de inventario**. El ejemplo viene incluido y deja intactos tus archivos.
2. Revisa las cinco tarjetas. T004 y T005 se pueden preparar en paralelo. T006 necesita ambas y T002. T007 cubre integración y documentación. T008 revisa las cuatro anteriores en modo de solo lectura.
3. En **Revisar y editar** puedes ajustar el título, el agente, los criterios, las dependencias, las referencias y las rutas. Si desmarcas una tarea que necesita otra tarjeta seleccionada, revisa el aviso antes de guardar. Los IDs existentes se conservan. Si coinciden con otra propuesta revisa que sean las tareas correctas.
4. **Crear 5 borradores** guarda el lote en una sola operación local. No inicia trabajos. Aprueba primero las tareas de las que dependen las demás. El QA espera a que sus fuentes terminen y estén vigentes.
5. Con tus propias respuestas puedes pulsar **Crear varios borradores** debajo de la respuesta en la ventana de Claude, pegar Markdown o abrir un archivo en Importar propuesta.

El lector interpreta secciones como `### T004 · Título`, líneas con etiquetas Depende de, Referencias, Agente, Lectura, Escritura, Aceptación y Pruebas. Para rutas usa comillas invertidas. También admite tablas de resumen de tres columnas con tarea, dependencias y agente, en ese orden. Una tarea que combina documentación y revisión con escrituras se puede desdoblar en dos. Comprueba la vista previa, especialmente las rutas sugeridas. Los textos libres pueden requerir edición.

El formato JSON acepta una lista o un objeto con una lista `tasks`. Cada tarjeta admite id, title, acceptance, agent, reads, writes, checks, depends y references. Los cinco últimos son listas de texto. Hasta 40 tarjetas por operación. La importación no concede permisos al modelo. El ejecutor web admite hasta ocho archivos de escritura por tarjeta.
