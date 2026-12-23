# Validación de 2.9.0-rc.8 · 23 de diciembre de 2026

Linux, Python 3.13.18, Node 22, Claude Code 2.1.357 (haiku). Proveedores externos con claves de planes gratuitos, cargadas solo en el entorno del proceso. Datos sintéticos. Cada cifra es una muestra y no demuestra ahorro general.

## Pruebas deterministas

311 pruebas Python correctas y 1 omitida; 10 suites JavaScript correctas. CI usa Python 3.11 y 3.12 y Windows: no se ha ejecutado para esta versión.

## Claude Code real

- Mission Control en Chromium, proyecto desechable: tarjeta completada, diff visible y código entregado correcto en 6 casos propios. La revisión `-R1` conservó su diff aparte.
- Laboratorio de bucles: recorrido completo aprobado y detenido en la aprobación humana.
- Antes de esas pasadas fallaron varias ejecuciones. Cada causa está corregida y con prueba, salvo la del JSON, que depende del modelo (4 de 4 respuestas válidas tras la corrección).

| Fallo observado | Salida gastada sin entrega (tokens) |
| --- | --- |
| Rechazo por creer que no podía escribir | 1996 |
| `files` como lista en lugar de contenido | 1880 |
| Hallazgo de QA con el ID de la propia revisión | 3899 |
| JSON de QA mal formado | 1083 |

## P2

| Energía, 18 casos | A · Claude | B · Gemini, Groq y QA Claude |
| --- | --- | --- |
| Resultado | Completo, QA aprobada | Completo, QA aprobada |
| Entrada + salida de Claude | 3616 | 1343 (−62,86 %) |
| Entrada + salida de todos los modelos | 3616 | 2535 |
| Caché leída / escrita por Claude | 13479 / 6196 | 2285 / 2258 |
| Segundos de solicitudes | 20,84 | 13,61 |

La tabla excluye el control sin skill. MMO: la ruta A se completó (15/15). La ruta B no llegó a completarse en tres intentos: HTTP 503 de Gemini, fallo de casos en T002 (Groq) y en T003 (Gemini). Energía B falló antes dos veces por HTTP 503 y por tiempo agotado. P2 no reintenta.

## Batería de 10 ejercicios

| Motor | Aciertos |
| --- | --- |
| Claude haiku | 10 |
| Gemini gemini-3.1-flash-lite | 8 |
| Groq openai/gpt-oss-20b | 8 |
| OpenRouter openrouter/free | Sin nota: respuesta truncada |

## Capa 0

Registro sintético de 9962 caracteres con tres incidencias. Groq devolvió 2477 caracteres y Gemini 1061, ambos con las tres. La segunda llamada salió de caché. Se corrigió antes un HTTP 403 de Groq causado por el agente por defecto de Python.

## Nota sobre la red

El entorno de prueba exige un proxy. Orchestra lo ignora a propósito en las llamadas con claves, así que se usó un túnel TLS solo en el lanzador de pruebas. El código del producto no cambia en eso. Quien necesite proxy corporativo no podrá usar proveedores externos.
