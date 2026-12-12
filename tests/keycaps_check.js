// Cap legend rules over every keyboard drawing: node tests/keycaps_check.js
const fs = require('fs'), path = require('path'), assert = require('assert')
const root = path.join(__dirname, '..')
const src = fs.readFileSync(path.join(root, 'js', 'keycaps.js'), 'utf8').replace('.pragma library', '')
const K = new Function(src + ';return { full, unit, isoEnter }')()
assert.strictEqual(K.full("Ent"), "Enter"); assert.strictEqual(K.full("Q"), "Q"); assert.strictEqual(K.full("toString"), "toString")
assert.strictEqual(K.full("Sup"), "Super"); assert.strictEqual(K.full("LGui"), "Super"); assert.strictEqual(K.full("RGui"), "Super")
const iso = {}
for (const art of ["q3", "mxkeys", "bcorne"]) {
  const keys = JSON.parse(fs.readFileSync(path.join(root, 'assets', 'art', art + '.keys.json'), 'utf8')).keys
  const u = K.unit(keys)
  iso[art] = keys.filter(k => K.isoEnter(k, u)).map(k => k.id)
}
assert.deepStrictEqual(iso, { q3: ["2,13"], mxkeys: ["return"], bcorne: [] })
console.log("keycaps_check: ok")
