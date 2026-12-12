"""Voice chain (filter-chain config, presets, A/B test) for the Yeti Nano."""
from yeti.core import *  # noqa: F401,F403  (stdlib names, constants, out, run, clamp)
from yeti import core
from yeti.autogain import RATE, atomic_json


# ---------------------------------------------------------------------------------------------
# Voice chain (Blue VO!CE style): its own transient user unit yeti-voice with ONE virtual source "Rigset Voice".
# State: yeti-voice.json (parameters) -> yeti-voice.conf (generated PipeWire filter-chain). Separate from yeti-profiles.
# Order: input gain, high-pass, RNNoise, gate, EQ (5 bands), de-esser, compressor, limiter, output gain.
# Builtins (always here): bq_*, noisegate, linear, clamp. LV2 (package lsp-plugins-lv2): de-esser, compressor, limiter.
# Without the package the chain degrades: no de-esser, no compressor, limiter = hard clamp at the ceiling.
# ---------------------------------------------------------------------------------------------
VOICE_UNIT = "yeti-voice"
VOICE_TEST_UNIT = "yeti-voice-test"
VOICE_NODE = "rigset_voice"
VOICE_DESC = "Rigset Voice"
# stable ids of the degraded[] texts (the UI translates by id; the English text stays as the fallback)
DEG_IDS = {"noise reduction (RNNoise plugin missing)": "rnnoise_missing", "de-esser (needs lsp-plugins-lv2)": "deesser_lv2",
           "compressor (needs lsp-plugins-lv2)": "compressor_lv2", "limiter is a hard clamp (soft limiter needs lsp-plugins-lv2)": "limiter_clamp"}
RNNOISE = os.path.join(HOME, ".local/lib/ladspa/librnnoise_ladspa.so")
LV2_DIRS = ["/usr/lib/lv2", "/usr/local/lib/lv2", os.path.join(HOME, ".lv2"), os.path.join(HOME, ".local/lib/lv2")]
LSP = "http://lsp-plug.in/plugins/lv2/"
EQ_BANDS = [("shelf", "bq_lowshelf", 100.0, 0.7), ("peak", "bq_peaking", 300.0, 0.9), ("peak", "bq_peaking", 1000.0, 1.0),
            ("peak", "bq_peaking", 3500.0, 1.0), ("shelf", "bq_highshelf", 9000.0, 0.7)]
# key: (kind, lo, hi, default); kind b = bool, f = float
VSPEC = {
    "in_gain": ("f", -12, 12, 0), "hpf_on": ("b", 0, 1, True), "hpf_freq": ("f", 20, 300, 80),
    "nr_on": ("b", 0, 1, False), "nr_vad": ("f", 0, 99, 60),
    "gate_on": ("b", 0, 1, False), "gate_thr": ("f", -70, -20, -50), "gate_release": ("f", 10, 1000, 150),
    "deess_on": ("b", 0, 1, False), "deess_freq": ("f", 3000, 10000, 6500), "deess_amt": ("f", 0, 12, 4),
    "comp_on": ("b", 0, 1, False), "comp_thr": ("f", -50, 0, -20), "comp_ratio": ("f", 1, 10, 3),
    "comp_attack": ("f", 1, 100, 10), "comp_release": ("f", 10, 1000, 120), "comp_makeup": ("f", 0, 18, 0),
    "lim_on": ("b", 0, 1, False), "lim_ceil": ("f", -12, 0, -1),
    "eq_on": ("b", 0, 1, False), "eq0": ("f", -12, 12, 0), "eq1": ("f", -12, 12, 0), "eq2": ("f", -12, 12, 0),
    "eq3": ("f", -12, 12, 0), "eq4": ("f", -12, 12, 0),
    "out_gain": ("f", -12, 12, 0),
}
# The four profiles of the panel (1-4) are presets of this one chain. Each sets every parameter (unlisted ones take
# the VSPEC default), so a profile always gives the same sound; a hand edit afterwards makes the chain "Custom".
VPRESETS = {
    "Voice": {"hpf_freq": 100, "nr_on": True, "nr_vad": 70, "gate_on": True, "gate_thr": -50, "deess_on": True, "deess_amt": 3,
              "comp_on": True, "comp_thr": -20, "comp_ratio": 2.5, "comp_makeup": 3, "lim_on": True, "lim_ceil": -1,
              "eq_on": True, "eq0": -1, "eq1": -2, "eq2": 0, "eq3": 3, "eq4": 1.5},
    "Gaming": {"hpf_freq": 120, "nr_on": True, "nr_vad": 85, "gate_on": True, "gate_thr": -42, "gate_release": 120,
               "comp_on": True, "comp_thr": -18, "comp_ratio": 4, "comp_makeup": 5, "lim_on": True, "lim_ceil": -2,
               "eq_on": True, "eq0": -3, "eq1": -1, "eq2": 0, "eq3": 2.5, "eq4": 0},
    "Streaming": {"hpf_freq": 90, "nr_on": True, "nr_vad": 55, "gate_on": True, "gate_thr": -48, "deess_on": True, "deess_amt": 4,
                  "comp_on": True, "comp_thr": -22, "comp_ratio": 3.5, "comp_attack": 8, "comp_release": 140, "comp_makeup": 4,
                  "lim_on": True, "lim_ceil": -1.5, "eq_on": True, "eq0": 2, "eq1": -1.5, "eq2": 0, "eq3": 2.5, "eq4": 2},
    "Natural": {"hpf_freq": 80, "lim_on": True, "lim_ceil": -1},
}
VORDER = ["Voice", "Gaming", "Streaming", "Natural"]
# names used before the profiles became presets
VRENAME = {"Clear": "Voice", "Game chat": "Gaming", "Broadcast": "Streaming", "Off": "Natural"}


def voice_defaults():
    return {k: v[3] for k, v in VSPEC.items()}


def voice_preset_params(name):
    p = voice_defaults()
    p.update(VPRESETS[name])
    return p


def voice_match_preset(params):
    """Name of the preset whose every value equals params, else "Custom"."""
    for n in VORDER:
        want, _ = voice_validate(VPRESETS[n])
        if want == params:
            return n
    return "Custom"


def voice_validate(raw):
    """(clean params, errors). Unknown key = error, out of range = error, nothing is silently clamped."""
    p, errs = voice_defaults(), []
    for k, v in raw.items():
        if k not in VSPEC:
            errs.append("unknown parameter %s" % k)
            continue
        kind, lo, hi, _ = VSPEC[k]
        if kind == "b":
            if isinstance(v, str) and v.lower() in ("on", "off", "true", "false", "1", "0"):
                v = v.lower() in ("on", "true", "1")
            if not isinstance(v, (bool, int)):
                errs.append("%s: on/off expected" % k)
                continue
            p[k] = bool(v)
        else:
            try:
                f = float(v)
            except (TypeError, ValueError):
                errs.append("%s: number expected" % k)
                continue
            if not (lo <= f <= hi) or f != f:
                errs.append("%s: %s outside %s..%s" % (k, v, lo, hi))
                continue
            p[k] = round(f, 3)
    return p, errs


def voice_paths(o=None):
    sdir = (o or {}).get("state-dir") or STATE_DIR
    return sdir, os.path.join(sdir, "yeti-voice.json"), os.path.join(sdir, "yeti-voice.conf")


def voice_load(o=None):
    _, jp, _ = voice_paths(o)
    try:
        d = json.load(open(jp, encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    params, errs = voice_validate(d.get("params") or {}) if isinstance(d, dict) else (voice_defaults(), [])
    if errs:
        params = voice_defaults()
    pre = d.get("preset", "Natural") if isinstance(d, dict) else "Natural"
    return {"preset": VRENAME.get(pre, pre), "params": params}


def voice_save(v, o=None):
    sdir, jp, _ = voice_paths(o)
    if core.DRY:
        DRYLOG.append("write " + jp)
        return
    os.makedirs(sdir, exist_ok=True)
    atomic_json(jp, v)


def lv2_status():
    """Which LSP plugins are installed and whether every port symbol we use is in its ttl. {present, bundle, missing}."""
    dirs = [d for d in os.environ.get("LV2_PATH", "").split(":") if d] + LV2_DIRS
    bundle = None
    for d in dirs:
        b = os.path.join(d, "lsp-plugins.lv2")
        if os.path.isdir(b):
            bundle = b
            break
    res = {"present": bundle is not None, "bundle": bundle, "missing": [], "package": "lsp-plugins-lv2"}
    if not bundle:
        return res
    for plug, syms in LV2_PORTS.items():
        txt = ""
        try:
            for fn in os.listdir(bundle):
                if fn.endswith(".ttl") and plug in fn:
                    txt += open(os.path.join(bundle, fn), encoding="utf-8", errors="replace").read()
        except OSError:
            pass
        if not txt:
            res["missing"].append(plug)
            continue
        for s in syms:
            if 'lv2:symbol "%s"' % s not in txt and 'lv2:symbol  "%s"' % s not in txt:
                res["missing"].append("%s:%s" % (plug, s))
    return res


# LV2 port symbols used per plugin (LSP 1.2, from the plugin metadata: to be confirmed by lv2_status once installed)
LV2_PORTS = {
    "compressor_mono": ["in", "out", "al", "at", "rt", "cr", "mk", "kn", "shpm", "shpf", "slpm", "slpf"],   # sidechain filter ports of LSP 1.2 are shpf/slpf, not hpf/lpf
    "limiter_mono": ["in", "out", "th"],
}


def db2lin(db):
    return 10 ** (db / 20.0)


def fnum(x):
    return ("%.6g" % x)


def voice_nodes(p, lv2_ok):
    """(nodes, degraded, side). nodes = [(name, text, in_port, out_port)] in chain order; side = (extra nodes, extra links)."""
    nodes, deg, side_n, side_l = [], [], [], []

    def ctl(d):
        return "{ " + " ".join('"%s" = %s' % (k, fnum(v)) for k, v in d.items()) + " }"

    def bq(name, label, d):
        nodes.append((name, "{ type = builtin name = %s label = %s control = %s }" % (name, label, ctl(d)), "In", "Out"))

    nodes.append(("ig", "{ type = builtin name = ig label = linear control = %s }" % ctl({"Mult": db2lin(p["in_gain"]), "Add": 0.0}), "In", "Out"))
    if p["hpf_on"]:
        bq("hp", "bq_highpass", {"Freq": p["hpf_freq"], "Q": 0.707})
    if p["nr_on"]:
        if os.path.isfile(RNNOISE):
            nodes.append(("rnn", '{ type = ladspa name = rnn plugin = "%s" label = noise_suppressor_mono control = %s }' % (
                RNNOISE, ctl({"VAD Threshold (%)": p["nr_vad"], "VAD Grace Period (ms)": 200.0})), "Input", "Output"))
        else:
            deg.append("noise reduction (RNNoise plugin missing)")
    if p["gate_on"]:
        # PipeWire's builtin noisegate has no detector wired (it stays shut), so the gate is built from builtins:
        # power = x*x, smoothed (40 Hz low-pass); gain = clamp((power - P/2) * 2/P), P = threshold power (RMS^2);
        # the gain is released slowly: gain = max(fast, slow) as fast + slow - fast*slow. Output = signal * gain.
        P = db2lin(p["gate_thr"]) ** 2
        prev = nodes[-1]
        rel = max(10.0, p["gate_release"]) / 1000.0
        nst = max(1, int(math.ceil(math.log10(2.0 / P) / math.log10(8.0))))
        side_n += [
            "{ type = builtin name = gsq label = mult }",
            "{ type = builtin name = genv label = bq_lowpass control = %s }" % ctl({"Freq": 40.0, "Q": 0.5}),
            ] + [
            # linear's Mult control is limited to +-10, so the big gain 2/P is a cascade of equal stages
            "{ type = builtin name = gth%d label = linear control = %s }" % (i, ctl({"Mult": (2.0 / P) ** (1.0 / nst), "Add": -1.0 if i == nst - 1 else 0.0}))
            for i in range(nst)
        ] + [
            "{ type = builtin name = gcl label = clamp control = %s }" % ctl({"Min": 0.0, "Max": 1.0}),
            "{ type = builtin name = gsl label = bq_lowpass control = %s }" % ctl({"Freq": max(0.5, 3.0 / (2 * math.pi * rel)), "Q": 0.5}),
            "{ type = builtin name = gpr label = mult }",
            "{ type = builtin name = gmx label = mixer control = %s }" % ctl({"Gain 1": 1.0, "Gain 2": 1.0, "Gain 3": -1.0})]
        side_l += ['{ output = "%s:%s" input = "gsq:In 1" }' % (prev[0], prev[3]), '{ output = "%s:%s" input = "gsq:In 2" }' % (prev[0], prev[3]),
                   '{ output = "gsq:Out" input = "genv:In" }', '{ output = "genv:Out" input = "gth0:In" }'] + [
                   '{ output = "gth%d:Out" input = "gth%d:In" }' % (i, i + 1) for i in range(nst - 1)] + ['{ output = "gth%d:Out" input = "gcl:In" }' % (nst - 1),
                   '{ output = "gcl:Out" input = "gsl:In" }', '{ output = "gcl:Out" input = "gpr:In 1" }', '{ output = "gsl:Out" input = "gpr:In 2" }',
                   '{ output = "gcl:Out" input = "gmx:In 1" }', '{ output = "gsl:Out" input = "gmx:In 2" }', '{ output = "gpr:Out" input = "gmx:In 3" }',
                   '{ output = "gmx:Out" input = "gate:In 2" }']
        nodes.append(("gate", "{ type = builtin name = gate label = mult }", "In 1", "Out"))
    if p["eq_on"]:
        for i, (kind, label, freq, q) in enumerate(EQ_BANDS):
            g = p["eq%d" % i]
            if abs(g) >= 0.05:
                bq("eq%d" % i, label, {"Freq": freq, "Q": q, "Gain": g})
    if p["deess_on"]:
        if lv2_ok:
            # sidechain band-limited compressor: ducks the signal when the 'ess' band is loud (broadband, not split-band)
            thr = db2lin(-30 + p["deess_amt"] * -1.0)
            nodes.append(("des", '{ type = lv2 name = des plugin = "%scompressor_mono" control = %s }' % (LSP, ctl({
                "al": thr, "at": 1.0, "rt": 60.0, "cr": 1.0 + p["deess_amt"] / 2.0, "kn": 0.5, "mk": 1.0,
                "shpm": 1, "shpf": p["deess_freq"] * 0.8, "slpm": 1, "slpf": min(16000.0, p["deess_freq"] * 1.6)})), "in", "out"))
        else:
            deg.append("de-esser (needs lsp-plugins-lv2)")
    if p["comp_on"]:
        if lv2_ok:
            nodes.append(("comp", '{ type = lv2 name = comp plugin = "%scompressor_mono" control = %s }' % (LSP, ctl({
                "al": db2lin(p["comp_thr"]), "at": p["comp_attack"], "rt": p["comp_release"], "cr": p["comp_ratio"],
                "mk": db2lin(p["comp_makeup"]), "kn": 0.5, "shpm": 0, "slpm": 0})), "in", "out"))
        else:
            deg.append("compressor (needs lsp-plugins-lv2)")
    if p["lim_on"]:
        if lv2_ok:
            nodes.append(("lim", '{ type = lv2 name = lim plugin = "%slimiter_mono" control = %s }' % (LSP, ctl({"th": db2lin(p["lim_ceil"])})), "in", "out"))
        else:
            c = db2lin(p["lim_ceil"])
            nodes.append(("lim", "{ type = builtin name = lim label = clamp control = %s }" % ctl({"Min": -c, "Max": c}), "In", "Out"))
            deg.append("limiter is a hard clamp (soft limiter needs lsp-plugins-lv2)")
    nodes.append(("og", "{ type = builtin name = og label = linear control = %s }" % ctl({"Mult": db2lin(p["out_gain"]), "Add": 0.0}), "In", "Out"))
    return nodes, deg, (side_n, side_l)


def voice_conf(p, source, lv2_ok, test=False):
    nodes, deg, side = voice_nodes(p, lv2_ok)
    links = ['{ output = "%s:%s" input = "%s:%s" }' % (a[0], a[3], b[0], b[2]) for a, b in zip(nodes, nodes[1:])] + side[1]
    name = VOICE_NODE + ("_test" if test else "")
    desc = VOICE_DESC + (" (test)" if test else "")
    cap = ('{ node.name = "capture.%s" node.passive = true%s stream.dont-remix = false }'
           % (name, " node.autoconnect = false" if test else ' target.object = "%s"' % source))
    objs = ""
    txt = ("# generated by yeti-ctl voice (io.github.sirallap.rigset): edit yeti-voice.json, not this file\n"
           "context.properties = { log.level = 0 }\n"
           "context.spa-libs = { audio.convert.* = audioconvert/libspa-audioconvert  support.* = support/libspa-support }\n"
           + objs +
           "context.modules = [\n"
           "  { name = libpipewire-module-rt args = { } flags = [ ifexists nofail ] }\n"
           "  { name = libpipewire-module-protocol-native }\n"
           "  { name = libpipewire-module-client-node }\n"
           "  { name = libpipewire-module-adapter }\n"
           "  { name = libpipewire-module-filter-chain\n    args = {\n"
           '      node.description = "%s"\n      media.name = "%s"\n'
           "      filter.graph = {\n        nodes = [\n          %s\n        ]\n        links = [\n          %s\n        ]\n"
           "        inputs = [ \"%s:%s\" ]\n        outputs = [ \"%s:%s\" ]\n      }\n"
           "      audio.rate = 48000\n      audio.channels = 1\n      audio.position = [ MONO ]\n"
           "      capture.props = %s\n"
           '      playback.props = { node.name = "%s" media.class = Audio/Source audio.position = [ MONO ] }\n'
           "    }\n  }\n]\n") % (desc, desc, "\n          ".join([n[1] for n in nodes] + side[0]), "\n          ".join(links),
                                  nodes[0][0], nodes[0][2], nodes[-1][0], nodes[-1][3], cap, name)
    return txt, deg


def voice_gen(v, o, test=False):
    sdir, _, cp = voice_paths(o)
    lv = lv2_status()
    lv2_ok = lv["present"] and not lv["missing"] and not o.get("no-lv2")
    txt, deg = voice_conf(v["params"], o.get("source") or raw_source(), lv2_ok, test)
    path = cp if not test else os.path.join(sdir, "yeti-voice-test.conf")
    if core.DRY:
        DRYLOG.append("write " + path)
    else:
        os.makedirs(sdir, exist_ok=True)
        tmp = "%s.%d.tmp" % (path, os.getpid())  # one temp file per writer: two writers never rename the same file
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(txt)
        os.replace(tmp, path)
    return path, deg, lv2_ok, lv


def voice_active(unit=VOICE_UNIT):
    # the chain runs from the panel (transient unit) or from the login unit: either one counts
    for u in ((unit, LOGIN_UNIT) if unit == VOICE_UNIT else (unit,)):
        if run(["systemctl", "--user", "is-active", u])[1].strip() == "active":
            return True
    return False


def voice_start(conf, unit=VOICE_UNIT):
    voice_stop(unit)
    rc, txt = run(["systemd-run", "--user", "--collect", "--unit=" + unit, "--description=Rigset Voice filter-chain (yeti-ctl)",
                   "/usr/bin/pipewire", "-c", conf], write=True)
    return rc == 0, txt.strip()[:200]


def voice_stop(unit=VOICE_UNIT):
    for u in ((unit, LOGIN_UNIT) if unit == VOICE_UNIT else (unit,)):
        run(["systemctl", "--user", "stop", u], write=True)
        run(["systemctl", "--user", "reset-failed", u], write=True)


def voice_node_id(name=VOICE_NODE):
    rc, txt = run(["pw-dump"])
    try:
        for ob in json.loads(txt):
            pr = (ob.get("info") or {}).get("props") or {}
            if ob.get("type") == "PipeWire:Interface:Node" and pr.get("node.name") == name:
                return ob["id"]
    except ValueError:
        pass
    return None


def voice_status(o=None, extra=None):
    v = voice_load(o)
    lv = lv2_status()
    nodes, deg, _ = voice_nodes(v["params"], lv["present"] and not lv["missing"])
    r = {"ok": True, "active": voice_active(), "node": VOICE_NODE, "node_id": voice_node_id() if voice_active() else None,
         "preset": v["preset"], "presets": VORDER, "params": v["params"], "lv2": lv, "degraded": deg, "degraded_ids": [DEG_IDS.get(d, "other") for d in deg],
         "stages": [n[0] for n in nodes], "test": os.path.isfile(os.path.join((o or {}).get("state-dir") or STATE_DIR, "yeti-test.wav")), "json": voice_paths(o)[1], "conf": voice_paths(o)[2], "dry_log": DRYLOG,
         "install": "sudo pacman -S --needed lsp-plugins-lv2"}
    # every parameter of each profile, so the Profiles tab shows what each one really does
    base = {k: s[3] for k, s in VSPEC.items()}
    r["preset_params"] = {n: dict(base, **VPRESETS.get(n, {})) for n in VORDER}
    r.update(extra or {})
    return r


def voice_apply(o, updates, preset=None, start=None):
    v = voice_load(o)
    p, errs = voice_validate(dict(v["params"], **updates))
    if errs:
        return {"ok": False, "code": "bad_args", "error": "; ".join(errs)}
    v["params"] = p
    v["preset"] = preset or (voice_match_preset(p) if updates else v["preset"])
    voice_save(v, o)
    path, deg, lv2_ok, lv = voice_gen(v, o)
    was = voice_active()
    note = note_id = None
    if (was or start) and not core.DRY:
        ok, msg = voice_start(path)
        time.sleep(1.2)
        if not (ok and voice_active()) and lv2_ok:
            # an LV2 port name in the map is wrong: fall back to builtins only, say so
            path, deg, _, _ = voice_gen(v, dict(o, **{"no-lv2": True}))
            ok, msg = voice_start(path)
            time.sleep(1.2)
            note = "LV2 stage failed to start; running builtins only"
            note_id = "lv2_fallback"
        if not voice_active():
            return voice_status(o, {"ok": False, "error": "yeti-voice did not start: " + (msg or "see journalctl --user -u yeti-voice")})
    return voice_status(o, {"note": note, "note_id": note_id} if note else None)


def voice_default(o):
    nid = voice_node_id()
    if nid is None:
        return {"ok": False, "error": "Rigset Voice is not running: yeti-ctl voice on"}
    rc, txt = run(["wpctl", "set-default", str(nid)], write=True)
    return {"ok": rc == 0, "node_id": nid, "error": None if rc == 0 else txt.strip()[:200], "dry_log": DRYLOG}


def voice_offline(o, src, dst):
    """Push a 48 kHz mono wav through the generated chain (its own transient unit, a null sink in front) -> dst wav."""
    v = voice_load(o)
    try:
        with wave.open(src, "rb") as w:
            secs = w.getnframes() / float(w.getframerate())
    except (OSError, wave.Error) as x:
        return {"ok": False, "error": "cannot read %s: %s" % (src, x)}
    path, deg, lv2_ok, lv = voice_gen(v, o, test=True)
    if core.DRY:
        return {"ok": True, "dry_log": DRYLOG}
    ok, msg = voice_start(path, VOICE_TEST_UNIT)
    play = None
    try:
        for _ in range(30):
            time.sleep(0.2)
            if voice_node_id(VOICE_NODE + "_test") is not None and voice_node_id("capture." + VOICE_NODE + "_test") is not None:
                break
        else:
            return {"ok": False, "error": "test chain did not appear: " + msg}
        time.sleep(0.4)
        rec = subprocess.Popen(["pw-record", "--target", VOICE_NODE + "_test", "--rate", str(RATE), "--channels", "1", "--format", "s16", dst],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.5)
        # player without autoconnect (never reaches the speakers), linked by hand to the chain input
        play = subprocess.Popen(["pw-play", "-P", "{ node.autoconnect = false node.name = vtest_play }", src],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        linked = False
        for _ in range(20):
            time.sleep(0.1)
            rc, txt = run(["pw-link", "vtest_play:output_MONO", "capture." + VOICE_NODE + "_test:input_MONO"], write=True)
            if rc == 0:
                linked = True
                break
        if not linked:
            return {"ok": False, "error": "pw-link failed: " + txt.strip()[:160]}
        try:
            play.wait(timeout=secs + 15)
        except subprocess.TimeoutExpired:
            play.kill()
        time.sleep(0.6)
        rec.send_signal(signal.SIGINT)
        try:
            rec.wait(timeout=4)
        except subprocess.TimeoutExpired:
            rec.kill()
    finally:
        voice_stop(VOICE_TEST_UNIT)
    return {"ok": os.path.isfile(dst), "out": dst, "degraded": deg, "seconds": round(secs, 1)}


def voice_ab(o, which):
    """A/B: play the last Test recording raw or through the chain (offline, in a private null sink: nothing else hears it)."""
    sdir = o.get("state-dir") or STATE_DIR
    wav = os.path.join(sdir, "yeti-test.wav")
    if not os.path.isfile(wav):
        return out({"ok": False, "stage": "failed", "code": "no_recording", "error": "no test recording: use Record 5 s first"})
    if which == "raw":
        out({"ok": True, "stage": "playing", "which": "raw"})
        if not (core.DRY or o.get("no-play")):
            subprocess.run(["pw-play", wav], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
        return out({"ok": True, "stage": "done", "which": "raw"})
    out({"ok": True, "stage": "processing", "which": "processed"})
    dst = os.path.join(sdir, "yeti-test-processed.wav")
    r = voice_offline(o, wav, dst)
    if not r.get("ok"):
        return out(dict(r, stage="failed"))
    out({"ok": True, "stage": "playing", "which": "processed"})
    if not (core.DRY or o.get("no-play")):
        subprocess.run(["pw-play", dst], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
    out({"ok": True, "stage": "done", "which": "processed"})


def voice_cmd(o, args):
    sub = args[0] if args else "status"
    rest = args[1:]
    if sub == "status":
        return out(voice_status(o))
    if sub in ("apply", "set"):
        upd = {}
        for a in rest:
            if "=" not in a:
                return out({"ok": False, "error": "key=value expected: " + a})
            k, val = a.split("=", 1)
            upd[k] = val
        if sub == "set":
            v = voice_load(o)
            p, errs = voice_validate(dict(v["params"], **upd))
            if errs:
                return out({"ok": False, "error": "; ".join(errs)})
            voice_save({"preset": voice_match_preset(p), "params": p}, o)
            return out(voice_status(o))
        return out(voice_apply(o, upd))
    if sub == "preset":
        name = " ".join(rest)
        name = VRENAME.get(name, name)
        hit = next((n for n in VPRESETS if n.lower() == name.lower()), None)
        if not hit:
            return out({"ok": False, "error": "presets: " + ", ".join(VORDER)})
        v = {"preset": hit, "params": voice_preset_params(hit)}
        voice_save(v, o)
        return out(voice_apply(o, {}, preset=hit, start=True))
    if sub == "on":
        return out(voice_apply(o, {}, start=True))
    if sub == "off":
        voice_stop()
        return out(voice_status(o))
    if sub == "gen":
        path, deg, lv2_ok, lv = voice_gen(voice_load(o), o, test=bool(o.get("test")))
        return out({"ok": True, "conf": path, "degraded": deg, "lv2_used": lv2_ok, "dry_log": DRYLOG})
    if sub == "default":
        return out(voice_default(o))
    if sub == "offline" and len(rest) == 2:
        return out(voice_offline(o, rest[0], rest[1]))
    if sub == "ab" and rest and rest[0] in ("raw", "processed"):
        return voice_ab(o, rest[0])
    if sub == "lv2":
        return out(dict(lv2_status(), ok=True, ports=LV2_PORTS))
    return out({"ok": False, "error": "voice status|set k=v..|apply [k=v..]|preset NAME|on|off|default|gen [--test]|offline IN OUT|ab raw|processed|lv2"})
