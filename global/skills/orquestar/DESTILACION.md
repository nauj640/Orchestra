# Destilación multiproveedor 2.1

Usa solo cuando la reducción de contexto compense. RTK y filtros deterministas primero. No se ejecutan comandos de los archivos ni se habilitan herramientas de los modelos.

## Flujo y política

1. Validar rutas autorizadas relativas al repositorio, archivos de texto, ausencia de enlaces simbólicos y patrones sensibles, presupuesto global. No se trunca ni recurre en carpetas.
2. Consultar caché de cualquier proveedor elegible, siguiendo orden de política.
3. Intentar cada proveedor elegible una sola vez. Si responde con error de red, cuota, respuesta truncada/bloqueada o formato inválido, continuar. El timeout por solicitud es de red/socket (no plazo global estricto). No esperar minutos por una cuota ni cambiar a plan de pago.
4. Si todo falla, el script termina con código 2. El coordinador puede usar filtrado determinista o Haiku con permiso. RTK y Haiku NO son llamadas del script.

La política reside en .ai/politica.json (modelo V2 "provider" singular aún aceptado). Los providers se ordenan y pueden quitarse. Limita max_chars por proveedor (aproximación por caracteres, no tokenización exacta). La cuota real y la ventana del modelo dependen de la cuenta y servidor. Si excede presupuesto, omite proveedor sin truncar. Es posible que un backend rechace por contexto incluso con el límite de caracteres.

## Locales

- Ollama: modelo local descargado, servidor en 127.0.0.1:11434. Ejemplo: `ollama pull qwen2.5-coder:7b`. No usar modelos que deleguen a nube.
- llama.cpp: GGUF local y servidor con alias igual al de la política, p. ej. `llama-server -m modelo.gguf --host 127.0.0.1 --port 9931 --alias distilador -c 8192`. Ajusta el contexto al equipo y reduce el presupuesto de entrada si es necesario.
- LM Studio: descarga modelo, levanta servidor local en 127.0.0.1:1234 y configura su identificador real en provider_options.lmstudio.model. Si no tiene modelo configurado se omite.
- Elige los motores que ya uses; no tienes que instalar los tres. No se arrancan ni instalan servicios automáticamente. El script limita destinos locales a loopback, pero debes comprobar que esos servicios estén configurados para inferencia realmente local (sin proxy, nube ni herramientas remotas).

## Externos (opcionales)

No se habilitan automáticamente. Tres condiciones para hacer una llamada:
1. .ai/politica.json tiene allow_external=true y el proveedor seleccionado en providers.
2. El proveedor tiene free_account_confirmed=true, model configurado y su clave dedicada en variable de entorno GROQ_FREE_API_KEY o GEMINI_FREE_API_KEY.
3. El usuario autoriza explícitamente los archivos concretos para ese proveedor (si se permite una cadena externa, debe autorizarla entera). Solo entonces usar --allow-external en esa ejecución.

**Importante:** free_tier_only=true impide modo de pago en el cliente, pero una API key no permite detectar de forma fiable la facturación de la cuenta. free_account_confirmed es una declaración del usuario, no una verificación del proveedor. Emplea cuenta/proyecto efectivamente gratuito, sin facturación habilitada o con controles que impidan cargos, y comprueba límites y términos antes de confirmar. Si no puedes asegurar gratuidad, no habilites el proveedor. No uses claves de suscripciones de pago por error. Al recibir HTTP 429 se sigue al siguiente proveedor autorizado; no se amplía cuota ni se compra nada. No se hace búsqueda web, grounding, tool calls ni cargas de archivos a terceros; se envía el texto de los archivos seleccionados como prompt.

- Groq: https://console.groq.com/docs/rate-limits y /docs/your-data; modelo configurable (ejemplo openai/gpt-oss-20b).
- Gemini: https://ai.google.dev/gemini-api/docs/pricing y https://ai.google.dev/gemini-api/docs/terms; elige un modelo vigente con cuota gratuita en tu cuenta e introduce su ID sin prefijo models/. Por defecto se omite hasta configurar modelo. La cuota gratuita puede tener condiciones diferentes de uso de datos; revísalas.
- Claves en variables de entorno, nunca en política, comandos, cache o handoff. No se imprime el cuerpo de errores HTTP. HTTP de localhost y HTTPS fijo de cada API; sin redirecciones ni proxies. Para repositorios corporativos sin permiso, mantener allow_external=false. La expresión regular de secretos NO garantiza anonimización ni detecta toda información confidencial.

## Caché

Las solicitudes simultáneas con el mismo material, opciones y secuencia de proveedores elegibles comparten un bloqueo local y comprueban de nuevo la caché antes de llamar a un modelo. Si la primera termina correctamente y guarda el resumen, las demás lo reutilizan. Si falla, no se guarda un resultado negativo: otra solicitud puede intentarlo. El bloqueo espera como máximo la suma de timeouts configurados de los candidatos más 5 segundos; si vence, termina sin lanzar una llamada duplicada. Solicitudes distintas o con --no-cache no comparten este bloqueo. Los archivos .ai/contexto/locks/*.lock son marcadores vacíos persistentes; solo límpialos cuando no haya ninguna destilación activa. No contienen material ni credenciales.


Persistente por proyecto en .ai/contexto/cache, con SHA-256 del material normalizado (rutas, líneas, texto), proveedor, modelo, opciones, prompt, versión de formato y cache_revision. No guarda prompt/archivos originales ni API keys; sí guarda resúmenes (potencialmente sensibles). Acierto evita llamadas, incluso tras reiniciar. TTL predeterminado 7 días; no se reutilizan resúmenes expirados, corruptos u obtenidos de proveedores no autorizados. No elimina automáticamente cache vencida: limpia el directorio manualmente si lo necesitas. Cambia cache_revision al cambiar pesos/modelos detrás de un mismo alias; el hash no puede detectar actualizaciones remotas de modelos. Usa --no-cache para no leer ni escribir caché. Los resúmenes siguen guardándose en .ai/contexto; protégelos por permisos del sistema (en Windows revisa ACL). El directorio está excluido por el .ai/.gitignore suministrado; comprueba el tuyo si has personalizado la plantilla. No subas resúmenes ni caché a git.

Ejemplo:
```bash
python "/ruta/a/orquestar/destilar-gratis.py" --file backend/contracts.py --file logs/test.log
# Solo si todo lo anterior está autorizado:
python "/ruta/a/orquestar/destilar-gratis.py" --file backend/contracts.py --allow-external
```
La salida JSON contiene path, provider, cache_hit. El resumen se marca "no verificado" y debe contrastarse con el original en seguridad, arquitectura y cálculos.
