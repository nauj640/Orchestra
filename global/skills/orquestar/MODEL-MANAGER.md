# Nivel 0 · Model Manager (Orchestra Lab RC2)

## Abrir
- Windows: doble clic en `02-Panel.cmd`; abre la dirección indicada por la terminal.
- Linux: desde la carpeta que contiene `suite.py`, ejecuta `python3 suite.py panel`. Abre la dirección indicada.
- Dentro de Mission Control, botón **Configuración · Nivel 0** en la cabecera.

No hace falta instalar Claude, Node ni ningún proveedor para editar la configuración.

## Qué probar
1. Selecciona un modelo y despliega la ficha. Las URLs del proveedor, modelo y API son independientes. Los botones Abrir fuente solo abren enlaces HTTPS por acción del usuario.
2. Duplica un modelo para dar de alta otra versión del mismo proveedor. También puedes pulsar Agregar modelo y seleccionar el adaptador. Cambia nombre e ID, autor y procedencia. Los modelos nuevos están inactivos hasta habilitarlos. Guarda el catálogo.
3. Ordena con las flechas, habilita o deshabilita con la casilla y guarda. Reinicia el panel para comprobar persistencia.
4. Pulsa Deshabilitar todos ahora. Solo afecta al Nivel 0, no detiene Claude Code ni cancela solicitudes que ya se enviaron. Para restaurar, selecciona Normal y pulsa Aplicar modo. En Privacidad solo se permite inferencia local; FreeLLMAPI se considera externo.
5. Para los dos repositorios de prueba, el catálogo reside en `.local/level0-models.json`. El perfil se comparte entre panel y procesos iniciados por `suite.py`; una sesión Claude externa necesita la misma variable ORCHESTRA_HOME explícita. No copiar claves al JSON.

Aplicar modo sin haber guardado el catálogo conserva las opciones legacy. Guardar catálogo activa las opciones de modelos globales. Las políticas por proyecto conservan sus listas de proveedores y limitaciones, y admiten `destilacion.mode` (normal/local/off) y `destilacion.model_ids` (IDs estables del catálogo). El orden del catálogo se usa entre candidatos autorizados. No copiar los ejemplos al repositorio de empresa sin permiso.

## Activación opcional externa

Las fichas de modelos nuevos están presentes pero inactivas. Antes de activar uno, verifica el precio, cuota y términos del proveedor desde sus fuentes oficiales; rellenar URLs no prueba que sean válidas. Las URLs base oficiales de adaptadores externos conocidos no se pueden redirigir a otro dominio. Los endpoints de adaptadores locales pueden editarse (loopback 127.0.0.1 y puerto), y un modelo local presupone que el servidor no reenvía datos fuera. Los proveedores personalizados se pueden registrar con sus URLs **como fichas informativas**; su ejecución se bloquea por falta de un contrato de coste y seguridad verificable.

Para ejecutar un modelo nuevo externo se necesita habilitarlo y confirmar cuenta gratuita en el catálogo, seleccionarlo explícitamente en la política del proyecto y autorizar la cuenta gratuita también allí. Ejemplo de sección de política:

```json
{
  "destilacion": {
    "providers": ["ollama", "openrouter"],
    "allow_external": true,
    "provider_options": {
      "openrouter": {"free_account_confirmed": true}
    }
  }
}
```

La clave se obtiene mediante la variable de entorno indicada en la ficha. Después, solo una llamada con `--allow-external` puede enviar material. No hay automatización de pagos. La confirmación de cuenta sigue siendo declarativa; no hay comprobación de facturación externa para todas las APIs. OpenRouter restringe los IDs a free y añade precio máximo 0 a la petición. No utilizar código confidential en servicios externos sin aprobación. El catálogo no contiene claves.

## Validación y límites de RC2
- `python3 suite.py pruebas` (Windows: 01-Pruebas.cmd) ejecuta pruebas de integridad, Mission, Nivel 0, proveedores y auto-usage, además de JS si se dispone de Node.
- API local validada por token, Origin, Host y revisión. Operaciones de gestión no invocan IA.
- El motor revalida el catálogo antes de consultar caché, generar y entregar resultados; rechaza un catálogo cambiado durante la operación.
- No se han ejecutado APIs de inferencia reales ni Windows. Los modelos por defecto son propuestas, especialmente Gemini/LM Studio que requieren ID. FreeLLMAPI es experimental.
- Pendiente: verificación real de disponibilidad/precio, descubrimiento y prueba de conexiones desde la UI, personalización de proveedores ejecutables, edición de políticas por proyecto desde el panel, mejoras granulares de Doctor/Analytics, circuit breaker de cuotas y tiempo global. Se conserva la analítica existente por proveedor. No se declaran ahorros de tokens medidos.
