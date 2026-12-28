/**
 * Red de la portería del Getafe: tela de nudos y cuerdas (Verlet) acoplada con el balón.
 * Se simula una vez desde el remate y se guarda a 60 Hz: el resultado no depende del orden en que se rendericen los fotogramas.
 */
const G = 52.5, HW = 3.72, TOP = 1, BOT = 2.1, R = .15, M_BALL = .43, M_KNOT = .035, H = 1 / 240, STEPS = 4.5 * 240, SAVE = 4;
const prof = (v: number) => G + BOT + (TOP - BOT) * v ** 1.6;
/** Mismos paneles que `goal()` en build_stadium_campnou.py, en ejes de la escena (x, y arriba, z). */
const PANELS: [(u: number, v: number) => number[], number, number][] = [
  [(u, v) => [prof(v) + .10 * Math.sin(Math.PI * u) * Math.sin(Math.PI * v), 2.5 * v, -HW + 2 * HW * u], 56, 20],
  [(u, v) => [G + TOP * v, 2.5 - .07 * Math.sin(Math.PI * v), -HW + 2 * HW * u], 56, 8],
  ...[-HW, HW].map((z): [(u: number, v: number) => number[], number, number] => [(u, v) => [G + (prof(v) - G) * u, 2.5 * v, z], 14, 20]),
];
const key = (x: number, y: number, z: number) => `${Math.round(x * 50)},${Math.round(y * 50)},${Math.round(z * 50)}`;

export type NetSim = { t0: number; hz: number; n: number; base: Float32Array; frames: Float32Array[]; ball: Float32Array; index: Map<string, number>; hit: number };
export function simulateNet(t0: number, p0: number[], v0: number[]): NetSim {
  const pos: number[] = [], index = new Map<string, number>(), E: [number, number, number][] = [];
  const node = (q: number[]) => { const k = key(q[0], q[1], q[2]); let i = index.get(k); if (i === undefined) { i = pos.length / 3; index.set(k, i); pos.push(...q); } return i; };
  for (const [f, nu, nv] of PANELS) for (let i = 0; i <= nu; i++) for (let j = 0; j <= nv; j++) { const a = node(f(i / nu, j / nv)); if (i < nu) E.push([a, node(f((i + 1) / nu, j / nv)), 0]); if (j < nv) E.push([a, node(f(i / nu, (j + 1) / nv)), 0]); }
  const base = Float32Array.from(pos), p = Float64Array.from(pos), q = Float64Array.from(pos), n = pos.length / 3, w = new Float64Array(n);
  for (const e of E) e[2] = Math.hypot(pos[e[0] * 3] - pos[e[1] * 3], pos[e[0] * 3 + 1] - pos[e[1] * 3 + 1], pos[e[0] * 3 + 2] - pos[e[1] * 3 + 2]) * 1.06;       // algo de holgura
  for (let i = 0; i < n; i++) { const [x, y, z] = [pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]]; w[i] = x < G + .03 || y < .02 || (y > 2.47 && Math.abs(z) > HW - .02) ? 0 : 1; }     // postes, larguero, suelo y tirantes
  const b = [...p0], v = [...v0], frames: Float32Array[] = [], ball: number[] = []; let hit = 0;
  for (let s = 0; s <= STEPS; s++) {
    if (s % SAVE === 0) { frames.push(Float32Array.from(p)); ball.push(...b); }
    for (let i = 0; i < n * 3; i++) { if (!w[(i / 3) | 0]) continue; const x = p[i]; p[i] += (x - q[i]) * .985 - (x - base[i]) * 20 * H * H; q[i] = x; }
    v[1] -= 9.81 * H; for (let c = 0; c < 3; c++) { v[c] *= 1 - .12 * H; b[c] += v[c] * H; }
    if (b[1] < .11) { b[1] = .11; v[1] = Math.abs(v[1]) > .6 ? -v[1] * .5 : 0; v[0] *= .9; v[2] *= .9; } if (b[1] < .115) { v[0] *= 1 - 1.6 * H; v[2] *= 1 - 1.6 * H; }
    for (let it = 0; it < 7; it++) {
      for (const [i, j, L] of E) { const a = i * 3, c = j * 3, dx = p[c] - p[a], dy = p[c + 1] - p[a + 1], dz = p[c + 2] - p[a + 2], d = Math.sqrt(dx * dx + dy * dy + dz * dz), W = w[i] + w[j]; if (d <= L || !W) continue; const k = (d - L) / d / W; p[a] += dx * k * w[i]; p[a + 1] += dy * k * w[i]; p[a + 2] += dz * k * w[i]; p[c] -= dx * k * w[j]; p[c + 1] -= dy * k * w[j]; p[c + 2] -= dz * k * w[j]; }
      for (let i = 0; i < n; i++) { const a = i * 3, dx = p[a] - b[0]; if (dx > R || dx < -R) continue; const dy = p[a + 1] - b[1], dz = p[a + 2] - b[2], d = Math.sqrt(dx * dx + dy * dy + dz * dz); if (d >= R || d < 1e-6) continue; if (!hit) hit = t0 + s * H;
        const k = (R - d) / d, wb = 1 / M_BALL, wn = w[i] / M_KNOT, f = wb / (wb + wn), r = wn / (wb + wn); for (const [c, e] of [[0, dx], [1, dy], [2, dz]] as const) { p[a + c] += e * k * r; const m = e * k * f; b[c] -= m; v[c] -= (m / H) * .9; } }        // reparto según masas: el balón se frena, la red se hunde
    }
  }
  return { t0, hz: 1 / (H * SAVE), n, base, frames, ball: Float32Array.from(ball), index, hit };
}
export const nodeOf = (s: NetSim, x: number, y: number, z: number) => s.index.get(key(x, y, z)) ?? -1;
