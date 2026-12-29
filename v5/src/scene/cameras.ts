import * as THREE from "three";
import type { Shot } from "../data/shots";
import { ACTORS, TOUCHES } from "../data/goal";
import { ballAt, drift, sample, smooth } from "../engine/choreography";
const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
/** Càmera en mà: suma de sinus lents, determinista, amb un cop sec petit a cada toc. */
const shake = (s: number, t: number) => { const k = TOUCHES.reduce((a, q) => a + (t >= q.t ? Math.exp(-(t - q.t) * 11) * Math.sin((t - q.t) * 60) : 0), 0); return V(.011 * Math.sin(s * 5.1) + .006 * Math.sin(s * 11.7 + 1), .009 * Math.sin(s * 6.3 + 2) + .005 * Math.sin(s * 13.9) + .008 * k, .008 * Math.sin(s * 4.7 + 4)); };
export function placeCamera(cam: THREE.PerspectiveCamera, shot: Shot, _u: number, t: number, s: number) {
  const c = shot.cam, p = drift("messi", t, .55), q = drift("messi", t, .3); let bx = 0, bz = 0, w = 0; for (let k = -6; k <= 6; k++) { const b = ballAt(Math.max(0, t + k * .05)), g = 7 - Math.abs(k); bx += b[0] * g; bz += b[2] * g; w += g; } bx /= w; bz /= w;
  // comença tres quarts de cara i es posa de costat quan ell encara la porteria; s'acosta en el retall i s'obre a l'esprint
  let ox = 0, oz = 0; for (const [id, k] of [["paredes", 1 - smooth(.75, 1.45, t)], ["nacho", .8 * smooth(1.3, 2, t) * (1 - smooth(2.0, 2.6, t))]] as const) { const e = drift(id, t, .4), dx = e.x - q.x, dz = e.z - q.z, l = Math.hypot(dx, dz), m = Math.min(.38, l * .3) * k / l; ox += dx * m; oz += dz * m; }      // el rival entra a quadre abans de cada regat, sense perdre Messi
  const a = THREE.MathUtils.degToRad(166 + 12 * smooth(.9, 2.2, t) + 24 * smooth(2.6, 4.2, t)), d = c.dist + .8 * smooth(1.2, 2, t) * (1 - smooth(2.7, 3.7, t));
  const pos = V(p.x + Math.sin(a) * d, c.h, p.z + Math.cos(a) * d).add(shake(s, t)), tgt = V(q.x * .72 + bx * .28 + ox, 1.0, q.z * .72 + bz * .28 + oz).add(shake(s * 1.3 + 9, t).multiplyScalar(1.2));
  cam.up.set(.012 * Math.sin(s * 3.1), 1, 0); cam.near = .15; cam.far = 260; cam.position.copy(pos); cam.lookAt(tgt); cam.fov = c.fov; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  if (c.head !== undefined) { const m = sample(ACTORS.messi.track, t), b = m.yaw + THREE.MathUtils.degToRad(c.head); const f = V(m.x + Math.sin(m.yaw) * .3, 1.22, m.z + Math.cos(m.yaw) * .3); cam.position.set(f.x + Math.sin(b) * 4, 1.5, f.z + Math.cos(b) * 4); cam.lookAt(f); cam.fov = 13; cam.updateProjectionMatrix(); cam.updateMatrixWorld(); return { focus: 4, bokeh: 0, close: true }; }
  const n = drift("messi", t, .1); return { focus: pos.distanceTo(V(n.x, .9, n.z)), bokeh: 11, close: true };
}
