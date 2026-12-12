// Loads js/logivalid.js and prints what clean() does with good and bad reads: node tests/logivalid_check.js -> JSON
const fs = require('fs'), path = require('path')
const src = fs.readFileSync(path.join(__dirname, '..', 'js', 'logivalid.js'), 'utf8').replace('.pragma library', '')
const V = new Function(src + ';return { clean, okHosts, okBattery, revert }')()
const good = { ok: true, hosts: { count: 3, current: 1 }, battery: { pct: 100, level: "Full", next: 0, status: 0, charging: false, full: false } }
const keysGood = { ok: true, battery: { pct: 80, level: "Good", status: 0, charging: false, full: false } }
console.log(JSON.stringify({
  hostsOk: [V.okHosts({ count: 3, current: 0 }), V.okHosts({ count: 1, current: 0 }), V.okHosts({ count: 3, current: 2 })],
  hostsBad: [V.okHosts({ count: 8, current: 0 }), V.okHosts({ count: 0, current: 0 }), V.okHosts({ count: 3, current: 3 }), V.okHosts({ count: 3, current: -1 }), V.okHosts({ count: "3", current: 0 }), V.okHosts(null)],
  batOk: [V.okBattery(good.battery), V.okBattery(keysGood.battery), V.okBattery({ pct: 0, level: "Critical", next: 0 })],
  batBad: [V.okBattery({ pct: 101, level: "Full" }), V.okBattery({ pct: -1 }), V.okBattery({ pct: 1.5 }), V.okBattery({ pct: 100, level: "Low", next: 0 }), V.okBattery({ pct: 40, level: "Bogus" }), V.okBattery(null)],
  // bad hosts + bad battery on a later read: dropped, the page shows nothing for them (never the last good one)
  keepLast: V.clean(good, { ok: true, hosts: { count: 8, current: 5 }, battery: { pct: 100, level: "Low", next: 0 }, dpi: { cur: 1000 } }),
  // bad with nothing before: dropped, not shown
  dropFirst: V.clean({}, { ok: true, hosts: { count: 8, current: 5 }, battery: { pct: 300 } }),
  // good read replaces
  takeGood: V.clean(good, { ok: true, hosts: { count: 3, current: 2 }, battery: { pct: 50, level: "Normal", next: 0 } }),
  // failed write (no_device): the clicked patch is taken back; a group the helper did answer for is kept
  revert: [V.revert({ fn: { on: true }, dpi: { cur: 1 } }, { fn: { on: false }, dpi: { cur: 1 } }, { fn: { on: true } }, {}),
           V.revert({ fn: { on: true } }, { fn: { on: false } }, { fn: { on: true } }, { fn: { on: false } }),
           V.revert({ fn: { on: true } }, {}, { fn: { on: true } }, {})],
  // a group the device never had stays absent
  absent: Object.keys(V.clean(good, { ok: true, dpi: {} }))
}))
