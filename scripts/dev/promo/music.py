#!/usr/bin/env python3
"""The film's sound: the desk plays the beat. The drums are real mouse clicks, wheel steps, keys and switches (foley/, public domain); bass, chords and voice are synthesised here.
The idea: until 10 s every device runs at its own tempo, a mess. At 10 s Rigset opens and they lock into one groove.
Every cue is a moment of src/film.ts; change a time there, change it here. 120 BPM: a bar is 2 s, a step 0.125 s.
Run: uv run --no-project --with numpy --with scipy python music.py OUT.wav"""
import sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt

SR, T = 48000, 59.0
N = int(SR * T)
R = np.random.default_rng(11)
E1, E2, SHOUT = 16.0, 20.4, 30.617
DIES = [18.25, 18.75, 19.125, 19.5]
EQT = [35.75, 36.77, 37.8, 38.82, 39.83]
KEYT = [42.9, 43.95, 44.98, 45.98]
ROOTS = [0, 0, 3, -2]          # the bar's shift from G: the same minor chord slides around
S = {p.stem: wavfile.read(p)[1].astype(float) / 32768 for p in (Path(__file__).parent / "foley").glob("*.wav")}
f = lambda m: 440.0 * 2 ** ((m - 69) / 12)
bus = {k: np.zeros((N, 2)) for k in ("drum", "foley", "bass", "stab", "vox", "fx")}
root = lambda t: ROOTS[int(t // 2) % 4]
step = lambda bar, s: bar + s * 0.125 + (0.021 if s % 2 else 0.0)   # swing: the odd steps come late


def filt(x, kind, hz, order=2):
    return sosfilt(butter(order, hz, kind, fs=SR, output="sos"), x, axis=0)


def tt(d):
    return np.arange(int(d * SR)) / SR


def put(b, x, t, g=1.0, pan=0.0):
    i = int(t * SR)
    if x.ndim == 1:
        x = np.stack([x * np.sqrt((1 - pan) / 2), x * np.sqrt((1 + pan) / 2)], 1) * 1.41
    if i < 0:
        x, i = x[-i:], 0
    n = min(len(x), N - i)
    if n > 0:
        bus[b][i:i + n] += x[:n] * g


def hit(name, t, g=0.3, pan=0.0, rate=1.0, b="foley", lp=0, hp=0):
    """one real sound; rate < 1 makes it bigger and lower"""
    x = S[name]
    if rate != 1:
        x = np.interp(np.arange(0, len(x) - 1, rate), np.arange(len(x)), x)
    if lp: x = filt(x, "lowpass", lp)
    if hp: x = filt(x, "highpass", hp)
    put(b, x, t, g, pan)


def tone(hz, cut, q=1.0, n=48, detune=0.0):
    """a saw through a resonant low-pass, drawn harmonic by harmonic (no aliasing); hz and cut may move"""
    ph = 2 * np.pi * np.cumsum(hz * (1 + detune)) / SR + R.uniform(0, 6.28); y = np.zeros(len(hz)); top = hz.max()
    for k in range(1, n + 1):
        if k * top > 14000: break
        r = k * hz / cut
        y += np.sin(ph * k) / k / np.sqrt((1 - r ** 2) ** 2 + (r / q) ** 2 + 1e-4)
    return y


def edge(x, a=0.004, r=0.03):
    t = tt(len(x) / SR + 0.001)[:len(x)]; d = len(x) / SR
    return x * np.clip(t / a, 0, 1) * np.clip((d - t) / r, 0, 1)


def bass(m, t, d, g=0.3, lo=140, hi=1100, dec=0.10, slide=None, wob=0.0, q=1.9, drive=1.6):
    x = tt(d); hz = np.full(len(x), f(m))
    if slide is not None: hz = f(m) * (f(slide) / f(m)) ** np.exp(-x / 0.035)
    cut = lo + (hi - lo) * (np.exp(-x / dec) if not wob else (0.5 - 0.5 * np.cos(2 * np.pi * wob * x)) ** 1.5)
    y = tone(hz, cut, q) + 0.8 * tone(hz, cut * 0.9, q, 40, 0.004)
    y = np.tanh(y * 0.5 * drive) * 0.6; y = filt(y, "highpass", 90)
    sub = np.sin(2 * np.pi * np.cumsum(hz) / SR)
    put("bass", edge(y * 1.25 + sub * 0.46, 0.005, min(0.05, d / 3)), t, g)


CH = [55, 58, 62, 65, 69]   # G minor 9


def stab(t, g=0.2, shift=None, d=0.22, hi=3200, lo=420, notes=CH, dec=0.07):
    s = root(t) if shift is None else shift; x = tt(d); L = np.zeros((len(x), 2))
    for i, m in enumerate(notes):
        for c, side in ((-9, 0.15), (8, 0.85), (0, 0.5)):
            v = tone(np.full(len(x), f(m + s) * 2 ** (c / 1200)), lo + (hi - lo) * np.exp(-x / dec), 1.3, 26)
            L[:, 0] += v * (1 - side); L[:, 1] += v * side
    put("stab", edge(L[:, 0], 0.003, d * 0.6)[:, None] * [1, 0] + edge(L[:, 1], 0.003, d * 0.6)[:, None] * [0, 1], t, g / 3)


VOW = {"o": ((450, 90), (800, 110), (2700, 200)), "a": ((780, 120), (1200, 140), (2700, 220)), "e": ((430, 90), (1850, 160), (2600, 220))}


def vox(t, m, v0, v1, d=0.2, g=0.16, pan=0.0):
    """a chopped voice: a vowel that moves from v0 to v1"""
    x = tt(d); hz = f(m) * (1 + 0.006 * np.sin(2 * np.pi * 5.5 * x)) * (1 - 0.06 * np.exp(-x / 0.025)); ph = 2 * np.pi * np.cumsum(hz) / SR; y = np.zeros(len(x)); w = np.clip(x / d * 1.6, 0, 1)
    for k in range(1, 40):
        fk = k * hz; a = sum((1 - w) * z0 * np.exp(-((fk - p0) / b0) ** 2) + w * z0 * np.exp(-((fk - p1) / b1) ** 2) for z0, (p0, b0), (p1, b1) in zip((1, 0.6, 0.25), VOW[v0], VOW[v1]))
        y += np.sin(ph * k) * (a + 0.012 / k)
    put("vox", edge(y + 0.05 * filt(R.standard_normal(len(x)), "highpass", 4000), 0.012, d * 0.45), t, g, pan)


KICKS = []


def kick(t, g=0.75):
    x = tt(0.34); ph = 2 * np.pi * np.cumsum(47 + 120 * np.exp(-x / 0.022)) / SR
    put("drum", np.sin(ph) * np.exp(-x / 0.10) * 0.66, t, g); hit("kick", t, g * 0.25, b="drum", hp=70); hit("space1", t, g * 0.34, rate=0.62, b="drum", lp=3800); KICKS.append((t, g))


def snare(t, g=0.4, key=1.0):
    """the space bar is the snare"""
    hit("space2", t, g * 0.75 * key, -0.08, 0.72, "drum"); hit("space1", t + 0.004, g * 0.5 * key, 0.12, 0.9, "drum"); hit("snare", t, g * 0.55, 0, 0.94, "drum", hp=160)


def keys(t, g=0.2, pan=None, rate=None):
    hit(f"key{R.integers(1, 9)}", t, g * R.uniform(0.8, 1.15), R.uniform(-0.5, 0.5) if pan is None else pan, rate or R.uniform(0.86, 1.06))


def boom(t, g=0.6, d=1.9):
    x = tt(d); ph = 2 * np.pi * np.cumsum(34 + 48 * np.exp(-x / 0.09)) / SR
    put("fx", np.sin(ph) * np.exp(-x / (d / 4)) + 0.3 * filt(R.standard_normal(len(x)), "lowpass", 380) * np.exp(-x / 0.3), t, g)


def suck(t, d=1.1, g=0.2, shift=0):
    """the chord backwards: it pulls you into t"""
    x = tt(d); L = np.zeros((len(x), 2))
    for i, m in enumerate(CH): v = tone(np.full(len(x), f(m + shift)), 300 + 4200 * (x / d) ** 3, 1.2, 24); L[:, i % 2] += v; L[:, 1 - i % 2] += v * 0.4
    put("fx", L * ((x / d) ** 3 * np.clip((d - x) / 0.006, 0, 1))[:, None], t - d, g / 5)


def blast(t, g=0.3):
    x = tt(0.9); put("fx", filt(R.standard_normal((len(x), 2)), "lowpass", 1800) * (np.exp(-x / 0.13) * np.clip(x / 0.002, 0, 1))[:, None], t, g); hit("switch1", t, g * 1.4, 0.2, 0.5, "fx"); hit("snare", t, g * 1.2, 0, 0.6, "fx")


def groove(t0, t1, drums=1.0, hats=1.0, low=1.0, chords=1.0, ghosts=1.0, snares=1.0, skip=lambda t: False):
    """two-step: the kick leaves holes, the clicks and the keys fill them"""
    b = t0 - (t0 % 2)
    while b < t1 - 1e-6:
        n = int(b // 2); r = root(b + 0.01); ok = lambda s: t0 - 1e-6 <= b + s * 0.125 < t1 - 1e-6 and not skip(b + s * 0.125)
        for s, v in ((0, 1), (10, 0.9)) + (((7, 0.55),) if n % 2 else ((13, 0.5),)):
            if drums and ok(s): kick(step(b, s), 0.72 * v * drums)
        for s in (4, 12):
            if snares and ok(s): snare(step(b, s), 0.42 * snares)
        for s in range(16):
            if not ok(s): continue
            if hats and s % 4 == 2: hit("click1", step(b, s), 0.30 * hats, 0.28); hit("hat", step(b, s), 0.13 * hats, 0.28, b="drum")
            if hats and s % 2 == 1 and R.random() < 0.72: hit("click2" if s % 4 == 1 else "click3", step(b, s), hats * R.uniform(0.08, 0.17), -0.35)
            if hats and s == 14 and n % 2: hit("open", step(b, s), 0.13 * hats, 0.2, b="drum")
            if ghosts and s in (3, 6, 9, 11, 15) and R.random() < 0.7: keys(step(b, s), 0.15 * ghosts)
        if ghosts and n % 4 == 3:
            for j in range(6): hit(f"wheel{j % 3 + 1}", b + 1.75 + j * 0.0417, 0.2 * ghosts * (0.5 + j / 10), -0.3 + j * 0.12)
        if low:
            for s, m, d, sl in ((0, 31, 0.30, None), (3, 31, 0.10, None), (6, 34, 0.19, 31), (10, 43, 0.09, None), (11, 41, 0.13, 43), (14, 29, 0.20, 34)) if n % 2 == 0 else ((0, 31, 0.22, None), (5, 43, 0.08, None), (6, 31, 0.24, 38), (10, 34, 0.12, None), (13, 36, 0.30, 31)):
                if ok(s): bass(m + r, step(b, s), d, 0.30 * low, slide=None if sl is None else sl + r, hi=1300 if s in (6, 13) else 900)
        if chords:
            for s, v in ((3, 1), (11, 0.6)) if n % 2 == 0 else ((6, 0.9),):
                if ok(s): stab(step(b, s), 0.21 * chords * v)
        b += 2


# 0-10  each device at its own tempo: first one, then all of them at once
boom(0.04, 0.16, 2.2); bass(31, 0.05, 3.9, 0.07, 90, 260, 1.2, q=1.2)
for t in (1.15, 1.9): hit("click1", t, 0.5); hit("click2", t + 0.095, 0.3)
def alone(t0, t1, period, fn, g0, g1):
    t = t0
    while t < t1: fn(t, g0 + (g1 - g0) * (t - t0) / (t1 - t0)); t += period
alone(2.65, 9.62, 0.47, lambda t, g: (hit("click1", t, g, 0.3), hit("click2", t + 0.09, g * 0.5, 0.3)), 0.42, 0.62)
alone(4.4, 9.62, 0.61, lambda t, g: [hit(f"wheel{j % 3 + 1}", t + j * 0.045, g * (0.6 + 0.1 * j), -0.4) for j in range(4)], 0.26, 0.46)
alone(5.2, 9.62, 0.263, lambda t, g: keys(t, g * (1 if R.random() < 0.75 else 0.4), 0.5), 0.22, 0.48)
alone(5.9, 9.62, 0.83, lambda t, g: (snare(t, g), None), 0.2, 0.46)
alone(6.4, 9.62, 0.715, lambda t, g: bass(38, t, 0.16, g, hi=700), 0.12, 0.3)
alone(7.0, 9.62, 0.549, lambda t, g: vox(t, 62, "o", "a", 0.16, g, -0.6), 0.04, 0.14)
alone(7.4, 9.62, 0.377, lambda t, g: stab(t, g, 1, 0.12), 0.04, 0.13)
for i in range(10): hit(("switch1", "switch2", "switch3")[i % 3], 7.02 + i * 0.07, 0.42, -0.6 + i * 0.13, 0.8 + i * 0.07)
suck(9.72, 0.9, 0.22, 1)
# 10-16  one panel, one groove
boom(10.06, 0.55, 1.4); groove(10.0, 15.5)
hit("switch1", 14.97, 0.4, -0.5); suck(15.96, 0.62, 0.22)
# 16-20.4  the game is in front: half the speed, twice the weight
hit("click1", 15.97, 0.9); boom(E1, 0.8, 1.6); stab(E1, 0.3, -4, 0.5, 2600, 300, dec=0.2)
for t, w, m in ((16.0, 4, 27), (17.0, 8, 27), (17.5, 5.333, 30), (18.0, 4, 27), (19.0, 8, 25), (19.5, 5.333, 27)): bass(m, t, 0.48 if w > 5 else 0.92, 0.34, 110, 2100, wob=w / 2, q=2.6, drive=2.6)
for t, g in ((16.0, 1), (16.75, 0.6), (17.625, 0.6), (18.0, 1), (18.875, 0.7), (19.25, 0.6)): kick(t, 0.8 * g)
for t in (17.0, 19.0): snare(t, 0.62); snare(t + 0.012, 0.3)
for i in range(28):
    if i % 8 not in (0, 4): hit("click3" if i % 2 else "click1", 16.0 + i * 0.125, 0.12 + 0.10 * (i % 4 == 2), 0.3 * (-1) ** i)
for d in DIES: x = tt(0.16); put("fx", np.sin(2 * np.pi * np.cumsum(170 + 1500 * np.exp(-x / 0.03)) / SR) * np.exp(-x / 0.05), d - 0.15, 0.12, 0.25); blast(d, 0.24)
# 20.4-22  closed: the mouse goes back by itself
hit("click1", E2 - 0.07, 0.95); hit("click2", E2 + 0.03, 0.6); stab(E2 + 0.02, 0.26, 0, 0.6, 2200, 350, dec=0.25); bass(31, E2 + 0.02, 1.1, 0.24, 100, 500, 0.4)
for t in (21.0, 21.25, 21.375, 21.75): hit("click1", t, 0.22, 0.3)
for j in range(5): keys(21.5 + j * 0.0833, 0.16 + j * 0.03)
# 22-27  work: the wheel clicks in the editor, then spins free in the browser
hit("switch1", 22.67, 0.35, -0.5); hit("switch1", 24.44, 0.4, -0.5, 1.15); hit("click1", 24.44, 0.6, -0.3)
wheel = lambda t: 23.2 <= t < 24.2 or 24.95 <= t < 26.1
groove(22.0, 26.75, 0.85, 0.7, 0.8, 0.8, 0.7, 0.75, skip=lambda t: False if not wheel(t) else int(round(t * 8)) % 4 != 0)
for i in range(8): hit(f"wheel{i % 3 + 1}", 23.25 + i * 0.125, 0.7, 0.15, 0.8); hit("switch3", 23.25 + i * 0.125, 0.22, 0.15, 1.3)
t, dt = 25.0, 0.017
while t < 26.6: hit(f"wheel{R.integers(1, 4)}", t, 0.42 * (1 - (t - 25.0) / 1.9), 0.15 * np.sin(t * 7), 1.25); t += dt; dt *= 1.045
# 27-33  the mic: a voice joins in
bass(31, 26.75, 0.9, 0.2, 110, 800, 0.25); stab(26.77, 0.16, 0, 0.5, 2400, 400, dec=0.2)
for i, s in enumerate((0, 3, 4, 6, 8, 10, 11)): hit("click1" if i % 2 else "click3", step(27.0, s), 0.3, 0.3 * (-1) ** i); keys(step(27.0, s + 1), 0.2)
hit("switch2", 27.9, 0.45); suck(28.4, 0.8, 0.14, root(28.5)); groove(28.5, 32.9, 0.9, 0.8, 0.85, 0.35, 0.7, 0.9)
for b in (28, 30, 32):
    r = root(b + 0.01)
    for s, m, v0, v1, d in ((3, 67, "o", "a", 0.2), (6, 70, "a", "e", 0.15), (8, 67, "e", "o", 0.22), (11, 65, "o", "a", 0.14), (14, 62, "a", "o", 0.24)):
        if 28.6 < b + s * 0.125 < 32.8: vox(step(b, s), m + r, v0, v1, d, 0.19, 0.25 * (-1) ** s)
# 33-40.5  the headphones: the full mix goes through the presets on screen (below)
hit("switch2", 33.0, 0.4); suck(34.0, 0.9, 0.2, root(34)); groove(34.0, 40.5, 1, 1, 1.05, 1.1)
for e in EQT: hit("switch3", e, 0.5)
# 40.5-46  the keyboard plays alone, then leads; a new chord for each theme
for i, s in enumerate((0, 2, 3, 5, 6, 8, 9, 10, 11)): keys(step(40.5, s), 0.36, -0.5 + i * 0.12, 0.8 + 0.04 * i)
kick(40.5, 0.6); suck(42.0, 0.7, 0.15, root(42)); groove(42.0, 46.0, 0.85, 0.45, 0.8, 0, 2.1, 0.9)
for i, kt in enumerate(KEYT):
    for j in range(4): keys(kt + j * 0.05 + R.uniform(0, 0.01), 0.42, -0.5 + j * 0.33)
    stab(kt, 0.30, (0, 5, 8, 3)[i], 0.5, 3000, 350, dec=0.2)
# 46-50  the rest of the desk
groove(46.0, 50.0); hit("switch1", 46.8, 0.3, 0.4); hit("switch1", 48.2, 0.3, 0.4)
# 50-59  open for yours; everything lands together on the name
groove(50.0, 53.5, 0, 0.9, 0.45, 0.8, 1.2, 0.6); hit("click1", 50.0, 0.6)
for i in range(4): hit("switch2", 52.78 + i * 0.09, 0.6, [-0.6, -0.6, 0.6, 0.6][i], 0.85 + 0.08 * i)
for j in range(9): keys(53.5 + j * 0.125, 0.16 + 0.03 * j, -0.5 + j * 0.12, 0.8 + j * 0.05)
for j in range(12): hit(f"wheel{j % 3 + 1}", 54.65 + j * 0.0625, 0.14 + 0.035 * j, 0.4 * (-1) ** j)
suck(55.46, 1.9, 0.30, 3)
END = [55, 58, 62, 65, 70, 74]   # E flat major 9, the first bright chord of the film
boom(55.58, 0.6, 2.4); kick(55.58, 0.8); snare(55.58, 0.3); stab(55.58, 0.17, 0, 2.6, 3600, 420, END, 0.7); stab(55.58, 0.09, 12, 2.0, 2600, 400, END[:3], 0.5); bass(39, 55.58, 2.4, 0.15, 110, 900, 0.5); bass(27, 55.58, 2.4, 0.12, 80, 200, 0.5)
for j, s in enumerate((0, 3, 6)): hit("click1", 56.08 + s * 0.125, 0.26, 0.3)

# ---- mix ----
tm = np.arange(N) / SR; duck = np.ones(N)
for t, g in KICKS:
    i = int(t * SR); x = tt(0.3); n = min(len(x), N - i); duck[i:i + n] = np.minimum(duck[i:i + n], 1 - min(0.72, g) * np.exp(-x[:n] / 0.075))
bus["bass"] *= duck[:, None]; bus["stab"] *= (0.35 + 0.65 * duck)[:, None]
def echo(x, d, gains, lo=350, hi=3200):
    e = filt(filt(x, "lowpass", hi), "highpass", lo); out = x.copy(); n = int(d * SR)
    for g in gains: e = np.vstack([np.zeros((n, 2)), e[:-n]])[:, ::-1]; out += e * g
    return out
bus["stab"] = echo(bus["stab"], 0.375, (0.42, 0.26, 0.15, 0.08)); bus["vox"] = echo(bus["vox"], 0.25, (0.28, 0.14), 500, 4500)
bus["drum"] = bus["drum"] * 0.7 + np.tanh(bus["drum"] * 3.2) * 0.22; bus["foley"] = bus["foley"] * 0.8 + np.tanh(bus["foley"] * 4) * 0.12
def room(d, hi): ir = R.standard_normal((int(d * 4 * SR), 2)) * np.exp(-tt(d * 4) / d)[:, None]; ir = filt(filt(ir, "lowpass", hi), "highpass", 260); return ir / np.sqrt((ir ** 2).sum(0))
def wet(send, ir): return np.stack([fftconvolve(send[:, c], ir[:, c])[:N] for c in (0, 1)], 1)
small = wet(bus["foley"] * 0.9 + bus["drum"] * 0.35 + bus["vox"] * 0.4, room(0.09, 9000)); big = wet(bus["stab"] * 0.6 + bus["vox"] * 0.5 + bus["fx"] * 0.3 + bus["foley"] * 0.10, room(0.55, 4800))
music = sum(bus.values()) + small * 0.42 + big * 0.45


def shape(x, name):   # the presets as they look on the panel
    lo, hi = filt(x, "lowpass", 190), filt(x, "highpass", 3200); mid = filt(x, "bandpass", [500, 2600])
    return {"bass": x * 0.62 + lo * 0.85 - hi * 0.35, "treble": (x * 0.75 - lo * 0.55 + hi * 1.6) * 1.35, "vocal": mid * 2.6 + x * 0.3, "excited": x * 0.85 + lo * 0.45 + hi * 0.9}[name]


for name, a, b in (("bass", EQT[0], EQT[1]), ("treble", EQT[1], EQT[2]), ("vocal", EQT[2], EQT[3]), ("excited", EQT[3], EQT[4])):
    i, j, m = int(a * SR), int(b * SR), int(0.04 * SR); w = np.zeros(N); w[i:j] = 1; w = np.convolve(w, np.ones(m) / m, "same")[:, None]
    p = i - SR; s = np.zeros_like(music); s[p:j + SR] = shape(music[p:j + SR], name); music = music * (1 - w) + s * w
# the game's window shrinks: its sound goes behind a door, until the click
w = np.interp(tm, [19.62, 20.05, E2 - 0.08, E2 - 0.07], [0, 1, 1, 0])[:, None]; music = music * (1 - w) + filt(music, "lowpass", 420, 4) * w * 1.2
# "I get loud": the level runs into the red, then the gain steps down
up = np.interp(tm, [29.7, 30.15, SHOUT, SHOUT + 0.10, 32.6, 33.2], [0, 4.5, 5.5, -1.5, -1.5, 0]); hot = np.interp(tm, [29.9, 30.2, SHOUT, SHOUT + 0.06], [0, 1, 1, 0])[:, None]
x = music * 10 ** (up / 20)[:, None]; music = x * (1 - hot) + np.tanh(x * 2.6) * 0.42 * hot
music *= np.interp(tm, [0, 0.03, 9.70, 9.74, 9.98, 9.99, 57.0, 58.4], [0, 1, 1, 0.12, 0.12, 1, 1, 0])[:, None]   # a held breath before the groove
# the last sound of the film: one click
for nm, t, g in (("click1", 58.0, 0.35), ("click2", 58.1, 0.22)): i = int(t * SR); music[i:i + len(S[nm])] += S[nm][:, None] * g
music = filt(music, "highpass", 30)
lvl = np.sqrt(np.convolve((music ** 2).mean(1), np.ones(4800) / 4800, "same") + 1e-9); ref = np.percentile(lvl, 80); gain = np.minimum(1.25, (ref / np.maximum(lvl, ref * 0.5)) ** 0.35); music *= np.convolve(gain, np.ones(2400) / 2400, "same")[:, None]
up4 = resample_poly(music / np.percentile(np.abs(music), 99.8) * 1.05, 4, 1, axis=0); music = resample_poly(np.tanh(up4), 1, 4, axis=0)[:N] * 0.80   # clipped at 4x the rate: no hidden peaks
wavfile.write(sys.argv[1], SR, (music * 32767).astype(np.int16))
