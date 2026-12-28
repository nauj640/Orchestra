# Orchestra — Roadmap: instalador de un clic + edición para marketing

> Documento para llevar a Claude Code y empezar a construir. SDD ligero: esto es el borrador de plan; Claude solo debe preguntar las ambigüedades reales.
> Procedencia: conversación de planificación del 2026-12-28 (open-higgsfield-skills, OpenMontage, marketingskills, Orca) + revisión del main de Orchestra ese día.
> La spec aprobada del instalador está en `instalador-windows.md`; donde difieran, manda la spec.
> Revisado el 2026-12-28: dos packs, marketing y constructora (obra nueva), cada uno con alguien que lo corrija. Los revisores necesitan el instalador para probar.

## 0. Punto de partida verificado (2026-12-28)

- `main` del repositorio en **2.9.0** (commit `b57ec57`, 2026-12-23).
- Ya existe `orchestra.py`, un gestor que instala/actualiza el panel, guarda cada versión en carpeta separada dentro de `~/.orchestra-app`, mantiene el perfil aparte (`~/.orchestra-app/perfil`), valida con manifiesto y permite volver a la versión anterior (`volver`). **Esto es el 70 % del sistema de actualización ya hecho**: el roadmap lo envuelve, no lo reescribe.
- Lo que falta para una persona no técnica: hoy hay que descargar un `.py`, abrir terminal y ejecutar comandos; el plugin se instala con órdenes dentro de Claude Code; no hay instalador, ni lanzador gráfico, ni tutorial.
- Principios que no se negocian (del README): eficiencia de tokens primero, reutilizar antes de construir, operaciones deterministas sin modelo, medir antes de optimizar. Todo lo nuevo llega **aditivo y opt-in**: el flujo actual de programador no cambia.

## 1. Visión

Una persona de marketing que no programa descarga `Orchestra-Setup.exe`, doble clic, sigue un asistente de 3 pantallas y en menos de 10 minutos tiene su primera landing o el guion de su primer vídeo, sin ver una terminal. Actualizar es un botón. Sus configuraciones y proyectos nunca se pierden al actualizar.

Dos ediciones sobre el mismo núcleo:
- **Orchestra Dev** (lo actual): plugin + standalone para programadores.
- **Orchestra Studio** (nuevo): instalador + lanzador gráfico + pack de agentes de marketing. Mismo motor, otra puerta de entrada.

## 2. Qué debe incluir Orchestra (piezas nuevas)

### 2.1 Empaquetado e instalador
- Instalador Windows (`.exe`, Inno Setup o NSIS) y macOS (`.dmg`) generado por CI en GitHub Actions al publicar una release `vX.Y.Z`.
- Python embebido: el usuario no instala Python ni Git ni Node.
- **Decidido:** gestionar un proyecto exige un repositorio Git, así que el instalador incluye Git portátil.
- Instala en carpeta de usuario, **sin permisos de administrador**.
- Crea acceso directo en escritorio y menú inicio; desinstalador limpio que pregunta si conservar datos.
- Firma de código: fase 1 sin firmar (documentar el aviso de SmartScreen); fase 2 certificado OV/EV o Azure Trusted Signing; en Mac, notarización cuando haya cuenta de desarrollador. Decisión de coste pendiente.

### 2.2 Separación programa / datos (regla de oro)
- Programa: carpeta de instalación, reemplazable entera.
- Datos: `~/.orchestra-app/perfil` (ya existe) + proyectos del usuario donde él elija. La actualización **nunca** toca datos.
- Migraciones de configuración versionadas y automáticas al arrancar, con copia de seguridad previa de la config anterior (patrón ya usado en migraciones v1→v2).
- Botón **Exportar mi Orchestra** (zip con perfil + agentes personalizados) e **Importar**, para cambiar de ordenador o compartir setups.

### 2.3 Actualización con botón
- Al abrir, comprobación silenciosa contra GitHub Releases (reutilizar la lógica de `orchestra.py comprobar/actualizar/volver`).
- Botón visible en Mission Control: «Actualizar a X.Y.Z» + notas de la versión en lenguaje humano.
- Descarga con verificación de checksum (y firma cuando exista), copia de seguridad automática, instalación al reiniciar, **rollback automático** si la nueva versión no arranca.
- Canales: estable por defecto; beta opt-in en ajustes. Nunca actualizar a mitad de una tarea en curso.

### 2.4 Lanzador gráfico y primera vez
- Doble clic en el icono → arranca el servidor local y abre Mission Control en el navegador. Sin terminal visible; logs en un «modo avanzado» escondido.
- Asistente de primera vez (3 pantallas): 1) conectar cuenta de Claude (login guiado, es su suscripción), 2) responder unas preguntas sobre el negocio, 3) crear primer proyecto desde plantilla.
- Detección de requisitos: si falta Claude Code, el asistente lo instala o guía el paso; nunca un error críptico.

### 2.5 Tutorial interactivo (dentro de la app)
No un PDF: un tutorial **guiado dentro de Mission Control**, con proyecto de ejemplo precargado y datos inventados (como la demo web actual).
- **Tour de 5 minutos** al primer arranque: qué es un agente, qué es una tarea, cómo aprobar o pedir cambios, dónde ver el coste en tokens. Saltable y repetible desde un botón «Tutorial».
- **Misiones guiadas** por perfil, paso a paso con resaltado de la interfaz:
  1. «Tu primera landing» (marketing): describir producto → revisar copy → ver la landing → pedir un cambio → exportar.
  2. «Tu primer vídeo» (marketing): idea → guion → escenas → render con metraje gratuito → descargar MP4.
  3. «Tu primera campaña» : landing + vídeo + posts desde un mismo brief.
  4. «Actualiza sin miedo»: dónde está el botón, qué se conserva, cómo volver atrás.
- Cada misión termina con un resultado real guardado en su proyecto, no con una pantalla de «enhorabuena».
- Vídeo corto opcional (60–90 s) generado con el propio pipeline de vídeo, enlazado desde el tutorial.
- Textos en español primero, inglés después; lenguaje sin jerga (nada de «worktree», «diff» o «repo» en la edición Studio).

### 2.6 Pack de agentes de marketing (subagentes de verdad)
**Dos packs, cada uno con alguien que lo corrija:** marketing y constructora (obra nueva). Se separan dos capas:
- **Piezas comunes:** copy, diseño de landing, guion, editor de vídeo y revisor.
- **Pack de marketing:** estratega, preguntas del negocio, plantillas, criterios de revisión y misiones.
- **Pack de constructora:** web de la promoción, dossier, anuncios, correos a interesados y vídeo recorrido desde renders y planos (antes de construir no suele haber fotos). Los avisos legales de la empresa van en los criterios.

Otro sector se empieza solo cuando haya alguien que lo corrija. Cada revisor aporta 2 o 3 ejemplos buenos y malos, y de ahí salen sus criterios.

- Agentes: **estratega** (brief y posicionamiento), **copywriter** (landing, emails, posts), **diseñador de landing** (HTML/CSS), **guionista** (vídeo), **editor de vídeo** (pipeline tipo OpenMontage con proveedores enchufables), **revisor** (CRO + coherencia de marca).
- Contexto compartido `product-marketing.md` generado en el asistente de primera vez y leído por todos los agentes.
- Oleadas en paralelo donde no haya dependencias (copy + diseño tras el brief), con presupuesto de tokens por tarea y parada dura: el diferenciador frente a Orca.
- Proveedores de vídeo enchufables y opcionales: sin claves, metraje de archivo + render por código (Remotion/FFmpeg); con claves, generadores de pago. La app muestra el coste estimado antes de gastar.
- El modelo escribe guion y escenas; un programa monta el vídeo. **Pendiente:** el ejecutor del panel escribe archivos, pero hoy no puede renderizar.

### 2.7 Guardarraíles para no técnicos
- Permisos seguros por defecto: los agentes solo escriben dentro del proyecto; nada de ejecutar comandos arbitrarios sin aprobación visible.
- Aprobación humana antes de gastar dinero (APIs de pago) y antes de publicar nada.
- Copias de seguridad automáticas del proyecto antes de cada oleada; botón «deshacer» por tarea.

## 3. Roadmap por fases

### Fase 0 — Fundamentos (sin UI nueva)
- [x] Requisito de Git: se incluye en el instalador.
- [ ] Congelar contrato de datos: qué vive en perfil, qué en proyecto, formato y versión de config.
- [ ] Migraciones de config automáticas con backup + test de actualización desde 2.9.0.
- [ ] `orchestra.py` gana modo silencioso invocable por el instalador (instalar/actualizar/volver sin terminal).
- [ ] CI: al etiquetar `vX.Y.Z`, construir artefactos y publicar checksums en la release.
- Aceptación: actualizar de una versión a otra por script conserva perfil y proyectos byte a byte.

### Fase 1 — Instalador y lanzador (Windows primero)
- [ ] Confirmar qué sistema usa cada revisor y que tiene cuenta de Claude con acceso a Claude Code.
- [ ] Instalador `.exe` con Python embebido, acceso directo y desinstalador.
- [ ] Lanzador gráfico: icono → servidor local → Mission Control en navegador.
- [ ] Asistente de primera vez (cuenta Claude, perfil, primer proyecto).
- [ ] Botón de actualización en Mission Control con rollback automático.
- Aceptación: una persona no técnica instala y abre Orchestra en un Windows limpio sin ayuda y sin ver una terminal.

### Fase 2 — Tutorial interactivo
- [ ] Tour de 5 minutos + proyecto de ejemplo precargado.
- [ ] Misiones «primera landing» y «primer vídeo» con resaltado de interfaz.
- [ ] Botón «Tutorial» permanente y progreso guardado en el perfil.
- **Ojo al orden:** estas misiones necesitan los agentes y el vídeo de la Fase 3.
- Aceptación: la misma persona completa la misión de la landing sola y entiende qué aprobó en cada paso.

### Fase 3 — Pack de marketing
- [ ] Agentes estratega/copywriter/diseñador/guionista/editor/revisor con contexto compartido.
- [ ] Instalar y asignar los especialistas del pack de una vez (hoy se aprueban uno por uno).
- [ ] Pieza de vídeo: guion y escenas → MP4. Revisar la licencia antes de reutilizar un editor.
- [ ] Los dos revisores prueban con casos reales, con material que puedan usar, y sus correcciones pasan a los criterios.
- [ ] Pack de constructora sin tocar código; si hace falta código, el formato de pack está mal.
- [ ] Plantillas de proyecto: landing, campaña, vídeo corto.
- [ ] Proveedores de vídeo enchufables con estimación de coste previa.
- [ ] Presupuesto de tokens por tarea visible en la tarjeta.
- Aceptación: desde un brief, landing + guion de vídeo en una sesión, con coste en tokens medido y mostrado.

### Fase 4 — Pulido y distribución
- [ ] Instalador macOS `.dmg`; firma de código y notarización si se aprueba el coste.
- [ ] Exportar/importar setup; canal beta opt-in.
- [ ] Página de descarga simple con requisitos y FAQ sin jerga.
- [ ] Medición: tiempo de instalación, % que completa el tutorial, tokens por misión.

## 4. Fuera de alcance (de momento)
- Versión web/hosted (cuentas, servidores, facturación): otro producto.
- Generación de vídeo «de cine» sin proveedor de pago o gráfica propia: se enchufa, no se promete.
- Sustituir a Orca como cabina para programadores: Orchestra Studio es para quien no programa.

## 5. Decisiones antes de la Fase 1
1. Plataforma: **Windows primero** (decidido).
2. Firma de código: **más adelante**, documentando el aviso (decidido).
3. ¿El pack de marketing reutiliza skills de terceros (MIT/AGPL) o conocimiento propio? Afecta a la licencia del conjunto (**pendiente**).
4. Nombre de la edición: **Orchestra Studio** (decidido).

## 6. Cómo empezar con Claude Code
1. Pega este documento como borrador de plan en una sesión de Claude Code dentro del repo.
2. Pide primero la Fase 0 con SDD ligero: plan corto, preguntas solo de ambigüedades reales, tests de actualización antes que UI.
3. Cada fase termina con su criterio de aceptación probado, no con «código escrito».
4. Regla de tokens: cada pieza nueva justifica su coste; el tutorial y el instalador son deterministas y no deben gastar modelo.
