import { hex, k, kv, seg, win, Key } from "./kf";

// The whole film as data: one take, one world. Times are seconds of film.
export const FPS = 60, W = 1920, H = 1080;
export const END = 59;
export const COL = (h: string) => hex(h);
export const BLUE = "#4a90ff", PURPLE = "#a86bff", GOLD = "#ffc83a", CYAN = "#35d0e8", GREEN = "#3ddc97", LOGO = "#9fb2ff", PINK = "#ff5f8f", ORANGE = "#ff9f43";

// ten devices in two rows, text between them
const R1 = 1.95, R2 = -1.95;
export const TEN = [
  { art: "prox", x: -4.6, y: R1, h: 1.75, color: BLUE, label: "Mouse app" }, { art: "bcorne", x: -2.3, y: R1, h: 0.76, color: ORANGE, label: "Split keyboard app" },
  { art: "yeti", x: 0, y: R1, h: 1.75, color: GOLD, label: "Mic app" }, { art: "q3", x: 2.3, y: R1, h: 0.7, color: PINK, label: "Keyboard app" }, { art: "xm4", x: 4.6, y: R1, h: 1.75, color: PURPLE, label: "Headphones app" },
  { art: "mx", x: -4.6, y: R2, h: 1.75, color: BLUE, label: "Other mouse app" }, { art: "mxkeys", x: -2.3, y: R2, h: 0.8, color: LOGO, label: "Other keyboard app" },
  { art: "monitor", x: 0, y: R2, h: 1.55, color: CYAN, label: "Monitor app" }, { art: "ath", x: 2.3, y: R2, h: 1.75, color: GREEN, label: "Studio headphones app" }, { art: "huawei", x: 4.6, y: R2, h: 1.2, color: LOGO, label: "Earbuds app" },
];

// ---- the panel: one object, its content changes ----
export const PW = 6.7, PH = 4.775;
export type Clip = { file: string; at: number; from: number; origin: [number, number]; dis: number }; // film time it starts, clip second at that moment, dissolve origin (u, v), dissolve seconds
export const E1 = 16.0, E2 = 20.4; // the game takes the focus; back on the desktop
export const CLIPS: Clip[] = [
  { file: "all", at: 10.1, from: 0.3, origin: [0.5, 0.5], dis: 1.1 },
  { file: "game", at: 13.517, from: 0, origin: [0.12, 0.28], dis: 0.8 },
  { file: "game", at: 19.2, from: 9.233 - (E2 - 19.2), origin: [0.5, 0.5], dis: 0.0001 },
  { file: "mxcode", at: 22.4, from: 0.3, origin: [0.2, 0.5], dis: 0.7 },
  { file: "mxweb", at: 24.7, from: 0.3, origin: [0.6, 0.3], dis: 0.4 },
  { file: "mic", at: 28.5, from: 1.5, origin: [0.2, 0.5], dis: 0.8 },
  { file: "eq", at: 34.7, from: 0.5, origin: [0.2, 0.5], dis: 0.8 },
  { file: "codec", at: 39.4, from: 0.3, origin: [0.6, 0.2], dis: 0.4 },
  { file: "keys", at: 41.9, from: 1.5, origin: [0.5, 0.4], dis: 0.8 },
  { file: "monitor", at: 48.0, from: 0.3, origin: [0.2, 0.35], dis: 0.7 },
];
export const SHOUT = 28.5 + (3.617 - 1.5);
export const EQT = [93, 154, 216, 277, 338].map((f) => 34.7 + f / 60 - 0.5);
const KEYT = [150, 213, 275, 335].map((f) => 41.9 + f / 60 - 1.5);

/** panel visibility 0..1 (the stipple dissolve) */
export const panelReveal = (t: number) => Math.min(
  k(t, [[10.1, 0], [11.2, 1, "lin"]]),
  t < 21.6 || t > 23.4 ? 1 : k(t, [[21.7, 1], [22.3, 0, "lin"], [22.4, 0], [23.2, 1, "lin"]]),
  t < 27.2 || t > 33 ? 1 : k(t, [[26.9, 1], [27.6, 0, "lin"], [28.5, 0], [29.3, 1, "lin"]]),
  t < 33 || t > 40 ? 1 : k(t, [[33.1, 1], [33.8, 0, "lin"], [34.7, 0], [35.5, 1, "lin"]]),
  t < 40.8 ? 1 : k(t, [[40.9, 1], [41.4, 0, "lin"], [41.9, 0], [42.7, 1, "lin"], [46.3, 1], [46.9, 0, "lin"], [48.0, 0], [48.6, 1, "lin"], [49.9, 1], [50.5, 0, "lin"]]),
);
const SIDE = [2.02, 0, 0, -0.2, 0.02, 0.8]; // leaves room for a program window on the left
const RIGHT = [1.72, 0, 0, -0.2, 0.02, 0.88], MID = [0, 0, 0, 0, 0, 1];
// x, y, z, rotY, rotX, scale
export const panelX = (t: number): number[] => {
  const v = kv(t, [
    [10.1, [0, 0, -1.2, 0.5, -0.06, 0.9]], [11.8, [0, 0, 0, 0.16, -0.02, 1], "out"], [13.4, [0, 0, 0, -0.06, 0, 1]], [14.6, SIDE], [16.75, [1.96, 0, 0.1, -0.14, 0.02, 0.8], "lin"],
    [17.5, [-2.3, -0.75, 0.6, 0.4, 0.02, 0.5]], [19.5, [-2.25, -0.7, 0.7, 0.34, 0.02, 0.5], "lin"], [20.15, SIDE], [20.6, SIDE], [21.3, [1.35, 0, 0, -0.16, 0.02, 0.92]], [22.2, [1.5, 0, 0, -0.18, 0.02, 0.9], "lin"],
    [23.0, SIDE], [26.8, [1.96, 0, 0.1, -0.13, 0.02, 0.8], "lin"],
    [28.4, RIGHT], [32.9, [1.66, 0, 0.1, -0.12, 0.02, 0.9], "lin"], [33.9, [1.2, 0, 0, -0.3, 0, 0.9], "lin"], [34.0, RIGHT], [35.9, RIGHT], [36.8, MID], [41.3, MID], [41.4, RIGHT],
    [46.6, [1.66, 0, 0.1, -0.12, 0.02, 0.88], "lin"], [47.4, [1.72, 0, 0, -0.34, 0.02, 0.88]], [48.8, RIGHT, "out"], [50.5, [1.66, 0, 0.1, -0.12, 0.02, 0.88], "lin"],
  ]);
  v[1] += 0.035 * Math.sin(t * 1.1); v[3] += 0.012 * Math.sin(t * 0.8);
  return v;
};

// ---- the cloud ----
// where each drawing sits in its recorded page (fractions of the panel), measured
const BOX: Record<string, [number, number, number, number]> = {
  prox: [0.0918, 0.1675, 0.2455, 0.6838], yeti: [0.1045, 0.1602, 0.2209, 0.6974], xm4: [0.0552, 0.1937, 0.3187, 0.6649], mx: [0.047, 0.1613, 0.3351, 0.6963], bcorne: [0.1478, 0.199, 0.7045, 0.3885], monitor: [0.0784, 0.1351, 0.2716, 0.4094],
};
export const SEGS: { t: number; d: number; name: string }[] = [ // morph to NAME starts at t and takes d
  { t: -1, d: 0.5, name: "prox" }, { t: 4.3, d: 1.5, name: "ten" }, { t: 8.9, d: 1.0, name: "line" }, { t: 10.1, d: 1.6, name: "dust" }, { t: 12.9, d: 1.2, name: "prox" },
  { t: 16.0, d: 1.7, name: "dust" }, { t: 20.2, d: 1.1, name: "dust" }, { t: 21.7, d: 1.3, name: "mx" }, { t: 26.8, d: 1.2, name: "yeti" }, { t: 33.0, d: 1.2, name: "xm4" }, { t: 40.5, d: 1.1, name: "bcorne" },
  { t: 46.2, d: 0.6, name: "q3" }, { t: 47.4, d: 0.8, name: "monitor" }, { t: 50.0, d: 1.3, name: "ten" }, { t: 54.0, d: 1.6, name: "word:Rigset" },
];
/** exposure of each target: the same number of dots fills very different areas */
export const GAIN: Record<string, number> = { prox: 0.2, ten: 0.36, line: 0.1, dust: 0.6, mx: 0.2, yeti: 0.2, xm4: 0.2, bcorne: 0.2, q3: 0.2, ath: 0.2, monitor: 0.2, "word:Rigset": 0.14 };
export type X = { pos: number[]; rotY: number; rotX: number; s: number };
const hero = (pos: number[], s: number): X => ({ pos, rotY: 0, rotX: 0, s });
const dock = (name: string, t: number): X => {
  const b = BOX[name], p = panelX(t), lx = (b[0] + b[2] / 2 - 0.5) * PW * p[5], ly = (0.5 - b[1] - b[3] / 2) * PH * p[5], c = Math.cos(p[3]), s = Math.sin(p[3]);
  return { pos: [p[0] + lx * c + 0.03 * s, p[1] + ly * Math.cos(p[4]), p[2] - lx * s + 0.03 * c], rotY: p[3], rotX: p[4], s: b[3] * PH * p[5] };
};
const mixX = (a: X, b: X, m: number): X => ({ pos: a.pos.map((v, i) => v + (b.pos[i] - v) * m), rotY: a.rotY + (b.rotY - a.rotY) * m, rotX: a.rotX + (b.rotX - a.rotX) * m, s: a.s + (b.s - a.s) * m });
/** transform of target NAME (the i-th segment) at time t */
export const xform = (i: number, t: number): X => {
  const g = (a: number, b: number, s: number) => s * (1 + 0.02 * Math.max(0, Math.min(t, b) - a)); // slow push
  switch (i) {
    case 0: return hero([0, 0, 0], g(0, 6, 3.7));
    case 1: case 13: return hero([0, 0, 0], 1);
    case 2: return hero([0, -0.62, 0], k(t, [[9.4, 1], [10.1, 1.5, "in"]]));
    case 3: case 5: case 6: return hero([0, 0, 0], 1);
    case 4: return dock("prox", t);
    case 7: return mixX(hero([-0.6, 0.1, 1.2], g(21.7, 24, 3.6)), dock("mx", t), seg(t, 22.5, 23.4));
    case 8: return mixX(hero([0, 0, 1.2], g(26.8, 30, 3.8)), dock("yeti", t), seg(t, 28.35, 29.3));
    case 9: return mixX(hero([0, 0, 1.2], g(33, 36, 3.75)), dock("xm4", t), seg(t, 34.55, 35.5));
    case 10: return mixX(hero([0, 0.2, 1], g(40.5, 43, 2.2)), dock("bcorne", t), seg(t, 41.8, 42.7));
    case 11: return hero([0, 0, 1], g(46.2, 48, 2.1));
    case 12: return mixX(hero([0, 0, 1], g(47.4, 49, 3.6)), dock("monitor", t), seg(t, 48.0, 48.8));
    default: return hero([0, 0.25, 0], g(54, 60, 1.75));
  }
};
export const scatter = (t: number) => Math.max(k(t, [[0, 0.35], [0.95, 0, "out"]]), 0);
/** once docked, the drawing in the recorded panel takes over: windows in which ours is hidden */
const HID: [number, number][] = [[14.0, 16.0], [23.3, 26.8], [29.2, 33.0], [35.4, 40.5], [42.6, 46.2], [48.7, 50.0]];
/** the drawing of segment i: it resolves out of the grain while its dots land, and breaks up again when the next flight starts */
export const artShow = (i: number, t: number) => {
  const s = SEGS[i], n = SEGS[i + 1]; if (s.name === "dust" || s.name === "line") return 0;
  const on = i === 0 ? seg(t, 0.05, 0.9, "lin") : seg(t, s.t + s.d * 0.62, s.t + s.d * 1.02, "lin"), off = n ? 1 - seg(t, n.t, n.t + 0.3, "lin") : 1;
  let a = Math.min(on, off); for (const [x, y] of HID) if (t > x && t < y && s.t < x && (!n || n.t >= y - 0.01)) a = Math.min(a, 1 - seg(t, x, x + 0.35, "lin")); return a;
};
/** the dots are only seen in flight */
export const cloudAlpha = (t: number) => {
  let i = 0; SEGS.forEach((s, j) => { if (t >= s.t) i = j; }); const s = SEGS[i], n = s.name;
  let a = i === 0 || n === "dust" ? k(t, [[0, 0], [0.12, 1]]) : seg(t, s.t, s.t + 0.22, "lin");
  if (n === "line") return a; if (n === "dust") return i === 3 ? a * k(t, [[11.2, 1], [12.2, 0.18]]) : i === 5 ? k(t, [[16, 1], [17.3, 0]]) : k(t, [[20.2, 0], [20.9, 0.4]]);
  return i === 0 ? a * (1 - seg(t, 0.6, 1.1, "lin")) : a * (1 - seg(t, s.t + s.d * 0.85, s.t + s.d * 1.12, "lin"));
};
export const sweep = (t: number) => { for (const [a, b] of [[0.15, 1.5], [2.5, 3.9], [22.2, 23.2], [27.5, 28.6], [33.8, 34.8], [41.2, 42.2], [55.6, 57.0]]) if (t > a && t < b) return -3.8 + 7.6 * seg(t, a, b); return -99; };

// ---- colour, camera, world ----
const A: Key<number[]>[] = [
  [0, hex(BLUE)], [8.6, hex(BLUE)], [9.6, hex(LOGO)], [13.2, hex(LOGO)], [13.9, hex(BLUE)], [E1 + 0.05, hex(BLUE)], [E1 + 0.35, hex(PURPLE)], [E2, hex(PURPLE)], [E2 + 0.35, hex(BLUE)], [26.8, hex(BLUE)], [27.8, hex(GOLD)], [33, hex(GOLD)], [34, hex(PURPLE)], [40.6, hex(PURPLE)], [41.3, hex(BLUE)],
  ...KEYT.flatMap((x, i): Key<number[]>[] => { const c = [BLUE, PURPLE, PINK, ORANGE, GREEN]; return [[x - 0.05, hex(c[i])], [x + 0.3, hex(c[i + 1])]]; }).filter((q) => q[0] < 46.2),
  [46.5, hex(GREEN)], [47.0, hex(GREEN)], [47.8, hex(CYAN)], [50, hex(CYAN)], [51.2, hex(LOGO)], [59, hex(LOGO)],
];
export const accent = (t: number) => kv(t, A);
/** camera: x, y, z, look x, y, z, roll */
export const camera = (t: number): number[] => {
  const v = kv(t, [
    [0, [0.3, 1.15, 2.4, 0.12, 1.05, 0, 0.05]], [2.7, [0.15, 0.15, 9.5, 0, 0, 0, 0]], [4.2, [0, 0.15, 9.0, 0, 0, 0, 0], "lin"], [5.8, [0, 0.1, 13.6, 0, 0, 0, 0]], [8.7, [0, 0.1, 12.9, 0, 0, 0, 0], "lin"], [9.9, [0, 0.1, 10.5, 0, 0, 0, 0]],
    [10.2, [0, 0.1, 10.5, 0, 0, 0, 0]], [11.6, [0.25, 0.1, 9.6, 0, 0, 0, 0], "out"], [13.4, [-0.35, 0.05, 9.2, 0, 0, 0, 0], "lin"], [14.6, [0, 0.15, 10, 0, 0, 0, 0]], [16.75, [0.12, 0.2, 9.6, 0, 0, 0, 0], "lin"],
    [17.5, [0.3, 0.5, 10.4, 0.3, 0.35, 0, 0.0]], [18.4, [0.6, 0.6, 10.2, 0.2, 0.3, 0, -0.05]], [19.4, [0, 0.5, 10.2, 0.5, 0.3, 0, 0.05]], [20.2, [0.2, 0.5, 10, 0.2, 0.2, 0, 0]],
    [21.0, [0, 0.25, 10, 0, 0, 0, 0]], [26.8, [0.15, 0.3, 9.5, 0, 0, 0, 0], "lin"], [28.0, [0, 0.15, 9.2, 0, 0, 0, 0]], [29.4, [0, 0.2, 10, 0, 0, 0, 0]], [32.9, [0.15, 0.3, 9.5, 0, 0, 0, 0], "lin"], [34.2, [0, 0.15, 9.2, 0, 0, 0, 0]],
    [35.5, [0, 0.2, 10, 0, 0, 0, 0]], [36.0, [0, 0.2, 9.9, 0, 0, 0, 0]], [36.9, [0.45, -0.95, 4.9, 0.45, -0.95, 0, 0]], [38.9, [0.55, -0.95, 4.6, 0.55, -0.95, 0, 0], "lin"], [39.8, [0.1, 1.25, 4.6, 0.1, 1.25, 0, 0]], [40.6, [0.1, 1.25, 4.4, 0.1, 1.25, 0, 0], "lin"],
    [41.6, [0, 0.2, 9.6, 0, 0, 0, 0]], [46.1, [0.15, 0.3, 9.6, 0, 0, 0, 0], "lin"], [47, [0, 0.1, 10, 0, 0, 0, 0]], [49.9, [0.1, 0.2, 9.7, 0, 0, 0, 0], "lin"], [51.4, [0, 0.1, 13.4, 0, 0, 0, 0]], [52.3, [0, 0.1, 13.1, 0, 0, 0, 0], "lin"], [53.4, [0, 0.1, 16.6, 0, 0, 0, 0]], [54.0, [0, 0.1, 16.7, 0, 0, 0, 0], "lin"], [55.7, [0, 0.15, 10.4, 0, 0, 0, 0]], [59, [0, 0.15, 9.4, 0, 0, 0, 0], "lin"],
  ]);
  v[0] += 0.05 * Math.sin(t * 0.7); v[1] += 0.03 * Math.sin(t * 0.9 + 1);
  return v;
};
/** terrain weights: calm sea, game ridges, voice, equalizer, keycaps */
export const world = (t: number): number[] => {
  const w = [0, win(t, E1, E2 + 0.5, 0.9, 0.5), win(t, 27.2, 33.4, 0.8, 0.6), win(t, 33.6, 41, 0.8, 0.6), win(t, 41.2, 46.8, 0.8, 0.6)];
  w[0] = Math.max(0, 1 - w[1] - w[2] - w[3] - w[4]);
  return w;
};
export const travel = (t: number) => t * 0.7 + k(t, [[E1, 0], [E1 + 1.2, 10, "in"], [E2, 10 + (E2 - E1 - 1.2) * 15, "lin"], [E2 + 1.0, 10 + (E2 - E1 - 1.2) * 15 + 6, "out"]]);
export const worldAlpha = (t: number) => (1 - space(t)) * k(t, [[0, 0], [2.2, 0], [4.2, 0.8], [END - 1.4, 0.8], [END - 0.5, 0]]);
/** the voice level (0..1) as it leaves the mic: phrases, then the shout, then the same voice 2 dB lower */
export const voice = (t: number) => {
  const env = Math.max(0, 0.5 + 0.55 * Math.sin((t - 28) * 1.9)) * (0.6 + 0.4 * Math.abs(Math.sin(t * 9.4)));
  if (t > SHOUT - 0.55 && t < SHOUT) return 1.5;
  if (t >= SHOUT && t < SHOUT + 2.1) return 0.82 + 0.1 * Math.sin(t * 9.4);
  return 0.25 + 0.5 * env;
};
const EQV = [[3, 3, 1, -1, 2, 4], [9, 5, 1, 0, -1, -2], [-2, -1, 0, 3, 7, 9], [-5, 1, 6, 5, 2, -3], [8, 2, 0, -1, 3, 7], [3, 1, -1, 2, 4, 5]];
export const bands = (t: number) => EQV[0].map((_, i) => k(t, [[33, EQV[0][i]], ...EQT.flatMap((x, j): Key<number>[] => [[x - 0.02, EQV[j][i]], [x + 0.35, EQV[j + 1][i], "out"]])]) / 9);
/** the game: targets come down the valley; each one dies at `die` */
export const DRONES = [{ born: 17.25, die: 18.25, x: 1.5, y: 0.9 }, { born: 17.6, die: 18.75, x: 3.6, y: 0.1 }, { born: 17.95, die: 19.125, x: 0.9, y: 0.3 }, { born: 18.3, die: 19.5, x: 2.9, y: 1.1 }];
/** the planet: position, size, presence */
export const planet = (t: number) => ({ pos: [k(t, [[16, 2.2], [20.8, 4.0, "lin"]]), k(t, [[16, 1.5], [20.8, 2.2, "lin"]]), -11], s: k(t, [[16.2, 2.0], [18, 2.75, "out"], [20.8, 3.1, "lin"]]), a: k(t, [[17.75, 0.42], [18.25, 1]]) });
// ---- programs: the cause of every change. A window opens or comes to the front, THEN the mouse changes ----
/** where a program window sits (picture area, 1920x1080 pixels); its title bar is BAR high, above it */
export const WIN = { x: 84, y: 374, w: 704, h: 396 }, BAR = 40;
/** the game: opens as a window, gets the focus (E1), grows to the whole screen, shrinks and closes (E2) */
export const gameWin = (t: number) => {
  const f = Math.min(seg(t, 16.75, 17.55), 1 - seg(t, 19.6, 20.05)), a = Math.min(seg(t, 14.95, 15.3, "out"), 1 - seg(t, E2 - 0.06, E2 + 0.16, "lin")), m = (p: number, q: number) => p + (q - p) * f;
  return { f, a, x: m(WIN.x, 0), y: m(WIN.y, 0) + (1 - seg(t, 14.95, 15.35, "out")) * 46, w: m(WIN.w, W), h: m(WIN.h, H), focus: seg(t, E1 - 0.2, E1 - 0.05, "lin") };
};
export const MX1 = 22.65, MX2 = 24.42; // the editor opens; the browser comes to the front (the DPI follows at 24.7)
export const CLICKS = Array.from({ length: 8 }, (_, i) => 23.25 + i * 0.125), SPIN = 25.0; // wheel steps in the editor; the free spin in the browser
/** 1 while the game covers the whole picture: nothing behind it needs drawing */
export const space = (t: number) => (gameWin(t).f >= 1 ? 1 : 0);
export const droneAt = (i: number, t: number): number[] => { const d = DRONES[i], p = (t - d.born) / (d.die - d.born); return [d.x * (0.7 + 0.3 * p) + 0.35 * Math.sin(t * 3 + i * 2), d.y + 0.2 * Math.sin(t * 2.3 + i), -34 + 32 * Math.min(1, Math.max(0, p))]; };
/** impact pulses: [time, strength] drive bloom, aberration and a ring on the ground */
export const HITS: [number, number][] = [[4.35, 0.4], [10.15, 1], [E1, 1], [18.25, 0.35], [18.75, 0.35], [19.125, 0.35], [19.5, 0.35], [E2, 0.8], [29.3, 0.3], [SHOUT - 0.5, 0.7], [35.5, 0.3], ...KEYT.slice(0, 4).map((x): [number, number] => [x, 0.45]), [54.1, 0.4]];
export const pulse = (t: number) => HITS.reduce((a, [x, s]) => a + (t >= x ? s * Math.exp(-(t - x) * 4.5) : 0), 0);
export const lastHit = (t: number) => { let b: [number, number] = [-9, 0]; for (const h of HITS) if (h[0] <= t && h[1] >= 0.4) b = h; return b; };

// ---- words ----
export type Line = { a: number; b: number; text: string[]; sub?: string; pos: "left" | "lefttop" | "mid" | "lowright" | "lowmid"; size?: number };
export const LINES: Line[] = [
  { a: 5.5, b: 7.1, text: ["Ten devices."], pos: "mid", size: 138 },
  { a: 7.1, b: 9.0, text: ["*Ten* *apps.*"], pos: "mid", size: 138 },
  { a: 9.05, b: 10.25, text: ["I wanted *one.*"], pos: "mid", size: 138 },
  { a: 15.0, b: 16.85, text: ["I open *a* *game.*"], pos: "lefttop", size: 100 },
  { a: 17.95, b: 19.6, text: ["I *play.*"], sub: "800 DPI. By itself.", pos: "lowright", size: 150 },
  { a: 20.75, b: 22.25, text: ["I *close* *it.*"], sub: "Back to 1600. By itself.", pos: "left", size: 118 },
  { a: 22.7, b: 24.5, text: ["I *code.*"], sub: "Editor in front: 800 DPI. The wheel clicks.", pos: "lefttop", size: 100 },
  { a: 24.5, b: 26.9, text: ["I *browse.*"], sub: "Browser in front: 2400 DPI. The wheel spins.", pos: "lefttop", size: 100 },
  { a: 29.2, b: 31.05, text: ["I get", "*loud.*"], pos: "left", size: 128 },
  { a: 31.1, b: 33.1, text: ["It turns", "me *down.*"], sub: "18 to 16 dB. By itself.", pos: "left", size: 118 },
  { a: 35.0, b: 36.5, text: ["My *sound.*"], sub: "Every band. Every codec.", pos: "left", size: 104 },
  { a: 42.4, b: 46.4, text: ["New theme?", "My keys", "*wear* *it.*"], pos: "left", size: 92 },
  { a: 48.4, b: 50.1, text: ["Even the", "*screen.*"], pos: "left", size: 118 },
  { a: 50.9, b: 52.4, text: ["Made for *my* desk."], pos: "mid", size: 118 },
  { a: 52.45, b: 54.1, text: ["Open for *yours.*"], sub: "Wire your device. Send a PR.", pos: "mid", size: 118 },
];
