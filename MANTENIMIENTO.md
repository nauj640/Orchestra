# Mantenimiento de Orchestra

Rutina ligera para mantener el repo vivo sin convertirlo en un segundo
trabajo. La regla de oro: poco y constante gana a mucho y esporádico.

## Cada semana (15 minutos)

- Revisa issues y PRs: responde aunque sea «lo miro la semana que viene».
  Un repo que responde parece vivo; uno silencioso, abandonado.
- Comprueba que el CI de main está en verde.
- Si usaste Orchestra en un proyecto real, anota un defecto o una mejora
  en un issue propio: tu uso es tu mejor QA.

## Cada mes (1 hora)

- Revisa Dependabot (acciones de GitHub) y fusiona lo trivial.
- Actualiza el ROADMAP: mueve lo hecho, retira lo que ya no creas.
- Revisa que el README sigue diciendo la verdad (versión, comandos,
  limitaciones). Si una cifra no está medida, dilo o quítala.
- Pasa `/doctor prompt-audit` sobre tus propios archivos de instrucciones
  cuando cambie el modelo: los fósiles también se acumulan en casa.

## Publicar una versión

1. Registra los cambios en `## Unreleased` del CHANGELOG.
2. Previsualiza y prepara la siguiente versión (ejemplo):
   ```bash
   python3 scripts/release.py prepare 2.5.0-rc.7
   python3 scripts/release.py prepare 2.5.0-rc.7 --apply
   python3 scripts/release.py check
   python3 -m unittest discover -s tests -v
   for test in tests/*.cjs; do node "$test" || exit 1; done
   ```
   VERSION, plugin.json, manifiesto y baseline Doctor se sincronizan. El
   marketplace hereda la versión del plugin, sin duplicarla. Nunca se
   reescriben manifiestos de versiones anteriores.
3. Revisa el diff, commit, push a main y espera el CI verde.
4. En GitHub **Actions → Release → Run workflow**, selecciona main y el
   tag exacto (p. ej. `v2.5.0-rc.7`). Alternativamente crea y empuja un
   tag anotado desde el commit de main, no ambas cosas.
   ```bash
   git tag -a v2.5.0-rc.7 -m "Orchestra 2.5.0-rc.7"
   git push origin refs/tags/v2.5.0-rc.7
   ```
5. El workflow repite CI, verifica identidad del tag y VERSION, genera
   ZIP de archivos versionados y SHA256SUMS.txt, y publica las notas
   reales del CHANGELOG. Las RC se marcan prerelease; no desplazan latest.
   Si el tag ya existe, solo se permite publicar del mismo commit; nunca se mueve.
6. Antes de una estable, aporta evidencias reproducibles en
   `release-status.json` de Claude Code real. La comparativa controlada de
   tokens es informativa: si falta, se emite una advertencia y se conserva
   el flag falso en las notas de publicación. No marques flags verdaderos
   sin pruebas. Las candidatas documentan explícitamente lo que falta.

No se necesita API de IA para estas operaciones. No se crea una release
en cada push. Dependabot abre PRs de acciones, sin fusión automática.
Si falla el paso de publicación después de crear el tag, reintenta el
workflow en el mismo commit; no borres ni muevas tags para ocultar fallos.

## Señales de salud

- Estrellas y forks importan menos que: issues respondidos, releases con
  notas claras y un README que un recién llegado entiende en dos minutos.
- Si una skill o agente no se usa o pierde contra la alternativa simple,
  se retira. Orchestra mide y poda; no acumula.

## Demo pública

`docs/index.html` se genera a partir de `mission.html`, `scripts/demo/fixture.json` (datos inventados) y
`scripts/demo/shim.js` (servidor simulado). No lo edites a mano. Tras cambiar la página ejecuta
`python scripts/build_demo.py`; `tests/test_demo.py` falla si la copia publicada se queda antigua.
GitHub Pages la sirve desde `main`.
