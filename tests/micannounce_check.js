// Loads js/micannounce.js, replays fake level samples, prints how many bubbles each scenario raises: node tests/micannounce_check.js -> JSON
const fs = require('fs'), path = require('path')
const src = fs.readFileSync(path.join(__dirname, '..', 'js', 'micannounce.js'), 'utf8').replace('.pragma library', '')
const M = new Function(src + ';return { init, step, stale, warmup }')()
const probe = (v, up) => ({ ok: true, mode: "probe", verdict: v, up: up === undefined ? 5 : up })
const mon = (v, up) => ({ ok: true, mode: "monitor", verdict: v, up: up })
function run(samples) {
  let st = M.init(), bubbles = []
  for (const s of samples) {
    if (s === "stale") { st = M.stale(st); continue }
    const r = M.step(st, s); st = r.st
    if (r.bubble !== null) bubbles.push(r.bubble)
  }
  return bubbles
}
const mute = [probe("live"), probe("silent"), probe("silent")]
console.log(JSON.stringify({
  once: run(mute),
  // panel opens: guard hands probe -> page analyser; its first sample reads idle at up 0.0, then silent
  panel_open: run(mute.concat([mon("idle", 0), mon("silent", 0.1), mon("silent", 1)])),
  // page analyser restarts three times (switch device and back), each one warms up with "idle" first
  pages3: run(mute.concat([mon("idle", 0), mon("silent", 0.2), mon("idle", 0), mon("silent", 0.3), mon("idle", 0.1), mon("silent", 2)])),
  // same state re-read by a second writer
  reread: run(mute.concat([probe("silent"), mon("silent", 3), probe("silent")])),
  unmute_mute: run(mute.concat([probe("live"), probe("silent")])),
  // stream stale (writer handoff gap > 4 s), then the same mute again: no new event
  stale_same: run(mute.concat(["stale", probe("silent")])),
  // stale, live, then a new mute: a real event
  stale_live_mute: run(mute.concat(["stale", probe("live"), probe("silent")])),
  pc_mute: run([probe("live"), Object.assign(probe("live"), { alsa: { on: false } })]),
}))
