/** Trayectorias planificadas (60 Hz) → asset-library/mocap/tracks.json, entrada de motion_match.py */
import { writeFileSync } from "node:fs";
import { ACTORS, SHOT_T, TOUCH_PLAN } from "../src/data/goal";
import { PLANNED, sampleTrack } from "../src/engine/choreography";
const HZ = 60, T0 = -1, T1 = 19, n = (T1 - T0) * HZ + 1, r = (v: number) => Math.round(v * 1e4) / 1e4;
const actors = Object.fromEntries(Object.keys(ACTORS).map((k) => { const s = Array.from({ length: n }, (_, i) => sampleTrack(PLANNED[k], T0 + i / HZ)); return [k, { model: ACTORS[k].model, x: s.map((q) => r(q.x)), z: s.map((q) => r(q.z)), yaw: s.map((q) => r(q.yaw)), lean: s.map((q) => r(q.lean)), dribble: !!ACTORS[k].dribble }]; }));
writeFileSync("asset-library/mocap/tracks.json", JSON.stringify({ hz: HZ, t0: T0, n, shot: SHOT_T, touches: TOUCH_PLAN, actors }));
console.log("trayectorias", Object.keys(actors).length);
