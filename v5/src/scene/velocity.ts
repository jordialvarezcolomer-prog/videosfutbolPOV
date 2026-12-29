/** Mapa de velocitat dels jugadors: cada vèrtex es calcula amb els ossos d'ara i amb els de quan s'ha obert l'obturador. */
import * as THREE from "three";
import type { Actor } from "../engine/Actor";
export class Velocity {
  scene = new THREE.Scene(); private twins: { src: THREE.SkinnedMesh; m: THREE.SkinnedMesh; actor: Actor }[] = []; uni = { uVP: { value: new THREE.Matrix4() }, uPrev: { value: new THREE.Matrix4() } };
  constructor(actors: Actor[]) {
    for (const a of actors) for (const [n, s] of Object.entries(a.meshes)) {
      if (/lashes|brows|teeth|eyes/.test(n)) continue;
      const mat = new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { ...this.uni, tPrev: { value: null } }, vertexShader: `#include <common>
        #include <skinning_pars_vertex>
        uniform sampler2D tPrev;uniform mat4 uVP,uPrev;varying vec4 vA,vB;
        mat4 prevBone(float i){int s=textureSize(tPrev,0).x,j=int(i)*4,x=j%s,y=j/s;return mat4(texelFetch(tPrev,ivec2(x,y),0),texelFetch(tPrev,ivec2(x+1,y),0),texelFetch(tPrev,ivec2(x+2,y),0),texelFetch(tPrev,ivec2(x+3,y),0));}
        void main(){vec4 p=bindMatrix*vec4(position,1.);
          mat4 A=skinWeight.x*getBoneMatrix(skinIndex.x)+skinWeight.y*getBoneMatrix(skinIndex.y)+skinWeight.z*getBoneMatrix(skinIndex.z)+skinWeight.w*getBoneMatrix(skinIndex.w);
          mat4 B=skinWeight.x*prevBone(skinIndex.x)+skinWeight.y*prevBone(skinIndex.y)+skinWeight.z*prevBone(skinIndex.z)+skinWeight.w*prevBone(skinIndex.w);
          vA=uVP*vec4((A*p).xyz,1.);vB=uPrev*vec4((B*p).xyz,1.);gl_Position=vA;}`,
        fragmentShader: "varying vec4 vA,vB;void main(){gl_FragColor=vec4((vA.xy/vA.w-vB.xy/vB.w)*.5,vA.w,1.);}" });
      const m = new THREE.SkinnedMesh(s.geometry, mat); m.bind(s.skeleton, s.bindMatrix); m.frustumCulled = false; this.scene.add(m); this.twins.push({ src: s, m, actor: a });
    }
  }
  update(vp: THREE.Matrix4, prev: THREE.Matrix4) { this.uni.uVP.value.copy(vp); this.uni.uPrev.value.copy(prev); for (const { src, m, actor } of this.twins) { m.visible = actor.group.visible && src.visible; (m.material as THREE.ShaderMaterial).uniforms.tPrev.value = actor.before.get(src.skeleton) ?? null; if (!(m.material as THREE.ShaderMaterial).uniforms.tPrev.value) m.visible = false; } }
}
