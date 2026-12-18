# Pruebas P1 + P2: Orchestra 2.5.0-rc.2

No es una publicación. Primero abre docs/studio/index.html en tu navegador; no necesita servidor ni Python. Es una demo ficticia, no un proyecto real.

## Revisión visual
1. Oscuro, Claro y H.
2. Pulsa cualquier nodo, inspecciona el agente, skills, dependencias y criterios.
3. Arrastra la cabecera; conecta arrastrando de un círculo de salida a una entrada o haciendo clic/tap en ambos puertos. Intenta crear un ciclo: debe rechazarse.
4. Cambia agente y skill del nodo ficticio; elimina una dependencia desde el inspector. Prueba zoom y minimapa.
5. Biblioteca → Flujos → usa una receta, añade/borra nodos y exporta. Prueba importar una receta exportada.
6. Abre Projects JSON panel en docs/projects/index.html con projects/example-state.json y prueba la pestaña Grafo en móvil. Nada se envía al servidor.

## Prueba local (sin cuota)
Desde carpeta descomprimida:

    python3 -m unittest discover -s tests -q
    for f in tests/*.cjs; do node "$f"; done

## Prueba integrado al laboratorio existente
Usa un laboratorio nuevo, no sobrescribas estado P0 o P1.

    cd ~/Descargas/Orchestra-2.5.0-rc.2
    python3 examples/preparar-p0.py --dest ../orchestra-p2-prueba
    cd ../orchestra-p2-prueba
    python3 ../Orchestra-2.5.0-rc.2/global/skills/orquestar/panel.py --serve

Abre http://127.0.0.1:8765/studio. En el laboratorio real no hay especialistas ni skills registradas inicialmente; estos son opcionales. En el grafo cambia una dependencia válida entre tareas PENDING y exporta el JSON. Detén el monitor con Ctrl+C si quieres. En otra terminal, desde la raíz del laboratorio:

    python3 ../Orchestra-2.5.0-rc.2/global/skills/orquestar/studio.py --draft ~/Descargas/orchestra-workflow.json

Revisa cambios, copia la huella confirm y repite el comando anterior seguido de --apply --confirm HUELLA. Solo tras aprobar. Si el navegador guardó el JSON en otro directorio, cambia la ruta. Vuelve a abrir Studio y confirma que se preservaron tareas, criterios y checks. Este paso no usa Claude ni tokens.

Para los especialistas sigue PRUEBAS-P1.md usando las rutas 2.5.0-rc.2. Para skills externas sigue global/skills/orquestar/STUDIO.md; no instales ECC entero. Prueba Claude Code real solo cuando lo autorices y sin dos versiones activas al mismo tiempo.
