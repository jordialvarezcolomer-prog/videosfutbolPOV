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

Mixamo: els FBX van a `asset-library/mocap/mixamo/` (*Without Skin*, 60 fps, sense *In Place*). No es pugen al repositori; cal tenir-los en local per tornar a generar l'escena. Un cop copiats:

```bash
python v5/tools/mixamo.py
```

A les seqüències de `build.py` es criden com `mx:Nom` i `mx:Nom*5` repeteix el cicle.

Messi té proporcions pròpies (`BODY` a `perform.py`) i gambada curta: a cada tram de `MESSI`, `k` encongeix la passa, `lo` abaixa el maluc i `r` puja la cadència.
