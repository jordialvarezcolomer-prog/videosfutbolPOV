# Vídeos de fútbol POV

Messi vs. Getafe (18-04-2007) en Remotion + React Three Fiber, 1080x1920 a 60 FPS.

- `asset-library/`: personajes, animaciones, estadio, objetos y sonido reutilizables.
- `src/data/goal.ts`: trayectorias, toques y acciones del gol.
- `src/data/shots.ts`: montaje, un elemento por corte.
- `src/data/captions.json`: subtítulos `[{ "text", "start", "end" }]` en segundos de vídeo. Se activan con `showSubtitles`.

```bash
npm install
npm run studio
npm run render:test
```

Con GPU: `REMOTION_GL=angle npm run render:test`.
