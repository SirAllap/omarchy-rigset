.pragma library

// ONE place that turns a device's raw state into its CURRENT mode index (0.. = Th.mode(i), -1 = not known yet).
// Pages bind their tone to these functions and the All tiles take the same index from FxState, so a tile and
// its page can never show two colours for one state. Pure: the shell and tests/modetone_check.js both load it.

// which page a device gets (same routing as RigsetPanel / DevRoute)
function kindOf(e) {
  const n = (e && e.name) || "", k = (e && e.kind) || ""
  if (e && e.id === "sysaudio") return "sys"
  if (e && e.id === "huawei-freebuds-pro") return "fbp"
  if (/Q3/i.test(n)) return "q3"
  if (e && e.id === "dh747-bcorne") return "bc"
  if (k === "mic") return "yeti"
  if (k === "headphones") return /ATH-M50x/i.test(n) ? "atm" : "xm4"
  if (e && e.link === "bluetooth" && /MX Master 3/i.test(n)) return "mxm"
  if (e && e.link === "bluetooth" && /MX Keys/i.test(n)) return "mxk"
  return "basic"
}

const XM4_MODES = ["anc", "ambient", "off"]
const YETI_KEYS = ["voz", "juego", "stream", "natural"]

// MX Master / MX Keys: the Easy-Switch host in use (logi-ctl read -> hosts.current)
function hostIdx(info) { return info && info.hosts && info.hosts.current >= 0 ? info.hosts.current : -1 }
// XM4: listening mode ("wind" is noise cancelling)
function xm4Idx(mode) { return XM4_MODES.indexOf(mode === "wind" ? "anc" : mode) }
// The XM4 page paints the cached last status (st.stale, from xm4-last.json) before the channel is live. That cache
// can be from another session, so it never gives the tile a colour: only a live state, or what the user just asked
// (want), counts; otherwise -1 and the tile keeps the value the startup probe read live. Page and probe both use this.
function xm4Live(st, want, last) {
  const m = want ? want : (st && !st.stale && st.mode ? st.mode : last)
  return xm4Idx(m || "")
}
// System audio: the active chain preset (audio-ctl status -> chain.presets / chain.preset)
function audioIdx(chain, preset) { return chain && chain.presets ? chain.presets.indexOf(preset !== undefined && preset !== "" ? preset : chain.preset) : -1 }
// Yeti: the profile key (voz, juego, stream, natural); "custom" and "" have no mode colour
function yetiIdx(key) { return YETI_KEYS.indexOf(key) }

// ATH-M50xBT2: its mode is the Rigset Output preset (flat, gaming, music, movie, voice_clarity) while the chain
// runs on ITS sink; -1 = Output off (the tile then takes the ATH's own base tone, Th.athBase).
function athSink(sinks, address) {
  const key = address ? "bluez_output." + String(address).replace(/:/g, "_") : ""
  const s = key !== "" && sinks ? sinks.find(x => String(x.name).toUpperCase().indexOf(key.toUpperCase()) === 0) : null
  return s ? s.name : ""
}
function athIdx(chain, sinkName, want) {
  if (!chain || !chain.active || !chain.default || sinkName === "" || chain.target !== sinkName || !chain.presets) return -1
  return chain.presets.indexOf(want ? want : chain.preset)
}
// The sink the user chose for sound (the default sink; behind the Rigset chain it is the chain's target), from audio-ctl status
function outputSink(st) {
  if (!st) return ""
  const c = st.chain
  if (c && c.active && c.default && c.target) return c.target
  return st.default || ""
}
// Which tile owns that sink: a Bluetooth headphone (its address is in the sink name), the Yeti (headphone jack), the monitor
// (HDMI / DisplayPort). Anything else (PC audio, USB DAC...) has no tile: "sysaudio" = the System audio button. "" = no output known.
function outputOwner(sink, devs) {
  const s = String(sink || "").toUpperCase()
  if (s === "") return ""
  for (const e of devs || []) {
    if (!e || !e.id) continue
    const k = sinkKey(e)
    if (k !== "" && s.indexOf(k) >= 0) return e.id
    if (e.kind === "mic" && /YETI/.test(s)) return e.id
    if (e.kind === "monitor" && /HDMI|DISPLAYPORT/.test(s)) return e.id
  }
  return "sysaudio"
}

// Name as sold: the Bluetooth alias carries a "LE_" prefix (LE_ATH-M50XBT2); devices.json gives the model name
function cleanName(name, table) {
  const a = table && table.ath
  if (a && a.name && new RegExp(a.name_re || "(?!)", "i").test(String(name || ""))) return a.name
  return String(name || "").replace(/^LE_/, "")
}

// What the startup probe (ModeProbe) stores for a device from the raw answer of its read-only helper.
// The pages use the same functions on the same raw state, so tile and page cannot differ.
function probeIdx(kind, r, address) {
  if (kind === "atm") return athIdx(r && r.chain, athSink(r && r.sinks, address))
  if (kind === "mxm" || kind === "mxk") return hostIdx(r)
  if (kind === "xm4") return xm4Live(r, "", "")
  if (kind === "fbp") return xm4Idx(r && r.mode !== undefined ? String(r.mode) : "")   // same three modes as the XM4
  if (kind === "sys") return audioIdx(r && r.chain, "")
  return -1
}

// ---- sound wave: moves only on the headphones that are the default sink with a stream playing
// the sink name of a Bluetooth device is bluez_output.<ADDRESS with _>.<n>; "" for a device with no address
function sinkKey(e) { return e && e.address ? String(e.address).toUpperCase().replace(/:/g, "_") : "" }
function audioOn(active, sinkName, key) { return !!active && key !== "" && String(sinkName || "").toUpperCase().indexOf(key) >= 0 }

// ---- the decoration behind a tile, chosen by device kind in ONE place (AllHome.dfxOf calls it).
// The audio wave (level / audio) exists only on audio devices; a keyboard gets a backlight glow in its live colour
// (Off or Solid, never a moving effect); a mouse keeps its wheel look; anything else none.
// DH747 BCORNE: the backdrop for a VialRGB effect id (moving rainbows spin, breathing ones breathe, the rest glow)
function bcFx(id) {
  if (id === undefined || id < 0) return ""
  if (id === 0) return "Off"
  if (id === 6 || id === 26) return "Breathing"
  return "Solid"
}

function decoration(e, s) {
  const n = (e && e.name) || "", k = (e && e.kind) || ""
  if (k === "mic") return { kind: "level", level: -1, speed: 0.5 }
  if (k === "headphones") return { kind: "audio", speed: 0.4, sink: sinkKey(e) }
  // OLED monitor: a dot grid of pixels that are truly off, lit by a slow glow; the level is the brightness (the page's live value, else the scan read)
  if (k === "monitor") return { kind: "pixels", level: s && s.level >= 0 ? s.level : (e.brightness >= 0 ? e.brightness / 100 : -1), speed: 0.25 }
  if (/MX Master/i.test(n)) return { kind: s && s.kind ? s.kind : "ratchet", speed: s && s.kind === "free" ? 1 : 0.2 }
  if (/MX Keys/i.test(n)) return { kind: "breathe", level: s ? s.level : 0.5, auto: s ? s.auto : true, speed: 0.4 }
  if (/Q3/i.test(n)) return { kind: s && s.kind === "Off" ? "Off" : "Solid", level: s && s.level !== undefined ? s.level : 0.7, speed: 0.4, hue: s ? s.hue : undefined, sat: s ? s.sat : undefined }
  // DH747 BCORNE (Vial): the effect its page last published (solid, breathing, rainbow…), else a calm solid glow
  if (/DH747 BCORNE/i.test(n)) return { kind: s && s.kind ? s.kind : "Solid", level: s && s.level !== undefined ? s.level : 0.7, speed: s && s.speed !== undefined ? s.speed : 0.4 }   // no hue: the mode colour
  return null
}

// The backdrop look (qml/ModeBackdrop.qml) of a device page: desktop | gaming | precision | speed.
// By the meaning of the mode's own (untranslated) name first; else the nearest hue of the mode colour (r g b 0..1)
// among the four profile colours (Desktop blue, Gaming purple, Precision cyan, Speed amber); a grey is Desktop.
function backdropKind(name, r, g, b) {
  const s = String(name || "").toLowerCase()
  if (/gam|juego|arcade|fps/.test(s)) return "gaming"
  if (/speed|fast|free|rapid/.test(s)) return "speed"
  if (/precis|aim|studio/.test(s)) return "precision"
  if (/desktop|base|normal|default|standard/.test(s)) return "desktop"
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn
  if (d < 0.08) return "desktop"
  let h = mx === r ? ((g - b) / d) % 6 : (mx === g ? (b - r) / d + 2 : (r - g) / d + 4)
  h = (h * 60 + 360) % 360
  const hues = [["desktop", 220], ["gaming", 275], ["precision", 190], ["speed", 45]]
  let best = "desktop", bd = 1e9
  for (const [k, c] of hues) { const x = Math.abs(h - c), dist = Math.min(x, 360 - x); if (dist < bd) { bd = dist; best = k } }
  return best
}
