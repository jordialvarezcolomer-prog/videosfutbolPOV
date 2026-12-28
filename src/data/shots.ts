/** Un plano = 1 corte. `t`: [inicio, fin] en segundos de la jugada (referencia). Fin-inicio < duración → cámara lenta. */
export type Cam =
  | { type: "pov"; fov?: number; pitch?: number; /** metros por delante del cuerpo */ fwd?: number }
  | { type: "shoulder"; side?: 1 | -1; dist?: number; h?: number; fov?: number }
  | { type: "boot"; side?: 1 | -1; dist?: number; fov?: number; ahead?: number }
  | { type: "orbit"; from: number; to: number; r?: number; h?: number; fov?: number; target?: string }
  | { type: "front"; dist?: number; h?: number; fov?: number; side?: number }
  | { type: "tv"; fov?: number; open?: [number, number] }
  | { type: "net"; fov?: number }
  | { type: "track"; dist?: number; h?: number; fov?: number; ang?: number; lead?: number; focus?: string; /** altura a la que apunta */ aim?: number }
  | { type: "fixed"; pos: [number, number, number]; look: [number, number, number]; /** parte del encuadre que sigue al balón */ follow?: number; fov?: number }
  | { type: "keeper"; fov?: number; h?: number };
export type Shot = { id: string; frames: number; t: [number, number]; cam: Cam; note: string; /** continúa el plano anterior: sin destello ni sonido de corte */ cont?: boolean; replay?: boolean };

const S = (id: string, a: number, b: number, speed: number, cam: Cam, note: string, extra: Partial<Shot> = {}): Shot => ({ id, frames: Math.round(((b - a) / speed) * 60), t: [a, b], cam, note, ...extra });
/**
 * Montaje para TikTok (~23 s): planos bajos y cortos, primera persona en cada regate y dos planos de televisión para situar la jugada.
 * Acaba con 3 s de cámara lenta del regate al portero y la definición, y corta cuando entra el balón: enlaza con el primer plano en bucle.
 */
export const GOAL_SHOTS: Shot[] = [
  S("rec", .95, 2.05, 1, { type: "track", dist: 6.4, h: .34, fov: 32, ang: 38, lead: .3, aim: .95 }, "Recibe y arranca, a ras de césped"),
  S("pov1", 2.0, 3.2, .65, { type: "pov" }, "Paredes y el caño a Nacho en primera persona"),
  S("cano", 2.72, 3.75, .5, { type: "track", dist: 6, h: .32, fov: 34, ang: 62, lead: .9, aim: .85 }, "El caño, a ras de césped"),
  S("tv2", 3.7, 5.2, 1, { type: "tv" }, "Cruza el medio campo perseguido"),
  S("front1", 5.1, 6.4, 1, { type: "track", dist: 5.4, h: .42, fov: 36, ang: 14, lead: .2, aim: .98 }, "Esprint de cara"),
  S("pov2", 6.35, 7.7, 1, { type: "pov" }, "Lo que ve Messi: Belenguer espera"),
  S("belen", 7.6, 8.75, .6, { type: "track", dist: 6.6, h: .36, fov: 34, ang: 125, lead: .8, aim: .9 }, "Quiebro a Belenguer"),
  S("pov3", 8.6, 9.45, .6, { type: "pov" }, "Alexis se tira"),
  S("low", 9.35, 10.35, 1, { type: "track", dist: 6.2, h: .34, fov: 34, ang: -64, lead: .5, aim: .9 }, "Entra en el área"),
  S("keeper", 10.25, 11.25, .55, { type: "keeper" }, "Regate a Luis García desde detrás del portero"),
  S("pov4", 11.15, 11.8, .8, { type: "pov", fwd: .12 }, "Portería a la vista"),
  S("shot", 11.62, 12.2, .4, { type: "track", dist: 5.8, h: .34, fov: 34, ang: -112, lead: .7, aim: .85 }, "Remate con la derecha"),
  S("net", 12.1, 12.95, .6, { type: "net" }, "La red se hunde"),
  S("fest", 14.3, 16.3, 1, { type: "track", dist: 6, h: .5, fov: 38, ang: 40, lead: 0, aim: 1.05 }, "Celebración"),
  S("rep1", 10.5, 11.2, 7 / 15, { type: "track", dist: 6, h: .3, fov: 38, ang: -72, lead: .6, aim: .8 }, "Repetición: el regate al portero", { replay: true }),
  S("rep2", 11.78, 12.28, 1 / 3, { type: "fixed", pos: [47.3, .42, 14.4], look: [51.2, 1.05, 5], follow: .25, fov: 42 }, "Repetición: la definición; corta cuando entra", { replay: true }),
];
/** Plano lateral continuo para revisar la animación (composición MotionReview). */
export const REVIEW_SHOTS: Shot[] = [{ id: "rev", frames: 1080, t: [0, 18], cam: { type: "track", dist: 7, h: 1.5, fov: 30, ang: -90 }, note: "revisión" }];
