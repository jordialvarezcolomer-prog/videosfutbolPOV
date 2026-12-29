/** Un sol pla continu: lateral baixa. */
export type Cam = { type: "side"; dist: number; h: number; fov: number; /** revisió: primer pla del cap, vist des d'aquest angle (graus respecte d'on mira) */ head?: number };
export type Shot = { id: string; frames: number; t: [number, number]; cam: Cam; note: string };
export const TEST_SHOTS: Shot[] = [{ id: "prova", frames: 300, t: [0, 5], cam: { type: "side", dist: 7, h: .85, fov: 32 }, note: "Arrencada, retall a Paredes i sortida davant de Nacho" }];
