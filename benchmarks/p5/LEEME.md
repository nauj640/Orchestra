# Orchestra 2.6.0-rc.6 · Prueba local

## Proyecto real y panel

Descomprime el ZIP en Documentos. En otra terminal, desde la raíz del proyecto que contiene .ai/tareas.json, ejecuta:

    python3 ~/Documentos/Orchestra-P5-RC6/panel_local.py

Abre http://127.0.0.1:8766. No hace falta cerrar el monitor anterior. El lanzador muestra la raíz seleccionada y desactiva la consulta Git para aislar posibles demoras. Para otro puerto usa --port 8767. Detén el servidor con Ctrl+C. El panel no consume cuota del modelo. Las instantáneas HTML, GitHub Pages y Projects no sincronizan con el servidor.

El panel consulta el plan cada dos segundos mientras la pestaña es visible. Si una petición se atasca, se cancela tras 12 s y el monitor lo reintenta. Al volver a la pestaña se actualiza. Revisa los filtros y comprueba la hora de lectura. RUNNING representa una reserva, nunca un porcentaje inventado. Un subagente lanzado por fuera de Orchestra puede trabajar sin reserva. No relances trabajo pendiente sin verificar si sigue activo.

Para incorporar los hooks en una sesión nueva de Claude Code, desde la raíz del proyecto y cuando haya terminado el trabajo actual, usa una única copia del plugin. Si ya tienes Orchestra instalado y activo, evita cargar dos versiones. Con el plugin anterior inactivo:

    claude --plugin-dir "$HOME/Documentos/Orchestra-P5-RC6/plugins/rc6"

Los hooks nuevos usan python3 y necesitan permisos de ejecución de hooks. Registran localmente inicio y fin por rol en .ai/orchestra-live con nombres de archivo derivados de hashes, sin copiar prompts ni respuestas. El monitor ignora señales de inicio de más de 4 horas y de fin de más de un minuto. Una señal no identifica una tarea concreta. Si no hay reserva del mismo rol aparece un aviso. El coordinador debe registrar dispatch antes de delegar y cerrar con evidencia. Los eventos anteriores al inicio de RC6 no se reconstruyen. No publiques los archivos locales .ai.

## Flujo y comparador

La automatización requiere auto_flow=true en la política, un plan aprobado y comandos exactos autorizados en complete_checks y direct_checks. El laboratorio ya está configurado. No copies su política en proyectos reales. Consulta fuente/global/skills/orquestar/FORMAT.md antes de activarlo. prepare y advance no generan código ni aprueban al revisor.

Pruebas simuladas sin cuota:

    python3 -m unittest test_runner test_lecturas test_diagnostico

Comparación real opcional desde la carpeta descomprimida:

    python3 comparar.py --caso rc6

G usa RC5, H usa RC6. El modo --restricted se usa solo si la ayuda local lo anuncia. Se comprueba igualmente que los plugins y MCP coincidan. Sin garantía de aislamiento de plugins internos. La prueba ejecuta código generado en un laboratorio local, sin aislamiento del sistema operativo. Escribe SI solo si aceptas el consumo. Presupuesto orientativo agregado de 3 USD, puede superarse. Revisa resultados/RESULTADOS_ORCHESTRA.md antes de compartirlo y conserva las trazas en privado. Una sola ronda es exploratoria. --carga ampliada prueba ocho tareas, --repeticiones 2 alterna el orden y duplica el presupuesto.

## Móvil

Para Claude Projects conserva ORCHESTRA-PROJECTS.txt y la instrucción del proyecto. Invoca «Orchestra, inicia» y «Orchestra, abre el panel H». La versión de skill con activación manual está en fuente/projects/orchestra-projects/SKILL.md. No se requiere para el uso con TXT.

## Resultado de la prueba básica del 18 de diciembre de 2026

Claude Code 2.1.351 con Sonnet y esfuerzo medio. La primera ronda quedó incompleta. En la segunda, G y H completaron 5 tareas y 15 pruebas con revisión independiente y sin reintentos. H utilizó prepare, dos advance y finalize.

| Medición | G (RC5) | H (RC6) |
| --- | ---: | ---: |
| Entrada nueva + salida | 6152 | 5613 |
| Escritura de caché | 34421 | 22653 |
| Lectura de caché | 243864 | 262117 |
| Turnos | 23 | 20 |
| USD estimados | 0.212604 | 0.167820 |

### Registro de ambas rondas

Totales de Claude Code por ejecución sobre una carga sintética básica, en orden G → H. Los costes son estimaciones del CLI en USD, sin equivalencia directa con la factura o la cuota de una suscripción.

| Ronda | Caso | Tareas | Pruebas | Entrada nueva | Salida | Caché leída | Caché escrita | Turnos | Segundos | USD estimados |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | RC5 | 5/5 | 15/15 | 36 | 6983 | 317171 | 31765 | 23 | 49,26 | 0,2111066 |
| 1 | RC6 | 0/5 | sin ejecutar | 2 | 84 | 7680 | 10201 | 2 | 3,08 | 0,0424160 |
| 2 | RC5 | 5/5 | 15/15 | 28 | 6124 | 243864 | 34421 | 23 | 41,57 | 0,2126039 |
| 2 | RC6 | 5/5 | 15/15 | 28 | 5585 | 262117 | 22653 | 20 | 38,25 | 0,1678202 |

La primera ejecución de RC6 se interrumpió por el límite de cinco horas. Se excluye esa pareja del cálculo. En la segunda ronda la entrada nueva más la salida bajó un 8,8 % y el coste estimado bajó un 21,1 %. Al incluir también ambas categorías de caché, el volumen contabilizado subió de 284437 a 290383 tokens (+2,1 %). Las lecturas reutilizan contexto y cada categoría tiene un precio distinto. Estas observaciones no determinan el ahorro en proyectos reales.

En ambas rondas solo RC5 cargó cc-plugin-easel. El orden fue fijo y el estado de caché del proveedor pudo variar. El resultado funcional es válido. Queda pendiente medir el ahorro con plugins y servidores MCP idénticos. Para invertir el orden desde el ZIP completo usa `python3 comparar.py --caso rc6 --orden inverso`. Comprueba la equivalencia en el informe antes de atribuir las diferencias a RC6. El repositorio excluye las copias de plugins del laboratorio.
