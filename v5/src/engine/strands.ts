/** Cabell de flocs: milers de tires fines que surten de la melena base, la segueixen i se'n separen una mica a les puntes. */
import * as THREE from "three";
const N = 6400, SEG = 6;
/** Pentinat de 2007: menys volum als costats, galtes lliures, puntes al clatell i no a l'espatlla. */
export function cut2007(base: THREE.SkinnedMesh) {
  const g = base.geometry = base.geometry.clone(), P = g.attributes.position as THREE.BufferAttribute, s = (a: number, b: number, x: number) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  for (let i = 0; i < P.count; i++) {
    let x = P.getX(i), y = P.getY(i), z = P.getZ(i); const low = 1 - s(1.52, 1.63, y);
    x *= 1 - .10 * low; if (z > .012) z = .012 + (z - .012) * (1 - .72 * low); if (y < 1.52) y = 1.52 + (y - 1.52) * .62; P.setXYZ(i, x, y, z);
  }
  g.computeVertexNormals();
}
export function strands(base: THREE.SkinnedMesh): THREE.SkinnedMesh {
  const g = base.geometry, P = g.attributes.position, Nn = g.attributes.normal, SI = g.attributes.skinIndex, SW = g.attributes.skinWeight, ix = g.index!, r = (k: number) => { const s = Math.sin(k * 12.9898) * 43758.5453; return s - Math.floor(s); };
  const n = P.count, box = new THREE.Box3().setFromBufferAttribute(P as THREE.BufferAttribute), mid = box.getCenter(new THREE.Vector3()), top = box.max.y, h = top - box.min.y; mid.y = top - h * .38;
  // malla de cerca: el vèrtex més proper sense recórrer-los tots
  const cell = .018, grid = new Map<string, number[]>(), key = (x: number, y: number, z: number) => `${Math.floor(x / cell)},${Math.floor(y / cell)},${Math.floor(z / cell)}`;
  for (let i = 0; i < n; i++) { const k = key(P.getX(i), P.getY(i), P.getZ(i)); (grid.get(k) ?? grid.set(k, []).get(k)!).push(i); }
  const near = (p: THREE.Vector3) => { let b = -1, bd = 1e9; const a = Math.floor(p.x / cell), c = Math.floor(p.y / cell), d = Math.floor(p.z / cell); for (let x = -1; x < 2; x++) for (let y = -1; y < 2; y++) for (let z = -1; z < 2; z++) for (const i of grid.get(`${a + x},${c + y},${d + z}`) ?? []) { const q = (P.getX(i) - p.x) ** 2 + (P.getY(i) - p.y) ** 2 + (P.getZ(i) - p.z) ** 2; if (q < bd) { bd = q; b = i; } } return b; };
  const area: number[] = []; let sum = 0; const A = new THREE.Vector3(), B = new THREE.Vector3(), C = new THREE.Vector3(), nor = new THREE.Vector3(), dir = new THREE.Vector3(), p = new THREE.Vector3(), side = new THREE.Vector3();
  for (let i = 0; i < ix.count; i += 3) { A.fromBufferAttribute(P, ix.getX(i)); B.fromBufferAttribute(P, ix.getX(i + 1)); C.fromBufferAttribute(P, ix.getX(i + 2)); sum += B.clone().sub(A).cross(C.clone().sub(A)).length(); area.push(sum); }
  const pos: number[] = [], nn: number[] = [], col: number[] = [], si: number[] = [], sw: number[] = [], id: number[] = []; let k = 1;
  for (let s = 0; s < N; s++) {
    const q = r(k++) * sum; let lo = 0, hi = area.length - 1; while (lo < hi) { const m = (lo + hi) >> 1; if (area[m] < q) lo = m + 1; else hi = m; }
    const a = Math.sqrt(r(k++)), b = r(k++); A.fromBufferAttribute(P, ix.getX(lo * 3)); B.fromBufferAttribute(P, ix.getX(lo * 3 + 1)); C.fromBufferAttribute(P, ix.getX(lo * 3 + 2)); p.copy(A).multiplyScalar(1 - a).addScaledVector(B, a * (1 - b)).addScaledVector(C, a * b);
    const clump = Math.floor(p.x * 60) * 7 + Math.floor(p.y * 45) * 13 + Math.floor(p.z * 45) * 29, len = .045 + .05 * r(k++), w = .0011 + .0016 * r(k++), lift = .0015 + .006 * r(k++) ** 2, stray = r(k++) < .07 ? .012 : 0, shade = .55 + .75 * r(clump) * (.6 + .8 * r(k++)), sweep = (r(clump + 5) - .5) * .9 + (r(k++) - .5) * .35, st = pos.length / 3; let last = near(p); if (last < 0) continue; const front = p.z > mid.z + .035 && Math.abs(p.x) < .075;
    const L = front ? len * .8 : len * (1 - .72 * Math.min(1, (top - p.y) / h));
    for (let j = 0; j <= SEG; j++) {
      const v = near(p); if (v >= 0) last = v; nor.fromBufferAttribute(Nn, last); if (nor.dot(A.copy(p).sub(mid)) < 0) nor.negate();
      // cau cap avall i enrere des de la coroneta, amb la clenxa una mica desplaçada
      if (front) dir.set(p.x > .015 ? 1.1 : -1.25, -.95, .1); else dir.set((p.x - .012) * 5, -.55 - (top - p.y) * 6, -.35); side.set(-nor.z, 0, nor.x); dir.addScaledVector(side, sweep); dir.addScaledVector(nor, -dir.dot(nor)).normalize(); side.crossVectors(nor, dir).normalize();
      const u = j / SEG, wd = w * (1 - u ** 3 * .92), up = lift * (.3 + u) + stray * u * u; for (const e of [-1, 1]) { pos.push(p.x + side.x * wd * e + nor.x * up, p.y + side.y * wd * e + nor.y * up, p.z + side.z * wd * e + nor.z * up); A.copy(nor).addScaledVector(side, e * .7).normalize(); nn.push(A.x, A.y, A.z); const c = shade * (.55 + .6 * u); col.push(c, c, c); for (let m = 0; m < 4; m++) { si.push(SI.getComponent(last, m)); sw.push(SW.getComponent(last, m)); } }
      p.addScaledVector(dir, L / SEG);
    }
    for (let j = 0; j < SEG; j++) { const o = st + j * 2; id.push(o, o + 1, o + 2, o + 2, o + 1, o + 3); }
  }
  const o = new THREE.BufferGeometry(); o.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); o.setAttribute("normal", new THREE.Float32BufferAttribute(nn, 3)); o.setAttribute("color", new THREE.Float32BufferAttribute(col, 3)); o.setAttribute("skinIndex", new THREE.Uint16BufferAttribute(si, 4)); o.setAttribute("skinWeight", new THREE.Float32BufferAttribute(sw, 4)); o.setIndex(id);
  const m = new THREE.SkinnedMesh(o, new THREE.MeshPhysicalMaterial({ specularIntensity: .22, color: new THREE.Color(.13, .06, .028), vertexColors: true, roughness: .7, side: THREE.DoubleSide, envMapIntensity: .15 })); m.name = "strands"; m.bind(base.skeleton, base.bindMatrix); m.frustumCulled = false; return m;
}
