// Loads js/vialkeys.js and asserts known codes from a real Vial keyboard: node tests/vialkeys_check.js
const fs = require('fs'), path = require('path'), assert = require('assert')
const src = fs.readFileSync(path.join(__dirname, '..', 'js', 'vialkeys.js'), 'utf8').replace('.pragma library', '')
const V = new Function(src + ';return { describe, isBlocked, cats, search, modTap, layerTap, modded, MODS }')()
const d = V.describe
let n = 0
const eq = function (a, b, m) { assert.strictEqual(a, b, m); n++ }
eq(d(0x0029).s, "Esc"); eq(d(0x0000).l, "None"); eq(d(0x0001).s, "▽")
eq(d(0x0004).s, "A"); eq(d(0x001E).s, "!\n1"); eq(d(0x003A).s, "F1"); eq(d(0x0073).s, "F24")
eq(d(0x2804).s, "LGui_T\nA"); eq(d(0x2416).s, "LAlt_T\nS"); eq(d(0x2107).s, "LCtl_T\nD"); eq(d(0x2209).s, "LSft_T\nF")
eq(d(0x4329).s, "LT 3\nEsc"); eq(d(0x412C).s, "LT 1\nSpace"); eq(d(0x422B).s, "LT 2\nTab")
eq(d(0x00A9).s, "Vol +"); eq(d(0x00AA).s, "Vol -"); eq(d(0x7820).s, "RGB\nToggle"); eq(d(0x7700).s, "M0"); eq(d(0x7705).s, "M5")
eq(d(0x00D9).l, "Mouse Wheel Up")
eq(d(0x0106).s, "C(C)"); eq(d(0x0106).l, "Ctrl+C"); eq(d(0x021E).s, "!")
eq(d(0x5223).s, "MO(3)"); eq(d(0x5701).s, "TD(1)"); eq(d(0x7C73).l, "Caps Word"); eq(d(0x7C79).l, "Repeat Key")
eq(d(0x7E40).s, "USER00"); eq(d(0x7F00 + 0xFF).s.slice(0, 2), "0x")
eq(V.isBlocked(0x7C00), true); eq(V.isBlocked(0x7C03), true); eq(V.isBlocked(0x7C04), true); eq(V.isBlocked(0x0004), false); eq(V.isBlocked(0x7C73), false)
eq(V.modTap(V.MODS.GUI, 0x04), 0x2804); eq(V.layerTap(3, 0x29), 0x4329); eq(V.modded(V.MODS.CTRL, 0x06), 0x0106)
const ids = V.cats.map(function (c) { return c.id }).join()
eq(ids, "basic,iso,layers,quantum,media,lighting,tapdance,macro,user")
V.cats.forEach(function (c) { c.codes.forEach(function (k) { assert.ok(!V.isBlocked(k), "blocked in " + c.id); assert.ok(d(k).s.slice(0, 2) !== "0x", "unnamed " + k.toString(16)); n++ }) })
assert.ok(V.search("vol").indexOf(0x00A9) >= 0); assert.ok(V.search("caps word").indexOf(0x7C73) >= 0); assert.deepStrictEqual(V.search("boot"), []); n += 3
console.log("vialkeys_check: " + n + " asserts ok")
