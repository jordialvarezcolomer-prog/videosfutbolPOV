# Biblioteca de activos

Índice: `library_manifest.json`. Regenerar todo: `pip install bpy numpy pillow && ./build_all.sh` (Python 3.13).

- **Nuevo jugador:** añade una línea `P(...)` en `blender_scripts/define_roster.py` (rasgos, pelo, dorsal, equipación), ejecútalo y luego `python build_character.py <id>` y `python build_manifest.py`.
- **Nueva equipación:** añade una entrada a `TEAMS` en `blender_scripts/kits.py`.
- **Nuevo gesto:** añade poses clave a `CLIPS` en `blender_scripts/export_animations.py`. Sirve para todos los personajes.
- **Revisión visual:** `python preview.py salida.png personaje.glb [--face]` y `python preview_anim.py salida.png <id> <clip>...`.

`define_roster.py` reescribe los parámetros de `profile.json` (conserva `generated`): los cambios permanentes van en ese script.

## Origen y licencias

- Malla humana, morphs, pieles y pelo: MakeHuman, CC0 (`source_data/LICENSE.txt`), obtenidos del paquete npm `ara3d-data`.
- Carreras, giros y frenadas (`mocap/cmu_db.npz`): captura de movimiento de CMU, libre para uso comercial y de investigación; conversión a BVH de B. Hahne. *The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.*
- Acciones sueltas (remate, entrada, estirada, celebración), estadio, objetos, texturas de equipación y sonido: generados por los scripts de este repositorio.
- Los escudos, la marca técnica y la publicidad son genéricos.

## Límites conocidos

- Las caras son aproximaciones con sliders, no escaneos: distinguen a los jugadores, pero no son retratos.
- Las posiciones del gol se estimaron a mano sobre el vídeo de referencia (error esperado de ~1 m).
- La captura es de personas corriendo sin balón: se adapta a cada trayectoria y los toques se ajustan a la zancada; no son los movimientos medidos de los jugadores.
- Estadio simplificado; las medidas de las gradas son aproximadas.
