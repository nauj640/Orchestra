## 2.4.0-rc.2 — public release candidate (experimental)
- Dispatch en lote con paquetes dirigidos; cierre atómico de recibos múltiples con siguiente oleada.
- Verify opt-in para tester de un check, ejecución local sin shell y evidencia real; política vacía por defecto.
- Explicación fiel de routing fast con Haiku deshabilitado; Sonnet recomendado como coordinador por defecto de uso, no cambia el modelo seleccionado.
- Importación local de un resultado final CLI con deduplicación por sesión, tokens y coste estimado; panel actualizado. Sin captura automática de sesiones interactivas ni red.
- Upgrade standalone desde RC1 con hashes y backup de archivos originales; sin cambios en Projects Edition.


## 2.4.0-rc.1 (experimental, unpublished)
- Linear dependency traversal, cached dashboard metadata, bounded recent history and coalesced identical distillation requests.
- Conservative per-task routing, compact context packets, local aggregate analytics and explicit maintenance.
- v2.3 standalone migration manifest; preserved custom files.
- P0 real Claude Code validation pending.

# 2.3.0
- Marketplace GitHub y plugin nativo con seis agentes, diez skills y rutas relativas.
- Bootstrap con previsualización, inicialización no destructiva, diagnóstico local y comando del panel.
- Hook SessionStart de solo lectura para proyectos inicializados; no reanuda automáticamente.
- Tema H rosa, selector Claro/Oscuro/H y preferencia local; demo y Pages actualizadas.
- Standalone conservado con manifiesto de migración v2.2 y plantillas compartidas.

# 2.2.0
- Orchestra Control Center: dashboard local en vivo y exportación HTML fija segura.
- Vistas de orquestación, agentes, métricas, memoria, validaciones y Git; inspector, búsqueda, filtro, tema claro/oscuro y actividad.
- Reutiliza el planificador para estados efectivos y disponibilidad, muestra errores de estado inválido y no modifica tareas ni ejecuta tests o agentes.
- Conserva manifiestos por versión; migración desde V2.0, V2.1 y V2.1.1 sin sobrescribir personalizaciones.
- Demostración sintética y pruebas de HTTP, seguridad, estado y exportación.

# 2.1.1
- Panel visual de orquestación (panel.py): oleadas, estados y progreso desde .ai/tareas.json, con recarga automática. Solo lectura.

# 2.1.0
- Caché de resúmenes local con SHA-256, TTL e invalidación por cambios de configuración.
- Proveedores locales Ollama, llama.cpp y LM Studio; externos Groq y Gemini opcionales con triple condición de autorización.
- Presupuestos de entrada y timeout por proveedor, diagnóstico seguro y fallback ante errores o cuota; sin cambio automático a pago.
- Actualización V2.0 no destructiva mediante --upgrade-v2; compatibilidad con política anterior.
- Pruebas simuladas de proveedores, cache, permisos y migración.

# 2.0.0
- Seis agentes con modelos explícitos; exploración, destilación, arquitectura y revisión de solo lectura.
- Skills manuales sin comandos duplicados; /spec y modos Fast, Standard, Complex.
- Estado JSON validado, dependencias, alcance, concurrencia, recibos, recuperación y reintentos.
- Bootstrap por componentes y comandos candidatos; no ejecuta código de proyectos.
- Destilación estrictamente local y explícita, sin fallback externo.
- Instalación global o de proyecto, previsualización, preservación de archivos y migración V1 con copia de seguridad.
- Memoria .ai independiente del historial, pruebas unitarias y CLI.
