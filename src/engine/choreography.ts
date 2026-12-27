import { ACTORS, ActorDef, BALL_IN, BALL_OUT, SHOT_T, Touch, TOUCHES } from "../data/goal";

const HZ = 120, T0 = -1, T1 = 19, N = (T1 - T0) * HZ + 1;
/** Velocidad propia (m/s) y zancada (m por ciclo) de cada clip de locomoción: ver animations/clips.json */
export const GAITS = [
  { clip: "idle", v: 0, stride: .8 }, { clip: "walk", v: 1.035, stride: 1.076 }, { clip: "jog", v: 3.02, stride: 2.18 },
  { clip: "run", v: 4.52, stride: 2.62 }, { clip: "sprint", v: 6.6, stride: 3.25 },
];
const DRIBBLE_STRIDE = 2.35;

const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
export const smooth = (a: number, b: number, v: number) => { const t = clamp((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

/** Hermite cúbico con tangentes de diferencias finitas (tiempos no uniformes). */
function curve(keys: number[][], dim: number, t: number) {
  const n = keys.length;
  if (t <= keys[0][0]) return keys[0][dim];
  if (t >= keys[n - 1][0]) return keys[n - 1][dim];
  let i = 0; while (keys[i + 1][0] < t) i++;
  const m = (k: number) => {
    if (k <= 0 || k >= n - 1) return 0;
    const a = (keys[k][dim] - keys[k - 1][dim]) / (keys[k][0] - keys[k - 1][0]), b = (keys[k + 1][dim] - keys[k][dim]) / (keys[k + 1][0] - keys[k][0]);
    return a * b <= 0 ? 0 : (2 * a * b) / (a + b);
  };
  const h = keys[i + 1][0] - keys[i][0], u = (t - keys[i][0]) / h, u2 = u * u, u3 = u2 * u;
  return (2 * u3 - 3 * u2 + 1) * keys[i][dim] + (u3 - 2 * u2 + u) * h * m(i) + (3 * u2 - 2 * u3) * keys[i + 1][dim] + (u3 - u2) * h * m(i + 1);
}

export type Track = { def: ActorDef; x: Float32Array; z: Float32Array; v: Float32Array; yaw: Float32Array; phase: Float32Array; lean: Float32Array };

type Pos = { x: Float32Array; z: Float32Array };
function bakePath(def: ActorDef): Pos {
  const x = new Float32Array(N), z = new Float32Array(N);
  for (let i = 0; i < N; i++) { const t = T0 + i / HZ; x[i] = curve(def.path, 1, t); z[i] = curve(def.path, 2, t); }
  for (let pass = 0; pass < 2; pass++) for (const a of [x, z]) { const c = a.slice(); for (let i = 6; i < N - 6; i++) { let s = 0; for (let k = -6; k <= 6; k++) s += c[i + k]; a[i] = s / 13; } }
  return { x, z };
}

/** Nadie atraviesa a nadie: empuja a los rivales hasta la distancia mínima y suaviza el desvío. Messi nunca se mueve. */
const MIN_GAP = 1.45, MIN_GAP_MESSI = 1.3;
function separate(P: Record<string, Pos>) {
  const ids = Object.keys(P);
  for (let pass = 0; pass < 14; pass++) {
    const D = Object.fromEntries(ids.map((k) => [k, { x: new Float32Array(N), z: new Float32Array(N) }]));
    for (let a = 0; a < ids.length; a++) for (let b = a + 1; b < ids.length; b++) {
      const A = P[ids[a]], B = P[ids[b]], me = ids[a] === "messi", base = me ? MIN_GAP_MESSI : MIN_GAP;
      for (let i = 0; i < N; i++) { const dx = B.x[i] - A.x[i], dz = B.z[i] - A.z[i], d = Math.hypot(dx, dz) || 1e-3;
        // en fila la zancada ocupa más que hombro con hombro
        const nm = me ? ACTORS[ids[b]].nutmeg : undefined, tt = T0 + i / HZ; if (nm && tt > nm[0] && tt < nm[1]) { if (d >= 1.06) continue; }
        const q = Math.min(N - 1, i + 6), vx = A.x[q] - A.x[i], vz = A.z[q] - A.z[i], v = Math.hypot(vx, vz), inline = v > .08 ? Math.abs(vx * dx + vz * dz) / (v * d) : 0, gap = base + .5 * inline * inline; if (d >= gap) continue;
        const p = ((gap - d) / d) * 1.1; D[ids[b]].x[i] += dx * p * (me ? 1 : .5); D[ids[b]].z[i] += dz * p * (me ? 1 : .5); if (!me) { D[ids[a]].x[i] -= dx * p * .5; D[ids[a]].z[i] -= dz * p * .5; } }
    }
    for (const k of ids) for (const c of ["x", "z"] as const) { const d = D[k][c], R = 30, o = P[k][c]; const pre = new Float32Array(N + 1); for (let i = 0; i < N; i++) pre[i + 1] = pre[i] + d[i];
      for (let i = 0; i < N; i++) { const lo = Math.max(0, i - R), hi = Math.min(N, i + R + 1); const m = (pre[hi] - pre[lo]) / (hi - lo); o[i] += Math.abs(d[i]) > Math.abs(m) ? m + (d[i] - m) * .35 : m; } }
  }
}

function bake(def: ActorDef, { x, z }: Pos): Track {
  const v = new Float32Array(N), yaw = new Float32Array(N), phase = new Float32Array(N), lean = new Float32Array(N);
  const cx = new Float32Array(N), cz = new Float32Array(N);
  for (let i = 0; i < N; i++) {
    const a = Math.max(0, i - 4), b = Math.min(N - 1, i + 4), k = HZ / (b - a), vx = (x[b] - x[a]) * k, vz = (z[b] - z[a]) * k;
    v[i] = Math.hypot(vx, vz);
    // parado o casi: mira al balón; en carrera: mira hacia donde corre
    const ball = ballAt(T0 + i / HZ), dx = ball[0] - x[i], dz = ball[2] - z[i], d = Math.hypot(dx, dz) || 1;
    const ready = def.ready?.some(([p, q]) => T0 + i / HZ > p && T0 + i / HZ < q);
    const w = ready ? 0 : smooth(.8, 2.4, v[i]);
    cx[i] = (vx / (v[i] || 1)) * w + (dx / d) * (1 - w); cz[i] = (vz / (v[i] || 1)) * w + (dz / d) * (1 - w);
  }
  // los que terminan en el suelo conservan la orientación de la caída
  const fall = def.actions?.find((a) => a.until); const fi = fall ? Math.round((fall.at - T0) * HZ) : N, fe = fall ? Math.min(N, Math.round((fall.until! + .45 - T0) * HZ)) : N;
  for (let i = fi; i < fe; i++) { cx[i] = cx[fi - 1]; cz[i] = cz[fi - 1]; }
  if (def.holdYaw) { const a = Math.round((def.holdYaw[0] - T0) * HZ), b = Math.round((def.holdYaw[1] - T0) * HZ); for (let i = a; i < b; i++) { cx[i] = cx[a - 1]; cz[i] = cz[a - 1]; } }
  const ema = (a: Float32Array, k: number) => { for (let i = 1; i < N; i++) a[i] = a[i - 1] + (a[i] - a[i - 1]) * k; for (let i = N - 2; i >= 0; i--) a[i] = a[i + 1] + (a[i] - a[i + 1]) * k; };
  ema(cx, .09); ema(cz, .09);
  for (let i = 0; i < N; i++) { yaw[i] = Math.atan2(cx[i], cz[i]); if (i) { while (yaw[i] - yaw[i - 1] > Math.PI) yaw[i] -= 2 * Math.PI; while (yaw[i] - yaw[i - 1] < -Math.PI) yaw[i] += 2 * Math.PI; } }
  if (!def.dribble) { const mx = 8.5 / HZ; for (let i = 1; i < N; i++) yaw[i] = yaw[i - 1] + clamp(yaw[i] - yaw[i - 1], -mx, mx); ema(yaw, .12); }      // nadie se gira en un fotograma
  for (let i = 1; i < N; i++) {
    phase[i] = phase[i - 1] + v[i] / strideAt(v[i], !!def.dribble) / HZ;
    lean[i] = clamp(((yaw[i] - yaw[i - 1]) * HZ * v[i]) / 9.81, -.45, .45);        // inclinación centrípeta en los giros
  }
  ema(lean, .08);
  if (def.dribble) {                                   // la pierna que toca llega adelantada (fase .86) en cada toque
    const at = (t: number) => phase[Math.round((t - T0) * HZ)]; const off = TOUCHES.map((q) => { const p = at(q.t), g = q.foot === "L" ? .86 : .36; return Math.round(p - g) + g - p; });
    for (let i = 0; i < N; i++) {
      const t = T0 + i / HZ; const k = TOUCHES.findIndex((q) => q.t > t);
      phase[i] += k === 0 ? off[0] : k < 0 ? off[off.length - 1] : off[k - 1] + (off[k] - off[k - 1]) * smooth(TOUCHES[k - 1].t, TOUCHES[k].t, t);
    }
    for (let i = 1; i < N; i++) phase[i] = Math.max(phase[i], phase[i - 1]);     // el ciclo nunca va hacia atrás
  }
  return { def, x, z, v, yaw, phase, lean };
}

export function strideAt(v: number, dribble: boolean) {
  if (dribble && v > 2.5) return DRIBBLE_STRIDE + clamp((v - 5) * .25, 0, .9);
  for (let i = 1; i < GAITS.length; i++) if (v < GAITS[i].v) { const a = GAITS[i - 1], b = GAITS[i]; return a.stride + ((b.stride - a.stride) * (v - a.v)) / (b.v - a.v); }
  return GAITS[GAITS.length - 1].stride * Math.max(1, v / 8);
}

const messiKeys = ACTORS.messi.path;
/** Punto de contacto del toque en el campo. */
export function touchPoint(q: Touch): [number, number] {
  const t = q.t, x = curve(messiKeys, 1, t), z = curve(messiKeys, 2, t), dx = curve(messiKeys, 1, t + .12) - curve(messiKeys, 1, t - .12), dz = curve(messiKeys, 2, t + .12) - curve(messiKeys, 2, t - .12);
  const d = Math.hypot(dx, dz) || 1, a = q.ahead ?? .5, s = q.side ?? .13;
  return [x + (dx / d) * a + (dz / d) * s, z + (dz / d) * a - (dx / d) * s];
}
const TP = TOUCHES.map(touchPoint);
export function ballAt(t: number): [number, number, number] {
  if (t < TOUCHES[0].t) { const x = curve(BALL_IN, 1, t), z = curve(BALL_IN, 3, t), k = smooth(.6, TOUCHES[0].t, t), e = BALL_IN[BALL_IN.length - 1]; return [x + (TP[0][0] - e[1]) * k, .11, z + (TP[0][1] - e[3]) * k]; }
  if (t >= SHOT_T) return [curve(BALL_OUT, 1, t), Math.max(.11, curve(BALL_OUT, 2, t)), curve(BALL_OUT, 3, t)];
  let k = TOUCHES.length - 1; while (TOUCHES[k].t > t) k--;
  const a = TOUCHES[k].t, b = TOUCHES[k + 1]?.t ?? SHOT_T, p = TP[k], q = TP[k + 1] ?? [BALL_OUT[0][1], BALL_OUT[0][3]];
  const u = (t - a) / (b - a), e = u + .22 * u * (1 - u);                                       // sale rápido y frena por rozamiento
  return [p[0] + (q[0] - p[0]) * e, .11 + Math.sin(Math.PI * u) * .015, p[1] + (q[1] - p[1]) * e];
}

const PATHS = Object.fromEntries(Object.entries(ACTORS).map(([k, d]) => [k, bakePath(d)]));
separate(PATHS);
export const TRACKS: Record<string, Track> = Object.fromEntries(Object.entries(ACTORS).map(([k, d]) => [k, bake(d, PATHS[k])]));

export function sample(tr: Track, t: number) {
  const f = clamp((t - T0) * HZ, 0, N - 1.001), i = Math.floor(f), u = f - i, L = (a: Float32Array) => a[i] + (a[i + 1] - a[i]) * u;
  return { x: L(tr.x), z: L(tr.z), v: L(tr.v), yaw: L(tr.yaw), phase: L(tr.phase), lean: L(tr.lean) };
}

/** Distancia rodada acumulada, para girar el balón sin deslizar. */
const roll: number[] = [0];
for (let i = 1; i < N; i++) { const a = ballAt(T0 + (i - 1) / HZ), b = ballAt(T0 + i / HZ); roll[i] = roll[i - 1] + Math.hypot(b[0] - a[0], b[2] - a[2]); }
export const ballRoll = (t: number) => roll[Math.round(clamp((t - T0) * HZ, 0, N - 1))];

/** Encuadre de TV: Messi, balón y rivales cercanos, suavizado en una ventana de ±0.7 s como haría un operador. */
export function tvFrame(t: number) {
  let sx = 0, sz = 0, sw = 0, n = 0;
  for (let k = -7; k <= 7; k++) {
    const q = t + k * .1, m = sample(TRACKS.messi, q), b = ballAt(q), w = 1 - Math.abs(k) / 8; let x0 = Math.min(m.x, b[0]), x1 = Math.max(m.x, b[0]);
    for (const id in TRACKS) { if (id === "messi") continue; const r = sample(TRACKS[id], q), d = Math.hypot(r.x - m.x, r.z - m.z); const p = 1 - smooth(3, 7, d); if (p > 0) { x0 = Math.min(x0, m.x + (r.x - m.x) * p); x1 = Math.max(x1, m.x + (r.x - m.x) * p); } }
    sx += ((x0 + x1) / 2 * .6 + m.x * .4) * w; sz += m.z * w; sw += (x1 - x0) * w; n += w;
  }
  return { x: sx / n, z: sz / n, width: sw / n };
}
/** Rumbo medio de Messi: la mirada del POV no hereda cada quiebro del cuerpo. */
export function smoothYaw(t: number, win = .3) { let s = 0; for (let k = -6; k <= 6; k++) s += sample(TRACKS.messi, t + (k / 6) * win).yaw; return s / 13; }
