# v5 · prova de 5 s (arrencada i dos primers regats)

Còpia de treball. La versió anterior (24 s) segueix intacta a `src/`.

- `bvh/` · captures de moviment de la Universitat Carnegie Mellon (mocap.cs.cmu.edu, ús lliure; creat amb finançament de NSF EIA-0196217).
- `tools/perform.py` · enllaça captures llargues, n'extreu el recorregut, clava els recolzaments i porta la bota a la pilota (IK).
- `tools/build.py` · l'escena: jugadors, defenses, tocs i pilota → `asset-library/v5/performance.*`.
- `tools/check.py` · mesures amb la malla real de les botes: contacte amb la pilota, sola respecte de la gespa i lliscament.
- `src/` · motor, càmera, llum i vídeo.

```bash
python v5/tools/build.py && python v5/tools/check.py
```

```bash
npx remotion render v5/src/index.ts MessiGetafe out/v5-prova.mp4
```

Animacions pròpies (Mixamo o altres): deixeu-les a `asset-library/mocap/mixamo/` en FBX, *Without Skin*, 60 fps i sense *In Place*.
