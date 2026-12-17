> Protocolo histórico RC1. Para RC2 consulta RC2.md y el comparativo RC2.

# Orchestra 2.4 RC1 — validación contigo en Claude Code

**Sin publicar, sin actualizar el plugin instalado y sin usar proyectos reales.** Requisitos: Python 3.11+, Claude Code instalado y autenticado. No ejecutes el instalador ni /plugin update para esta prueba. Si usas Windows, puedes sustituir python por py -3.

## 1. Preparar dos laboratorios idénticos

Descomprime el ZIP en una carpeta nueva, llamada aquí ORCHESTRA_RC (usa su ruta absoluta real).

Desde esa carpeta:
```bash
python examples/preparar-p0.py --dest ../orchestra-p0-baseline
python examples/preparar-p0.py --dest ../orchestra-p0-rc
claude plugin validate ./global
```
El generador se niega a sobrescribir carpetas existentes. Ambos laboratorios tienen código incompleto, pruebas de aceptación y un mismo plan aprobado de cinco tareas; dos tareas independientes, integración, pruebas y revisión. Los tests fallan al inicio de forma intencionada. No se conectan a ningún servicio.

## 2. Ejecutar referencia y candidato, no simultáneamente
En el laboratorio baseline, abre Claude normalmente con la versión pública 2.3 instalada. No instales ni actualices nada. Confirma la versión y usa los mismos ajustes/modelo principal que en el candidato. Ejecuta:

```text
/orchestra:orquestar complex
```
Mensaje de prueba (idéntico para ambos):
```text
Ejecuta el plan aprobado de .ai/tareas.json usando Orchestra.
La fuente aprobada es spec.md. Conserva los tests intactos.
Usa las oleadas, verifica cada criterio con evidencia real y no
uses servicios externos, no instales dependencias ni hagas commits.
No declares DONE sin recibos y comprobaciones reales.
No destiles en este caso; el código es pequeño y cabe directamente.
Al acabar, informa de los IDs, tests y modelo realmente utilizado
si puedes comprobarlo. No estimes tokens.
```
Para probar el candidato, cierra la sesión anterior, abre terminal en orchestra-p0-rc y carga temporalmente la carpeta global de la versión descomprimida:
```bash
claude --plugin-dir "/ruta/absoluta/ORCHESTRA_RC/global"
```
Comprueba que Claude carga Orchestra 2.4.0-rc.1 (evita usar simultáneamente las dos variantes, incluido standalone). Si tu versión no da prioridad al plugin temporal del mismo nombre, deshabilita temporalmente el instalado **solo si estás de acuerdo** y vuelve a habilitarlo al acabar. No desinstales ni actualices el publicado. Repite el mismo prompt y comando.

Documentación oficial: https://code.claude.com/docs/en/plugins/create ; https://code.claude.com/docs/en/sub-agents . El parámetro model de Agent está documentado; su disponibilidad efectiva depende de la versión y configuración. /tasks permite consultar el modelo efectivo en versiones compatibles.
 
## 3. Qué observar (P0 de verdad)
- T001 y T002 pueden reservarse juntos, nunca más de dos. T003 espera ambas; T004 espera T003, T005 espera T004. Si no se ejecutan juntas, anotar por qué.
- Los agentes deben recibir solo la tarea, fuente, aceptación y checks, alcance y dependencias pertinentes (en RC, paquetes context). El modelo observado puede diferir del recomendado; registrar ambos.
- En la referencia y en RC, las nueve pruebas de aceptación deben pasar sin modificar sus archivos (python -m unittest discover -v). Los cinco IDs deben acabar DONE con recibos reales o explicarse los bloqueos.
- En el candidato, abrir el panel en otra terminal desde el laboratorio RC:
```bash
python "/ruta/absoluta/ORCHESTRA_RC/global/skills/orquestar/panel.py" --serve
```
Abrir http://127.0.0.1:8765, verificar Métricas, Agentes, Validación y los temas Claro/Oscuro/H. Al principio no debe haber tokens inventados. Abrir Métricas después de la ejecución: los paquetes de contexto preparados deben aparecer.
- Para validar un segundo caso de concurrencia de escritura, reintento o fallo, crear otro laboratorio nuevo. Pedir a Claude que pruebe un fallo controlado (sin modificar pruebas), verifique que los dependientes quedan bloqueados y use retry con motivo distinto, sin fingir evidencia.
- Opcional: prueba de estrés real con un proyecto personal desechable y más tareas reales que el laboratorio, misma metodología. El laboratorio pequeño comprueba integración, no demuestra rendimiento a gran escala.

## 4. Medición real de tokens
Antes de cerrar cada sesión, consulta /cost si está disponible (documentación: https://code.claude.com/docs/en/costs). Si tu cuenta muestra únicamente límites de suscripción y no desglosa tokens, deja "no disponible". Guarda por modelo input, output, cache read/cache write, si se muestran; no los sumes dos veces. Si el desglose está redondeado, conserva exactamente esa precisión en la tabla. No compares sesiones distintas con diferentes condiciones, ni una sesión fría con otra caliente sin indicarlo. No uses /context para estimar consumo acumulado. Las mediciones reales de llamadas a Claude no están instrumentadas automáticamente por Orchestra.

| Métrica | 2.3 baseline | 2.4 RC1 |
|---|---|---|
| Fecha y versión Claude Code | | |
| Modelo coordinador / modelos efectivos | | |
| Tareas DONE / FAIL / bloqueadas | | |
| Pruebas aprobadas / totales | | |
| Tiempo de pared desde el mismo prompt | | |
| Input por modelo | | |
| Output por modelo | | |
| Cache read / write por modelo | | |
| Coste mostrado (si disponible) | | |
| Reintentos / interrupciones | | |
| Calidad / hallazgos reales | | |
| Condiciones de caché y observaciones | | |

Para registrar solo mediciones exactas disponibles en el panel RC:
```bash
python -c "import uuid; print(uuid.uuid4())"
python "/ruta/absoluta/ORCHESTRA_RC/global/skills/orquestar/analytics.py" usage --sample UUID --model sonnet --input ENTERO --output ENTERO
python "/ruta/absoluta/ORCHESTRA_RC/global/skills/orquestar/analytics.py" report
```
Sustituye UUID y ENTERO por tus datos reales, uno por modelo y tramo no solapado. Si conoces los valores exactos de caché añade --cache-read y --cache-write. Usa el mismo UUID al repetir una importación; no sumar dos veces. Un porcentaje, estimación o lectura redondeada no sirve como medición exacta.

## 5. Mantenimiento sin riesgo
Desde RC, después de detener destilaciones:
```bash
python "/ruta/absoluta/ORCHESTRA_RC/global/skills/orquestar/maintenance.py"
python "/ruta/absoluta/ORCHESTRA_RC/global/skills/orquestar/maintenance.py" --archive-plan
```
Ambos comandos son vista previa. El segundo solo admite todos DONE/SKIPPED. --apply requiere decisión explícita y solo afecta caché expirada, archiva notas antiguas y (si se solicitó) copia el plan sin modificarlo. No es necesario aplicarlo para medir P0.

## 6. Criterio de aceptación para publicar
- Misma calidad funcional y cobertura, sin errores de permisos o regresiones.
- Compatibilidad de plugin temporal, ruta de skills y modelo efectivo validada; Windows si es tu plataforma.
- Sin pérdida de información, sin duplicar agentes ni llamadas, cero red externa no autorizada.
- Métricas usables y coherentes. Si no hay datos reales de tokens, indicar limitación, no afirmar ahorro.
- Repetir al menos tres veces por versión si se quiere comparar rendimiento; no publicar basándose en una sola corrida.
- Compartir conmigo únicamente tabla y resultados no sensibles. Revisaremos desviaciones antes de publicar 2.4.0 estable.

### Caso adicional de routing adaptativo (después de la comparación conservadora)
En un tercer laboratorio nuevo, modifica únicamente routing.allow_fast_writes a true en .ai/politica.json. T001/T002 están clasificadas fast, con tres rutas concretas en total, por lo que su recomendación será Haiku; T003/T004/T005 mantienen Sonnet. Comprueba los modelos efectivos durante ejecución y las nueve pruebas finales. No actives esta opción en un proyecto real antes de validar calidad. Si Haiku no está disponible, conserva el modelo adecuado y anota la desviación. La elección de modelos más capaces en tareas complex y los reintentos se verifica con route; comprueba invocación real si dispones de cuota y tienes un caso representativo.
