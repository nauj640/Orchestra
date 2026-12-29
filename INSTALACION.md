# Instalar y actualizar Orchestra

Elige el componente que utilizas. Si solo quieres abrir Mission Control, basta con el primer apartado.

| Quiero… | Método |
| --- | --- |
| Ver el panel multiproyecto | [Gestor del panel](#gestor-del-panel) |
| Usar las órdenes de Orchestra en Claude Code | [Plugin](#plugin-de-claude-code) |
| Mantener una instalación de agentes y reglas copiados en disco | [Instalación standalone](#instalación-standalone) |
| Seguir probando un ZIP de laboratorio | [Laboratorio](#laboratorio-y-versiones-candidatas) |

## Orchestra Studio para Windows

Para quien no programa. No necesita Python, Git ni Node, ni permisos de administrador. Para usar la IA hace falta una cuenta de Claude con Claude Code (Pro, Max, Team, Enterprise o Console; la gratuita no lo incluye).

1. Ejecuta `Orchestra-Setup.exe`. Si quieres comprobarlo antes, compara `Get-FileHash Orchestra-Setup.exe` en PowerShell con el archivo `Orchestra-Setup.exe.sha256` publicado a su lado.
2. El instalador todavía no está firmado, así que Windows puede mostrar **«Windows protegió su PC»**. Pulsa **Más información** y después **Ejecutar de todas formas**. Hazlo solo si el archivo viene de quien esperas.
3. Abre **Orchestra Studio** desde el escritorio o el menú Inicio. El asistente conecta Claude y crea tu primer proyecto.

**Actualizar:** cuando haya una versión estable posterior aparece el botón **Actualizar**. **Cerrar:** botón **Cerrar Orchestra**. **Desinstalar:** desde «Aplicaciones» de Windows; pregunta si conservar tus ajustes y nunca toca las carpetas de tus proyectos. **Si no abre:** el mensaje tiene el botón **Abrir registro**.

### Packs por sector

En **Packs** puedes ver todo lo que trae un pack antes de instalarlo, actualizarlo o quitarlo. Al crear un proyecto, marca uno o varios **Tipos** y responde lo que sepas sobre el negocio. Con dos packs, un encargo puede revisarse también con los criterios del otro. Con **Nuevo encargo** describes lo que necesitas y aparecen tarjetas en borrador para revisar, aprobar y ejecutar; los resultados quedan en la carpeta `entregas` del proyecto. Un pack solo contiene texto y sus agentes no pueden ejecutar órdenes en tu equipo. Quitarlo o actualizarlo no cambia tus proyectos sin que lo apruebes.

## Gestor del panel

Necesitas Python 3.11 o posterior. Para descargar versiones estables necesitas Git y acceso a GitHub. No hay paquetes de Python que instalar. El gestor no requiere Claude Code, claves ni permisos de administrador.

1. Abre [orchestra.py](orchestra.py) en GitHub. Descarga el archivo original y guárdalo en una carpeta permanente. También puedes usar el de tu copia del repositorio.
2. Abre una terminal en esa carpeta. En Linux o macOS ejecuta `python3 orchestra.py`. En Windows usa `py -3 orchestra.py`.
3. Elige **1 Instalar**. Cuando termine, vuelve a ejecutar el gestor y elige **2 Panel**. Si el navegador no se abre, copia la URL que aparece en la terminal. Para cerrar el servidor pulsa Ctrl+C.

### Órdenes directas

| Acción | Linux y macOS | Windows PowerShell |
| --- | --- | --- |
| Instalar | `python3 orchestra.py instalar` | `py -3 orchestra.py instalar` |
| Abrir | `python3 orchestra.py panel` | `py -3 orchestra.py panel` |
| Verificar sin conexión | `python3 orchestra.py estado` | `py -3 orchestra.py estado` |
| Consultar GitHub | `python3 orchestra.py comprobar` | `py -3 orchestra.py comprobar` |
| Actualizar | `python3 orchestra.py actualizar` | `py -3 orchestra.py actualizar` |
| Volver a la anterior | `python3 orchestra.py volver` | `py -3 orchestra.py volver` |

### Actualizar en un paso

Espera a que terminen las tareas y cierra el panel con Ctrl+C. Ejecuta **actualizar** y vuelve a abrir **panel**. Puedes usar **comprobar** primero si solo quieres consultar la versión disponible.

El gestor busca la etiqueta numéricamente mayor con formato `vX.Y.Z` desde 2.7.0. Omite las candidatas y los cambios sin etiquetar de main. Comprueba que la etiqueta siga apuntando al mismo objeto durante la descarga y valida los archivos de agentes, skills y plantilla con el manifiesto de esa versión. Estas comprobaciones detectan inconsistencias, pero no verifican la firma del autor.

Cada versión se guarda en una carpeta separada dentro de `~/.orchestra-app`. La selección activa cambia al finalizar la validación. Si una descarga falla, puedes seguir con la instalación anterior. **Volver** intercambia la activa y la anterior sin descargar nada. No revierte datos, tareas ni cambios de código. Si el nuevo panel introdujo un formato incompatible, revisa los datos antes de volver.

El gestor se conserva junto a tu guía. Para renovar el propio gestor, descarga la nueva copia de `orchestra.py`. La orden actualizar solo cambia el panel. El plugin y las instalaciones standalone tienen sus propios mecanismos.

### Proyectos, preferencias y privacidad

- El perfil del gestor se guarda en `~/.orchestra-app/perfil`. Si ya defines `ORCHESTRA_HOME`, se respeta esa ruta. Las versiones del gestor comparten perfil. No abras dos servidores con el mismo perfil al mismo tiempo.
- La primera instalación no importa automáticamente el perfil del laboratorio ni el de otros paneles. Vuelve a vincular los proyectos desde la interfaz. Tus archivos se quedan donde están.
- Mantén el mismo navegador, dirección y puerto para recuperar la personalización. El puerto predeterminado es 8765. Si está ocupado, se muestra otro. Para fijar uno diferente usa `python3 orchestra.py panel --port 8785`.
- El gestor no inicia modelos. Instalar o actualizar desde Git y comprobar versiones consulta GitHub. Las acciones de IA del panel sí pueden gastar cuota.
- En 2.7.0, vincula solo raíces Git de confianza. La vinculación de carpetas en modo de solo lectura y el explorador integrado corresponden a versiones posteriores del laboratorio.

### Qué guarda el panel en tu perfil

Desde la versión posterior a 2.10.0-rc.1, el perfil lleva un número de formato en `schema.json`. La 2.9.0 no lo escribe, y sus datos se leen sin cambios.

| En el perfil | Qué es | ¿Se copia antes de cambiar de formato? |
| --- | --- | --- |
| `projects.json` | Proyectos vinculados | Sí |
| `routes29.json`, `level0-models.json` | Motores y modelos | Sí |
| `templates29/`, `contracts28/` | Plantillas y contratos | Sí |
| `changes/`, `logs/` | Historial de cambios y registros | No, no se modifican |
| `paused`, `freeze-running` | Estado de las colas | No, no se modifican |

Las copias quedan en `backups/` dentro del perfil. Si un cambio de formato falla, se recupera la configuración anterior. Si el panel encuentra datos de una versión más nueva, no los toca y te pide actualizar. Las tareas y decisiones de cada proyecto viven en su carpeta `.ai/`, que ni la actualización ni el cambio de formato abren.

## Laboratorio y versiones candidatas

Si ya tienes un ZIP con `suite.py`, puedes seguir usando `python3 suite.py panel` en la carpeta extraída. El laboratorio tiene sus propios ejemplos, lanzadores y perfil. Las descargas estables no incluyen necesariamente esas funciones.

Para instalar **solo el panel** de una copia local de confianza, indica la carpeta que contiene VERSION y global, o su carpeta superior si el motor está en Orchestra. Por ejemplo, desde el directorio del gestor en Linux.

```bash
python3 orchestra.py instalar --desde "$HOME/Descargas/Orchestra-2.8.0-rc.6"
```

El equivalente en PowerShell es el siguiente.

```powershell
py -3 orchestra.py instalar --desde "$HOME\Downloads\Orchestra-2.8.0-rc.6"
```

Si ya tienes una versión gestionada, sustituye `instalar` por `actualizar`. La ruta debe apuntar a una carpeta extraída. Las candidatas locales solo se activan al indicarlas expresamente. Una RC 2.8.0 se conserva frente a 2.7.0 y puede actualizarse a 2.8.0 estable cuando se publique.

## Plugin de Claude Code

Dentro de Claude Code, para una instalación nueva usa las órdenes documentadas en [README](README.md).

```text
/plugin marketplace add nauj640/Orchestra
/plugin install orchestra@orchestra
```

Para actualizar el plugin instalado ejecuta ambas órdenes.

```text
/plugin marketplace update orchestra
/plugin update orchestra@orchestra
```

Reinicia Claude Code y comprueba el entorno con `/orchestra:doctor`. El marketplace sigue main y puede diferir del panel instalado por etiqueta. No actives el plugin y otra copia standalone de los mismos agentes en el mismo proyecto.

## Instalación standalone

Desde una copia de la versión elegida de Orchestra, previsualiza antes de aplicar. En Windows sustituye `python3` por `py -3`. Usa el mismo alcance de la instalación original.

```bash
python3 install.py --scope project --project "/ruta/proyecto"
python3 install.py --scope project --project "/ruta/proyecto" --apply
```

Para actualizar una instalación V2 existente usa estas dos órdenes.

```bash
python3 install.py --scope project --project "/ruta/proyecto" --upgrade-v2
python3 install.py --scope project --project "/ruta/proyecto" --upgrade-v2 --apply
```

Con alcance global cambia `project` después de `--scope` por `global` en ambas órdenes. Revisa cada operación antes de usar `--apply`. El código 2 indica archivos personalizados preservados que debes revisar. La copia de los archivos originales reemplazados queda en `.ai/backup-v2/` del proyecto. Consulta [LEEME](LEEME.md) para migrar desde V1.

## Si algo falla

- **Veo una interfaz antigua.** Cierra los servidores anteriores, ejecuta estado y usa la dirección impresa al abrir el panel. Comprueba si estás usando la estable o una candidata local.
- **No encuentra Git.** Comprueba `git --version` en la misma terminal. Para una instalación local sin descarga, usa una copia extraída de confianza.
- **Falla el manifiesto.** Conserva los archivos actuales. Revisa la versión y los cambios locales, o vuelve a la anterior. No mezcles dos ZIP dentro del mismo directorio.
- **Quiero desinstalar.** Cierra el panel y guarda una copia del perfil y de estado.json. Retira solo las carpetas de versiones que quieras eliminar. No borres los repositorios vinculados.
