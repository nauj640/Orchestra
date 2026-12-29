# Spec — Packs por sector (Orchestra Studio)

Estado: **implementada** con el pack de Marketing. El de Constructora queda, sin publicar, en la rama `claude/pack-constructora` por decisión del 2026-12-29. Falta la revisión de los correctores (P8).
Base: `dev` con el instalador. Complementa `roadmap-studio.md` (fase 3); donde difieran, manda esta spec.

## 1. Objetivo

En Orchestra hay una pestaña **Packs**. La persona instala el que quiere y, al crear un proyecto, elige su tipo entre los instalados. El proyecto nace con los agentes y encargos de ese sector.

## 2. Alcance

Dentro:
- formato de pack y su publicación;
- pestaña Packs: ver, instalar, actualizar y quitar;
- tipo de proyecto al crearlo, y «Añadir pack» a un proyecto existente;
- dos packs: **Marketing** y **Constructora** (obra nueva).

Fuera, para otra spec:
- **montar vídeo (MP4)**. En esta entrega los packs escriben guion y escenas;
- tutorial y misiones;
- proveedores de pago, publicación automática en redes o web;
- packs de terceros.

## 3. Qué es un pack

Una carpeta `packs/<id>/` con **solo texto**. No contiene programas y Orchestra no ejecuta nada de ella.

| Archivo | Contenido |
| --- | --- |
| `pack.json` | `formato`, `id`, `version`, `nombre`, `descripcion`, `orchestra_minima`, agentes y encargos |
| `agentes/<id>-<nombre>.md` | Un especialista, en el formato que ya acepta Orchestra |
| `preguntas.json` | Preguntas sobre el negocio, con su texto de ayuda |
| `encargos/<nombre>.json` | Tarjetas ya preparadas, con sus criterios de aceptación y dependencias |
| `criterios.md` | Qué debe comprobar el revisor, con ejemplos buenos y malos |
| `LEEME.md` | Quién lo ha revisado, cuándo y qué no cubre |

Reglas:
- Los nombres de agente empiezan por el `id` del pack, para que dos packs no choquen.
- Cada agente usa uno de los seis roles actuales y respeta su modelo mínimo.
- Orchestra rechaza un pack con archivos de otro tipo, enlaces, rutas fuera de su carpeta, más de 64 archivos o más de 1 MB.
- Añadir un sector nuevo no requiere cambiar código. Si lo requiere, el formato está mal.

## 4. Permisos de los agentes

Hoy cada rol obliga a una lista exacta de herramientas, y la de `implementador` incluye `Bash` (ejecutar órdenes en el equipo). Un redactor no lo necesita.

- Se admite además, para cada rol, la misma lista **sin `Bash`**.
- Los agentes de un pack no pueden declarar `Bash`. Orchestra rechaza el pack que lo haga.
- Los permisos reales los sigue aplicando Claude Code; el pack no los amplía.

## 5. Publicación y descarga

- Cada versión de un pack es una etiqueta `pack-<id>-<X.Y.Z>` en el repositorio de Orchestra. Se puede publicar desde `dev` sin tocar `main`.
- Orchestra solo descarga de ese repositorio. No se puede escribir otra dirección.
- Antes de instalar se comprueba la estructura y que la versión coincide con la etiqueta.
- Sin conexión, la pestaña muestra los packs instalados y avisa de que no puede buscar otros.

## 6. Pantallas

```text
Packs
  Marketing      1.0.0   [Instalado]  [Ver contenido] [Quitar]
  Constructora   1.0.0                [Ver contenido] [Instalar]

Nuevo proyecto
  Nombre:   [ Promoción Los Olivos ]
  Carpeta:  [ Documentos/Orchestra ]
  Tipo:     [x] Marketing  [ ] Constructora   (ninguno = General)
```

- **Ver contenido** enseña los agentes, sus instrucciones y los encargos antes de instalar.
- **General** existe siempre y deja el proyecto como hoy.
- Si el tipo tiene pack, después aparecen sus preguntas. Se pueden saltar y rellenar más tarde.
- Antes de crear se listan los agentes que se van a añadir, con **una sola aprobación** para todos.

## 7. Qué pasa en el proyecto

- Los agentes se copian a `.claude/agents/` y quedan registrados y aprobados.
- Las respuestas se guardan en `negocio.md`. Todos los encargos del pack lo incluyen como contexto.
- `.ai/pack.json` anota el pack y su versión.
- El botón **Nuevo encargo** ofrece los del pack (por ejemplo «Landing» o «Campaña») y crea sus tarjetas, ya asignadas a su agente.
- El revisor recibe `criterios.md`. Nada se publica: la persona aprueba cada resultado.

Un proyecto existente puede usar **Añadir pack**, con la misma aprobación. Si ya hay un agente con el mismo nombre, no se sobrescribe y se avisa.

## 8. Actualizar y quitar

- **Actualizar pack** cambia la copia instalada. Los proyectos nuevos usan la nueva versión.
- En un proyecto existente, «Actualizar sus agentes» es una acción aparte, con su aprobación. Un agente que la persona haya editado no se toca. Las tarjetas pendientes de un agente cambiado hay que volver a asignarlas, como hoy.
- **Quitar** un pack no borra nada de los proyectos.
- Los packs instalados forman parte de los datos que se conservan al actualizar Orchestra.

## 9. Los dos primeros packs

| | Marketing | Constructora (obra nueva) |
| --- | --- | --- |
| Agentes | estratega, copywriter, diseñador de landing, guionista, revisor | redactor de promoción, diseñador de landing, guionista, revisor |
| Encargos | landing, campaña, guion de vídeo corto | web de promoción, dossier, anuncios, correo a interesados, guion de recorrido |
| Material | lo que aporte la persona | renders y planos; antes de construir no suele haber fotos |
| Lo corrige | la persona de marketing | la persona de marketing de la constructora |

- Las instrucciones y criterios son **propios**, no copiados de skills de terceros, para no arrastrar sus licencias.
- La primera versión la escribo yo y va marcada como **sin revisar** en `LEEME.md`.
- Cada corrector aporta 2 o 3 ejemplos buenos y malos, y los avisos legales que use su empresa. Con eso se publica la versión revisada.
- Ningún ejemplo con datos de clientes se guarda en el repositorio, que es público.

## 10. Orden de construcción

1. Formato, validación y permisos sin `Bash`.
2. Instalar desde una carpeta local y crear un proyecto con tipo.
3. Pack de Marketing sin revisar.
4. Pestaña Packs con descarga, actualizar y quitar.
5. Pack de Constructora, sin tocar código.

Las pantallas se enseñan antes de guardarlas en `dev`.

## 11. Aceptación

| | Se comprueba |
| --- | --- |
| P1 | Instalar un pack desde la pestaña y verlo en «Tipo» al crear un proyecto |
| P2 | Un proyecto Marketing nace con sus agentes registrados tras una sola aprobación |
| P3 | Ningún agente de pack puede declarar `Bash`; un pack con archivos no permitidos se rechaza sin dejar restos |
| P4 | El encargo «Landing» crea sus tarjetas asignadas y el texto enviado al modelo incluye `negocio.md`; el del revisor, `criterios.md` |
| P5 | Actualizar o quitar un pack no cambia ningún proyecto sin aprobación |
| P6 | Actualizar Orchestra conserva los packs instalados |
| P7 | El pack de Constructora se añade sin cambiar código |
| P8 | Cada corrector completa un encargo real y sus correcciones quedan en una versión nueva (manual) |

## 12. Sin verificar

- Cuánto contexto de `negocio.md` y `criterios.md` cabe en una tarea del ejecutor del panel, y su coste en tokens. Se mide en el paso 3.
- La calidad de los agentes: solo la pueden juzgar los correctores.

## 13. Decisiones tomadas al aprobar

1. **Vídeo:** fuera de esta entrega; primero guion y escenas.
2. **Descarga:** etiquetas en tu repositorio de GitHub.
3. **Contenido:** escrito por nosotros, sin skills de terceros.

## 14. Límites al combinar packs

Comprobado el 2026-12-29 con Marketing y Constructora en un mismo proyecto. El pack de inmobiliaria no existe: no hay quien lo corrija.

**Funciona hoy**
- Un proyecto puede tener varios packs: uno al crearlo y los demás con «Añadir pack».
- Los agentes llevan el nombre de su pack y no se pisan.
- Las respuestas de todos los packs quedan en `negocio.md`, y cada encargo lo lee entero.

**Límites**

| | Límite | Efecto |
| --- | --- | --- |
| L1 | Cada encargo es de un solo pack: usa sus agentes y sus criterios | Una campaña de Marketing no se revisa con las reglas del otro sector, salvo lo que esté escrito en `negocio.md` |
| L2 | Al crear el proyecto solo se elige un tipo | El segundo pack se añade después |
| L3 | La lista de encargos no dice de qué pack es cada uno | Con nombres parecidos se puede elegir el equivocado |
| L4 | Preguntas repetidas entre packs (por ejemplo, el tono) se guardan dos veces | Si las respuestas se contradicen, nadie avisa |
| L5 | No hay forma guiada de juntar partes de dos packs en un encargo | Habría que editar las tarjetas en borrador una a una (sin probar) |

**Mejora**
1. La lista de encargos agrupada por pack (L3).
2. Al pedir un encargo, la opción «Revisar también con los criterios de…» otro pack del proyecto (L1).
3. Elegir varios packs al crear el proyecto y preguntar una sola vez lo común (L2, L4).

**Hecho el 2026-12-29** (las tres, aprobadas). Queda un caso de L4: una pregunta común dejada en blanco se vuelve a preguntar al añadir otro pack y puede quedar dos veces en `negocio.md`. L1 queda cubierto para la revisión: quien redacta solo conoce las reglas del otro pack por lo escrito en `negocio.md`. L4 queda cubierto para las preguntas con el mismo identificador; dos preguntas distintas pueden seguir solapándose. L5 sigue igual.

Mezclar agentes de dos packs dentro de un mismo encargo queda fuera: si una combinación se repite, se publica como encargo de un pack.
