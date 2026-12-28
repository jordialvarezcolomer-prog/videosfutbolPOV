import * as THREE from "three";
import { clone } from "three/examples/jsm/utils/SkeletonUtils.js";
type GLTF = { scene: THREE.Group; animations: THREE.AnimationClip[] };
import clipInfo from "../../asset-library/animations/clips.json";
import { NET_T, SHOT_T } from "../data/goal";
import motionInfo from "../../asset-library/animations/messi_getafe_motion.json";
import { ballAt, sample, smooth, Track } from "./choreography";

type Clip = { dur: number; q: Map<string, THREE.Interpolant>; root?: THREE.Interpolant };
const INFO = clipInfo.clips as Record<string, { duration: number; loop: boolean; contact_time?: number }>;

export function buildClips(gltf: GLTF) {
  const out: Record<string, Clip> = {};
  for (const a of gltf.animations) {
    const c: Clip = { dur: a.duration, q: new Map() };
    for (const tr of a.tracks) {
      const [bone, prop] = tr.name.split("."); const it = (tr as unknown as { createInterpolant(): THREE.Interpolant }).createInterpolant();
      if (prop === "quaternion") c.q.set(bone, it); else if (prop === "position" && bone === "root") c.root = it;
    }
    out[a.name] = c;
  }
  return out;
}

const Q = new THREE.Quaternion(), E = new THREE.Euler(), V = new THREE.Vector3();
type Layer = [clip: string, time: number, w: number];

/** Movimiento capturado y ajustado al césped por motion_match.py: cuaterniones locales + desplazamiento de la pelvis. */
export type Motion = Int16Array;
const NB = motionInfo.bones.length, STRIDE = NB * 4 + 3, ARMS = /clavicle|upperarm|lowerarm|wrist|finger/;

export class Actor {
  root: THREE.Object3D; group = new THREE.Group(); bones = new Map<string, THREE.Bone>(); meshes: Record<string, THREE.SkinnedMesh> = {};
  private rest = new Map<string, THREE.Vector3>(); private kRoot = 1;
  constructor(public id: string, src: GLTF, private clips: Record<string, Clip>, public track: Track, private motion: Motion) {
    this.root = clone(src.scene); this.group.add(this.root);
    this.root.traverse((o) => {
      if ((o as THREE.Bone).isBone) { this.bones.set(o.name, o as THREE.Bone); this.rest.set(o.name, o.position.clone()); }
      const m = o as THREE.SkinnedMesh;
      if (m.isSkinnedMesh) { m.castShadow = !/lashes|brows|teeth|eyes/.test(m.name); m.receiveShadow = true; if (m.name.startsWith("hair")) { const h = (m.material as THREE.MeshStandardMaterial).clone(); h.roughness = .92; h.color.setScalar(.8); m.material = h; } m.frustumCulled = false; this.meshes[m.name.replace(/_\d+$/, "")] = m; }
    });
    this.kRoot = this.rest.get("root")!.y / clipInfo.reference_root_height_m;
  }
  private apply(t: number, layers: Layer[], arms: Layer[]) {
    // base: captura de movimiento
    const f = Math.max(0, Math.min(motionInfo.frames - 1.001, (t - motionInfo.t0) * motionInfo.hz)), i = Math.floor(f), u = f - i, o = (motionInfo.offsets as Record<string, number>)[this.id] + i * STRIDE, m = this.motion, base = 1 - Math.min(1, layers.reduce((s, l) => s + l[2], 0));
    const read = (k: number) => { const a = m[o + k], b = m[o + k + STRIDE]; return a + (b - a) * u; };
    this.bones.forEach((b, name) => { if (name.startsWith("finger") || name.startsWith("lowerarm02")) { const r = this.clips.run.q.get(name)?.evaluate(.1) as unknown as number[] | undefined; if (r) b.quaternion.set(r[0], r[1], r[2], r[3]); } });
    motionInfo.bones.forEach((n, k) => this.bones.get(n)!.quaternion.set(read(k * 4), read(k * 4 + 1), read(k * 4 + 2), read(k * 4 + 3)).normalize());
    const root = this.bones.get("root")!; root.position.set(read(NB * 4) / 1e4, read(NB * 4 + 1) / 1e4, read(NB * 4 + 2) / 1e4).multiplyScalar(1); let y = root.position.y * base; root.position.x *= base; root.position.z *= base;
    // encima: gestos sin captura (entradas al suelo, portero, remate) y brazos de la celebración
    for (const [c, tt, k] of layers) for (const [name, it] of this.clips[c].q) { const b = this.bones.get(name); if (!b || k <= 0) continue; const r = it.evaluate(tt) as unknown as number[]; b.quaternion.slerp(Q.set(r[0], r[1], r[2], r[3]), k); }
    for (const [c, tt, k] of layers) { const r = this.clips[c].root?.evaluate(tt) as unknown as number[]; y += (r ? r[1] : clipInfo.reference_root_height_m) * this.kRoot * k; }
    root.position.y = y;
    for (const [c, tt, k] of arms) for (const [name, it] of this.clips[c].q) { const b = this.bones.get(name); if (!b || !ARMS.test(name)) continue; const r = it.evaluate(tt) as unknown as number[]; b.quaternion.slerp(Q.set(r[0], r[1], r[2], r[3]), k * .85); }
  }
  update(t: number, opts: { lookAtBall?: number; /** abre los brazos (rad): en primera persona no tapan el balón */ spread?: number } = {}) {
    const s = sample(this.track, t), def = this.track.def, layers: Layer[] = [], arms: Layer[] = [], ph = ((s.phase % 1) + 1) % 1;
    for (const [clip, a0, b0] of def.styles ?? []) { const w = smooth(a0, a0 + .3, t) * (1 - smooth(b0 - .3, b0, t)); if (w > 0) arms.push([clip, INFO[clip].loop ? ph * this.clips[clip].dur : Math.min(t - a0, this.clips[clip].dur - 1e-3), w]); }
    for (const ac of def.actions ?? []) {
      const inf = INFO[ac.clip], sp = ac.speed ?? 1, local = (t - ac.at) * sp + (inf.contact_time ?? 0), end = ac.until ? (ac.until - ac.at) * sp + (inf.contact_time ?? 0) + .05 : inf.duration;
      if (local < 0 || local > end) continue;
      const w = smooth(0, /^(get_up|rise)/.test(ac.clip) ? .02 : .16, local) * (ac.until ? 1 : 1 - smooth(inf.duration - .25, inf.duration, local));
      for (const l of layers) l[2] *= 1 - w; layers.push([ac.clip, Math.min(local, inf.duration - 1e-3), w]);
    }
    this.apply(t, layers, arms);
    this.group.position.set(s.x, 0, s.z); this.group.rotation.set(0, s.yaw, 0);
    const fallen = def.actions?.some((q) => q.until && t > q.at - .1 && t < q.until + .5);
    const look = (opts.lookAtBall ?? .45) * (fallen ? .25 : 1) * (1 - smooth(NET_T + .3, NET_T + 1, t)); const ball = ballAt(t), dx = ball[0] - s.x, dz = ball[2] - s.z;
    let yaw = Math.atan2(dx, dz) - s.yaw; yaw = Math.atan2(Math.sin(yaw), Math.cos(yaw)); yaw = Math.max(-1.1, Math.min(1.1, yaw)) * look;
    const pitch = Math.min(.55, Math.atan2(1.55 - ball[1], Math.hypot(dx, dz) + .3) * .5) * look;
    for (const [n, k] of [["neck01", .4], ["head", .6]] as const) this.bones.get(n)!.quaternion.premultiply(Q.setFromEuler(E.set(pitch * k, yaw * k, 0, "YXZ")));
    if (layers.length) this.ground();
    if (def.dribble) this.kickIK(t);
    if (opts.spread) {
      this.group.updateMatrixWorld(true); const fwd = new THREE.Vector3(Math.sin(s.yaw), 0, Math.cos(s.yaw));
      for (const [sd, k] of [["L", 1], ["R", -1]] as const) { const b = this.bones.get("upperarm01_" + sd)!, pq = b.parent!.getWorldQuaternion(new THREE.Quaternion()); b.quaternion.premultiply(pq.clone().invert().multiply(new THREE.Quaternion().setFromAxisAngle(fwd, k * opts.spread)).multiply(pq)); }
    }
    this.hair(t, s.v, ph);
    this.face(t, s.v);
  }
  /** Vaivén de la pelvis en la captura respecto a su media de un paso: lateral (x) y vertical (y), en metros. */
  bob(t: number) {
    const o = (motionInfo.offsets as Record<string, number>)[this.id], at = (q: number, c: number) => { const f = Math.max(0, Math.min(motionInfo.frames - 1.001, (q - motionInfo.t0) * motionInfo.hz)), i = Math.floor(f), k = o + i * STRIDE + NB * 4 + c, a = this.motion[k], b = this.motion[k + STRIDE]; return (a + (b - a) * (f - i)) / 1e4; };
    const avg = (c: number) => { let s = 0, n = 0; for (let i = -9; i <= 9; i++) { const w = 1 - Math.abs(i) / 10; s += at(t + i * .045, c) * w; n += w; } return s / n; }, lim = (v: number) => Math.max(-.07, Math.min(.07, v)); return { x: lim(at(t, 0) - avg(0)), y: lim(at(t, 1) - avg(1)) };
  }
  /** Ningún pie se hunde: si la mezcla de clips baja una bota del césped, sube el cuerpo lo justo. */
  private ground() {
    this.group.updateMatrixWorld(true); let low = 0; const p = new THREE.Vector3();
    for (const sd of ["L", "R"]) for (const [n, h] of [["foot_", .055], ["toe2_1_", .022]] as const) low = Math.max(low, h - p.setFromMatrixPosition(this.bones.get(n + sd)!.matrixWorld).y);
    this.group.position.y += Math.min(low, .4);
  }
  /** Remate: lleva la bota derecha al balón (IK de dos huesos). El resto de toques ya viene ajustado en la captura. */
  private kickIK(t: number) {
    if (t < SHOT_T - .07 || t > SHOT_T + .05) return;
    const w = smooth(SHOT_T - .07, SHOT_T, t) * (1 - smooth(SHOT_T, SHOT_T + .05, t)), sd = "R", at = sample(this.track, SHOT_T), b0 = ballAt(SHOT_T);
    const dx = b0[0] - at.x, dz = b0[2] - at.z, c = Math.cos(at.yaw), n = Math.sin(at.yaw), tgt = new THREE.Vector3(dx * c - dz * n, .115, dx * n + dz * c - .235);
    this.group.updateMatrixWorld(true);
    const hip = this.bones.get("upperleg01_" + sd)!, knee = this.bones.get("lowerleg01_" + sd)!, foot = this.bones.get("foot_" + sd)!, wp = (b: THREE.Object3D) => new THREE.Vector3().setFromMatrixPosition(b.matrixWorld);
    this.group.localToWorld(tgt); const H = wp(hip), K = wp(knee), A = wp(foot), T = A.clone().lerp(tgt, w), fq = foot.getWorldQuaternion(new THREE.Quaternion());
    const a = H.distanceTo(K), b = K.distanceTo(A), d = Math.min(H.distanceTo(T), (a + b) * .995), rot = (bone: THREE.Bone, r: THREE.Quaternion) => { const pq = bone.parent!.getWorldQuaternion(new THREE.Quaternion()); bone.quaternion.premultiply(pq.clone().invert().multiply(r).multiply(pq)); bone.updateWorldMatrix(false, true); };
    const u = K.clone().sub(H), v = A.clone().sub(K), side = new THREE.Vector3(1, 0, 0).applyQuaternion(hip.getWorldQuaternion(new THREE.Quaternion())), cur = Math.atan2(u.clone().cross(v).dot(side), u.dot(v)), want = Math.PI - Math.acos(Math.max(-1, Math.min(1, (a * a + b * b - d * d) / (2 * a * b))));
    rot(knee, new THREE.Quaternion().setFromAxisAngle(side, want - cur)); rot(hip, new THREE.Quaternion().setFromUnitVectors(wp(foot).sub(H).normalize(), T.sub(H).normalize()));
    foot.quaternion.copy(knee.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(fq));
  }
  /** Melena: respuesta analítica (retardo de fase + arrastre). Sin estado, idéntica en cualquier orden de render. */
  private hair(t: number, v: number, ph: number) {
    if (!this.bones.has("hair_B1")) return;
    const bounce = Math.min(1, v / 6), w = ph * 4 * Math.PI, turn = sample(this.track, t).yaw - sample(this.track, t - .12).yaw, drag = Math.min(.12, v * .015);
    // la melena cuelga: compensa la inclinación de la cabeza para que caiga hacia el suelo y no quede tiesa
    const hq = this.bones.get("head")!.getWorldQuaternion(new THREE.Quaternion()), down = new THREE.Vector3(0, -1, 0).applyQuaternion(hq.invert());
    const none = new THREE.Quaternion(), rest = new THREE.Vector3(0, 0, -1);
    for (const [b, x, z, p] of [["hair_B", 1, 0, 0], ["hair_L", .5, .35, .4], ["hair_R", .5, -.35, -.4]] as const) for (const [n, k] of [["1", .6], ["2", 1]] as const) {
      // cada mechón descansa sobre la cabeza: puede separarse de ella, nunca entrar
      const lag = n === "2" ? 1.1 : .5, d = down.clone(), side = Math.sign(z); if (side) { d.x = side * Math.max(.04, d.x * side); d.y = Math.max(-.12, Math.min(.05, d.y)); } else { d.x *= .4; d.y = Math.max(.02, Math.min(.16, d.y)); } d.z = Math.min(-.35, d.z); d.normalize();
      const twist = Math.max(-.12, Math.min(.12, Math.sin(w / 2 - lag) * .10 * bounce - turn * .5));
      this.bones.get(b + n)!.quaternion.setFromEuler(E.set(Math.max(-.02, Math.min(.16, drag + Math.sin(w - lag + p) * .07 * bounce)) * k * x, side ? -side * Math.abs(twist) * k : 0, side ? 0 : twist * k)).premultiply(none.clone().slerp(new THREE.Quaternion().setFromUnitVectors(rest, d), n === "1" ? .45 : .2));
    }
  }
  private face(t: number, v: number) {
    const blink = Math.exp(-((((t * .37 + this.id.length * .31) % 1) - .5) ** 2) / .00025), eff = smooth(3, 7, v);
    for (const m of Object.values(this.meshes)) {
      const d = m.morphTargetDictionary, inf = m.morphTargetInfluences; if (!d || !inf) continue;
      const set = (k: string, x: number) => { if (k in d) inf[d[k]] = x; };
      set("blink", Math.max(blink, eff * .08)); set("browsDown", .25 + eff * .35); set("effort", eff * .35); set("mouthOpen", eff * (.22 + .10 * Math.sin(t * 9 + this.id.length))); set("squint", eff * .3);
    }
  }
  world(bone: string, off: THREE.Vector3Tuple, out = new THREE.Vector3()) { return out.set(...off).applyMatrix4(this.bones.get(bone)!.matrixWorld); }
  dir(bone: string, d: THREE.Vector3Tuple) { return V.set(...d).transformDirection(this.bones.get(bone)!.matrixWorld).clone(); }
}
