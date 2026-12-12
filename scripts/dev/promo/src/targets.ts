import * as THREE from "three";
import { staticFile } from "remotion";
import { COL, TEN } from "./film";

// Every device drawing exists twice: as itself (a texture, always flat and sharp) and as N dots that only fly between two drawings.
export const N = 150000;
export type Target = { p: Float32Array; c: Float32Array | null }; // p = x, y, 0, brightness; c = own colour or null (the film accent)
export type Art = { tex: THREE.CanvasTexture; aspect: number; dots: HTMLCanvasElement };

const mul = (a: number) => () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const load = (src: string) => new Promise<HTMLImageElement>((res, rej) => { const im = new Image(); im.onload = () => res(im); im.onerror = () => rej(new Error("image " + src)); im.src = src; });
const mk = (w: number, h: number) => { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; };
const px = (c: HTMLCanvasElement) => c.getContext("2d", { willReadFrequently: true })!;

/** cut to the drawn box, then pack: red = the drawing, green = the filled silhouette (so the body hides what is behind it) */
const pack = (c: HTMLCanvasElement, body: boolean): Art => {
  const w0 = c.width, h0 = c.height, d = px(c).getImageData(0, 0, w0, h0).data, A = (i: number) => (d[i * 4 + 3] / 255) * ((d[i * 4] + d[i * 4 + 1] + d[i * 4 + 2]) / 765);
  let x0 = w0, x1 = 0, y0 = h0, y1 = 0;
  for (let i = 0; i < w0 * h0; i++) if (A(i) > 0.2) { const x = i % w0, y = (i / w0) | 0; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  const w = x1 - x0 + 1, h = y1 - y0 + 1, S = 3, gw = Math.ceil(w / S) + 2, gh = Math.ceil(h / S) + 2, wall = new Uint8Array(gw * gh), out = new Uint8Array(gw * gh);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (A((y + y0) * w0 + x + x0) > 0.3) wall[(((y / S) | 0) + 1) * gw + ((x / S) | 0) + 1] = 1;
  const q = [0]; out[0] = 1;
  while (q.length) { const i = q.pop()!, x = i % gw, y = (i / gw) | 0; for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const X = x + a, Y = y + b, j = Y * gw + X; if (X >= 0 && Y >= 0 && X < gw && Y < gh && !out[j] && !wall[j]) { out[j] = 1; q.push(j); } } }
  const pad = 6, o = mk(w + pad * 2, h + pad * 2), g = px(o), im = g.createImageData(o.width, o.height);
  for (let y = 0; y < o.height; y++) for (let x = 0; x < o.width; x++) {
    const k = (y * o.width + x) * 4, sx = x - pad, sy = y - pad, inside = sx >= 0 && sy >= 0 && sx < w && sy < h;
    im.data[k] = inside ? Math.round(A((sy + y0) * w0 + sx + x0) * 255) : 0; im.data[k + 1] = body && inside && !out[(((sy / S) | 0) + 1) * gw + ((sx / S) | 0) + 1] ? 255 : 0; im.data[k + 3] = 255;
  }
  g.putImageData(im, 0, 0);
  const t = new THREE.CanvasTexture(o); t.colorSpace = THREE.NoColorSpace; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.anisotropy = 8;
  return { tex: t, aspect: w / h, dots: o };
};
export const PAD = 6;

const word = async (text: string) => { await document.fonts.load("700 100px Inter").catch(() => undefined); const c = mk(3000, 1000), g = c.getContext("2d")!; g.fillStyle = "#fff"; g.font = "700 780px Inter"; g.textAlign = "center"; g.textBaseline = "middle"; (g as any).letterSpacing = "-36px"; g.fillText(text, 1500, 500);
  const src = g.getImageData(0, 0, 3000, 1000).data, r = mul(99), o = mk(3000, 1000), q = o.getContext("2d")!; q.fillStyle = "#fff";
  for (let i = 0; i < 330000; i++) { const x = r() * 3000, y = r() * 1000; if (src[(((y | 0) * 3000) + (x | 0)) * 4 + 3] < 200) continue; const d = (y - 180) / 640; if (r() > 0.28 + 0.72 * d * d) continue; q.globalAlpha = 0.45 + 0.55 * r(); q.beginPath(); q.arc(x, y, 1.2 + 1.1 * r(), 0, 7); q.fill(); }
  q.globalAlpha = 1; q.strokeStyle = "#fff"; q.lineWidth = 7; q.lineJoin = "round"; q.font = g.font; q.textAlign = "center"; q.textBaseline = "middle"; (q as any).letterSpacing = "-36px"; q.strokeText(text, 1500, 500); return o; };
// the opening looks at the mouse from very near: its 440 px drawing is enlarged smoothly there, so the lines have no steps
const artCanvas = async (name: string) => {
  const im = await load(staticFile(`art/${name}-art.png`)), Z = name === "prox" ? 4 : 1, c = mk(im.width * Z, im.height * Z), g = c.getContext("2d", { willReadFrequently: true })!;
  g.imageSmoothingQuality = "high"; if (Z > 1) g.filter = `blur(${Z * 0.55}px)`; g.drawImage(im, 0, 0, c.width, c.height);
  if (Z > 1) { const d = g.getImageData(0, 0, c.width, c.height); for (let i = 0; i < d.data.length; i += 4) { const a = d.data[i + 3] / 255, x = Math.min(1, Math.max(0, (a - 0.07) * 1.75)); d.data[i + 3] = Math.round(255 * x); } g.putImageData(d, 0, 0); }
  return c;
};
const arts = new Map<string, Promise<Art>>();
export const getArt = (name: string): Promise<Art> => { if (!arts.has(name)) arts.set(name, (async () => (name.startsWith("word:") ? pack(await word(name.slice(5)), true) : pack(await artCanvas(name), true)))()); return arts.get(name)!; };

/** n dots on the drawing: height 1, centred on 0, flat */
const sample = (a: Art, n: number, seed: number): Float32Array => {
  const w = a.dots.width, h = a.dots.height, d = px(a.dots).getImageData(0, 0, w, h).data, cum = new Float64Array(w * h); let sum = 0;
  for (let i = 0; i < w * h; i++) { const l = d[i * 4] / 255; sum += l < 0.06 ? 0 : 0.1 + l * l; cum[i] = sum; }
  const r = mul(seed), out = new Float32Array(n * 4), H = h - PAD * 2;
  for (let e = 0; e < n; e++) {
    const v = r() * sum; let lo = 0, hi = w * h - 1; while (lo < hi) { const m = (lo + hi) >> 1; if (cum[m] < v) lo = m + 1; else hi = m; }
    out[e * 4] = ((lo % w) + r() - w / 2) / H; out[e * 4 + 1] = (h / 2 - ((lo / w) | 0) - r()) / H; out[e * 4 + 3] = d[lo * 4] / 255;
  }
  return out;
};

const cache = new Map<string, Promise<Target>>();
export const getTarget = (name: string): Promise<Target> => { if (!cache.has(name)) cache.set(name, build(name)); return cache.get(name)!; };
const build = async (name: string): Promise<Target> => {
  const r = mul(name.length * 977 + 5);
  if (name === "ten") {
    const p = new Float32Array(N * 4), c = new Float32Array(N * 3), per = Math.floor(N / TEN.length);
    for (let i = 0; i < TEN.length; i++) {
      const it = TEN[i], a = sample(await getArt(it.art), i === TEN.length - 1 ? N - per * i : per, 50 + i), col = COL(it.color);
      for (let e = 0; e < a.length / 4; e++) { const o = per * i + e; p[o * 4] = a[e * 4] * it.h + it.x; p[o * 4 + 1] = a[e * 4 + 1] * it.h + it.y; p[o * 4 + 3] = a[e * 4 + 3]; c.set(col, o * 3); }
    }
    for (let i = N - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); for (let q = 0; q < 4; q++) { const t = p[i * 4 + q]; p[i * 4 + q] = p[j * 4 + q]; p[j * 4 + q] = t; } for (let q = 0; q < 3; q++) { const t = c[i * 3 + q]; c[i * 3 + q] = c[j * 3 + q]; c[j * 3 + q] = t; } }
    return { p, c };
  }
  if (name === "line" || name === "dust") {
    const p = new Float32Array(N * 4);
    for (let i = 0; i < N; i++) {
      if (name === "line") { const e = r() * 2 - 1; p.set([e * 2.1, (r() - 0.5) * 0.012, 0, 0.3 + 0.7 * (1 - e * e)], i * 4); }
      else { const a = r() * 6.28318, R = 4.2 + 9 * Math.pow(r(), 0.7); p.set([Math.cos(a) * R, Math.sin(a) * R * 0.7, -r() * 5, 0.2 + 0.6 * r()], i * 4); }
    }
    return { p, c: null };
  }
  return { p: sample(await getArt(name), N, 31 + name.length * 7), c: null };
};
export const seeds = (() => { const r = mul(4242), a = new Float32Array(N * 4); for (let i = 0; i < a.length; i++) a[i] = r(); return a; })();
