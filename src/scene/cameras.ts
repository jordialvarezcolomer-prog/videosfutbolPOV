import * as THREE from "three";
import type { Shot } from "../data/shots";
import { ballAt, sample, smooth, TRACKS } from "../engine/choreography";
import type { Actor } from "../engine/Actor";

const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
/** Vibración de cámara en mano: suma de senos, determinista. */
const shake = (t: number, a: number) => V(Math.sin(t * 13.1) + .5 * Math.sin(t * 29.7 + 1), Math.sin(t * 15.7 + 2) + .5 * Math.sin(t * 33.3), Math.sin(t * 11.3 + 4)).multiplyScalar(a);

/** Coloca la cámara. u = progreso del plano (0..1), t = tiempo de jugada, s = segundos de vídeo. */
export function placeCamera(cam: THREE.PerspectiveCamera, shot: Shot, u: number, t: number, s: number, actors: Record<string, Actor>) {
  const c = shot.cam, m = sample(TRACKS.messi, t), b = ballAt(t), ball = V(...b), me = V(m.x, 0, m.z);
  const f = V(Math.sin(m.yaw), 0, Math.cos(m.yaw)), left = V(Math.cos(m.yaw), 0, -Math.sin(m.yaw));
  cam.up.set(0, 1, 0); cam.near = .06; cam.far = 260; let fov = 50; const pos = V(0, 0, 0), tgt = V(0, 0, 0);
  switch (c.type) {
    case "pov": {
      const h = actors.messi; h.world("head", [0, .085, .105], pos); fov = c.fov ?? 88;
      const look = c.look ?? "ahead", yaw = look === "scanL" ? Math.sin(u * Math.PI * 1.5) * .75 : look === "scanR" ? -Math.sin(u * Math.PI * 1.5) * .75 : 0;
      const dir = f.clone().applyAxisAngle(V(0, 1, 0), yaw); const down = look === "boots" ? 1.0 : look === "ball" ? .8 : .3;
      const ahead = dir.multiplyScalar(Math.cos(down)).add(V(0, -Math.sin(down), 0)); const toBall = ball.clone().sub(pos).normalize();
      // el balón solo atrae la mirada en horizontal; la inclinación se limita para no pasar de la vertical
      const flat = V(toBall.x, 0, toBall.z).normalize(), aim = flat.dot(f) > .2 ? V(ahead.x, 0, ahead.z).normalize().lerp(flat, look === "boots" ? .35 : .12).normalize() : f.clone();
      tgt.copy(pos).addScaledVector(aim, Math.cos(down)).add(V(0, -Math.sin(down), 0));
      if (look === "boots" || look === "ball") {                  // siempre por delante del cuello: no se ve el interior de la camiseta
        const gap = pos.clone().sub(h.world("neck01", [0, 0, 0])).dot(f), k = Math.max(0, .30 - gap); pos.addScaledVector(f, k); tgt.addScaledVector(f, k);
      }
      const tilt = h.dir("head", [1, 0, 0]).y * .5; cam.up.set(0, 1, 0).addScaledVector(left, tilt); cam.near = .12;
      if (c.at) { const k = sample(TRACKS[c.at], t), d = V(k.x, .9, k.z).sub(pos).normalize(); if (d.dot(f) > .2) tgt.sub(pos).normalize().lerp(d, .5).add(pos); } break;
    }
    case "shoulder": {
      const d = c.dist ?? 2.5; pos.copy(me).addScaledVector(f, -d).addScaledVector(left, -(c.side ?? 1) * .62).add(V(0, c.h ?? 1.78, 0)).add(shake(s, .012));
      tgt.copy(me).addScaledVector(f, 5).add(V(0, .75, 0)); fov = c.fov ?? 62; break;
    }
    case "boot": {
      const sd = c.side ?? 1, d = c.dist ?? 1.7; pos.copy(me).addScaledVector(f, c.ahead ?? 1.5).addScaledVector(left, sd * d).setY(.17).add(shake(s, .006).setY(0));
      tgt.copy(me).lerp(ball, .5).setY(.52); fov = c.fov ?? 66; break;
    }
    case "orbit": {
      const a = m.yaw + THREE.MathUtils.degToRad(c.from + (c.to - c.from) * (u + .25 * Math.sin(2 * Math.PI * u) / Math.PI)), r = c.r ?? 3.5;
      const o = me.clone().lerp(ball.clone().setY(0), .35); pos.copy(o).add(V(Math.sin(a) * r, c.h ?? 1.2, Math.cos(a) * r)); tgt.copy(o).setY(.88); fov = c.fov ?? 56; break;
    }
    case "front": {
      const d = c.dist ?? 5; pos.copy(me).addScaledVector(f, d).addScaledVector(left, c.side ?? .8).setY(c.h ?? 1.1).add(shake(s, .015)); tgt.copy(me).setY(.95); fov = c.fov ?? 38; break;
    }
    case "tv": { pos.set(m.x * .55 + 4, 21, -66); tgt.copy(me).lerp(ball, .4).setY(.8).add(V(1.2, 0, -1)); fov = c.fov ?? 15; cam.near = 1; break; }
    case "net": { pos.set(54.05, 1.25, .9); tgt.copy(ball).lerp(V(49.5, 1, 8), 1 - smooth(.15, .75, u)); fov = c.fov ?? 82; break; }
    case "keeper": { const k = sample(TRACKS.luis_garcia, t); pos.set(k.x + 3.6, .75, k.z - 2.2).add(shake(s, .012)); tgt.set((k.x + m.x) / 2, .75, (k.z + m.z) / 2); fov = c.fov ?? 58; break; }
  }
  cam.position.copy(pos); cam.lookAt(tgt); cam.fov = fov; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  return { focus: c.type === "pov" ? 3 : pos.distanceTo(me), close: c.type !== "tv" };
}
