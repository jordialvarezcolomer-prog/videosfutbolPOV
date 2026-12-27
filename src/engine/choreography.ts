import { ACTORS, ActorDef, BALL_IN, BALL_OUT, SHOT_T, TOUCHES } from "../data/goal";

const HZ = 120, T0 = -1, T1 = 16, N = (T1 - T0) * HZ + 1;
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

function bake(def: ActorDef): Track {
  const x = new Float32Array(N), z = new Float32Array(N), v = new Float32Array(N), yaw = new Float32Array(N), phase = new Float32Array(N), lean = new Float32Array(N);
  for (let i = 0; i < N; i++) { const t = T0 + i / HZ; x[i] = curve(def.path, 1, t); z[i] = curve(def.path, 2, t); }
  for (let pass = 0; pass < 2; pass++) for (const a of [x, z]) { const c = a.slice(); for (let i = 6; i < N - 6; i++) { let s = 0; for (let k = -6; k <= 6; k++) s += c[i + k]; a[i] = s / 13; } }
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
  const fall = def.actions?.find((a) => a.hold); const fi = fall ? Math.round((fall.at - T0) * HZ) : N;
  for (let i = fi; i < N; i++) { cx[i] = cx[fi - 1]; cz[i] = cz[fi - 1]; }
  const ema = (a: Float32Array, k: number) => { for (let i = 1; i < N; i++) a[i] = a[i - 1] + (a[i] - a[i - 1]) * k; for (let i = N - 2; i >= 0; i--) a[i] = a[i + 1] + (a[i] - a[i + 1]) * k; };
  ema(cx, .09); ema(cz, .09);
  for (let i = 0; i < N; i++) { yaw[i] = Math.atan2(cx[i], cz[i]); if (i) { while (yaw[i] - yaw[i - 1] > Math.PI) yaw[i] -= 2 * Math.PI; while (yaw[i] - yaw[i - 1] < -Math.PI) yaw[i] += 2 * Math.PI; } }
  for (let i = 1; i < N; i++) {
    phase[i] = phase[i - 1] + v[i] / strideAt(v[i], !!def.dribble) / HZ;
    lean[i] = clamp(((yaw[i] - yaw[i - 1]) * HZ * v[i]) / 9.81, -.45, .45);        // inclinación centrípeta en los giros
  }
  ema(lean, .08);
  if (def.dribble) {                                   // el pie izquierdo llega adelantado (fase .88) en cada toque
    const at = (t: number) => phase[Math.round((t - T0) * HZ)]; const off = TOUCHES.map((t) => { const p = at(t); return Math.round(p - .88) + .88 - p; });
    for (let i = 0; i < N; i++) {
      const t = T0 + i / HZ; let k = TOUCHES.findIndex((q) => q > t);
      const o = k === 0 ? off[0] : k < 0 ? off[off.length - 1] : off[k - 1] + (off[k] - off[k - 1]) * smooth(TOUCHES[k - 1], TOUCHES[k], t);
      phase[i] += o;
    }
  }
  return { def, x, z, v, yaw, phase, lean };
}

export function strideAt(v: number, dribble: boolean) {
  if (dribble && v > 2.5) return DRIBBLE_STRIDE + clamp((v - 5) * .25, 0, .9);
  for (let i = 1; i < GAITS.length; i++) if (v < GAITS[i].v) { const a = GAITS[i - 1], b = GAITS[i]; return a.stride + ((b.stride - a.stride) * (v - a.v)) / (b.v - a.v); }
  return GAITS[GAITS.length - 1].stride * Math.max(1, v / 8);
}

const messiKeys = ACTORS.messi.path;
function messiFoot(t: number, ahead: number) {
  const x = curve(messiKeys, 1, t), z = curve(messiKeys, 2, t), dx = curve(messiKeys, 1, t + .06) - curve(messiKeys, 1, t - .06), dz = curve(messiKeys, 2, t + .06) - curve(messiKeys, 2, t - .06);
  const d = Math.hypot(dx, dz) || 1;
  return [x + (dx / d) * ahead + (dz / d) * .10, z + (dz / d) * ahead - (dx / d) * .10];       // +0.10 m hacia su izquierda
}
const AHEAD = .62;
export function ballAt(t: number): [number, number, number] {
  if (t < TOUCHES[0]) return [curve(BALL_IN, 1, t), .11, curve(BALL_IN, 3, t)];
  if (t >= SHOT_T) return [curve(BALL_OUT, 1, t), Math.max(.11, curve(BALL_OUT, 2, t)), curve(BALL_OUT, 3, t)];
  let k = TOUCHES.length - 1; while (TOUCHES[k] > t) k--;
  const a = TOUCHES[k], b = TOUCHES[k + 1] ?? SHOT_T;
  const p = messiFoot(a, AHEAD), q = b === SHOT_T ? [BALL_OUT[0][1], BALL_OUT[0][3]] : messiFoot(b, AHEAD);
  const u = (t - a) / (b - a), e = u + .32 * u * (1 - u);                                       // sale rápido y frena por rozamiento
  return [p[0] + (q[0] - p[0]) * e, .11 + Math.sin(Math.PI * u) * .025, p[1] + (q[1] - p[1]) * e];
}

export const TRACKS: Record<string, Track> = Object.fromEntries(Object.entries(ACTORS).map(([k, d]) => [k, bake(d)]));

export function sample(tr: Track, t: number) {
  const f = clamp((t - T0) * HZ, 0, N - 1.001), i = Math.floor(f), u = f - i, L = (a: Float32Array) => a[i] + (a[i + 1] - a[i]) * u;
  return { x: L(tr.x), z: L(tr.z), v: L(tr.v), yaw: L(tr.yaw), phase: L(tr.phase), lean: L(tr.lean) };
}

/** Distancia rodada acumulada, para girar el balón sin deslizar. */
const roll: number[] = [0];
for (let i = 1; i < N; i++) { const a = ballAt(T0 + (i - 1) / HZ), b = ballAt(T0 + i / HZ); roll[i] = roll[i - 1] + Math.hypot(b[0] - a[0], b[2] - a[2]); }
export const ballRoll = (t: number) => roll[Math.round(clamp((t - T0) * HZ, 0, N - 1))];
