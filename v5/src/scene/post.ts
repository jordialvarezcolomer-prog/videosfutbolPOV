/**
 * Óptica y acabado: oclusión ambiental, desenfoque de movimiento por objeto, profundidad de campo, halo de focos, ACES Filmic y grano.
 * Todo sale del color y la profundidad del fotograma actual, así que cada fotograma se puede renderizar suelto y en cualquier orden.
 */
import * as THREE from "three";
import type { Velocity } from "./velocity";
export type Lens = { focus: number; /** radio de desenfoque en el infinito, en px sobre 1080 */ bokeh: number };
export type Blur = { prev: THREE.Matrix4; velocity: Velocity; ball: { now: THREE.Vector3; before: THREE.Vector3 } };

const VERT = "varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);}";
const COMMON = `varying vec2 vUv;uniform sampler2D tDepth;uniform mat4 uPI,uVI;uniform float uNear,uFar;uniform vec2 uRes;
float linz(float d){return uNear*uFar/(uFar-d*(uFar-uNear));}
float dist(vec2 uv){return linz(texture2D(tDepth,uv).r);}
vec3 vpos(vec2 uv,float d){vec4 p=uPI*vec4(uv*2.-1.,d*2.-1.,1.);return p.xyz/p.w;}
float ign(vec2 p){return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715))));}`;
const AO = `${COMMON}uniform mat4 uP;
void main(){float d=texture2D(tDepth,vUv).r,z=linz(d);if(z>45.){gl_FragColor=vec4(1.);return;}
  vec3 p=vpos(vUv,d);vec2 px=1./uRes;vec3 a=vpos(vUv+vec2(px.x,0.),texture2D(tDepth,vUv+vec2(px.x,0.)).r)-p,a2=p-vpos(vUv-vec2(px.x,0.),texture2D(tDepth,vUv-vec2(px.x,0.)).r),b=vpos(vUv+vec2(0.,px.y),texture2D(tDepth,vUv+vec2(0.,px.y)).r)-p,b2=p-vpos(vUv-vec2(0.,px.y),texture2D(tDepth,vUv-vec2(0.,px.y)).r);
  vec3 n=normalize(cross(abs(a.z)<abs(a2.z)?a:a2,abs(b.z)<abs(b2.z)?b:b2));float R=.34,rs=R*uP[1][1]*.5/z,occ=0.,ph=ign(gl_FragCoord.xy)*6.283;rs=min(rs,.12);
  for(int i=0;i<11;i++){float f=(float(i)+.5)/11.,an=ph+float(i)*2.39996;vec2 q=vUv+vec2(cos(an)*uRes.y/uRes.x,sin(an))*rs*f;vec3 v=vpos(q,texture2D(tDepth,q).r)-p;float l=length(v);occ+=max(0.,dot(v,n)/max(l,1e-4)-.12)*smoothstep(R*1.6,R*.4,l);}
  gl_FragColor=vec4(vec3(1.-min(.85,occ/11.*2.3)*smoothstep(45.,25.,z)),1.);}`;
const MOTION = `${COMMON}uniform sampler2D tColor,tAO;uniform sampler2D tVel;uniform mat4 uPrev;uniform vec3 uBall,uBallPrev;uniform mat4 uVP;uniform float uScale;
vec2 proj(mat4 m,vec3 p){vec4 c=m*vec4(p,1.);return c.xy/c.w*.5+.5;}
void main(){float d=texture2D(tDepth,vUv).r,z=linz(d);vec3 w=(uVI*vec4(vpos(vUv,d),1.)).xyz;
  vec2 vel=(vUv-proj(uPrev,w))*uRes;vec4 sv=texture2D(tVel,vUv);
  if(sv.a>.5&&abs(sv.b-z)<.12)vel=sv.rg*uRes;
  else{float bz=z-.15;for(int i=0;i<8;i++){float a=float(i)*.7854+ign(gl_FragCoord.xy)*.78;vec2 dr=vec2(cos(a),sin(a))*uRes.x*(i%2==0?.009:.018);vec4 q=texture2D(tVel,vUv+dr/uRes);vec2 qv=q.rg*uRes;if(q.a>.5&&q.b<bz&&length(qv)>length(dr)*1.6&&abs(dot(normalize(qv),normalize(dr)))>.75){vel=qv;bz=q.b;}}}      // l'estela del membre també cau a fora de la silueta
  // balón: la estela también cae sobre los píxeles de alrededor
  vec2 b0=proj(uVP,uBall)*uRes,b1=proj(uPrev,uBallPrev)*uRes,ab=b0-b1,pp=vUv*uRes;vec4 bc=uVP*vec4(uBall,1.);float rb=.11*uScale/max(bc.w,.1);float h=clamp(dot(pp-b1,ab)/max(dot(ab,ab),1e-3),0.,1.);
  if(bc.w>.1&&z>bc.w-.2&&length(pp-b1-ab*h)<rb*1.02)vel=ab;
  float l=length(vel),mx=uRes.x*.032;if(l>mx)vel*=mx/l;l=min(l,mx);vec3 c=texture2D(tColor,vUv).rgb;
  {vec2 e=1./uRes;vec3 n1=texture2D(tColor,vUv+vec2(e.x,0.)).rgb,n2=texture2D(tColor,vUv-vec2(e.x,0.)).rgb,n3=texture2D(tColor,vUv+vec2(0.,e.y)).rgb,n4=texture2D(tColor,vUv-vec2(0.,e.y)).rgb;c=clamp(c,min(min(n1,n2),min(n3,n4)),max(max(n1,n2),max(n3,n4)));}      // píxeles sueltos en las siluetas
  if(l>1.2){float j=(ign(gl_FragCoord.xy)-.5)*.9;c=vec3(0.);for(int i=0;i<21;i++){float f=(float(i)+.5+j)/21.-.5;c+=min(texture2D(tColor,vUv-vel/uRes*f).rgb,vec3(4.));}c/=21.;}
  vec2 px=2./uRes;float ao=0.,ww=0.;for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++){vec2 q=vUv+vec2(x,y)*px*1.3;float k=exp(-abs(dist(q)-z)*7.);ao+=texture2D(tAO,q).r*k;ww+=k;}
  gl_FragColor=vec4(c*mix(1.,ao/max(ww,1e-3),.95),1.);}`;
const COC = `uniform float uFocus,uBokeh;float coc(float z){float c=(z-uFocus)/z;c=sign(c)*max(0.,abs(c)-.10)/.90;return c>0.?c*uBokeh:max(c*uBokeh*.8,-uBokeh*.6);}`;
const DOF = `${COMMON}${COC}uniform sampler2D tColor;uniform float uPx;
void main(){float z=dist(vUv),c0=coc(z),R=uBokeh*uPx;vec3 s=min(texture2D(tColor,vUv).rgb,vec3(9.));float w=1.,near=0.,ph=ign(gl_FragCoord.xy)*6.283;
  for(int i=0;i<34;i++){float f=sqrt((float(i)+.5)/34.),an=ph*.35+float(i)*2.39996;vec2 q=vUv+vec2(cos(an),sin(an))*f*R/uRes;float c=coc(dist(q)),r=f*uBokeh;
    float k=c<0.?smoothstep(r-1.5,r+.5,-c):smoothstep(r-1.5,r+.5,min(c,max(c0,0.)+0.));vec3 t=min(texture2D(tColor,q).rgb,vec3(9.));k*=1.+.35*max(0.,dot(t,vec3(.333))-.8);s+=t*k;w+=k;if(c<0.)near+=k;}
  gl_FragColor=vec4(s/w,clamp(near/34.*2.,0.,1.));}`;
const BRIGHT = `varying vec2 vUv;uniform sampler2D tColor;uniform vec2 uDir,uSub;uniform float uCut;vec3 tap(vec2 q){vec3 c=vec3(0.);for(int a=0;a<4;a++)for(int b=0;b<2;b++)c+=min(texture2D(tColor,q+uSub*(vec2(a,b*2)-vec2(1.5,1.))).rgb,vec3(8.));return c*.125;}void main(){vec3 s=vec3(0.);float w=0.;for(int i=-7;i<=7;i++){float k=exp(-float(i*i)/22.);vec3 c=tap(vUv+uDir*float(i));if(uCut>0.)c*=smoothstep(uCut,uCut*2.2,dot(c,vec3(.3,.5,.2)));s+=c*k;w+=k;}gl_FragColor=vec4(s/w,1.);}`;
const FINAL = `${COMMON}${COC}
#include <tonemapping_pars_fragment>
uniform sampler2D tColor,tDof,tBloom;uniform float uSeed,uVig;
void main(){float z=dist(vUv);vec4 d=texture2D(tDof,vUv);vec3 c=texture2D(tColor,vUv).rgb;c=mix(c,d.rgb,max(smoothstep(.6,2.2,abs(coc(z))),d.a));
  float hz=1.-exp(-max(0.,z-12.)*.0034);c=mix(c,vec3(.030,.040,.066),hz);c+=texture2D(tBloom,vUv).rgb*.30;
  c=ACESFilmicToneMapping(c);
  float l=dot(c,vec3(.2126,.7152,.0722)),gr=smoothstep(.0,.12,c.g-max(c.r,c.b));c=mix(vec3(l),c,mix(1.04,.90,gr));c+=mix(vec3(-.006,.000,.012),vec3(.012,.004,-.010),smoothstep(.05,.7,l));   // sombras frías, luces cálidas
  c=mix(c*12.92,1.055*pow(max(c,vec3(0.)),vec3(1./2.4))-.055,step(.0031308,c));
  vec2 v=(vUv-vec2(.5,.52))*vec2(.9,1.);c*=1.-uVig*smoothstep(.16,.62,dot(v,v)*1.9);
  c+=(fract(sin(dot(gl_FragCoord.xy+uSeed,vec2(12.9898,78.233)))*43758.5453)-.5)*.022;gl_FragColor=vec4(c,1.);}`;

export class Post {
  private main: THREE.WebGLRenderTarget; private ao: THREE.WebGLRenderTarget; private mb: THREE.WebGLRenderTarget; private vel: THREE.WebGLRenderTarget; private dof: THREE.WebGLRenderTarget; private b1: THREE.WebGLRenderTarget; private b2: THREE.WebGLRenderTarget;
  private quad: THREE.Mesh; private sc = new THREE.Scene(); private cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); private m: Record<string, THREE.ShaderMaterial> = {}; private vp = new THREE.Matrix4();
  constructor(private w: number, private h: number) {
    const rt = (k: number, o: THREE.RenderTargetOptions = {}) => new THREE.WebGLRenderTarget(Math.round(w * k), Math.round(h * k), { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false, ...o });
    this.main = rt(1, { depthBuffer: true, samples: 4, depthTexture: new THREE.DepthTexture(w, h, THREE.FloatType) }); this.ao = rt(.5); this.mb = rt(1); this.vel = rt(1, { depthBuffer: true, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }); this.dof = rt(.5); this.b1 = rt(.125); this.b2 = rt(.125);
    const u = (o: Record<string, unknown>) => Object.fromEntries(Object.entries(o).map(([k, value]) => [k, { value }])), base = () => ({ tDepth: this.main.depthTexture, uPI: new THREE.Matrix4(), uVI: new THREE.Matrix4(), uNear: .1, uFar: 1, uRes: new THREE.Vector2(w, h) });
    const mk = (f: string, o: Record<string, unknown>) => new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: f, uniforms: u(o), depthTest: false, depthWrite: false, toneMapped: false });
    this.m = {
      ao: mk(AO, { ...base(), uP: new THREE.Matrix4() }),
      mb: mk(MOTION, { ...base(), tColor: this.main.texture, tAO: this.ao.texture, uPrev: new THREE.Matrix4(), uVP: new THREE.Matrix4(), tVel: this.vel.texture, uBall: new THREE.Vector3(), uBallPrev: new THREE.Vector3(), uScale: 1 }),
      dof: mk(DOF, { ...base(), tColor: this.mb.texture, uFocus: 5, uBokeh: 8, uPx: w / 1080 }),
      br: mk(BRIGHT, { tColor: this.mb.texture, uDir: new THREE.Vector2(), uSub: new THREE.Vector2(), uCut: 1.6 }),
      fin: mk(FINAL, { ...base(), tColor: this.mb.texture, tDof: this.dof.texture, tBloom: this.b2.texture, uFocus: 5, uBokeh: 8, uSeed: 0, uVig: .4, toneMappingExposure: 1 }),
    };
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.m.fin); this.quad.frustumCulled = false; this.sc.add(this.quad);
  }
  private pass(gl: THREE.WebGLRenderer, m: THREE.ShaderMaterial, to: THREE.WebGLRenderTarget | null) { this.quad.material = m; gl.setRenderTarget(to); gl.render(this.sc, this.cam); }
  render(gl: THREE.WebGLRenderer, scene: THREE.Scene, cam: THREE.PerspectiveCamera, lens: Lens, blur: Blur, o: { seed: number; exposure: number; vignette: number }) {
    gl.setRenderTarget(this.main); gl.render(scene, cam); const auto = gl.shadowMap.autoUpdate; gl.shadowMap.autoUpdate = false;
    for (const m of Object.values(this.m)) { const u = m.uniforms; if (!u.uPI) continue; u.uPI.value.copy(cam.projectionMatrixInverse); u.uVI.value.copy(cam.matrixWorld); u.uNear.value = cam.near; u.uFar.value = cam.far; if (u.uFocus) { u.uFocus.value = lens.focus; u.uBokeh.value = lens.bokeh; } }
    this.m.ao.uniforms.uP.value.copy(cam.projectionMatrix); this.pass(gl, this.m.ao, this.ao);
    const u = this.m.mb.uniforms; u.uVP.value.copy(this.vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse)); u.uPrev.value.copy(blur.prev); u.uScale.value = this.h * .5 * cam.projectionMatrix.elements[5]; u.uBall.value.copy(blur.ball.now); u.uBallPrev.value.copy(blur.ball.before);
    blur.velocity.update(this.vp, blur.prev); const cc = gl.getClearColor(new THREE.Color()).clone(), ca = gl.getClearAlpha(); gl.setClearColor(0, 0); gl.setRenderTarget(this.vel); gl.clear(); gl.render(blur.velocity.scene, cam); gl.setClearColor(cc, ca);
    this.pass(gl, this.m.mb, this.mb); this.pass(gl, this.m.dof, this.dof);
    const b = this.m.br.uniforms, px = 1 / this.b1.width, py = 1 / this.b1.height; b.tColor.value = this.mb.texture; b.uDir.value.set(px, 0); b.uSub.value.set(2 / this.w, 2 / this.h); b.uCut.value = 1.6; this.pass(gl, this.m.br, this.b1); b.tColor.value = this.b1.texture; b.uDir.value.set(0, py); b.uSub.value.set(0, 0); b.uCut.value = 0; this.pass(gl, this.m.br, this.b2);
    const f = this.m.fin.uniforms; f.uSeed.value = o.seed; f.uVig.value = o.vignette; f.toneMappingExposure.value = o.exposure; this.pass(gl, this.m.fin, null); gl.shadowMap.autoUpdate = auto;
  }
}
