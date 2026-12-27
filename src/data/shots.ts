/** Un plano = 1 corte. `t`: [inicio, fin] en segundos de la jugada (referencia). Fin-inicio < duración → cámara lenta. */
export type Cam =
  | { type: "pov"; fov?: number; pitch?: number }
  | { type: "shoulder"; side?: 1 | -1; dist?: number; h?: number; fov?: number }
  | { type: "boot"; side?: 1 | -1; dist?: number; fov?: number; ahead?: number }
  | { type: "orbit"; from: number; to: number; r?: number; h?: number; fov?: number; target?: string }
  | { type: "front"; dist?: number; h?: number; fov?: number; side?: number }
  | { type: "tv"; fov?: number; open?: [number, number] }
  | { type: "net"; fov?: number }
  | { type: "keeper"; fov?: number };
export type Shot = { id: string; frames: number; t: [number, number]; cam: Cam; note: string; /** continúa el plano anterior: sin destello ni sonido de corte */ cont?: boolean };

/** Primero la jugada entera desde la televisión, sin cortes; después la misma jugada en primera persona. */
const pov = (id: string, frames: number, a: number, b: number, note: string, cont = true): Shot => ({ id, frames, t: [a, b], cam: { type: "pov" }, note, cont });
export const GOAL_SHOTS: Shot[] = [
  { id: "tv", frames: 960, t: [0, 16], cam: { type: "tv", open: [.1, 1.5] }, note: "TV: jugada completa a velocidad real" },
  pov("pov1", 66, .9, 2.0, "Recepción", false), pov("pov2", 150, 2.0, 3.4, "Paredes y caño a Nacho (lento)"), pov("pov3", 288, 3.4, 8.2, "Carrera por el centro"),
  pov("pov4", 150, 8.2, 9.65, "Belenguer y Alexis (lento)"), pov("pov5", 48, 9.65, 10.45, "Al área"), pov("pov6", 156, 10.45, 11.9, "Luis García (lento)"), pov("pov7", 72, 11.9, 12.9, "Definición y gol"),
];
