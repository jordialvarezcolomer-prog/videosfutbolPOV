/** Un plano = 1 corte. `t`: [inicio, fin] en segundos de la jugada (referencia). Fin-inicio < duración → cámara lenta. */
export type Cam =
  | { type: "pov"; look?: "ball" | "ahead" | "scanL" | "scanR" | "boots"; at?: string; fov?: number }
  | { type: "shoulder"; side?: 1 | -1; dist?: number; h?: number; fov?: number }
  | { type: "boot"; side?: 1 | -1; dist?: number; fov?: number; ahead?: number }
  | { type: "orbit"; from: number; to: number; r?: number; h?: number; fov?: number; target?: string }
  | { type: "front"; dist?: number; h?: number; fov?: number; side?: number }
  | { type: "tv"; fov?: number }
  | { type: "net"; fov?: number }
  | { type: "keeper"; fov?: number };
export type Shot = { id: string; frames: number; t: [number, number]; cam: Cam; note: string };

/** Montaje de PRUEBA (12 planos). La escaleta definitiva de 62 cortes sustituye a esta lista. */
export const TEST_SHOTS: Shot[] = [
  { id: "s01", frames: 60, t: [1.0, 2.0], cam: { type: "pov", look: "boots" }, note: "Recepción en 1ª persona" },
  { id: "s02", frames: 60, t: [2.0, 3.0], cam: { type: "boot", side: 1 }, note: "Boot-cam: caño a Nacho" },
  { id: "s03", frames: 60, t: [2.85, 3.05], cam: { type: "orbit", from: 75, to: -20, r: 3.3, h: 1.1 }, note: "Bullet-time" },
  { id: "s04", frames: 60, t: [4.6, 5.6], cam: { type: "tv" }, note: "Televisión 2007" },
  { id: "s05", frames: 60, t: [6.0, 7.0], cam: { type: "shoulder", side: 1 }, note: "Sobre el hombro" },
  { id: "s06", frames: 60, t: [7.0, 8.0], cam: { type: "pov", look: "scanL", at: "belenguer" }, note: "POV: escaneo de defensas" },
  { id: "s07", frames: 60, t: [8.5, 9.4], cam: { type: "front", dist: 6, h: 1 }, note: "Entre Belenguer y Alexis" },
  { id: "s08", frames: 60, t: [8.93, 9.13], cam: { type: "orbit", from: 330, to: 420, r: 3.8, h: .7 }, note: "Bullet-time: entrada de Alexis" },
  { id: "s09", frames: 60, t: [10.1, 11.0], cam: { type: "pov", look: "ahead", at: "luis_garcia" }, note: "POV: portero a la salida" },
  { id: "s10", frames: 60, t: [10.8, 11.5], cam: { type: "keeper" }, note: "Regate a Luis García" },
  { id: "s11", frames: 60, t: [11.7, 12.2], cam: { type: "boot", side: -1, dist: 2.1 }, note: "Definición con la derecha" },
  { id: "s12", frames: 60, t: [12.0, 12.9], cam: { type: "net" }, note: "Dentro de la red" },
];
