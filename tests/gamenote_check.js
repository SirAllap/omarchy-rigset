// Drives js/gamenote.js through the cases of the one game notification: node tests/gamenote_check.js -> JSON
const fs = require('fs'), path = require('path')
const src = fs.readFileSync(path.join(__dirname, '..', 'js', 'gamenote.js'), 'utf8').replace('.pragma library', '')
const G = new Function(src + ';return { create, onProx, onBc, ready, take, pending }')()
const run = (f) => { const s = G.create(); G.onBc(s, { applied: false }); return f(s) }
const out = {
  enter_both: run(s => { G.onProx(s, true); G.onBc(s, { applied: true }); return G.take(s) }),
  leave_both: run(s => { G.onBc(s, { applied: true }); s.bc = null; G.onProx(s, false); G.onBc(s, { applied: false }); return G.take(s) }),
  only_prox: run(s => { G.onProx(s, true); return G.take(s) }),
  only_bc: run(s => { G.onBc(s, { applied: true }); return G.take(s) }),
  rainbow_failed: run(s => { G.onBc(s, { applied: true, lastError: "LED rainbow failed: x" }); return G.take(s) }),
  busy_holds: run(s => { G.onProx(s, true); G.onBc(s, { applied: false, busy: "on" }); return [G.ready(s), G.ready(s, true)] }),
  idle_ready: run(s => { G.onProx(s, true); return G.ready(s) }),
  nothing: run(s => G.ready(s)),
  baseline_is_silent: (() => { const s = G.create(); G.onBc(s, { applied: true }); return G.pending(s) })(),
  latest_focus_wins: run(s => { G.onProx(s, true); G.onBc(s, { applied: true }); G.onProx(s, false); G.onBc(s, { applied: false }); return G.take(s) }),
  cleared_after_take: run(s => { G.onProx(s, true); G.take(s); return G.pending(s) }),
  game_to_game_bc_unchanged: run(s => { G.onBc(s, { applied: true }); G.take(s); G.onBc(s, { applied: true, busy: "on" }); G.onBc(s, { applied: true }); return G.pending(s) }),
  translated: run(s => { G.onProx(s, true); return G.take(s, x => "<" + x + ">") }),
}
console.log(JSON.stringify(out))
