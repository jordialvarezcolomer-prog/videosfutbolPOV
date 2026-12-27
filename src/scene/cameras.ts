import * as THREE from "three";
import { SHOT_T } from "../data/goal";
import type { Shot } from "../data/shots";
import { ballAt, sample, smooth, smoothYaw, TRACKS, tvFrame } from "../engine/choreography";
import type { Actor } from "../engine/Actor";

/** A quién mira Messi en primera persona desde cada instante. */
const POV_GAZE: [number, string][] = [[-1, "ball"], [1.4, "nacho"], [3.3, "centro24"], [4.6, "goal"], [6.3, "belenguer"], [8.55, "alexis"], [9.25, "luis_garcia"], [11.2, "goal"]];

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
      // Ojos de Messi, estabilizados: el balón y las botas abajo, el siguiente rival arriba.
      const yaw = smoothYaw(t), sf = V(Math.sin(yaw), 0, Math.cos(yaw)), h = actors.messi.world("head", [0, .085, .105]); fov = c.fov ?? 104; const neck = actors.messi.world("neck01", [0, 0, 0]), fwd = Math.max(.22, V(neck.x - me.x, 0, neck.z - me.z).dot(sf) + .20);
      const upright = smooth(.9, 1.4, h.y); pos.copy(me).addScaledVector(sf, fwd).setY(1.66).lerp(h.clone().addScaledVector(sf, Math.max(0, fwd - V(h.x - me.x, 0, h.z - me.z).dot(sf))), .28); if (upright < 1) pos.lerp(h.clone().addScaledVector(sf, .12), 1 - upright);
      const flat = V(0, 0, 0), look = (id: string) => { if (id === "goal") return V(53.4, 0, 1.8); if (id === "ball") return ball.clone(); const k = sample(TRACKS[id], t); return V(k.x, 0, k.z); };
      const G = POV_GAZE; let k = 0; while (k < G.length - 1 && G[k + 1][0] < t) k++;
      const dirTo = (id: string) => { const d = look(id).sub(pos).setY(0).normalize(), lim = id === "goal" && t > 10.9 ? 1.5 : .85, a = Math.max(-lim, Math.min(lim, Math.atan2(sf.z * d.x - sf.x * d.z, sf.dot(d)))); return sf.clone().applyAxisAngle(V(0, 1, 0), a * (lim > 1 ? .95 : .85)); };
      flat.copy(dirTo(G[k][1])); if (k) flat.lerp(dirTo(G[k - 1][1]), 1 - smooth(G[k][0], G[k][0] + .55, t)).normalize();
      pos.addScaledVector(flat.clone().sub(sf), .15 * upright).addScaledVector(flat, .34 * (1 - upright)).add(V(0, .22 * (1 - upright), 0));                    // la cabeza gira con la mirada: el cuello de la camiseta queda fuera
      const down = THREE.MathUtils.lerp(.2, c.pitch ?? .70, upright) * (1 - .55 * smooth(SHOT_T - .1, SHOT_T + .25, t));
      tgt.copy(pos).addScaledVector(flat, Math.cos(down)).add(V(0, -Math.sin(down), 0)); cam.up.addScaledVector(left, Math.sin(m.lean) * .18); cam.near = .1; break;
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
    case "tv": {
      // Plató de tribuna; el zoom encuadra a Messi y a los rivales que le disputan el balón.
      const q = tvFrame(t), open = c.open ? 1 - smooth(c.open[0], c.open[1], t) : 0; pos.set(q.x * .55 + 6, 23, -58); tgt.set(q.x, .8 + open * 7, q.z);
      const w = Math.max(7.6, q.width + 3.4), goal = smooth(10.9, 12.2, t) * 2.5, d = pos.distanceTo(tgt), v = 2 * Math.atan(((w + goal) * 16) / 9 / 2 / d) * 180 / Math.PI;
      fov = c.fov ?? THREE.MathUtils.lerp(v, 40, open); cam.near = 1; break;
    }
    case "track": {
      // carro lateral o frontal: ang en grados respecto al rumbo medio (0 = delante, -90 = banda izquierda)
      const a = smoothYaw(t, .5) + THREE.MathUtils.degToRad(c.ang ?? -90), d = c.dist ?? 6, q = V(0, 0, 0); let n = 0;
      for (let k = -5; k <= 5; k++) { const p = sample(TRACKS.messi, t + k * .05), w = 6 - Math.abs(k); q.add(V(p.x * w, 0, p.z * w)); n += w; } q.divideScalar(n).addScaledVector(V(Math.sin(smoothYaw(t, .5)), 0, Math.cos(smoothYaw(t, .5))), c.lead ?? .4);
      pos.copy(q).add(V(Math.sin(a) * d, c.h ?? 1.2, Math.cos(a) * d)).add(shake(s, .010)); tgt.copy(q).setY(.92); if (c.focus) { const r = sample(TRACKS[c.focus], t); tgt.lerp(V(r.x, .92, r.z), .35); } fov = c.fov ?? 40; break;
    }
    case "net": { pos.set(54.05, 1.25, .9); tgt.copy(ball).lerp(V(49.5, 1, 8), 1 - smooth(.15, .75, u)); fov = c.fov ?? 82; break; }
    case "keeper": { const k = sample(TRACKS.luis_garcia, t); pos.set(k.x + 3.6, .75, k.z - 2.2).add(shake(s, .012)); tgt.set((k.x + m.x) / 2, .75, (k.z + m.z) / 2); fov = c.fov ?? 58; break; }
  }
  cam.position.copy(pos); cam.lookAt(tgt); cam.fov = fov; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  return { focus: c.type === "pov" ? 3 : pos.distanceTo(me), close: c.type !== "tv" };
}
