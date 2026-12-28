# Spec · Instalador de Orchestra Studio para Windows

Estado: **aprobada** el 2026-12-28. Implementada; faltan las pruebas manuales (A1, A3, A9) y las imágenes de B3.
Fuente: [roadmap de instalador y marketing](roadmap-studio.md), §2.1 a §2.5, Fases 0 y 1. Base de código: rama `dev` (2.10.0-rc.1).

## 1. Objetivo

Una persona que no programa instala Orchestra en un Windows limpio, lo abre desde un icono y crea su primer proyecto, sin ayuda y sin ver una terminal. Actualizar es un botón. Sus datos y proyectos no se pierden.

## 2. Alcance

**Entra:** instalador y desinstalador, lanzador, asistente de primera vez, botón de actualizar con vuelta atrás, separación de datos y construcción en CI.

**No entra:** macOS, firma de código, tutorial, packs de sector, exportar e importar, canal beta y los guardarraíles de §2.7 del roadmap, que piden su propia spec. El uso actual para programadores no cambia; en Linux se sigue abriendo como hoy.

## 3. Lo que se reutiliza

| Ya existe | Uso en el instalador |
| --- | --- |
| `orchestra.py`: `instalar --desde`, `actualizar`, `volver`, `estado` | Instalar la versión incluida, actualizar y volver atrás. Con la orden como argumento ya funciona sin preguntar |
| Verificación por manifiesto | Comprobar cada versión antes de activarla |
| Versiones en `~/.orchestra-app`, perfil en `~/.orchestra-app/perfil` | Misma estructura, sin migrar de sitio |
| `ORCHESTRA_OPEN_PANEL=1` | Abrir el navegador al arrancar |
| «Vincular carpeta» del panel | Registrar el primer proyecto |

## 4. Instalador (I)

- **I1.** Un único archivo `Orchestra-Setup.exe`, hecho con Inno Setup.
- **I2.** Se instala por usuario en `%LOCALAPPDATA%\Programs\Orchestra`, sin permisos de administrador.
- **I3.** Incluye un Python propio (3.11 o posterior, **con tkinter**, que usa el selector de carpetas), Git portátil (MinGit), el lanzador, `orchestra.py` y la versión del panel. No requiere Python, Git ni Node en el equipo.
- **I4.** Crea accesos directos en el escritorio y en el menú Inicio.
- **I5.** No incluye Claude Code: lo instala el asistente con el instalador oficial (W2).
- **I6.** Incluye las licencias de Python y Git, y para Git (GPL) el enlace a su código fuente.
- **I7.** Si ya hay una instalación hecha con `orchestra.py`, conserva perfil y proyectos, y nunca baja de versión.

## 5. Datos (D)

| Qué | Dónde | Al desinstalar |
| --- | --- | --- |
| Programa | `%LOCALAPPDATA%\Programs\Orchestra` | Se borra |
| Versiones del panel y `estado.json` | `~/.orchestra-app` | Se borran |
| Perfil y registro de proyectos | `~/.orchestra-app/perfil` | Pregunta; por defecto se conserva |
| Registros de errores | `~/.orchestra-app/perfil/logs` | Con el perfil |
| Proyectos | La carpeta que elija la persona; por defecto `Documentos\Orchestra` | No se tocan nunca |

- **D1.** La configuración lleva un número de versión. Las migraciones se aplican solas al arrancar, después de copiar la configuración anterior.
- **D2.** Una actualización no escribe en los proyectos.

## 6. Lanzador (L)

El lanzador es el proceso que arranca, vigila y reinicia el panel.

- **L1.** Doble clic: arranca el servidor local sin ventana de consola y abre Mission Control en el navegador.
- **L2.** **Una sola instancia.** Si ya está abierto, solo abre el navegador. Hoy un segundo servidor toma otro puerto y ambos ejecutan automatizaciones sobre el mismo perfil.
- **L3.** La salida y los errores van a un archivo. Si no arranca, muestra un mensaje en lenguaje normal con «Abrir registro», nunca una traza.
- **L4.** El panel tiene un botón «Cerrar Orchestra». Si hay tareas en curso, avisa antes.
- **L5.** Añade el Git incluido y `%USERPROFILE%\.local\bin` al `PATH` de su proceso, sin cambiar el del sistema.
- **L6.** El Python incluido debe poder importar los módulos de la versión activa, también en los procesos hijos. El paquete «embeddable» de python.org no lo hace por defecto y además no trae tkinter.

## 7. Asistente de primera vez (W)

Vive dentro del panel, no en el instalador. Se puede saltar y volver a abrir.

- **W1.** Antes de empezar avisa de que hace falta una cuenta de Claude con Claude Code (Pro, Max, Team, Enterprise o Console; la gratuita no lo incluye).
- **W2.** Busca `claude`. Si falta, explica qué va a hacer y, al pulsar «Instalar», ejecuta el instalador oficial (`irm https://claude.ai/install.ps1 | iex`), que no pide administrador.
- **W3.** Comprueba la sesión con `claude auth status`. Si no hay, lanza `claude auth login`, que la persona completa en el navegador.
- **W4.** Las preguntas sobre el negocio las aporta cada pack (Fase 3). Sin packs, este paso no aparece.
- **W5.** Crea el primer proyecto: carpeta, `git init`, plantilla y alta como «Gestionar con Orchestra». **Es función nueva:** hoy el panel solo gestiona carpetas que ya existen y son repositorios Git. Debe funcionar sin nombre ni correo de Git configurados.

## 8. Actualizar (U)

- **U1.** Al abrir, consulta en segundo plano si hay una versión estable posterior. Sin conexión, no muestra error.
- **U2.** Botón «Actualizar a X.Y.Z» con las novedades en lenguaje normal.
- **U3.** No actualiza con tareas en curso.
- **U4.** El lanzador copia el perfil, descarga, verifica, activa y reinicia. Si el panel nuevo no responde en 30 segundos, ejecuta `volver`, arranca el anterior y lo dice.
- **U5.** El botón actualiza el panel. Python, Git, el lanzador y `orchestra.py` cambian solo con un instalador nuevo.

## 9. Desinstalar (X)

- **X1.** Cierra Orchestra, borra lo indicado en §5 y pregunta si conservar los datos.
- **X2.** No desinstala Claude Code ni toca su sesión.

## 10. Construcción (B)

- **B1.** GitHub Actions construye el `.exe` en Windows: desde una etiqueta para publicar y desde `dev` para probar.
- **B2.** Publica el SHA-256 junto al archivo.
- **B3.** Sin firma, Windows mostrará el aviso de SmartScreen. Se documenta cómo continuar, con imágenes.

## 11. Aceptación

| Id | Criterio | Prueba |
| --- | --- | --- |
| A1 | En Windows sin Python, Git ni Node y sin administrador, se instala y abre | Manual en un equipo limpio; instalación silenciosa en CI |
| A2 | Dos dobles clics dejan un solo servidor | CI |
| A3 | Sin Claude Code, el asistente lo instala y conecta; con sesión, lo salta | Manual: requiere una cuenta real |
| A4 | El primer proyecto aparece como gestionado | CI |
| A5 | Actualizar conserva perfil y proyectos byte a byte, salvo migraciones declaradas | CI con un origen de prueba |
| A6 | Una versión rota vuelve sola a la anterior | CI |
| A7 | Desinstalar conservando datos deja perfil y proyectos intactos | CI |
| A8 | Una instalación previa con `orchestra.py` conserva sus proyectos | CI |
| A9 | Los revisores instalan y abren sin ayuda | Manual con ellos |

## 12. Orden de trabajo

Cada paso se cierra con sus pruebas antes del siguiente.

1. Contrato de datos y migraciones (D1, D2, A5).
2. Python y Git incluidos, y lanzador (L1 a L6, A2).
3. Instalador, desinstalador y construcción (I, X, B, A1, A7, A8).
4. Asistente y creación de proyectos (W, A3, A4).
5. Actualizar y volver atrás (U, A6).

## 13. Decidido

1. **Versiones para los revisores mientras `main` siga en 2.9:** durante las pruebas reciben cada instalador nuevo enviado a mano. No habrá canal de prueba.
2. **Firma de código:** más adelante. Se documenta el aviso de Windows.
3. **Nombre:** Orchestra Studio.

## 14. Sin verificar

- Que `claude auth login`, lanzado desde un programa sin consola, abra el navegador en Windows.
- La ruta de `claude.exe`: se deduce de las instrucciones de desinstalación oficiales.
- Que MinGit baste para todo lo que hacen `orchestra.py` y el panel.
- Que el panel y las tareas funcionen en un proyecto recién creado, sin ningún commit.
