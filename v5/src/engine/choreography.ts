import { ACTORS, PERF } from "../data/goal";
const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
export const smooth = (a: number, b: number, v: number) => { const t = clamp((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const N = PERF.frames, HZ = PERF.hz, at = (t: number) => { const f = clamp(t * HZ, 0, N - 1.001), i = Math.floor(f); return [i, f - i] as const; };
export type Track = number[][];
export const TRACKS: Record<string, Track> = Object.fromEntries(Object.entries(ACTORS).map(([k, a]) => [k, a.track]));
export function sample(tr: Track, t: number) {
  const [i, u] = at(t), a = tr[i], b = tr[i + 1], [j] = at(t - .05), [k] = at(t + .05), c = tr[j], d = tr[k], dt = Math.max(1, k - j) / HZ;
  return { x: a[0] + (b[0] - a[0]) * u, z: a[1] + (b[1] - a[1]) * u, yaw: a[2] + (b[2] - a[2]) * u, v: Math.hypot(d[0] - c[0], d[1] - c[1]) / dt };
}
export function ballAt(t: number): [number, number, number] { const [i, u] = at(t), a = PERF.ball[i], b = PERF.ball[i + 1]; return [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u]; }
/** Orientació de la pilota: roda exactament la distància recorreguda, tram a tram, i conserva el gir quan canvia de direcció. */
const spin: number[][] = [[0, 0, 0, 1]];
for (let i = 1; i < N; i++) {
  const a = PERF.ball[i - 1], b = PERF.ball[i], dx = b[0] - a[0], dz = b[2] - a[2], d = Math.hypot(dx, dz), h = d / .11 / 2, s = d > 1e-7 ? Math.sin(h) / d : 0, [x, y, z, w] = [dz * s, 0, -dx * s, Math.cos(h)], [X, Y, Z, W] = spin[i - 1];
  spin.push([w * X + x * W + y * Z - z * Y, w * Y - x * Z + y * W + z * X, w * Z + x * Y - y * X + z * W, w * W - x * X - y * Y - z * Z]);
}
export const ballSpin = (t: number) => { const [i, u] = at(t), a = spin[i], b = spin[i + 1]; return a.map((v, k) => v + (b[k] - v) * u) as [number, number, number, number]; };
/** Posició mitjana en una finestra: la càmera segueix el cos, no cada passa. */
export function drift(id: string, t: number, win: number) { let x = 0, z = 0, w = 0; for (let k = -12; k <= 12; k++) { const p = sample(TRACKS[id], clamp(t + (k / 12) * win, 0, (N - 2) / HZ)), g = 13 - Math.abs(k); x += p.x * g; z += p.z * g; w += g; } return { x: x / w, z: z / w }; }
