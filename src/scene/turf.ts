/** Contacto con el césped: sombras bajo botas, cuerpos y balón, y briznas y tierra que saltan en apoyos fuertes. */
import * as THREE from "three";
import { SHOT_T, TOUCHES } from "../data/goal";
import type { Actor } from "../engine/Actor";
import { sample, smooth, TRACKS } from "../engine/choreography";

const MAX = 19 * 7 + 1; export const NEAR_CONTACTS = 14;
const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), P = new THREE.Vector3(), S = new THREE.Vector3(), A = new THREE.Vector3(), B = new THREE.Vector3(), UP = new THREE.Vector3(0, 1, 0);
export class Contacts {
  mesh: THREE.InstancedMesh; /** los más próximos a la cámara, para oscurecer también las briznas 3D: x, z, radio, fuerza */ near = Array.from({ length: NEAR_CONTACTS }, () => new THREE.Vector4(0, 0, 1, 0)); private op: THREE.InstancedBufferAttribute;
  constructor() {
    const g = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2); this.op = new THREE.InstancedBufferAttribute(new Float32Array(MAX), 1); g.setAttribute("aOp", this.op);
    const m = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, vertexShader: "attribute float aOp;varying vec2 vU;varying float vO;void main(){vU=uv*2.-1.;vO=aOp;gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);}", fragmentShader: "varying vec2 vU;varying float vO;void main(){float r=length(vU);gl_FragColor=vec4(.004,.008,.003,vO*pow(max(0.,1.-r),1.25)*1.25);}" });
    this.mesh = new THREE.InstancedMesh(g, m, MAX); this.mesh.frustumCulled = false; this.mesh.renderOrder = 2;
  }
  update(actors: Record<string, Actor>, ball: THREE.Vector3, cam: THREE.Vector3) {
    let n = 0; const all: { v: [number, number, number, number]; d: number }[] = [];
    const put = (x: number, z: number, sx: number, sz: number, yaw: number, op: number) => { if (op < .02 || n >= MAX) return; this.mesh.setMatrixAt(n, M.compose(P.set(x, .006, z), Q.setFromAxisAngle(UP, yaw), S.set(sx, 1, sz))); this.op.array[n++] = Math.min(1, op); all.push({ v: [x, z, (sx + sz) * .25, Math.min(1, op)], d: Math.hypot(x - cam.x, z - cam.z) }); };
    for (const a of Object.values(actors)) {
      if (!a.group.visible) continue; const at = (b: string, o: THREE.Vector3) => o.setFromMatrixPosition(a.bones.get(b)!.matrixWorld);
      for (const s of ["_L", "_R"]) { at("foot" + s, A); at("toe2_1" + s, B); const h = Math.max(0, Math.min(A.y - .07, B.y - .02)), k = 1 - smooth(0, .3, h), g = 1 + h * 2.2; put(A.x * .4 + B.x * .6, A.z * .4 + B.z * .6, .26 * g, .46 * g, Math.atan2(B.x - A.x, B.z - A.z), .95 * k * k); }
      for (const [b, r, o] of [["root", 1.15, .5], ["spine01", .85, .8], ["head", .5, .8], ["lowerleg01_L", .4, .8], ["lowerleg01_R", .4, .8]] as const) { at(b, A); const k = b === "root" ? .75 * (1 - smooth(.95, 1.5, A.y)) + .5 * (1 - smooth(.15, .6, A.y)) : 1 - smooth(.12, .5, A.y); put(A.x, A.z, r, r, 0, o * k); }
    }
    const h = Math.max(0, ball.y - .11); put(ball.x, ball.z, .34 * (1 + h * 1.5), .34 * (1 + h * 1.5), 0, .95 * (1 - smooth(0, 1.3, h)));
    this.mesh.count = n; this.mesh.instanceMatrix.needsUpdate = true; this.op.needsUpdate = true;
    all.sort((a, b) => a.d - b.d); this.near.forEach((v, i) => (all[i] ? v.set(...all[i].v) : v.set(0, 0, 1, 0)));
  }
}

/** Apoyos que arrancan césped: [instante, jugador, fuerza, duración de la rozadura]. */
const DIGS: [number, string, number, number][] = [[1.95, "messi", .6, 0], [3.0, "messi", .8, 0], [3.35, "messi", .8, 0], [3.05, "nacho", .5, 0], [7.98, "messi", 1, 0], [8.32, "messi", 1.2, 0], [8.62, "messi", .9, 0], [9.1, "alexis", 1.6, .55], [9.3, "messi", .7, 0], [10.42, "messi", 1.2, 0], [10.72, "messi", 1, 0], [11.12, "luis_garcia", 1.3, .4], [11.45, "messi", .7, 0], [SHOT_T - .04, "messi", 1.5, 0], [12.2, "cortes", 1.4, .5]];
type Bit = { t0: number; p: THREE.Vector3; v: THREE.Vector3; s: THREE.Vector3; ax: THREE.Vector3; w: number; c: THREE.Color; a: number };
export class Divots {
  mesh: THREE.InstancedMesh; private bits: Bit[] = [];
  constructor() {
    const r = (k: number) => { const s = Math.sin(k * 91.345) * 47453.5453; return s - Math.floor(s); }; let k = 1; const list = [...DIGS, ...TOUCHES.map((q): [number, string, number, number] => [q.t, "messi", .16, 0])];
    for (const [t, id, f, dur] of list) for (let i = 0; i < Math.round(46 * f * (dur ? 1.6 : 1)); i++) {
      const t0 = t + dur * r(k++), m = sample(TRACKS[id], t0), fx = Math.sin(m.yaw), fz = Math.cos(m.yaw), an = (r(k++) - .5) * 2.4 + Math.PI, sp = (.5 + 2.1 * r(k++)) * Math.sqrt(f), dirt = r(k++) < .3, side = (r(k++) - .5) * (dur ? .9 : .28), along = (r(k++) - .3) * (dur ? .9 : .3);
      const c = Math.cos(an), s = Math.sin(an), dx = fx * c + fz * s, dz = fz * c - fx * s, q = .6 + .8 * r(k++);
      this.bits.push({ t0, p: new THREE.Vector3(m.x + fx * along + fz * side, .015, m.z + fz * along - fx * side), v: new THREE.Vector3(dx * sp * .75 + fx * m.v * .12, (.9 + 2.0 * r(k++)) * Math.sqrt(f), dz * sp * .75 + fz * m.v * .12), s: dirt ? new THREE.Vector3(.010, .008, .010).multiplyScalar(q) : new THREE.Vector3(.0035, .0035, .034).multiplyScalar(q), ax: new THREE.Vector3(r(k++) - .5, r(k++) - .5, r(k++) - .5).normalize(), w: 8 + 22 * r(k++), c: dirt ? new THREE.Color(.050, .032, .016) : new THREE.Color(.07 + .05 * r(k++), .17 + .08 * r(k++), .025), a: r(k++) * 6 });
    }
    this.mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({ roughness: .9 }), this.bits.length); this.mesh.frustumCulled = false; this.bits.forEach((b, i) => this.mesh.setColorAt(i, b.c.multiplyScalar(1.9)));
  }
  update(t: number) {
    let n = 0; this.bits.forEach((b) => { const a = t - b.t0; if (a < 0 || a > 2.2) return; const land = (b.v.y + Math.sqrt(b.v.y ** 2 + 19.62 * .01)) / 9.81, q = Math.min(a, land), k = (1 - Math.exp(-q * 1.6)) / 1.6, fade = 1 - smooth(1.6, 2.2, a);
      this.mesh.setMatrixAt(n, M.compose(P.set(b.p.x + b.v.x * k, Math.max(.012, b.p.y + b.v.y * q - 4.905 * q * q), b.p.z + b.v.z * k), Q.setFromAxisAngle(b.ax, b.a + b.w * q), S.copy(b.s).multiplyScalar(fade))); this.mesh.setColorAt(n++, b.c); });
    this.mesh.count = n; this.mesh.instanceMatrix.needsUpdate = true; if (this.mesh.instanceColor) this.mesh.instanceColor.needsUpdate = true;
  }
}
