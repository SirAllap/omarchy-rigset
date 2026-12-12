import { Easing } from "remotion";

// ---- keyframes: pure functions of the film time (seconds) ----
export type Ease = "io" | "out" | "in" | "lin";
export type Key<T> = [number, T, Ease?];
const E: Record<Ease, (x: number) => number> = {
  io: Easing.bezier(0.7, 0, 0.2, 1), out: Easing.bezier(0.12, 0.9, 0.2, 1), in: Easing.bezier(0.7, 0, 0.9, 0.4), lin: (x) => x,
};
export const ease = (e: Ease, x: number) => E[e](Math.min(1, Math.max(0, x)));
export const k = (t: number, ks: Key<number>[]): number => {
  if (t <= ks[0][0]) return ks[0][1];
  for (let i = 1; i < ks.length; i++) if (t <= ks[i][0]) { const a = ks[i - 1], b = ks[i]; return a[1] + (b[1] - a[1]) * ease(b[2] ?? "io", (t - a[0]) / (b[0] - a[0])); }
  return ks[ks.length - 1][1];
};
export const kv = (t: number, ks: Key<number[]>[]): number[] => ks[0][1].map((_, j) => k(t, ks.map(([a, v, e]) => [a, v[j], e] as Key<number>)));
export const seg = (t: number, a: number, b: number, e: Ease = "io") => ease(e, (t - a) / (b - a));
/** 0 before a, rises over `i`, holds, falls over `o` before b */
export const win = (t: number, a: number, b: number, i = 0.3, o = 0.3) => Math.min(seg(t, a, a + i, "lin"), 1 - seg(t, b - o, b, "lin"));
export const hex = (h: string): [number, number, number] => { const n = parseInt(h.slice(1), 16); return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255]; };
