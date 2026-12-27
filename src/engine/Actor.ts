import * as THREE from "three";
import { clone } from "three/examples/jsm/utils/SkeletonUtils.js";
type GLTF = { scene: THREE.Group; animations: THREE.AnimationClip[] };
import clipInfo from "../../asset-library/animations/clips.json";
import { ballAt, GAITS, sample, smooth, Track } from "./choreography";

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

export class Actor {
  root: THREE.Object3D; group = new THREE.Group(); bones = new Map<string, THREE.Bone>(); meshes: Record<string, THREE.SkinnedMesh> = {};
  private rest = new Map<string, THREE.Vector3>(); private kRoot = 1;
  constructor(public id: string, src: GLTF, private clips: Record<string, Clip>, public track: Track) {
    this.root = clone(src.scene); this.group.add(this.root);
    this.root.traverse((o) => {
      if ((o as THREE.Bone).isBone) { this.bones.set(o.name, o as THREE.Bone); this.rest.set(o.name, o.position.clone()); }
      const m = o as THREE.SkinnedMesh;
      if (m.isSkinnedMesh) { m.castShadow = !/lashes|brows|teeth|eyes/.test(m.name); m.receiveShadow = true; if (m.name.startsWith("hair")) { const h = (m.material as THREE.MeshStandardMaterial).clone(); h.roughness = .92; h.color.setScalar(.8); m.material = h; } m.frustumCulled = false; this.meshes[m.name.replace(/_\d+$/, "")] = m; }
    });
    this.kRoot = this.rest.get("root")!.y / clipInfo.reference_root_height_m;
  }
  private apply(layers: Layer[]) {
    const tot = layers.reduce((s, l) => s + l[2], 0) || 1; let y = 0;
    for (const [name, b] of this.bones) {
      let x = 0, yy = 0, z = 0, w = 0, any = false;
      for (const [c, t, k] of layers) {
        const it = this.clips[c].q.get(name); if (!it || k <= 0) continue;
        const r = it.evaluate(t) as unknown as number[]; const s = (any && x * r[0] + yy * r[1] + z * r[2] + w * r[3] < 0 ? -1 : 1) * k; any = true;
        x += r[0] * s; yy += r[1] * s; z += r[2] * s; w += r[3] * s;
      }
      if (any) b.quaternion.set(x, yy, z, w).normalize();
    }
    for (const [c, t, k] of layers) { const r = this.clips[c].root?.evaluate(t) as unknown as number[]; y += (r ? r[1] : clipInfo.reference_root_height_m) * k; }
    this.bones.get("root")!.position.set(0, (y / tot) * this.kRoot, 0);
  }
  update(t: number, opts: { lookAtBall?: number } = {}) {
    const s = sample(this.track, t), def = this.track.def, layers: Layer[] = [], ph = ((s.phase % 1) + 1) % 1;
    const ready = def.ready?.some(([a, b]) => t > a && t < b);
    let i = 1; while (i < GAITS.length - 1 && s.v > GAITS[i].v) i++;
    const a = GAITS[i - 1], b = GAITS[i], u = Math.min(1, Math.max(0, (s.v - a.v) / (b.v - a.v)));
    const g = (n: string, w: number) => { if (w > .001) layers.push([n, n === "idle" ? (((t + this.id.length * .37) % 2.8) + 2.8) % 2.8 : ph * this.clips[n].dur, w]); };
    if (ready) {
      const m = smooth(.5, 1.6, s.v); layers.push(["defend_ready", (((t + this.id.length * .2) % 1.4) + 1.4) % 1.4, 1 - m]); layers.push(["side_shuffle", (((s.phase * 1.6) % 1) + 1) % 1 * this.clips.side_shuffle.dur, m + .001]);
    } else if (def.dribble && s.v > 1) { const d = smooth(1, 3, s.v); g(a.clip, (1 - u) * (1 - d)); g(b.clip, u * (1 - d)); const sp = smooth(6.5, 9, s.v) * .45; g("dribble", d * (1 - sp)); g("sprint", d * sp); }
    else { g(a.clip, 1 - u); g(b.clip, u); }
    for (const ac of def.actions ?? []) {
      const inf = INFO[ac.clip], sp = ac.speed ?? 1, local = (t - ac.at) * sp + (inf.contact_time ?? 0), end = ac.hold ? 1e9 : inf.duration;
      if (local < 0 || local > end) continue;
      const w = smooth(0, .09, local) * (ac.hold ? 1 : 1 - smooth(inf.duration - .14, inf.duration, local));
      for (const l of layers) l[2] *= 1 - w; layers.push([ac.clip, Math.min(local, inf.duration - 1e-3), w]);
    }
    this.apply(layers);
    this.group.position.set(s.x, 0, s.z); this.group.rotation.set(0, s.yaw, 0);
    const fallen = def.actions?.some((q) => q.hold && t > q.at - .1);
    if (!fallen) { const r = this.bones.get("root")!; r.quaternion.premultiply(Q.setFromEuler(E.set(0, 0, -s.lean * .8))); }
    const look = (opts.lookAtBall ?? .7) * (fallen ? .25 : 1); const ball = ballAt(t), dx = ball[0] - s.x, dz = ball[2] - s.z;
    let yaw = Math.atan2(dx, dz) - s.yaw; yaw = Math.atan2(Math.sin(yaw), Math.cos(yaw)); yaw = Math.max(-1.1, Math.min(1.1, yaw)) * look;
    const pitch = Math.min(.55, Math.atan2(1.55 - ball[1], Math.hypot(dx, dz) + .3) * .5) * look;
    for (const [n, k] of [["neck01", .4], ["head", .6]] as const) this.bones.get(n)!.quaternion.premultiply(Q.setFromEuler(E.set(pitch * k, yaw * k, 0, "YXZ")));
    this.hair(t, s.v, ph);
    this.face(t, s.v);
  }
  /** Melena: respuesta analítica (retardo de fase + arrastre). Sin estado, idéntica en cualquier orden de render. */
  private hair(t: number, v: number, ph: number) {
    if (!this.bones.has("hair_B1")) return;
    const bounce = Math.min(1, v / 6), w = ph * 4 * Math.PI, turn = sample(this.track, t).yaw - sample(this.track, t - .12).yaw, drag = Math.min(.22, v * .028);
    for (const [b, x, z, p] of [["hair_B", 1, 0, 0], ["hair_L", .5, .35, .4], ["hair_R", .5, -.35, -.4]] as const) for (const [n, k] of [["1", .6], ["2", 1]] as const) {
      const lag = n === "2" ? 1.1 : .5;
      this.bones.get(b + n)!.quaternion.setFromEuler(E.set((drag + Math.sin(w - lag + p) * .16 * bounce) * k * x, 0, (Math.sin(w / 2 - lag) * .14 * bounce - turn * .8 + z * drag * .5) * k));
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
