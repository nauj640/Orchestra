# Orchestra 2.9.0-rc.3 · Laboratorio de bucles

Con Python 3.11 o 3.12 y Git, descomprime el código completo y abre una terminal en la carpeta que contiene scripts. En Windows puedes sustituir python3 por py -3.12. No hace falta actualizar el plugin.

## P0 · Verificar sin gastar cuota

```sh
python3 scripts/lab29.py tests
python3 scripts/lab29.py panel
```

La primera orden ejecuta la batería de regresión. La segunda crea un perfil y un repositorio Git nuevos en una carpeta temporal. Abre la dirección que imprime la consola. El panel del laboratorio simulado solo permite ejecutar el bucle y cancelarlo por la API de ejecución. Los botones y avisos generales del panel se mantienen. El simulador produce datos sintéticos, incluidos los tokens.

1. Abre **SIMULACIÓN · sin IA** y busca T015. Pulsa **Repetir tramo**.
2. Introduce tu nombre y pide «Saludar a Ana». Autoriza la simulación.
3. Observa el rechazo en T014-R1 y la aparición de T003-R2. El segundo QA debe superar la revisión. Comprueba el archivo saludo.md en la carpeta Proyecto del laboratorio.
4. Comprueba que T003 conserva el recibo inicial y que T015 sigue pendiente. **Aprobar paso** la habilita. No ejecuta la tarjeta ni hace push o merge.
5. Detén el servidor con Ctrl+C. Cada inicio crea una carpeta distinta y conserva la anterior para inspección. No uses proyectos reales dentro del laboratorio.

| Grupo | Resultado que se comprueba |
| --- | --- |
| Historial y ramas | Nuevos ID, dependencias y referencias QA actualizadas. Las tareas anteriores y la rama lateral conservan sus datos. |
| Decisiones | Cero, una y varias rondas. QA limpio, con observaciones o rechazado. Una aprobación previa se vuelve a pedir. |
| Límites | Parada por tiempo, rondas, consumo observado, métricas ausentes o rechazo repetido. |
| Permisos | Modo manual, privacidad, falta de confirmación, modelo o alcance cambiado. |
| Operación | Pausa, reanudación, cancelación, fallo técnico y guardado en Studio. |

## Configurar otro circuito

En Workflow Studio selecciona la tarea que debe esperar. En **Antes de ejecutar** elige el antecesor al que quieres volver. En Mission también puedes usar **Exigir aprobación**. Configura límites y el modo.

| Modo | Comportamiento |
| --- | --- |
| Solo origen | Crea un borrador de una tarjeta. |
| Repetir tramo | Ejecuta el recorrido una vez. Espera al responsable. |
| Repetir si QA rechaza | Un rechazo explícito solicita otra ronda. La aprobación final es humana. |
| Habilitar si aprueba | Igual que el anterior. Un QA limpio habilita el siguiente paso sin ejecutarlo. Las observaciones requieren revisión humana. |

Selecciona autonomía **Automático** y autoriza **Repetir tramo** en la tarjeta de espera. Se necesita un resultado previo. En los dos últimos modos el tramo debe terminar en un único code-reviewer directamente anterior a la espera. El primer inicio siempre es explícito. Las rondas siguientes autorizadas se generan sin pedir al modelo que elija el recorrido.

Se copian hasta 40 tareas entre el origen y la espera, en orden de dependencias, una ejecución cada vez. Las ramas externas se reutilizan. Se conservan las tarjetas y sus recibos. Los archivos autorizados pueden cambiar, así que guarda sus versiones en Git. Las aprobaciones intermedias vuelven a pedirse. Cada rechazo se compara con los anteriores por texto normalizado. Una reformulación puede escapar a esta comprobación.

El permiso de continuar reside en el servidor. Cancelar o reiniciar evita nuevos inicios automáticos. La cancelación no interrumpe por sí sola el trabajo en curso. Las tarjetas pendientes quedan para revisión manual. Los límites de tiempo y tokens se revisan antes de lanzar otra tarea. Cero tokens significa sin techo. Se suma entrada y salida observadas, sin estimar caché ni importe. Una petición ya enviada puede exceder el límite. Deja desmarcada la excepción para detenerte si faltan métricas.

## P1 · Validación opcional con Claude Code real

```sh
python3 scripts/lab29.py real
```

Este modo usa la sesión de Claude Code del equipo. La orden abre un laboratorio nuevo. Autorizar el tramo puede consumir cuota en hasta seis ejecuciones. Los datos iniciales son de ejemplo. El modelo real podría aprobar en la primera ronda. Guarda la versión de Claude, el commit de Orchestra, la política y los recibos de las nuevas tarjetas de Proyecto/.ai/tareas.json, sin claves ni datos privados. Comprueba el contenido de los archivos y repite en otro laboratorio limpio. No cuentes los recibos iniciales ni las simulaciones como evidencia real.

La ejecución automática se limita a Claude Code en tareas web compatibles. Usa ejecución individual para rutas personalizadas, especialistas, skills de Studio y contratos específicos. La comparación de calidad y tokens entre proveedores queda pendiente de una prueba equivalente.
