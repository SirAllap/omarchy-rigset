.pragma library

// Parsers for wpctl output; kept pure so they can be tested on live output.
function section(line, cur) {
  const m = /(Devices|Sinks|Sources|Filters|Streams):/.exec(line)
  return m ? m[1] : cur
}

// wpctl status -> ids of the three voice sources and of the raw Yeti source (-1 when absent)
function parseStatus(text) {
// Legacy PipeWire node names (Spanish: voz = voice, juego = game): installed profiles still use them, so they stay.
  const ids = { voz: -1, juego: -1, stream: -1, nat: -1 }
  let sec = ""
  for (const l of String(text).split("\n")) {
    sec = section(l, sec)
    const m = /(\d+)\.\s+(\S.*?)\s+\[(.*)\]\s*$/.exec(l)
    if (!m) continue
    const id = parseInt(m[1])
    if (m[2] === "yeti_voz" && /Audio\/Source/.test(m[3])) ids.voz = id
    else if (m[2] === "yeti_juego" && /Audio\/Source/.test(m[3])) ids.juego = id
    else if (m[2] === "yeti_stream" && /Audio\/Source/.test(m[3])) ids.stream = id
    else if (sec === "Sources" && ids.nat < 0 && m[2].indexOf("Yeti Nano") >= 0 && /^vol:/.test(m[3])) ids.nat = id
  }
  return ids
}

// wpctl inspect <id|@DEFAULT_AUDIO_SOURCE@> -> node.name ("" when missing)
function parseNodeName(text) {
  const m = /node\.name = "([^"]+)"/.exec(String(text))
  return m ? m[1] : ""
}

// "Volume: 0.42 [MUTED]" -> { vol: 42, muted: true }, or null
function parseVolume(text) {
  const m = /Volume:\s*([0-9.]+)(\s*\[MUTED\])?/.exec(String(text))
  return m ? { vol: Math.round(parseFloat(m[1]) * 100), muted: !!m[2] } : null
}

// A profile card is usable when the Rigset Voice chain is known (every card is a preset of it) or its own legacy
// source node exists. Gating on the old yeti_voz/juego/stream nodes alone disabled three cards after the split.
function profileAvailable(ids, key, hasVoice) {
  const v = ids[key === "natural" ? "nat" : key]
  return !!hasVoice || (v !== undefined && v >= 0)
}

// profile key for a default source node name
function keyFor(name) {
  if (name === "yeti_voz") return "voz"
  if (name === "yeti_juego") return "juego"
  if (name === "yeti_stream") return "stream"
  if (/^alsa_input\..*Yeti_Nano/.test(name)) return "natural"
  return ""
}
