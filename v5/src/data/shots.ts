/** Un sol pla continu: lateral baixa. */
export type Cam = { type: "side"; dist: number; h: number; fov: number };
export type Shot = { id: string; frames: number; t: [number, number]; cam: Cam; note: string };
export const TEST_SHOTS: Shot[] = [{ id: "prova", frames: 300, t: [0, 5], cam: { type: "side", dist: 5.5, h: .42, fov: 37 }, note: "Arrencada, retall a Paredes i sortida davant de Nacho" }];
