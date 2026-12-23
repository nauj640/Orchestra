# Medición de 2.10.0-rc.1 · 23 de diciembre de 2026

Linux, Claude Code 2.1.357, modelos Haiku y Sonnet (los que la CLI usaba ese día con esos alias), peticiones reales a través del ejecutor web de Mission Control, con proyectos desechables y datos inventados. No es una comparación sobre un proyecto real ni cambia `comparative_tokens` en `release-status.json`.

## Antes y después

Cinco tareas pequeñas: crear un archivo, cambiar una condición en un archivo largo, añadir una función a un archivo corto, revisar código con un fallo y revisar código correcto. «Antes» es 2.9.0. Se comprobó cada resultado: el código ejecutando aserciones y la revisión por su veredicto. Haiku, 3 repeticiones por tarea; Sonnet, 2 antes y 3 después. Las cifras son medias por tarea; la entrada suma entrada nueva y caché leída y escrita.

| Modelo | Versión | Aciertos | Entrada | Salida | Coste estimado (USD) | Segundos |
| --- | --- | --- | --- | --- | --- | --- |
| Haiku | 2.9.0 | 15/15 | 5.627 | 2.605 | 0,0023 | 11,0 |
| Haiku | 2.10.0 | 14/15 | 3.200 | 1.298 | 0,0009 | 6,5 |
| Sonnet | 2.9.0 | 10/10 | 5.430 | 1.540 | 0,0346 | 9,3 |
| Sonnet | 2.10.0 | 15/15 | 3.178 | 564 | 0,0101 | 4,4 |

- El fallo de Haiku fue una revisión sin veredicto por tarea. El esquema lo exige desde entonces; después pasaron 8 de 8 revisiones con cada modelo.
- En el archivo largo, la salida bajó de 6.405 a 1.523 tokens (Haiku) y de 4.781 a 766 (Sonnet).
- El coste depende de la caché y las peticiones se hicieron seguidas. Cobrando toda la entrada como caché escrita, el ahorro sería del 47 % (Haiku) y del 51 % (Sonnet), no del 60 % y 71 %.
- La versión no cambia modelos ni esfuerzo. Se probó `--effort low` y usar Haiku y Sonnet en más sitios; se retiró para no arriesgar calidad.

## Archivo grande

El mismo cambio de una condición en un archivo de 62 KB, solo con Haiku y 3 repeticiones por versión.

| Versión | Aciertos | Entrada | Salida | Segundos | Coste estimado (USD) |
| --- | --- | --- | --- | --- | --- |
| 2.9.0 | 2/3 | 37.409 | 36.300 | 104 | 0,026 |
| 2.10.0 | 3/3 | 35.116 | 1.100–1.500 | 5–7 | 0,001–0,008 |

La salida, el tiempo y el coste de 2.9.0 son los de sus dos aciertos; en el tercer intento el modelo rechazó devolver el archivo entero. El coste más alto de 2.10.0 es el de la petición sin caché. La entrada casi no cambia porque el archivo se sigue enviando entero: en archivos grandes es ahora la mayor parte del coste.

## Respuesta con esquema

- Añade unos 650 tokens de entrada por petición.
- Sin describir el campo `ok`, Sonnet rechazaba trabajo correcto porque no lo había ejecutado: acertó 5 de 8 en la tarea corta. Con el campo descrito acertó 54 de 56 tareas de escritura, frente a 34 de 34 sin esquema. La muestra no permite saber si queda diferencia.
- Tarea de dos archivos: Haiku 8/8 con esquema y 6/8 sin él (dos respuestas con formato inválido); Sonnet 6/6 en ambos.
- Los formatos de pruebas locales y de reemplazos en varios archivos solo se comprobaron con una petición por modelo.

## Sin medir

Proyectos reales, tareas grandes, reintentos, chat, piloto con modelos locales, el modo de pruebas Python dentro de Mission Control, Opus y las órdenes del plugin.
