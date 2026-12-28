# Vídeos de fútbol POV

Messi vs. Getafe (18-04-2007) en Remotion + React Three Fiber, 1080x1920 a 60 FPS.

- `asset-library/`: personajes, animaciones, estadio, objetos y sonido reutilizables.
- `src/data/goal.ts`: trayectorias, toques y acciones del gol.
- `src/data/shots.ts`: montaje, un elemento por corte.
- `src/data/captions.json`: subtítulos `[{ "text", "start", "end" }]` en segundos de vídeo. Se activan con `showSubtitles`.

```bash
npm install
npm run studio
npm run render
```

Con GPU: `REMOTION_GL=angle npm run render`.

La edición por defecto (`GOAL_SHOTS`, unos 23 s) alterna primera persona, planos a ras de césped, televisión, frontal, portero y red; tras la celebración, repite a cámara lenta solo el regate al portero y el remate, y corta cuando entra el balón para que el vídeo haga bucle.
Imagen: `src/scene/post.ts` (ACES, profundidad de campo, desenfoque de movimiento, oclusión), `src/scene/turf.ts` (sombras de contacto y césped arrancado). La red es una tela simulada que el balón deforma (`src/engine/net.ts`).
`npm run check:contacts` comprueba sin renderizar que nadie se atraviesa, que la bota toca el balón y que ningún pie se hunde.
Tras cambiar trayectorias o toques en `goal.ts`, `npm run motion` recalcula las carreras y los toques a partir de la captura de movimiento.
