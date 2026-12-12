// Loads js/modetone.js and prints the mode index for fake raw states: node tests/modetone_check.js -> JSON
const fs = require('fs'), path = require('path')
const src = fs.readFileSync(path.join(__dirname, '..', 'js', 'modetone.js'), 'utf8').replace('.pragma library', '')
const M = new Function(src + ';return { kindOf, hostIdx, xm4Idx, audioIdx, yetiIdx, xm4Live, probeIdx, outputSink, outputOwner, athIdx, athSink, cleanName, sinkKey, audioOn, decoration }')()
const e = (o) => Object.assign({ id: "x", name: "", kind: "", link: "" }, o)
console.log(JSON.stringify({
  kinds: [e({ name: "Logitech G Q3" }), e({ kind: "mic", name: "Yeti Nano" }), e({ kind: "headphones", name: "WH-1000XM4" }),
          e({ kind: "headphones", name: "ATH-M50xBT2" }), e({ id: "sysaudio" }), e({ name: "MX Master 3", link: "bluetooth" }),
          e({ name: "MX Keys Mini", link: "bluetooth" }), e({ name: "Other" })].map(M.kindOf),
  host: [M.hostIdx({ hosts: { current: 2 } }), M.hostIdx({}), M.hostIdx(null)],
  xm4: [M.xm4Idx("anc"), M.xm4Idx("wind"), M.xm4Idx("ambient"), M.xm4Idx("off"), M.xm4Idx("")],
  audio: [M.audioIdx({ presets: ["flat", "gaming", "music"], preset: "music" }), M.audioIdx(null), M.audioIdx({ presets: ["flat"], preset: "zzz" }),
          M.audioIdx({ presets: ["flat", "gaming"], preset: "flat" }, "gaming")],
  // probe vs page on the SAME fake state, per device kind (page side = the exact calls the pages bind)
  same: {
    mxm: [M.probeIdx("mxm", { hosts: { current: 1 } }), M.hostIdx({ hosts: { current: 1 } })],
    mxk: [M.probeIdx("mxk", { hosts: { current: 2 } }), M.hostIdx({ hosts: { current: 2 } })],
    xm4: [M.probeIdx("xm4", { ok: true, mode: "ambient" }), M.xm4Live({ ok: true, mode: "ambient" }, "", "")],
    xm4wind: [M.probeIdx("xm4", { ok: true, mode: "wind" }), M.xm4Live({ ok: true, mode: "wind" }, "", "")],
    sys: [M.probeIdx("sys", { ok: true, chain: { presets: ["flat", "music"], preset: "music" } }), M.audioIdx({ presets: ["flat", "music"], preset: "music" }, "")],
    yeti: [M.yetiIdx("stream"), M.yetiIdx("stream")]
  },
  // the cached (stale) XM4 status never gives a colour; a live one, or a pick, does
  xm4stale: [M.xm4Live({ ok: true, mode: "ambient", stale: true }, "", ""), M.xm4Live({ ok: true, mode: "ambient", stale: true }, "", "off"),
             M.xm4Live({ ok: true, mode: "ambient", stale: true }, "anc", ""), M.xm4Live({ ok: true, mode: "ambient" }, "", "off"), M.xm4Live(null, "", "")],
  ath: (() => {
    const sinks = [{ name: "bluez_output.AA_BB_CC_11_22_33.1" }], ch = (o) => Object.assign({ active: true, default: true, target: "bluez_output.AA_BB_CC_11_22_33.1", preset: "music", presets: ["flat", "gaming", "music", "movie", "voice_clarity"] }, o)
    const r = (o) => ({ ok: true, sinks: sinks, chain: ch(o) }), a = "aa:bb:cc:11:22:33"
    return { on: M.probeIdx("atm", r({}), a), page: M.athIdx(ch({}), M.athSink(sinks, a)), voice: M.probeIdx("atm", r({ preset: "voice_clarity" }), a),
             off: M.probeIdx("atm", r({ active: false }), a), notdef: M.probeIdx("atm", r({ default: false }), a), other: M.probeIdx("atm", r({ target: "x" }), a),
             nosink: M.probeIdx("atm", { ok: true, sinks: [], chain: ch({}) }, a), want: M.athIdx(ch({}), sinks[0].name, "gaming") }
  })(),
  out: (() => {
    const devs = [e({ id: "xm4", kind: "headphones", address: "aa:bb:cc:11:22:33" }), e({ id: "atm", kind: "headphones", address: "00:11:22:33:44:55" }), e({ id: "yeti", kind: "mic" }), e({ id: "monitor", kind: "monitor" })]
    const ch = (o) => Object.assign({ active: true, default: true, target: "bluez_output.00_11_22_33_44_55.1" }, o)
    return { xm4: M.outputOwner("bluez_output.AA_BB_CC_11_22_33.1", devs), atm: M.outputOwner(M.outputSink({ default: "rigset_output", chain: ch({}) }), devs),
             chainoff: M.outputOwner(M.outputSink({ default: "bluez_output.AA_BB_CC_11_22_33.1", chain: ch({ active: false }) }), devs),
             yeti: M.outputOwner("alsa_output.usb-Blue_Microphones_Yeti_Nano-00.analog-stereo", devs), mon: M.outputOwner("alsa_output.pci-0000_01_00.1.hdmi-stereo", devs),
             pc: M.outputOwner("alsa_output.pci-0000_00_1f.3.analog-stereo", devs), none: M.outputOwner("", devs), nodev: M.outputOwner("bluez_output.11_22_33_44_55_66.1", []) }
  })(),
  names: [M.cleanName("LE_ATH-M50XBT2", { ath: { name: "ATH-M50xBT2", name_re: "ATH-M50x" } }), M.cleanName("LE_Other", {}), M.cleanName("WH-1000XM4", {})],
  yeti: [M.yetiIdx("juego"), M.yetiIdx("custom"), M.yetiIdx("")],
  // sound wave only on the headphones that are the default sink with a stream (fake FxState.sinkActive / sinkName)
  sink: [M.sinkKey(e({ address: "aa:bb:cc:11:22:33" })), M.sinkKey(e({}))],
  wave: [M.audioOn(true, "bluez_output.AA_BB_CC_11_22_33.1", "AA_BB_CC_11_22_33"),   // the active headphones
         M.audioOn(true, "bluez_output.AA_BB_CC_11_22_33.1", "00_11_22_33_44_55"),   // other headphones: static
         M.audioOn(false, "bluez_output.AA_BB_CC_11_22_33.1", "AA_BB_CC_11_22_33"),  // default sink but nothing plays
         M.audioOn(true, "bluez_output.AA_BB_CC_11_22_33.1", ""), M.audioOn(true, "", "AA_BB_CC_11_22_33")],
  // decoration per kind: the wave kinds only on mic / headphones; the Q3 never leaves Off / Solid, whatever its effect
  deco: {
    mic: M.decoration(e({ kind: "mic", name: "Yeti Nano" }), null).kind,
    hp: M.decoration(e({ kind: "headphones", name: "WH-1000XM4" }), null).kind,
    atm: M.decoration(e({ kind: "headphones", name: "ATH-M50xBT2" }), null).kind,
    master: M.decoration(e({ name: "MX Master 3" }), null).kind,
    keys: M.decoration(e({ name: "MX Keys Mini" }), null).kind,
    other: M.decoration(e({ name: "Other", kind: "keyboard" }), null),
    q3: ["Off", "Solid", "Wave", "Rain", "Spiral", "Cycle", "Breathing", "Cycle Left Right", "Reactive", "Effect 30", ""].map(k => M.decoration(e({ name: "Keychron Q3", kind: "keyboard" }), { kind: k, hue: 10, sat: 200 }).kind),
    oled: [M.decoration(e({ kind: "monitor", name: "MSI MPG 321UX OLED", brightness: 70 }), null), M.decoration(e({ kind: "monitor", brightness: 20 }), null),
           M.decoration(e({ kind: "monitor", brightness: 20 }), { kind: "pixels", level: 0.5 }), M.decoration(e({ kind: "monitor", brightness: -1 }), null)],
    q3none: M.decoration(e({ name: "Keychron Q3", kind: "keyboard" }), null).kind
  }
}))
