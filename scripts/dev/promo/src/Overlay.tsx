import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import * as F from "./film";
import { k, seg, win } from "./kf";
import { makeCamera, project } from "./World";

const FONT = `"Inter", "Inter Variable", system-ui, sans-serif`, MONO = `"JetBrains Mono", ui-monospace, monospace`;
const css = (a: number[], al = 1) => `rgba(${a.map((v) => Math.round(v * 255)).join(",")},${al})`;
const POS: Record<F.Line["pos"], React.CSSProperties> = {
  lefttop: { left: F.WIN.x, top: 128, alignItems: "flex-start" }, left: { left: 118, top: 0, bottom: 0, justifyContent: "center", alignItems: "flex-start" }, mid: { left: 0, right: 0, top: 0, bottom: 0, justifyContent: "center", alignItems: "center" },
  lowright: { right: 118, bottom: 104, alignItems: "flex-start" }, lowmid: { left: 0, right: 0, bottom: 90, alignItems: "center" },
};

/** One caption: each word rises from behind its own line (a mask), leaves the same way. *word* = the accent. */
const Words: React.FC<{ l: F.Line; t: number; a: number[] }> = ({ l, t, a }) => {
  if (t < l.a || t > l.b) return null;
  const size = l.size ?? 110; let n = 0;
  return (
    <div style={{ position: "absolute", display: "flex", flexDirection: "column", fontFamily: FONT, ...POS[l.pos] }}>
      {l.text.map((line, i) => (
        <div key={i} style={{ display: "flex", gap: size * 0.24 }}>
          {line.split(" ").map((raw, j) => {
            const key = raw.startsWith("*"), w = raw.replace(/\*/g, ""), q = n++, inn = seg(t, l.a + q * 0.055, l.a + q * 0.055 + 0.6, "out"), out = seg(t, l.b - 0.26 + q * 0.015, l.b, "in");
            return <span key={j} style={{ display: "inline-block", overflow: "hidden", padding: `${size * 0.08}px ${size * 0.06}px ${size * 0.14}px`, margin: `${-size * 0.08}px ${-size * 0.06}px ${-size * 0.12}px` }}>
              <span style={{ display: "inline-block", fontSize: size, lineHeight: 1.0, letterSpacing: "-0.045em", fontWeight: 650, color: key ? css(a.map((v) => v * 0.82 + 0.18)) : "#f3f4f8", transform: `translateY(${(1 - inn) * 118 - out * 118}%)` }}>{w}</span>
            </span>;
          })}
        </div>
      ))}
      {l.sub && <div style={{ marginTop: size * 0.2, fontSize: 34, fontWeight: 450, letterSpacing: "-0.012em", color: "rgba(236,238,248,0.9)", textShadow: "0 0 5px #000, 0 0 14px #000, 0 0 28px #000", opacity: seg(t, l.a + 0.35, l.a + 0.75, "lin") * (1 - seg(t, l.b - 0.25, l.b - 0.05, "lin")), transform: `translateY(${(1 - seg(t, l.a + 0.35, l.a + 0.95, "out")) * 14}px)` }}>{l.sub}</div>}
    </div>
  );
};

/** "ten apps": a small window closes around every device, then all of them snap shut */
const Apps: React.FC<{ t: number }> = ({ t }) => {
  if (t < 6.9 || t > 9.4) return null;
  const c = makeCamera(t), rot = F.xform(1, t).rotY;
  return <>{F.TEN.map((d, i) => {
    const on = seg(t, 7.0 + i * 0.07, 7.45 + i * 0.07, "out"), off = seg(t, 8.75 + i * 0.015, 9.1 + i * 0.015, "in"); if (on <= 0 || off >= 1) return null;
    const x = d.x * Math.cos(rot), z = -d.x * Math.sin(rot), hw = 1.08, hh = 1.22, p0 = project(c, [x - hw, d.y + hh, z]), p1 = project(c, [x + hw, d.y - hh, z]);
    const w = p1[0] - p0[0], h = p1[1] - p0[1], col = F.COL(d.color);
    return <div key={i} style={{ position: "absolute", left: p0[0], top: p0[1], width: w, height: h, borderRadius: 14, opacity: on * (1 - off), transform: `scale(${(0.86 + 0.14 * on) * (1 - off * 0.3)})`, border: `1.5px solid ${css(col, 0.6)}`, background: css(col, 0.045), boxSizing: "border-box" }}>
      <div style={{ height: 30, borderBottom: `1px solid ${css(col, 0.32)}`, display: "flex", alignItems: "center", justifyContent: "space-between", padding: "0 11px", fontFamily: FONT, fontSize: 14.5, fontWeight: 550, color: css(col.map((v) => v * 0.6 + 0.4), 0.95) }}><span>{d.label}</span><span style={{ fontSize: 17, opacity: 0.8 }}>×</span></div>
    </div>;
  })}</>;
};

/** "open for yours": empty places appear at both ends of the rows */
const Slots: React.FC<{ t: number }> = ({ t }) => {
  if (t < 52.6 || t > 54.6) return null;
  const c = makeCamera(t), rot = F.xform(13, t).rotY, ys = [F.TEN[0].y, F.TEN[5].y];
  return <>{[-6.9, 6.9].flatMap((sx, i) => ys.map((y, j) => {
    const q = i * 2 + j, on = seg(t, 52.75 + q * 0.09, 53.3 + q * 0.09, "out"), off = seg(t, 53.95, 54.3, "in"); if (on <= 0 || off >= 1) return null;
    const x = sx * Math.cos(rot), z = -sx * Math.sin(rot), p0 = project(c, [x - 0.95, y + 0.95, z]), p1 = project(c, [x + 0.95, y - 0.95, z]);
    return <div key={q} style={{ position: "absolute", left: p0[0], top: p0[1], width: p1[0] - p0[0], height: p1[1] - p0[1], borderRadius: 18, border: "2px dashed rgba(178,194,255,0.75)", boxSizing: "border-box", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT, fontWeight: 300, fontSize: 84, color: "rgba(200,212,255,0.95)", opacity: on * (1 - off), transform: `scale(${0.8 + 0.2 * on})` }}><span style={{ marginTop: -10 }}>+</span></div>;
  }))}</>;
};

/** the game's own screen furniture */
const Hud: React.FC<{ t: number; a: number[] }> = ({ t, a }) => {
  const gw = F.gameWin(t), o = gw.a; if (o <= 0) return null;
  const c = makeCamera(t);
  // the aim glides from target to target and lands on each one as it dies
  let q = 0; F.DRONES.forEach((d, i) => { if (t > d.die + 0.06) q = Math.min(i + 1, F.DRONES.length - 1); });
  const d = F.DRONES[q], prev = q > 0 ? F.DRONES[q - 1].die + 0.06 : 17.7, play = seg(t, 17.7, 18.1, "lin"), tgt = project(c, F.droneAt(q, Math.min(t, d.die))), from = q > 0 ? project(c, F.droneAt(q - 1, F.DRONES[q - 1].die)) : [1150, 470];
  const m = seg(t, prev, d.die - 0.12, "io"), x = from[0] + (tgt[0] - from[0]) * m, y = from[1] + (tgt[1] - from[1]) * m;
  const shot = F.DRONES.reduce((s, e) => s + (t >= e.die ? Math.exp(-(t - e.die) * 14) : 0), 0), kills = F.DRONES.filter((e) => t >= e.die).length, col = css(a.map((v) => v * 0.5 + 0.5));
  const small: React.CSSProperties = { position: "absolute", fontFamily: MONO, fontSize: 21, letterSpacing: "0.06em", color: "rgba(240,236,255,0.82)" };
  return <div style={{ position: "absolute", left: gw.x, top: gw.y, width: F.W, height: F.H, overflow: "hidden", transformOrigin: "0 0", transform: `scale(${gw.w / F.W})`, opacity: o }}>
    <div style={{ position: "absolute", left: x, top: y, opacity: play, transform: `scale(${1 + shot * 0.45})` }}>
      {[0, 90, 180, 270].map((r) => <div key={r} style={{ position: "absolute", width: 2.5, height: 20, left: -1.25, top: -34, transformOrigin: "1.25px 34px", transform: `rotate(${r}deg)`, background: "#fff" }} />)}
      <div style={{ position: "absolute", width: 5, height: 5, left: -2.5, top: -2.5, borderRadius: 5, background: col }} />
      <div style={{ position: "absolute", width: 92, height: 92, left: -46, top: -46, borderRadius: 92, border: `1.5px solid ${col}`, opacity: 0.35 + shot * 0.65, boxSizing: "border-box" }} />
    </div>
    {(() => { const s = seg(t, F.E1 + 1.75, F.E1 + 2.35), z = 5.2 + (1 - 5.2) * s; /* the title screen, then it moves to the corner */
      return <div style={{ ...small, left: 118 + (1130 - 118) * (1 - s), top: 76 + (214 - 76) * (1 - s), transform: `translateX(${-50 * (1 - s)}%) scale(${z})`, transformOrigin: `${50 * (1 - s)}% 0`, fontFamily: FONT, fontWeight: 800, fontSize: 34, letterSpacing: "-0.035em", color: "#fff", textShadow: "0 1px 12px rgba(10,3,28,0.75)", whiteSpace: "nowrap" }}>Orbit Strike</div>; })()}
    <div style={{ ...small, right: 118, top: 82, opacity: play }}>{String(1200 + kills * 350).padStart(5, "0")}</div>
  </div>;
};

/** the frame of a program window: title bar, and a chip that lights when the program has the focus */
const Frame: React.FC<{ x: number; y: number; w: number; h: number; name: string; focus: number; col: number[]; o: number; children?: React.ReactNode; dim?: number; s?: number; bar?: number }> = ({ x, y, w, h, name, focus, col, o, children, dim = 0, s = 1, bar = 1 }) => (
  <div style={{ position: "absolute", left: x, top: y - F.BAR, width: w, height: h + F.BAR, opacity: o, transform: `scale(${s})`, filter: dim ? `brightness(${1 - dim})` : undefined, borderRadius: 14 * bar, boxSizing: "border-box", overflow: "hidden", boxShadow: `0 0 0 ${1 + focus}px ${css(col.map((v) => v * (0.35 + 0.65 * focus)), bar)}, 0 0 ${46 * focus}px ${css(col, 0.42 * focus * bar)}, 0 24px 60px rgba(0,0,0,${0.55 * bar})` }}>
    <div style={{ position: "absolute", left: 0, right: 0, top: 0, height: F.BAR, background: "#15161c", opacity: bar, display: "flex", alignItems: "center", justifyContent: "space-between", padding: "0 14px 0 16px", boxSizing: "border-box", fontFamily: FONT, fontSize: 18, fontWeight: 560, color: "rgba(240,242,250,0.92)", borderBottom: "1px solid rgba(255,255,255,0.07)" }}>
      <span>{name}</span>
      <span style={{ fontSize: 15, fontWeight: 600, padding: "3px 11px 4px", borderRadius: 20, color: css(col.map((v) => v * 0.55 + 0.45)), background: css(col, 0.22), opacity: focus, transform: `scale(${0.8 + 0.2 * focus})` }}>in front</span>
    </div>
    <div style={{ position: "absolute", left: 0, right: 0, top: F.BAR, bottom: 0, overflow: "hidden" }}>{children}</div>
  </div>
);
const GameFrame: React.FC<{ t: number }> = ({ t }) => {
  const g = F.gameWin(t), bar = 1 - Math.min(1, g.f * 5); if (g.a <= 0 || bar <= 0) return null;
  return <Frame x={g.x} y={g.y} w={g.w} h={g.h} name="Orbit Strike" focus={g.focus} col={F.COL(F.PURPLE)} o={g.a} bar={bar} />;
};

// the editor and the browser: invented content, drawn here
const CODE = ["import { desk } from \"orbit\";", "", "type Device = { name: string; dpi: number };", "", "export function follow(app: App, mouse: Device) {", "  const rule = rules.find((r) => r.match(app));", "  if (!rule) return mouse.restore();", "  mouse.set(rule.dpi);", "  mouse.wheel(rule.wheel);", "  return rule;", "}", "", "// one panel, every device", "desk.on(\"focus\", (app) => {", "  const rule = follow(app, desk.mouse);", "  log.info(app.name, rule?.dpi);", "});", "", "const wheel = { clicks: true, step: 3 };", "", "export const scenes = [", "  { app: \"editor\", dpi: 800 },", "  { app: \"browser\", dpi: 2400 },", "];", ""];
const KW = /^(import|from|type|export|function|const|if|return|string|number|true)$/;
const CodeLine: React.FC<{ s: string }> = ({ s }) => s.startsWith("//") ? <span style={{ color: "#667089" }}>{s}</span> : <>{(s.match(/"[^"]*"|\w+|\s+|[^\w\s"]+/g) ?? []).map((w, i) => <span key={i} style={{ color: w[0] === "\"" ? "#8fd6a5" : KW.test(w) ? "#8fb0ff" : /^\d+$/.test(w) ? "#ffc27a" : "#d5dae8" }}>{w}</span>)}</>;
const Programs: React.FC<{ t: number }> = ({ t }) => {
  if (t < F.MX1 || t > 27.3) return null;
  const { x, y, w, h } = F.WIN, LH = 28, blue = F.COL(F.BLUE), out = 1 - seg(t, 26.75, 27.1, "lin"), in1 = seg(t, F.MX1, F.MX1 + 0.4, "out"), in2 = seg(t, F.MX2, F.MX2 + 0.34, "out"), f2 = seg(t, F.MX2 + 0.1, F.MX2 + 0.24, "lin"), f1 = seg(t, F.MX1 + 0.2, F.MX1 + 0.35, "lin") * (1 - f2);
  const code = F.CLICKS.reduce((a, c) => a + seg(t, c, c + 0.08, "out"), 0) * 3 * LH, D = 2300, TAU = 0.52, q = Math.max(0, t - F.SPIN), page = D * (1 - Math.exp(-q / TAU)), v = t > F.SPIN ? (D / TAU) * Math.exp(-q / TAU) / F.FPS : 0;
  return <>
    <Frame x={x} y={y + (1 - in1) * 46 - in2 * 16} w={w} h={h} s={1 - in2 * 0.05} name="Code editor" focus={f1} col={blue} o={in1 * out} dim={in2 * 0.5}>
      <div style={{ position: "absolute", inset: 0, background: "#0d0f15" }} />
      <div style={{ position: "absolute", left: 0, right: 0, top: 12 - code, fontFamily: MONO, fontSize: 18, lineHeight: `${LH}px`, whiteSpace: "pre" }}>
        {Array.from({ length: 46 }, (_, i) => <div key={i} style={{ height: LH }}><span style={{ display: "inline-block", width: 48, textAlign: "right", marginRight: 20, color: "#454c60" }}>{i + 1}</span><CodeLine s={CODE[i % CODE.length]} /></div>)}
      </div>
    </Frame>
    {in2 > 0 && <Frame x={x} y={y + (1 - in2) * 130} w={w} h={h} name="Web browser" focus={f2} col={blue} o={Math.min(1, in2 * 1.6) * out}>
      <svg width="0" height="0" style={{ position: "absolute" }}><filter id="vb" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation={`0 ${(v * 0.2).toFixed(2)}`} /></filter></svg>
      <div style={{ position: "absolute", inset: 0, background: "#eef0f5" }} />
      <div style={{ position: "absolute", inset: 0, filter: v > 1 ? "url(#vb)" : undefined }}>
        <div style={{ position: "absolute", left: 44, right: 44, top: 66 - page, fontFamily: FONT, color: "#1b1f2b" }}>
          {["Ten desks we love", "A quiet keyboard", "Light for late nights", "One cable less", "The small things", "Notes from the desk"].map((s, i) => <div key={i} style={{ height: 520 }}>
            <div style={{ fontSize: 36, fontWeight: 720, letterSpacing: "-0.03em", marginBottom: 14 }}>{s}</div>
            <div style={{ height: 250, borderRadius: 12, background: `linear-gradient(${120 + i * 37}deg, ${["#7aa5ff,#c8b2ff", "#ffb98a,#ff8fae", "#2b3766,#7c6ad6", "#8fe0c4,#6cb6ff", "#ffd98a,#ff9f7a", "#a7b4cf,#dfe5f2"][i]})`, marginBottom: 18 }} />
            {[1, 0.94, 0.97, 0.6].map((z, j) => <div key={j} style={{ height: 11, width: `${z * 100}%`, borderRadius: 6, background: "#c3c8d6", marginBottom: 12 }} />)}
          </div>)}
        </div>
      </div>
      <div style={{ position: "absolute", left: 0, right: 0, top: 0, height: 46, background: "#dfe2ea", display: "flex", alignItems: "center", padding: "0 14px" }}><div style={{ flex: 1, height: 28, borderRadius: 15, background: "#fff", fontFamily: FONT, fontSize: 15.5, color: "#59607a", display: "flex", alignItems: "center", paddingLeft: 16 }}>orbit.example/desks</div></div>
    </Frame>}
  </>;
};

const End: React.FC<{ t: number }> = ({ t }) => {
  const o = win(t, 56.1, F.END - 0.2, 0.6, 0.5); if (o <= 0) return null;
  return <div style={{ position: "absolute", left: 0, right: 0, top: 752, textAlign: "center", fontFamily: FONT, fontSize: 38, fontWeight: 450, letterSpacing: "-0.015em", color: "rgba(236,238,248,0.8)", opacity: o, transform: `translateY(${(1 - seg(t, 56.1, 57, "out")) * 16}px)` }}>One panel for your whole desk. An Omarchy plugin, open source.</div>;
};

export const Overlay: React.FC = () => {
  const t = useCurrentFrame() / F.FPS, a = F.accent(t);
  return <AbsoluteFill style={{ opacity: k(t, [[F.END - 0.6, 1], [F.END - 0.05, 0]]) }}>
    <Apps t={t} /><Slots t={t} /><GameFrame t={t} /><Hud t={t} a={a} /><Programs t={t} />{F.LINES.map((l, i) => <Words key={i} l={l} t={t} a={a} />)}<End t={t} />
  </AbsoluteFill>;
};
