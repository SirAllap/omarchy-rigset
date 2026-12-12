// Runs js/bento.js autoSizes for 1..40 tiles (0..2 keyboards): no hole, fast, deterministic. Prints BAD lines.
const fs = require('fs'), path = require('path')
const src = fs.readFileSync(path.join(__dirname, '..', 'js', 'bento.js'), 'utf8').replace('.pragma library', '')
const B = new Function(src + ';return { autoSizes, pack, SPAN, parse, serialize }')()
let bad = 0
for (let n = 1; n <= 40; n++) for (const kbs of [0, 1, 2]) {
  const items = [...Array(n)].map((_, i) => ({ id: 't' + i, kb: i >= 1 && i <= kbs }))
  const t = Date.now()
  const s = B.autoSizes(items, 4, 3)
  const again = B.autoSizes(items, 4, 3)
  const p = B.pack(items.map(i => i.id), s, 4)
  let cells = 0
  for (const i of items) { const q = B.SPAN[s[i.id]]; cells += q[0] * q[1] }
  const kbBad = items.some(i => i.kb && (s[i.id] === 'S' || s[i.id] === 'T'))
  if (cells !== p.rows * 4 || kbBad || Date.now() - t > 300 || JSON.stringify(s) !== JSON.stringify(again)) { bad++; console.log('BAD', n, kbs, cells, p.rows, Date.now() - t) }
  if (process.argv[2] && kbs === 0 && n <= 14) console.log(n, items.map(i => s[i.id]).join(''), p.rows)
}
const lay = B.parse(B.serialize({ order: [], sizes: {}, hidden: [], auto: false }))
if (lay.auto !== false || B.parse('{}').auto !== true) { bad++; console.log('BAD auto flag') }
console.log('bad', bad)
process.exit(bad ? 1 : 0)
