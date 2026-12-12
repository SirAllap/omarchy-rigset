"""Offline checks of the Yeti Nano source: ffmpeg level and noise measurements."""
from yeti.core import *  # noqa: F401,F403  (stdlib names, constants, out, run, clamp)
from yeti import core
from yeti.voice import voice_apply, voice_load


# ---- sound check: record a few seconds of you reading, from the raw mic and from what the apps get, then
# measure what a listener hears: loudness (EBU R128 LUFS), clipping, cut-outs, noise, tone balance, and how
# much the filters change you. Also renders the voice through the Opus codec at Discord and bad-Meet rates.
CHECK_DIR = os.path.join(STATE_DIR, "check")
CHECK_BANDS = [("boom", 60, 150), ("body", 150, 500), ("mid", 500, 2000), ("presence", 2000, 5000), ("air", 5000, 12000)]


def _ff(args):
    try:
        return subprocess.run(["ffmpeg", "-hide_banner", "-nostats"] + args, capture_output=True, text=True, timeout=60).stderr
    except (OSError, subprocess.SubprocessError):
        return ""


def _wav_samples(path):
    with wave.open(path, "rb") as w:
        n, ch, sw = w.getnframes(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    a = array.array("h")
    a.frombytes(raw[: len(raw) - len(raw) % 2])
    if ch > 1:
        a = array.array("h", a[::ch])
    return a, 48000


def check_analyze(path):
    r = {}
    log = _ff(["-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"])
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
    r["lufs"] = float(m[-1]) if m else None
    m = re.findall(r"Peak:\s+(-?[\d.inf]+) dBFS", log)
    try:
        r["true_peak"] = float(m[-1]) if m else None
    except ValueError:
        r["true_peak"] = None
    s, rate = _wav_samples(path)
    fr = rate // 50                                        # 20 ms frames
    dbs = []
    for i in range(0, len(s) - fr, fr):
        seg = s[i:i + fr]
        e = sum(x * x for x in seg) / fr
        dbs.append(10 * math.log10(e / (32768.0 ** 2)) if e > 0 else -120.0)
    srt = sorted(dbs)
    floor = srt[int(len(srt) * 0.1)] if srt else -120
    speech = srt[int(len(srt) * 0.95)] if srt else -120
    r["floor_db"] = round(floor, 1)
    r["speech_db"] = round(speech, 1)
    r["snr_db"] = round(speech - floor, 1)
    voiced = [d > speech - 20 for d in dbs]
    r["voiced_pct"] = round(100.0 * sum(voiced) / max(1, len(voiced)))
    # clipping: 3+ samples in a row at full scale
    clips, run_ = 0, 0
    for x in s:
        if x >= 32700 or x <= -32700:
            run_ += 1
            if run_ == 3:
                clips += 1
        else:
            run_ = 0
    r["clips"] = clips
    # cut-outs: a frame of exact silence (or a 30 dB drop) between two speech frames
    cuts = 0
    for i in range(1, len(dbs) - 1):
        if voiced[i - 1] and voiced[i + 1] and not voiced[i] and dbs[i] < min(dbs[i - 1], dbs[i + 1]) - 30:
            cuts += 1
    r["cuts"] = cuts
    # tone: RMS of each band, relative to the mids
    bands = {}
    for name, lo, hi in CHECK_BANDS:
        log = _ff(["-i", path, "-af", "highpass=f=%d:poles=2,highpass=f=%d:poles=2,lowpass=f=%d:poles=2,lowpass=f=%d:poles=2,astats=measure_perchannel=none:measure_overall=RMS_level" % (lo, lo, hi, hi), "-f", "null", "-"])
        m = re.findall(r"RMS level dB:\s+(-?[\d.inf]+)", log)
        try:
            bands[name] = float(m[-1]) if m else -120.0
        except ValueError:
            bands[name] = -120.0
    mid = bands.get("mid", -120.0)
    r["bands"] = {k: round(v - mid, 1) for k, v in bands.items()}
    return r


def check_verdicts(raw, voice):
    v = []
    main = voice or raw
    L = main.get("lufs")
    if L is not None:
        v.append({"k": "volume", "sev": "bad" if L < -30 or L > -10 else ("warn" if L < -24 or L > -14 else "ok"),
                  "v": L, "say": "quiet" if L < -24 else ("loud" if L > -14 else "good")})
    broken = main["clips"] > 0 or (main.get("true_peak") is not None and main["true_peak"] > -0.5)
    rawclip = raw["clips"] > 0
    v.append({"k": "distortion", "sev": "bad" if broken else "ok", "v": main["clips"],
              "say": ("mic" if rawclip else "chain") if broken else "clean"})
    v.append({"k": "cuts", "sev": "bad" if main["cuts"] > 4 else ("warn" if main["cuts"] > 1 else "ok"), "v": main["cuts"],
              "say": ("gate" if voice and voice["cuts"] > raw["cuts"] + 1 else "usb") if main["cuts"] > 1 else "none"})
    snr = main["snr_db"]
    v.append({"k": "noise", "sev": "bad" if snr < 15 else ("warn" if snr < 25 else "ok"), "v": snr,
              "say": "noisy" if snr < 15 else ("some" if snr < 25 else "clean")})
    b = main["bands"]
    tone = "balanced"
    if b["boom"] > 2 or b["body"] > 8:
        tone = "boomy"
    elif b["presence"] < -14:
        tone = "muffled"
    elif b["presence"] > 0:
        tone = "harsh"
    elif b["air"] < -30:
        tone = "dull"
    v.append({"k": "tone", "sev": "ok" if tone == "balanced" else "warn", "v": b, "say": tone})
    if voice:
        air_loss = raw["bands"]["air"] - voice["bands"]["air"]
        v.append({"k": "filters", "sev": "warn" if air_loss > 8 else "ok", "v": round(air_loss, 1),
                  "say": "eats_highs" if air_loss > 8 else "fine"})
    worst = "bad" if any(x["sev"] == "bad" for x in v) else ("warn" if any(x["sev"] == "warn" for x in v) else "ok")
    return v, worst


def check_cmd(arg, sec=20):
    os.makedirs(CHECK_DIR, exist_ok=True)
    if arg == "play":
        return None
    if arg == "analyse":
        # measure the clips of the last check again (no recording): rewrites result.json
        res = {n: check_analyze(os.path.join(CHECK_DIR, n + ".wav")) for n in ("raw", "voice") if os.path.exists(os.path.join(CHECK_DIR, n + ".wav"))}
        if "raw" not in res:
            return out({"ok": False, "code": "no_recording", "error": "record a check first"})
        verd, worst = check_verdicts(res["raw"], res.get("voice"))
        result = {"ok": True, "stage": "done", "worst": worst, "verdicts": verd, "raw": res["raw"], "voice": res.get("voice"),
                  "files": sorted(x[:-4] for x in os.listdir(CHECK_DIR) if x.endswith(".wav"))}
        with open(os.path.join(CHECK_DIR, "result.json"), "w", encoding="utf-8") as f:
            json.dump(result, f)
        result["plan"] = check_plan(result)
        return out(result)
    if arg == "last":
        try:
            with open(os.path.join(CHECK_DIR, "result.json"), encoding="utf-8") as f:
                result = json.load(f)
        except (OSError, ValueError):
            return out({"ok": False, "code": "no_recording", "error": "no check yet"})
        result["plan"] = {"changes": {}, "why": []} if result.get("fixed") else check_plan(result)
        return out(result)
    if arg in ("plan", "fix"):
        try:
            with open(os.path.join(CHECK_DIR, "result.json"), encoding="utf-8") as f:
                result = json.load(f)
        except (OSError, ValueError):
            return out({"ok": False, "code": "no_recording", "error": "record a check first"})
        if result.get("fixed"):
            # applied once already: a second run would add the same dB again on top
            return out({"ok": True, "changes": {}, "why": [], "fixed": True})
        plan = check_plan(result)
        if arg == "plan" or not plan["changes"]:
            return out(dict(plan, ok=True))
        r = voice_apply({}, {k: (("true" if x else "false") if isinstance(x, bool) else str(x)) for k, x in plan["changes"].items()})
        if r.get("ok", True):
            result["fixed"] = True
            with open(os.path.join(CHECK_DIR, "result.json"), "w", encoding="utf-8") as f:
                json.dump(result, f)
        return out(dict(plan, ok=bool(r.get("ok", True)), applied=True, voice=r))
    if arg.startswith("play:"):
        name = arg[5:]
        f = os.path.join(CHECK_DIR, name + ".wav")
        if not os.path.exists(f):
            return out({"ok": False, "code": "no_recording", "error": "record a check first"})
        # exec: the panel's process IS the player, so stopping it stops the sound (no orphan pw-play playing on)
        os.execvp("pw-play", ["pw-play", f])
    srcs = [l.split("\t")[1] for l in sh(["pactl", "list", "short", "sources"]).splitlines() if "\t" in l]
    raw_src = next((x for x in srcs if x.startswith("alsa_input.") and "Yeti" in x), None)
    dflt = sh(["pactl", "get-default-source"]).strip()
    # Legacy PipeWire node names (Spanish: voz = voice, juego = game): installed profiles still use them, so they stay.
    voice_src = dflt if dflt in ("rigset_voice", "yeti_voz", "yeti_juego", "yeti_stream") else ("rigset_voice" if "rigset_voice" in srcs else None)
    if not raw_src:
        return out({"ok": False, "error": "Yeti not found"})
    jobs = []
    for name, src in (("raw", raw_src), ("voice", voice_src)):
        if not src:
            continue
        f = os.path.join(CHECK_DIR, name + ".wav")
        jobs.append((name, f, subprocess.Popen(["pw-record", "-P", "{ node.dont-move = true node.dont-fallback = true }", "--target", src, "--rate", "48000", "--channels", "1", "--format", "s16", f],
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)))
    print(json.dumps({"ok": True, "stage": "recording", "sec": sec}), flush=True)
    time.sleep(sec)
    for _, _, p in jobs:
        p.send_signal(signal.SIGINT)
    for _, _, p in jobs:
        try:
            p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            p.kill()
    print(json.dumps({"ok": True, "stage": "analysing"}), flush=True)
    res = {}
    for name, f, _ in jobs:
        res[name] = check_analyze(f)
    if "voice" in res:
        vf = os.path.join(CHECK_DIR, "voice.wav")
        for name, br, extra in (("discord", "64k", []), ("meet_bad", "12k", ["-packet_loss", "15"])):
            enc = os.path.join(CHECK_DIR, name + ".opus")
            _ff(["-y", "-i", vf, "-ac", "1", "-c:a", "libopus", "-b:a", br, "-application", "voip"] + extra + [enc])
            _ff(["-y", "-i", enc, "-ar", "48000", "-ac", "1", os.path.join(CHECK_DIR, name + ".wav")])
    verd, worst = check_verdicts(res["raw"], res.get("voice"))
    result = {"ok": True, "stage": "done", "worst": worst, "verdicts": verd, "raw": res["raw"], "voice": res.get("voice"),
              "voice_source": voice_src, "files": sorted(x[:-4] for x in os.listdir(CHECK_DIR) if x.endswith(".wav"))}
    try:
        with open(os.path.join(CHECK_DIR, "result.json"), "w", encoding="utf-8") as f:
            json.dump(result, f)
    except OSError:
        pass
    result["plan"] = check_plan(result)
    return out(result)


def check_plan(result, o=None):
    """Turn the yellow/red rows of a sound check into concrete changes of the Rigset Voice chain.
    Only what the measurement supports: volume to about -18 LUFS (the level Discord and Meet expect), the tone
    rows to the matching filter, noise to noise reduction, cut-outs to a gentler gate."""
    p = voice_load(o or {})["params"]
    main = result.get("voice") or result.get("raw") or {}
    v = {x["k"]: x for x in result.get("verdicts", [])}
    ch = {}
    why = []
    L = main.get("lufs")
    if "volume" in v and v["volume"]["sev"] != "ok" and L is not None:
        delta = max(-12.0, min(12.0, -18.0 - L))
        og = max(-12.0, min(12.0, p["out_gain"] + delta))
        rest = delta - (og - p["out_gain"])
        ch["out_gain"] = round(og, 1)
        if rest > 0.5:
            ch["in_gain"] = round(max(-12.0, min(12.0, p["in_gain"] + rest)), 1)
        if delta > 0:
            ch["lim_on"] = True
            ch["lim_ceil"] = min(p["lim_ceil"], -1.0)
        why.append(("louder" if delta > 0 else "quieter") + " %+.1f dB" % delta)
    t = v.get("tone", {}).get("say") if v.get("tone", {}).get("sev") != "ok" else None
    if t == "boomy":
        ch["hpf_on"] = True
        ch["hpf_freq"] = min(200, max(p["hpf_freq"], 80) + 40)
        ch["eq_on"] = True
        ch["eq0"] = max(-12, p["eq0"] - 2)
        why.append("less bass: high-pass %d Hz, low EQ -2 dB" % ch["hpf_freq"])
    elif t == "muffled":
        ch["eq_on"] = True; ch["eq3"] = min(12, p["eq3"] + 2); why.append("clearer: presence +2 dB")
    elif t == "harsh":
        ch["eq_on"] = True; ch["eq3"] = max(-12, p["eq3"] - 2); ch["deess_on"] = True; why.append("softer: presence -2 dB, de-esser on")
    elif t == "dull":
        ch["eq_on"] = True; ch["eq4"] = min(12, p["eq4"] + 2); why.append("brighter: air +2 dB")
    if v.get("noise", {}).get("sev") in ("warn", "bad") and not p["nr_on"]:
        ch["nr_on"] = True; why.append("noise reduction on")
    if v.get("cuts", {}).get("sev") in ("warn", "bad") and p["gate_on"]:
        ch["gate_thr"] = max(-70, p["gate_thr"] - 6); ch["gate_release"] = min(1000, p["gate_release"] + 100)
        why.append("gentler gate: %d dB" % ch["gate_thr"])
    return {"changes": ch, "why": why}
