import * as THREE from "three";
import { clone } from "three/examples/jsm/utils/SkeletonUtils.js";
type GLTF = { scene: THREE.Group; animations: THREE.AnimationClip[] };
import { cut2007, strands } from "./strands";
import { NB, STRIDE } from "./layout";
import { PERF } from "../data/goal";
import { ballAt, sample, smooth, Track } from "./choreography";

/** Postura de repòs dels dits i de l'avantbraç secundari, que la captura no porta. */
export function handPose(gltf: GLTF) {
  const out = new Map<string, THREE.Quaternion>(), a = gltf.animations.find((c) => c.name === "run")!;
  for (const tr of a.tracks) { const [bone, prop] = tr.name.split("."); if (prop === "quaternion" && /^(finger|lowerarm02)/.test(bone)) { const r = (tr as unknown as { createInterpolant(): THREE.Interpolant }).createInterpolant().evaluate(.1) as unknown as number[]; out.set(bone, new THREE.Quaternion(r[0], r[1], r[2], r[3])); } }
  return out;
}
const Q = new THREE.Quaternion(), E = new THREE.Euler(), V = new THREE.Vector3();

/** Moviment capturat a 120 Hz: quaternions locals + desplaçament de la pelvis (v5/tools/build.py). */
export type Motion = Float32Array;

export class Actor {
  root: THREE.Object3D; group = new THREE.Group(); bones = new Map<string, THREE.Bone>(); meshes: Record<string, THREE.SkinnedMesh> = {};
  /** ossos de l'instant anterior de l'obturador, per al desenfocament de moviment */
  before = new Map<THREE.Skeleton, THREE.DataTexture>(); wind = { t: { value: 0 }, v: { value: 0 } };
  constructor(public id: string, src: GLTF, private hands: Map<string, THREE.Quaternion>, public track: Track, private motion: Motion) {
    this.root = clone(src.scene); this.group.add(this.root);
    this.root.traverse((o) => {
      if ((o as THREE.Bone).isBone) this.bones.set(o.name, o as THREE.Bone);
      const m = o as THREE.SkinnedMesh;
      if (m.isSkinnedMesh) { m.material = (m.material as THREE.Material).clone(); m.castShadow = !/lashes|brows|teeth|eyes/.test(m.name); m.receiveShadow = true; if (m.name.startsWith("hair")) { const h = m.material as THREE.MeshStandardMaterial; h.roughness = .62; h.color.setScalar(.62); } m.frustumCulled = false; this.meshes[m.name.replace(/_\d+$/, "")] = m; }
    });
    if (id === "messi" && this.meshes.hair) { cut2007(this.meshes.hair); const s = strands(this.meshes.hair); this.meshes.hair.parent!.add(s); this.meshes.strands = s; s.receiveShadow = true; (this.meshes.hair.material as THREE.MeshStandardMaterial).color.setScalar(.12); (this.meshes.hair.material as THREE.MeshStandardMaterial).roughness = .95; }
    const body = PERF.actors[id].body; if (body) { for (const a of ["L", "R"]) { this.bones.get(`upperleg01_${a}`)!.scale.setScalar(body.leg); this.bones.get(`upperarm01_${a}`)!.scale.setScalar(body.arm); } this.bones.get("head")!.scale.set(...body.head); }
    this.bones.forEach((b, n) => { const q = hands.get(n); if (q) b.quaternion.copy(q); });
  }
  update(t: number) {
    const s = sample(this.track, t), f = Math.max(0, Math.min(PERF.frames - 1.001, t * PERF.hz)), i = Math.floor(f), u = f - i, o = PERF.actors[this.id].offset + i * STRIDE, m = this.motion, read = (k: number) => m[o + k] + (m[o + k + STRIDE] - m[o + k]) * u;
    PERF.bones.forEach((n, k) => this.bones.get(n)!.quaternion.set(read(k * 4), read(k * 4 + 1), read(k * 4 + 2), read(k * 4 + 3)).normalize());
    this.bones.get("root")!.position.set(read(NB * 4), read(NB * 4 + 1), read(NB * 4 + 2)); this.group.position.set(s.x, 0, s.z); this.group.rotation.set(0, s.yaw, 0);
    // la mirada va a la pilota i, entre tocs, endavant
    const b = ballAt(t), dx = b[0] - s.x, dz = b[2] - s.z, d = Math.hypot(dx, dz), k = this.id === "messi" ? .35 : .55 * (1 - smooth(6, 14, d)); let yaw = Math.atan2(dx, dz) - s.yaw; yaw = Math.max(-1, Math.min(1, Math.atan2(Math.sin(yaw), Math.cos(yaw)))) * k * smooth(.25, .7, d);
    for (const [n, w] of [["neck01", .4], ["head", .6]] as const) this.bones.get(n)!.quaternion.premultiply(Q.setFromEuler(E.set(0, yaw * w, 0)));
    this.wind.t.value = t; this.wind.v.value = Math.min(1, s.v / 7);
    this.hair(t, s.v, t * 2.1); this.face(t, s.v);
  }
  /** Desa la matriu de cada os tal com és ara. */
  remember() {
    this.group.updateMatrixWorld(true);
    for (const m of Object.values(this.meshes)) { const k = m.skeleton; k.update(); let x = this.before.get(k); if (!x) { if (!k.boneTexture) k.computeBoneTexture(); const im = k.boneTexture!.image as { width: number; height: number }; x = new THREE.DataTexture(new Float32Array(im.width * im.height * 4), im.width, im.height, THREE.RGBAFormat, THREE.FloatType); this.before.set(k, x); } (x.image.data as unknown as Float32Array).set(k.boneMatrices!.subarray(0, (x.image.data as unknown as Float32Array).length)); x.needsUpdate = true; }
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
