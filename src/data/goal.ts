import motion from "../../asset-library/animations/messi_getafe_motion.json";
/**
 * Coreografía del gol en coordenadas de campo (metros), estimada a mano sobre el vídeo de referencia
 * usando las líneas del campo (línea de medios, área, punto de penalti, área pequeña). Error esperado: ~1 m.
 * t = segundos del vídeo de referencia. +X hacia la portería del Getafe (x=52.5), +Z banda derecha.
 */
export type Key = [t: number, x: number, z: number];
export type ActionKey = { clip: string; at: number; until?: number; speed?: number };
/** styles: sustituye el ciclo de carrera por otro clip entre dos instantes, sin perder el paso. Solo afecta a los brazos: las piernas vienen de captura de movimiento. */
export type ActorDef = { model: string; path: Key[]; actions?: ActionKey[]; styles?: [clip: string, from: number, to: number][]; dribble?: boolean; ready?: [number, number][]; /** no gira aunque el balón lo rebase */ holdYaw?: [number, number]; /** ventana en la que Messi puede pasarle más cerca */ nutmeg?: [number, number] };

const g = "getafe_defenders_2007";
export const ACTORS: Record<string, ActorDef> = {
  messi: {
    model: "messi_2007", dribble: true,
    path: [[-1, -6.8, 31], [0, -6.7, 30.8], [1.2, -6.4, 30.4], [1.75, -5.7, 29.8], [2.2, -5.1, 28.9], [2.6, -4.1, 28.2], [2.95, -3.05, 27.6], [3.2, -1.9, 28], [3.45, -.7, 27.85], [3.75, .7, 26.5], [4, 1.6, 25.1], [4.5, 3.5, 22.7], [5, 5.5, 20.3], [5.5, 7.8, 18.2], [6, 10.2, 16.2], [6.5, 13, 14.5], [7, 16.2, 13], [7.5, 20.1, 12], [7.9, 23.3, 11.55], [8.2, 25.4, 11.65], [8.5, 27.3, 10], [8.75, 29.1, 8.5], [9, 31.1, 7.95], [9.25, 33.2, 8.15], [9.5, 35.3, 7.6], [9.8, 37.8, 6], [10.15, 40.2, 5.3], [10.5, 42, 5.8], [10.8, 43.3, 7.4], [11.15, 44.9, 8.85], [11.5, 47, 9.3], [11.9, 49.2, 9.7], [12.3, 50.6, 10.2], [12.8, 51, 10.4], [13.5, 51, 10.6], [14.2, 49.9, 12.8], [15, 47, 18], [15.9, 43.6, 24], [16.6, 42, 27], [17.2, 41.6, 27.8], [19, 41.5, 28]],
    actions: [{ clip: "shot_right_lift", at: 11.93, until: 12.95 }, { clip: "get_up", at: 12.95 }, { clip: "celebrate_arms", at: 16.7 }],
    styles: [["celebrate_run", 14, 16.8]],
  },
  paredes: { model: `${g}/paredes`, path: [[-1, 4, 33], [0, 1.4, 33], [.8, -1.8, 32.2], [1.4, -3.9, 31.5], [1.8, -4.6, 31.1], [2.2, -4.9, 30.9], [2.6, -4.9, 30.7], [3, -4.2, 30], [3.5, -2.4, 28.8], [4, -.4, 27], [4.5, 1.6, 25.1], [5, 3.5, 23], [6, 7.7, 18.9], [7, 13.2, 15.9], [8, 20.6, 14.4], [9, 28.2, 13], [10, 34, 11.8], [11, 38.5, 10.8], [12, 41, 10], [14, 40, 6], [19, 28, -3]], ready: [[1.1, 1.75]], styles: [["arms_thrown", 12.8, 15.2]] },
  nacho: { model: `${g}/nacho`, path: [[-1, -6, 24.5], [0, -6.6, 25.6], [1, -5.2, 26.6], [1.8, -3, 26.95], [2.4, -1.7, 26.95], [2.8, -1.15, 26.92], [3.38, -1.12, 26.88], [3.7, -1.15, 26.3], [4.1, -.1, 25.3], [4.5, 3, 23.6], [5, 5.1, 21.7], [5.5, 7.3, 19.6], [6, 9.7, 17.6], [6.5, 12.5, 15.9], [7, 15.7, 14.4], [7.5, 19.5, 13.4], [8, 23.3, 12.6], [8.5, 26.3, 11.8], [9, 28.8, 11], [10, 35, 9.6], [11, 40, 9], [12, 43.6, 8.8], [13, 44, 7], [16, 37, 1], [19, 30, -2]], actions: [{ clip: "beaten_side_on", at: 3.04 }], ready: [[1.6, 3.4]], holdYaw: [3.0, 3.42], nutmeg: [2.6, 3.6], styles: [["chase_reach_left", 5.2, 7.9], ["hands_on_head", 12.9, 19]] },
  centro24: { model: `${g}/reference_24`, path: [[-1, 3, 18], [0, 2, 16.5], [1, .6, 14.5], [2, -.8, 14.5], [3, -2.4, 16.4], [3.5, -2.6, 17.4], [4, -1.8, 17.8], [5, 2, 16.6], [6, 6.2, 13.2], [7, 11.8, 9.8], [8, 18.6, 7.2], [9, 25.4, 4.4], [10, 31, 2.8], [11, 34.8, 2.6], [12, 36.6, 2.4], [19, 37, 2.4]] },
  belenguer: { model: `${g}/belenguer`, path: [[-1, 21, 17], [4, 23, 15.4], [6.5, 26.6, 13.6], [7, 27.2, 13.1], [7.5, 28, 12.5], [8, 28.4, 12.1], [8.3, 28.6, 12.3], [8.6, 28.9, 12.1], [9, 30, 11], [9.4, 32.4, 10], [10, 36.6, 8.9], [11, 41.6, 11.2], [12, 44, 11], [13, 43, 9.5], [16, 36, 6], [19, 29, 3]], ready: [[6.2, 8.3]], actions: [{ clip: "lunge_miss", at: 8.34 }], styles: [["hands_on_head", 13.1, 19]] },
  alexis: { model: `${g}/alexis`, path: [[-1, 34.6, 4], [5, 34.4, 4.4], [7.5, 34.8, 4.8], [8.2, 34.7, 4.9], [8.6, 34.2, 5.3], [8.9, 33.2, 6.1], [9.15, 32.7, 6.5], [9.5, 32.5, 6.65], [11.3, 32.5, 6.65], [12.2, 33.6, 6.6], [13.4, 35, 6.4], [15, 36.2, 5.4], [19, 34, 1]], ready: [[6, 8.45]], actions: [{ clip: "slide_tackle", at: 9, until: 10.3 }, { clip: "rise_slide", at: 10.3 }], styles: [["hands_on_head", 12.7, 19]] },
  cortes: { model: `${g}/cortes`, path: [[-1, 34, -9], [6, 34.5, -9], [8, 35.6, -8.4], [9, 36.8, -4.2], [9.5, 38.6, -1.6], [10, 41.2, .2], [10.5, 44, .7], [11, 46.6, 1.6], [11.5, 49.4, 3.4], [11.9, 51.2, 4.9], [12.2, 51.9, 5.2], [12.6, 52.2, 5], [14, 52.2, 5], [15.2, 51, 4], [17, 48, 2.4], [19, 45, 1]], actions: [{ clip: "goal_line_slide", at: 12.12, until: 12.95 }, { clip: "rise_line", at: 12.95 }], styles: [["arms_thrown", 14.05, 16.4]] },
  luis_garcia: { model: `${g}/luis_garcia_gk`, path: [[-1, 50.5, 1], [8, 50.2, 2], [9, 49.8, 2.6], [9.5, 49, 3], [10, 47.4, 3.5], [10.4, 45.8, 4], [10.7, 44.9, 4.6], [11, 44.4, 5.3], [11.3, 44.2, 5.6], [13.4, 44.2, 5.6], [14.6, 45.4, 5], [16.5, 48.4, 3.4], [19, 50.4, 1]], ready: [[-1, 9.2]], actions: [{ clip: "gk_rush_dive", at: 10.98, until: 12.2 }, { clip: "rise_keeper", at: 12.2 }], styles: [["arms_thrown", 13.4, 15.8]] },
  etoo: { model: "etoo_2007", path: [[-1, 14, 0], [5, 19, -1], [7, 22.4, .2], [8, 25.4, -.8], [8.5, 28, -1.6], [9, 31, -2.2], [9.5, 34.4, -2.5], [10, 37.8, -2.4], [10.5, 41, -1.9], [11, 43.8, -1], [11.5, 46, .4], [12, 47.6, 1.8], [12.6, 48.3, 2.4], [13.6, 49, 4.2], [15, 48.4, 11], [16.4, 45.6, 18.6], [17.6, 43.2, 25], [18.2, 42.7, 26.5], [19, 42.6, 26.7]], styles: [["celebrate_run", 12.7, 17.8]], actions: [{ clip: "celebrate_arms", at: 18 }] },
  xavi: { model: "xavi_2007", path: [[-1, -9.2, 26.4], [0, -9.2, 26], [1, -10.2, 24.4], [2.5, -10.4, 22.4], [4, -6.5, 17], [5, .8, 10.5], [6, 8.2, 5.4], [7, 13.6, 2.8], [8, 19.6, 1], [9, 25.4, -.6], [10, 30.6, -.8], [12, 37.6, .4], [14, 40.5, 11], [16, 41, 19.4], [17.6, 40.4, 25.6], [18.2, 40.3, 26.6], [19, 40.3, 26.8]], styles: [["celebrate_run", 12.8, 17.8]] },
  deco: { model: "deco_2007", path: [[-1, -8, 11], [0, -7, 10], [4, -2, 3], [6, 6, -2], [8, 17, -5], [10, 29, -5], [12, 40, -4], [14, 44, 3], [16, 44.4, 14], [18.2, 41.5, 25], [19, 41.4, 25.5]], styles: [["celebrate_run", 12.8, 18]] },
  gudjohnsen: { model: "gudjohnsen_2007", path: [[-1, 14, -14], [5, 17, -13], [8, 25, -12], [10, 36, -10], [11, 42, -7.6], [12, 46.5, -4.7], [13, 48.2, -2.2], [15, 46.8, 6.4], [17, 44.4, 18.6], [18.4, 43.4, 24.4], [19, 43.3, 24.9]], styles: [["celebrate_run", 13, 18.2]] },
  arbitro: { model: "referee_2007/perez_burrull", path: [[-1, -1, 11], [2, -.4, 8], [4, 2, 7], [5, 6, 7.6], [6, 10.4, 6.8], [7, 14.6, 4.8], [8, 19.4, 3.6], [9, 24.6, 1.4], [10, 29.8, -.2], [12, 36, -1.4], [13, 37, -1.6], [15, 30, -1], [19, 16, 0]] },
  linier: { model: "referee_2007/assistant_1", path: [[-1, 20, 35.4], [5, 24, 35.4], [7, 28, 35.4], [9, 35, 35.4], [11, 45, 35.4], [12, 48.5, 35.4], [14, 48, 35.4], [19, 20, 35.4]] },
  puyol: { model: "puyol_2007", path: [[-1, -26, 4], [6, -14, 4], [12, 4, 5], [19, 26, 14]] },
  iniesta: { model: "iniesta_2007", path: [[-1, -8, -9], [5, 2, -11], [9, 21, -13], [12, 35, -10], [15, 41, 4], [18, 40, 22], [19, 40, 23.4]] },
  zambrotta: { model: "zambrotta_2007", path: [[-1, -22, 25], [4, -13, 26], [9, 8, 26], [12, 20, 27], [16, 34, 28], [17.8, 39, 28.4], [19, 39.8, 28.4]] },
  jorquera: { model: "jorquera_2007", path: [[-1, -46, 0], [19, -40, 0]] },
};

/** Toques previstos. motion_match.py los mueve (±win) al instante en que la zancada adelanta esa bota y escribe el resultado en messi_getafe_motion.json. */
export type Touch = { t: number; foot: "L" | "R"; x: number; z: number };
const p = (t: number, foot: "L" | "R" = "L", win = .22, any = false) => ({ t, foot, win, any });
export const TOUCH_PLAN = [
  p(1.3, "L", .12), p(1.72), p(2.1, "L", .2), p(2.5), p(2.95, "L", .1), p(3.75, "L", .12), p(4.15), p(4.6), p(5.05), p(5.5), p(5.95), p(6.4), p(6.85), p(7.3), p(7.75), p(8.15), p(8.5, "L", .16), p(8.9), p(9.35), p(9.75), p(10.15), p(10.5, "L", .16), p(10.85, "L", .16), p(11.4, "L", .16),
];
export const TOUCHES = motion.touches as Touch[];
export const SHOT_T = 11.93;
export const NET_T = 12.47;
/** El balón cruza la línea de gol. */
export const LINE_T = 12.25;
/** Balón antes de que lo toque Messi: [t, x, y, z] */
export const BALL_IN: [number, number, number, number][] = [[-1, -9.6, .11, 24.6], [.35, -9.1, .11, 25.6], [1.3, -6.2, .11, 29.97]];
/** Salida del remate: posición (m) y velocidad (m/s). El vuelo, el choque con la red y los botes los calcula engine/net.ts. */
export const SHOT_FROM = [49.7, .11, 9.5], SHOT_V = [8.95, 5.5, -21];
