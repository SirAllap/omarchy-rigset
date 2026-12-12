import React, { useLayoutEffect, useRef } from "react";
import { cancelRender, continueRender, delayRender, staticFile, useCurrentFrame } from "remotion";
import { NoReactInternals } from "remotion/no-react";
import * as THREE from "three";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { ShaderPass } from "three/examples/jsm/postprocessing/ShaderPass.js";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import * as F from "./film";
import { k, seg } from "./kf";
import { FullScreenQuad } from "three/examples/jsm/postprocessing/Pass.js";
import { TexturePass } from "three/examples/jsm/postprocessing/TexturePass.js";
import { artFS, bgFS, cloudVS, dotFS, endFS, glowFS, landVS, panelFS, panelVS, planetFS, rockFS, rockVS, winFS } from "./shaders";
import { getArt, getTarget, N, PAD, seeds } from "./targets";

const { W, H, FPS } = F;
export const FOV = 32;
const DZ = 250, DX = 430, DRN = 1400;
/** motion blur: every frame is the mean of SUB moments spread over SHUTTER of the frame time */
const SUB = 9, SHUTTER = 0.62;

const over = { transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor } as const;
const add = { transparent: true, depthWrite: false, blending: THREE.AdditiveBlending } as const;
const v3 = (a: number[]) => new THREE.Vector3(a[0], a[1], a[2]);

/** the camera as three.js sees it; also used by the overlay to pin HTML to points in the world */
export const makeCamera = (t: number) => {
  const c = new THREE.PerspectiveCamera(FOV, W / H, 0.1, 120), q = F.camera(t), p = F.pulse(t) * 0.02;
  c.position.set(q[0] + p * Math.sin(t * 71), q[1] + p * Math.sin(t * 83 + 1), q[2]); c.up.set(Math.sin(q[6]), Math.cos(q[6]), 0); c.lookAt(q[3], q[4], q[5]); c.updateMatrixWorld(); return c;
};
export const project = (c: THREE.PerspectiveCamera, p: number[]): [number, number] => { const v = v3(p).project(c); return [(v.x * 0.5 + 0.5) * W, (0.5 - v.y * 0.5) * H]; };

type Scene = ReturnType<typeof build>;
const build = (canvas: HTMLCanvasElement) => {
  const r = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, preserveDrawingBuffer: true, powerPreference: "high-performance" });
  r.setPixelRatio(1); r.setSize(W, H, false); r.outputColorSpace = THREE.LinearSRGBColorSpace; r.toneMapping = THREE.NoToneMapping; // colours stay exactly as recorded
  const scene = new THREE.Scene(), acc = { value: new THREE.Vector3() }, time = { value: 0 }, focus = { value: 10 }, coc = { value: 0.5 };

  const bgM = new THREE.ShaderMaterial({ vertexShader: "varying vec2 vU; void main(){ vU=uv; gl_Position=vec4(position.xy,1.,1.); }", fragmentShader: bgFS, depthTest: false, depthWrite: false, uniforms: { uAccent: acc, uI: { value: 1 }, uGame: { value: 0 }, uT: time } });
  const bg = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), bgM); bg.frustumCulled = false; bg.renderOrder = 0; scene.add(bg);

  const glowM = new THREE.ShaderMaterial({ vertexShader: panelVS, fragmentShader: glowFS, ...add, depthTest: false, uniforms: { uAccent: acc, uI: { value: 0 } } });
  const glow = new THREE.Mesh(new THREE.PlaneGeometry(15, 12), glowM); glow.renderOrder = 1; scene.add(glow);

  const tex = [0, 1].map(() => { const t = new THREE.Texture(); t.colorSpace = THREE.NoColorSpace; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.anisotropy = 8; return t; });
  const panM = new THREE.ShaderMaterial({ vertexShader: panelVS, fragmentShader: panelFS, transparent: true, depthWrite: true, side: THREE.DoubleSide, uniforms: { uA: { value: tex[0] }, uB: { value: tex[1] }, uMix: { value: 0 }, uShow: { value: 0 }, uSheen: { value: -1 }, uPulse: { value: 0 }, uO: { value: new THREE.Vector2() }, uO0: { value: new THREE.Vector2() }, uAccent: acc, uCam: { value: new THREE.Vector3() } } });
  const panel = new THREE.Mesh(new THREE.PlaneGeometry(F.PW, F.PH), panM); panel.renderOrder = 2; panel.rotation.order = "YXZ"; scene.add(panel);

  const lg = new THREE.BufferGeometry(), gp = new Float32Array(DX * DZ * 2);
  for (let j = 0; j < DZ; j++) for (let i = 0; i < DX; i++) { const o = (j * DX + i) * 2; gp[o] = ((i + (j % 2) * 0.5) / DX) * 2 - 1; gp[o + 1] = j / DZ; }
  lg.setAttribute("position", new THREE.BufferAttribute(new Float32Array(DX * DZ * 3), 3)); lg.setAttribute("aG", new THREE.BufferAttribute(gp, 2));
  const landM = new THREE.ShaderMaterial({ vertexShader: landVS, fragmentShader: dotFS, ...add, defines: { DZ: DZ.toFixed(1) }, uniforms: { uAccent: acc, uTime: time, uFocus: focus, uCoc: coc, uTravel: { value: 0 }, uPx: { value: 1.9 }, uEnv: { value: new Array(64).fill(0) }, uBand: { value: new Array(6).fill(0) }, uW: { value: [1, 0, 0, 0, 0] }, uRingT: { value: 9 }, uRingS: { value: 0 }, uWarn: { value: 0 }, uAlpha: { value: 1 } } });
  const land = new THREE.Points(lg, landM); land.frustumCulled = false; land.renderOrder = 3; scene.add(land);

  const cg = new THREE.BufferGeometry(), zero = new THREE.BufferAttribute(new Float32Array(N * 3), 3);
  cg.setAttribute("position", zero); cg.setAttribute("aS", new THREE.BufferAttribute(seeds, 4));
  const cloudM = new THREE.ShaderMaterial({ vertexShader: cloudVS, fragmentShader: dotFS, ...add, uniforms: { uAccent: acc, uTime: time, uFocus: focus, uCoc: coc, uMA: { value: new THREE.Matrix4() }, uMB: { value: new THREE.Matrix4() }, uM: { value: 0 }, uScatter: { value: 0 }, uPx: { value: 1.55 }, uSweep: { value: -99 }, uOwnA: { value: 0 }, uOwnB: { value: 0 }, uSwirl: { value: 0.5 }, uPulse: { value: 0 }, uGa: { value: 1 }, uGb: { value: 1 }, uAlpha: { value: 1 } } });
  const cloud = new THREE.Points(cg, cloudM); cloud.frustumCulled = false; cloud.renderOrder = 4; scene.add(cloud);

  // ---- the game: its own scene, shown in a window of the film ----
  const gscene = new THREE.Scene(), grt = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: 4, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
  const gbg = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ vertexShader: "varying vec2 vU; void main(){ vU=uv; gl_Position=vec4(position.xy,1.,1.); }", fragmentShader: bgFS, depthTest: false, depthWrite: false, uniforms: { uAccent: { value: new THREE.Vector3(...F.COL(F.PURPLE)) }, uI: { value: 1 }, uGame: { value: 1 }, uT: time } })); gbg.frustumCulled = false; gbg.renderOrder = 0; gscene.add(gbg);
  const gwinM = new THREE.ShaderMaterial({ vertexShader: "varying vec2 vU; void main(){ vU=uv; gl_Position=vec4(position.xy,0.,1.); }", fragmentShader: winFS, ...over, depthTest: false, uniforms: { uG: { value: grt.texture }, uR: { value: new THREE.Vector4() }, uA: { value: 0 }, uRad: { value: 0 } } });
  const gwin = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), gwinM); gwin.frustumCulled = false; gwin.renderOrder = 1.5; gwin.visible = false; scene.add(gwin);
  const planetM = new THREE.ShaderMaterial({ vertexShader: panelVS, fragmentShader: planetFS, ...over, uniforms: { uT: time, uA: { value: 0 } } });
  const planet = new THREE.Mesh(new THREE.PlaneGeometry(5.6, 5.6), planetM); planet.renderOrder = 3; gscene.add(planet);
  const sg = new THREE.BufferGeometry(), SL = 520, sp = new Float32Array(SL * 6), se = new Float32Array(SL * 2);
  for (let i = 0; i < SL; i++) { const a = seeds[i * 4] * 6.28318, R = 2.6 + 13 * seeds[i * 4 + 1], z = seeds[i * 4 + 2] * 50; for (const e of [0, 1]) { sp.set([Math.cos(a) * R, Math.sin(a) * R, z], (i * 2 + e) * 3); se[i * 2 + e] = e; } }
  sg.setAttribute("position", new THREE.BufferAttribute(sp, 3)); sg.setAttribute("aE", new THREE.BufferAttribute(se, 1));
  const streakM = new THREE.ShaderMaterial({ ...add, uniforms: { uTr: { value: 0 }, uA: { value: 0 } }, vertexShader: "attribute float aE; uniform float uTr, uA; varying float vA; void main(){ float z = mod(position.z + uTr, 50.) - 42. - aE*1.5; vec4 mv = viewMatrix*vec4(position.xy, z, 1.); vA = uA*(1.-aE)*smoothstep(-42., -24., z)*(1.-smoothstep(2., 7., z)); gl_Position = projectionMatrix*mv; }", fragmentShader: "varying float vA; void main(){ gl_FragColor = vec4(vec3(.80,.72,1.), vA*.55); }" });
  const streaks = new THREE.LineSegments(sg, streakM); streaks.frustumCulled = false; streaks.renderOrder = 4; gscene.add(streaks);
  const bg2 = new THREE.BufferGeometry(); { const p = new Float32Array(DRN * 3); for (let i = 0; i < DRN; i++) { const u = seeds[i * 4] * 2 - 1, a = seeds[i * 4 + 1] * 6.28318, s = Math.sqrt(1 - u * u); p.set([s * Math.cos(a), u, s * Math.sin(a)], i * 3); } bg2.setAttribute("position", new THREE.BufferAttribute(p, 3)); bg2.setAttribute("aS", new THREE.BufferAttribute(seeds.slice(0, DRN * 4), 4)); }
  const rockG = new THREE.IcosahedronGeometry(1, 24), boltG = new THREE.CylinderGeometry(0.016, 0.016, 1.5, 8);
  const drones = F.DRONES.map((_, i) => {
    const rockM = new THREE.ShaderMaterial({ vertexShader: rockVS, fragmentShader: rockFS, uniforms: { uS: { value: i * 3.7 + 1.3 }, uHot: { value: 0 }, uR: { value: new THREE.Matrix4() } } });
    const rock = new THREE.Mesh(rockG, rockM); rock.renderOrder = 4; gscene.add(rock);
    const sparkM = new THREE.ShaderMaterial({ ...add, fragmentShader: dotFS, uniforms: { uB: { value: 0 }, uAlpha: { value: 1 } }, vertexShader: "attribute vec4 aS; uniform float uB; varying vec3 vC; varying float vA; void main(){ float v = .25 + aS.z*aS.z*3.6; vec3 p = position*(.3 + uB*v) + vec3(0.,-.5*uB*uB,0.); vec4 mv = modelViewMatrix*vec4(p,1.); vC = mix(vec3(1.,.92,.80), vec3(1.,.42,.62), smoothstep(0.,.7,uB)); vA = (1.-uB)*(.6+.4*aS.w); gl_PointSize = max(1.6, 46./-mv.z*(.35+aS.x)); gl_Position = projectionMatrix*mv; }" });
    const sparks = new THREE.Points(bg2, sparkM); sparks.frustumCulled = false; sparks.renderOrder = 6; gscene.add(sparks);
    const flashM = new THREE.ShaderMaterial({ vertexShader: panelVS, fragmentShader: glowFS, ...add, depthTest: false, uniforms: { uAccent: { value: new THREE.Vector3(1, 0.72, 0.78) }, uI: { value: 0 } } });
    const flash = new THREE.Mesh(new THREE.PlaneGeometry(5, 5), flashM); flash.renderOrder = 6; gscene.add(flash);
    const bolts = [-1, 1].map(() => { const b = new THREE.Mesh(boltG, new THREE.MeshBasicMaterial({ color: new THREE.Color(1, 0.75, 0.95), ...add })); b.renderOrder = 6; gscene.add(b); return b; });
    return { rock, rockM, sparks, sparkM, flash, flashM, bolts };
  });

  // ---- the drawings ----
  const artMesh = (aspect: number, pad: number, tex: THREE.Texture, own?: number[]) => {
    const m = new THREE.ShaderMaterial({ vertexShader: panelVS, fragmentShader: artFS, ...over, uniforms: { uT: { value: tex }, uCol: own ? { value: new THREE.Vector3(...own) } : acc, uShow: { value: 0 }, uSweep: { value: -99 }, uBody: { value: 1 } } });
    const o = new THREE.Mesh(new THREE.PlaneGeometry(aspect + pad * 2, 1 + pad * 2), m); o.renderOrder = 5; o.rotation.order = "YXZ"; o.visible = false; scene.add(o); return o;
  };

  const rt = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: 4 }), accum = new THREE.WebGLRenderTarget(W, H, { type: THREE.FloatType, depthBuffer: false });
  const sumQ = new FullScreenQuad(new THREE.ShaderMaterial({ uniforms: { t: { value: rt.texture } }, vertexShader: "varying vec2 u; void main(){ u=uv; gl_Position=vec4(position.xy,0.,1.); }", fragmentShader: `uniform sampler2D t; varying vec2 u; void main(){ gl_FragColor = vec4(texture2D(t,u).rgb/${SUB.toFixed(1)}, 1.); }`, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, depthTest: false, depthWrite: false }));
  const comp = new EffectComposer(r, new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType })); comp.setPixelRatio(1); comp.setSize(W, H);
  comp.addPass(new TexturePass(accum.texture));
  const bloom = new UnrealBloomPass(new THREE.Vector2(W, H), 0.3, 0.7, 0.7); comp.addPass(bloom);
  const endP = new ShaderPass(new THREE.ShaderMaterial({ vertexShader: "varying vec2 vU; void main(){ vU=uv; gl_Position=vec4(position.xy,0.,1.); }", fragmentShader: endFS, uniforms: { tDiffuse: { value: null }, uCA: { value: 0 }, uSeed: { value: 0 }, uFade: { value: 1 } } })); comp.addPass(endP);
  r.autoClear = true;
  return { r, scene, rt, accum, sumQ, acc, time, focus, bgM, glow, glowM, tex, panM, panel, landM, land, cg, cloudM, cloud, drones, gscene, grt, gwin, gwinM, planet, planetM, streaks, streakM, comp, bloom, endP, artMesh, arts: new Map<string, THREE.Mesh>(), attr: new Map<string, { p: THREE.BufferAttribute; c: THREE.BufferAttribute | null }>(), zero };
};

const loadFrame = (file: string, sec: number) => new Promise<HTMLImageElement>((res, rej) => {
  const im = new Image(); im.crossOrigin = "anonymous"; im.onload = () => res(im); im.onerror = () => rej(new Error("clip frame " + file + " @" + sec));
  im.src = NoReactInternals.getOffthreadVideoSource({ src: new URL(staticFile(`raw/${file}.mp4`), window.location.href).href, currentTime: sec, transparent: false, toneMapped: false });
});

const matrix = (x: F.X) => new THREE.Matrix4().compose(v3(x.pos), new THREE.Quaternion().setFromEuler(new THREE.Euler(x.rotX, x.rotY, 0, "YXZ")), new THREE.Vector3(x.s, x.s, x.s));

type Frame = { clip: F.Clip | null; mixOf: (t: number) => number };

/** everything that needs waiting for: the panel's pictures, the dots and the drawings of this moment */
const prepare = async (S: Scene, t: number): Promise<Frame> => {
  let i = 0; F.SEGS.forEach((s, j) => { if (t + 0.05 >= s.t) i = j; });
  for (const j of [Math.max(0, i - 2), Math.max(0, i - 1), i]) {
    const n = F.SEGS[j].name;
    if (!S.attr.has(n)) { const q = await getTarget(n); S.attr.set(n, { p: new THREE.BufferAttribute(q.p, 4), c: q.c ? new THREE.BufferAttribute(q.c, 3) : null }); }
    for (const [key, art, own] of n === "ten" ? F.TEN.map((d, q): [string, string, number[] | undefined] => ["ten" + q, d.art, F.COL(d.color)]) : n === "line" || n === "dust" ? [] : [[n, n, undefined] as [string, string, number[] | undefined]])
      if (!S.arts.has(key)) { const a = await getArt(art); S.arts.set(key, S.artMesh(a.aspect, PAD / (a.dots.height - PAD * 2), a.tex, own)); }
  }
  let ci = -1; F.CLIPS.forEach((c, j) => { if (t >= c.at) ci = j; });
  if (ci < 0 || F.panelReveal(t) <= 0.001) return { clip: ci < 0 ? null : F.CLIPS[ci], mixOf: () => 1 };
  const c = F.CLIPS[ci], prev = F.CLIPS[ci - 1], hidden = ci === 0 || F.panelReveal(c.at) < 0.01, mixOf = (x: number) => (hidden ? 1 : seg(x, c.at, c.at + c.dis, "lin")), sec = (q: F.Clip) => Math.max(0, q.from + t - q.at);
  const two = !hidden && prev && mixOf(t - 0.02) < 1, [b, a] = await Promise.all([loadFrame(c.file, sec(c)), two ? loadFrame(prev.file, sec(prev)) : null]);
  S.tex[1].image = b; S.tex[1].needsUpdate = true; if (a) { S.tex[0].image = a; S.tex[0].needsUpdate = true; } else if (!S.tex[0].image) { S.tex[0].image = b; S.tex[0].needsUpdate = true; }
  return { clip: c, mixOf: two ? mixOf : () => 1 };
};

/** puts every object where it belongs at film time t */
const pose = (S: Scene, t: number, fr: Frame) => {
  const a = F.accent(t), cam = makeCamera(t), pu = F.pulse(t), sp = F.space(t);
  S.acc.value.set(a[0], a[1], a[2]); S.time.value = t;
  const show = fr.clip ? F.panelReveal(t) : 0, p = F.panelX(Math.max(t, 10.1)); S.panel.visible = show > 0.001;
  if (S.panel.visible && fr.clip) {
    const u = S.panM.uniforms, c = fr.clip; u.uMix.value = fr.mixOf(t); u.uShow.value = show; u.uO.value.set(...c.origin); u.uO0.value.set(...c.origin); u.uPulse.value = pu; u.uCam.value.copy(cam.position); u.uSheen.value = -0.3 + 1.9 * seg(t, c.at + 0.5, c.at + 2.0, "lin");
    S.panel.position.set(p[0], p[1], p[2]); S.panel.rotation.set(p[4], p[3], 0); S.panel.scale.setScalar(p[5]);
  }
  S.glow.position.set(p[0], p[1], p[2] - 1.2); S.glow.scale.setScalar(p[5]); S.glowM.uniforms.uI.value = (0.34 - 0.2 * sp) * show + pu * 0.12 * show;
  S.bgM.uniforms.uI.value = k(t, [[0, 0], [2.5, 0.5], [4.5, 1]]) * (1 + pu * 0.5); S.bgM.uniforms.uGame.value = 0;

  let i = 0; F.SEGS.forEach((s, j) => { if (t >= s.t) i = j; });
  const sB = F.SEGS[i], j = Math.max(0, i - 1), A = S.attr.get(F.SEGS[j].name)!, B = S.attr.get(sB.name)!, u = S.cloudM.uniforms, xa = F.xform(j, t), xb = F.xform(i, t);
  S.cg.setAttribute("aA", A.p); S.cg.setAttribute("aB", B.p); S.cg.setAttribute("cA", A.c ?? S.zero); S.cg.setAttribute("cB", B.c ?? S.zero);
  u.uOwnA.value = A.c ? 1 : 0; u.uOwnB.value = B.c ? 1 : 0; u.uMA.value.copy(matrix(xa)); u.uMB.value.copy(matrix(xb)); u.uGa.value = F.GAIN[F.SEGS[j].name]; u.uGb.value = F.GAIN[sB.name];
  u.uM.value = seg(t, sB.t, sB.t + sB.d, "lin"); u.uScatter.value = F.scatter(t); u.uPulse.value = pu; u.uAlpha.value = F.cloudAlpha(t); S.cloud.visible = u.uAlpha.value > 0.002;
  S.focus.value = cam.position.distanceTo(v3(sB.name === "dust" ? [0, 0, 0] : xb.pos));
  S.arts.forEach((m) => { m.visible = false; });
  for (const q of [j, i]) {
    const o = F.artShow(q, t), n = F.SEGS[q].name; if (o <= 0.001 || (q === j && j === i)) { if (!(q === i && o > 0.001)) continue; }
    const x = F.xform(q, t), put = (key: string, pos: number[], h: number) => { const m = S.arts.get(key)!, mu = (m.material as THREE.ShaderMaterial).uniforms; m.visible = true; m.position.set(pos[0], pos[1], pos[2]); m.rotation.set(x.rotX, x.rotY, 0); m.scale.setScalar(h); mu.uShow.value = o; mu.uSweep.value = F.sweep(t) < -50 ? -99 : F.sweep(t) + x.pos[0]; };
    if (n === "ten") F.TEN.forEach((d, e) => put("ten" + e, [d.x, d.y, 0.01], d.h)); else put(n, x.pos, x.s);
  }

  const L = S.landM.uniforms; L.uTravel.value = F.travel(t); L.uW.value = F.world(t); L.uBand.value = F.bands(t); L.uAlpha.value = F.worldAlpha(t); L.uWarn.value = 1; S.land.visible = L.uAlpha.value > 0.002;
  L.uEnv.value = Array.from({ length: 64 }, (_, q) => F.voice(t - (q / 63) * 0.85)); const lh = F.lastHit(t); L.uRingT.value = t - lh[0]; L.uRingS.value = lh[1];

  // the game
  const gw = F.gameWin(t), G = S.gwinM.uniforms; S.gwin.visible = gw.a > 0.002; S.land.renderOrder = S.gwin.visible ? 1.2 : 3; G.uR.value.set(gw.x, gw.y, gw.w, gw.h); G.uA.value = gw.a; G.uRad.value = 14 * (1 - gw.f);
  const pl = F.planet(t); S.planet.visible = pl.a > 0.002; S.planet.position.set(pl.pos[0], pl.pos[1], pl.pos[2]); S.planet.scale.setScalar(pl.s); S.planetM.uniforms.uA.value = pl.a;
  S.streakM.uniforms.uA.value = 1; S.streakM.uniforms.uTr.value = (t - F.E1) * 26;
  S.drones.forEach((d, q) => {
    const e = F.DRONES[q], g = F.droneAt(q, Math.min(t, e.die)), born = seg(t, e.born, e.born + 0.3, "lin"), live = t > e.born && t < e.die, dead = t >= e.die && t < e.die + 0.9;
    d.rock.visible = live && born > 0.01; d.rock.position.set(g[0], g[1], g[2]); d.rock.rotation.set(t * 0.9 + q, t * 1.3 + q * 2, 0.4 * q); d.rock.scale.setScalar(0.46 * born); d.rock.updateMatrixWorld(); d.rockM.uniforms.uR.value.extractRotation(d.rock.matrixWorld);
    d.sparks.visible = dead; d.sparks.position.copy(d.rock.position); d.sparkM.uniforms.uB.value = 1 - (1 - seg(t, e.die, e.die + 0.9, "lin")) ** 2.2;
    const fl = t >= e.die ? Math.exp(-(t - e.die) * 6.5) : 0; d.flash.visible = fl > 0.01; d.flash.position.copy(d.rock.position); d.flashM.uniforms.uI.value = fl * 1.5; d.flash.scale.setScalar(0.6 + (1 - fl) * 0.8);
    d.bolts.forEach((b, w) => {
      const m = (t - (e.die - 0.16)) / 0.16; b.visible = m > 0 && m < 1; if (!b.visible) return;
      const from = new THREE.Vector3(w ? 1.5 : -0.5, -1.7, -2).applyMatrix4(cam.matrixWorld), to = v3(F.droneAt(q, e.die)), dir = to.clone().sub(from); b.position.copy(from.clone().lerp(to, m)); b.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
    });
  });
  return cam;
};

const draw = async (S: Scene, frame: number) => {
  const t = frame / FPS, fr = await prepare(S, t), r = S.r;
  r.setRenderTarget(S.accum); r.setClearColor(0, 1); r.clear();
  for (let q = 0; q < SUB; q++) {
    const cam = pose(S, Math.max(0, t + ((q + 0.5) / SUB - 0.5) * (SHUTTER / FPS)), fr);
    if (S.gwin.visible) { r.setRenderTarget(S.grt); r.autoClear = true; r.render(S.gscene, cam); }
    r.setRenderTarget(S.rt); r.autoClear = true; r.render(S.scene, cam);
    r.setRenderTarget(S.accum); r.autoClear = false; S.sumQ.render(r); r.autoClear = true;
  }
  const pu = F.pulse(t); S.bloom.strength = 0.26 + pu * 0.18; const E = S.endP.uniforms; E.uCA.value = 0.003 + pu * 0.012; E.uSeed.value = (frame % 97) * 0.137; E.uFade.value = k(t, [[0, 0], [0.15, 1], [F.END - 0.6, 1], [F.END - 0.05, 0]]);
  r.setRenderTarget(null); S.comp.render();
};

export const World: React.FC = () => {
  const frame = useCurrentFrame(), ref = useRef<HTMLCanvasElement>(null), S = useRef<Scene | null>(null);
  useLayoutEffect(() => {
    const h = delayRender(`world ${frame}`, { timeoutInMilliseconds: 120000 }); let dead = false;
    (async () => { if (!S.current) S.current = build(ref.current!); await draw(S.current, frame);
      // the screenshot must see THIS frame: let the GPU finish, then let the browser show the canvas twice; without it some frames came out one step old (the film stuttered)
      S.current.r.getContext().finish(); for (let q = 0; q < 2; q++) await new Promise((ok) => requestAnimationFrame(ok)); })().then(() => continueRender(h)).catch((e) => { if (!dead) cancelRender(e); });
    return () => { dead = true; continueRender(h); };
  }, [frame]);
  return <canvas ref={ref} width={W} height={H} style={{ position: "absolute", inset: 0, width: W, height: H }} />;
};
