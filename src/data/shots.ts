/** Un plano = 1 corte. `t`: [inicio, fin] en segundos de la jugada (referencia). Fin-inicio < duración → cámara lenta. */
export type Cam =
  | { type: "pov"; fov?: number; pitch?: number }
  | { type: "shoulder"; side?: 1 | -1; dist?: number; h?: number; fov?: number }
  | { type: "boot"; side?: 1 | -1; dist?: number; fov?: number; ahead?: number }
  | { type: "orbit"; from: number; to: number; r?: number; h?: number; fov?: number; target?: string }
  | { type: "front"; dist?: number; h?: number; fov?: number; side?: number }
  | { type: "tv"; fov?: number; open?: [number, number] }
  | { type: "net"; fov?: number }
  | { type: "track"; dist?: number; h?: number; fov?: number; ang?: number; lead?: number; focus?: string }
  | { type: "keeper"; fov?: number };
export type Shot = { id: string; frames: number; t: [number, number]; cam: Cam; note: string; /** continúa el plano anterior: sin destello ni sonido de corte */ cont?: boolean; replay?: boolean };

const S = (id: string, a: number, b: number, speed: number, cam: Cam, note: string, extra: Partial<Shot> = {}): Shot => ({ id, frames: Math.round(((b - a) / speed) * 60), t: [a, b], cam, note, ...extra });
/** La jugada avanza sin saltos mientras cambia la perspectiva; al final, repetición entera desde la televisión. */
export const GOAL_SHOTS: Shot[] = [
  S("tv1", .45, 2.05, 1, { type: "tv", open: [.4, 1.3] }, "Recibe de Xavi junto a la banda"),
  S("side1", 1.95, 2.95, .85, { type: "track", dist: 4.6, h: .75, fov: 46, ang: -70, lead: .5 }, "Se va de Paredes"),
  S("pov1", 2.55, 3.75, .55, { type: "pov" }, "Caño a Nacho en primera persona"),
  S("cano", 2.85, 3.95, .5, { type: "track", dist: 4.4, h: .55, fov: 46, ang: 62, lead: .8 }, "El caño, a ras de césped"),
  S("tv2", 3.8, 5.6, 1, { type: "tv" }, "Cruza el medio campo perseguido"),
  S("front1", 5.5, 6.7, 1, { type: "track", dist: 5.2, h: 1.15, fov: 44, ang: 22, lead: .2 }, "Esprint de cara"),
  S("pov2", 6.6, 7.9, 1, { type: "pov" }, "Lo que ve Messi: Belenguer espera"),
  S("belen", 7.8, 8.9, .6, { type: "track", dist: 5.4, h: .8, fov: 46, ang: 125, lead: .8 }, "Quiebro a Belenguer"),
  S("pov3", 8.65, 9.55, .6, { type: "pov" }, "Alexis se tira"),
  S("tv3", 9.0, 10.4, .9, { type: "tv" }, "Entra en el área"),
  S("keeper", 10.3, 11.2, .6, { type: "keeper" }, "Se va de Luis García"),
  S("pov4", 11.0, 11.98, .75, { type: "pov" }, "Portería a la vista"),
  S("shot", 11.55, 12.3, .4, { type: "track", dist: 4.4, h: .6, fov: 48, ang: -112, lead: .7 }, "Remate con la derecha"),
  S("net", 12.0, 12.95, .8, { type: "net" }, "Dentro de la red"),
  S("tv4", 12.4, 14.6, 1, { type: "tv" }, "El Camp Nou estalla"),
  S("fest", 14.5, 16.6, 1, { type: "track", dist: 5.5, h: 1.2, fov: 46, ang: 12, lead: 0 }, "Celebración"),
  S("rep", .7, 13.2, 1, { type: "tv", open: [.7, 1.4] }, "Repetición completa", { replay: true }),
];
/** Plano lateral continuo para revisar la animación (composición MotionReview). */
export const REVIEW_SHOTS: Shot[] = [{ id: "rev", frames: 1080, t: [0, 18], cam: { type: "track", dist: 7, h: 1.5, fov: 30, ang: -90 }, note: "revisión" }];
