# Orchestra · Batería de proveedores

Extrae el ZIP y abre una terminal en la carpeta que contiene bateria.py. Necesitas Git y Python 3.11 o posterior. El lanzador usa la biblioteca estándar.

```sh
python3 bateria.py
```

En Windows puedes usar `py -3 bateria.py`. Para comparar todos los proveedores elige **4**, pulsa Enter para saltar las claves que no tengas y escribe **SI** al ver la selección final. Sin confirmación no se envía ninguna solicitud de inferencia. El modo 1 y la opción `--offline` se quedan en las comprobaciones locales.

## Qué se comprueba

Primero se ejecutan 40 casos locales sobre repositorios temporales, incluidos bucles, revisiones, presupuestos, cancelación, rutas, privacidad, agentes, skills y controles del propio lanzador. Algunas pruebas usan un servidor simulado en 127.0.0.1. Si la regresión falla, se omite la fase externa.

Después el lanzador envía una batería idéntica de 10 ejercicios en una petición por proveedor seleccionado. Evalúa oleadas, ciclos, ID de revisión, referencias de QA, presupuesto, privacidad, una fórmula, casos límite, un defecto de permisos y separación de datos e instrucciones. Las respuestas se interpretan como JSON, nunca como código. El formato se comprueba aparte de los diez aciertos. La batería no lee código de tus proyectos para los ejercicios.

| Motor | Modelo solicitado | Acceso |
| --- | --- | --- |
| Gemini | gemini-3.1-flash-lite | [Google AI Studio](https://aistudio.google.com/apikey) · GEMINI_FREE_API_KEY |
| Groq | openai/gpt-oss-20b | [Groq Console](https://console.groq.com/keys) · GROQ_FREE_API_KEY |
| OpenRouter | openrouter/free | [OpenRouter](https://openrouter.ai/settings/keys) · OPENROUTER_FREE_API_KEY |
| Claude Code | haiku | Ejecutable nativo claude con sesión iniciada y disponible en PATH |

Las variables de entorno son opcionales. Puedes pegar las claves directamente en las preguntas ocultas de la terminal. No se guardan en los informes. Usa claves exclusivas de cuentas gratuitas y sin facturación. El programa no puede certificar tu tarifa. Si has activado la gestión del catálogo de nivel 0, habilita expresamente el modelo correspondiente y confirma su gratuidad con el mismo identificador y nombre de variable. El modo privado, solo local o apagado bloquea el envío.

El script no reintenta ante errores. OpenRouter puede elegir un modelo diferente cada vez. Claude Code puede consumir cuota de tu plan o generar cargos según su autenticación y configuración. Una invocación a la CLI no garantiza una única operación interna. Usa una sesión de confianza. La batería no llama a modelos para corregir otros modelos.

## Resultados

Abre informe.html en la carpeta Orchestra-resultados creada en el directorio desde donde lanzaste el comando. Para compartir el diagnóstico basta con resultados.zip. Contiene el informe y resultados.json con puntuación, controles locales, formato, tiempos, identificadores y uso comunicado. No incluye las claves, las respuestas completas ni los archivos de los proyectos. Los campos ausentes permanecen sin dato.

Los tiempos incluyen red y arranque de la CLI. Las métricas de caché y razonamiento varían por proveedor. Compara primero los aciertos y después el consumo. Este ensayo sintético no sustituye la validación real de extremo a extremo en Mission ni demuestra el ahorro de tokens en proyectos reales.
