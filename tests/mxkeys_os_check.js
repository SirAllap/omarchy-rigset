// Loads js/mxkeys.js and asserts the Mac / Windows legends: node tests/mxkeys_os_check.js
const fs = require('fs'), path = require('path'), assert = require('assert')
const src = fs.readFileSync(path.join(__dirname, '..', 'js', 'mxkeys.js'), 'utf8').replace('.pragma library', '')
const M = new Function(src + ';return { legendFor }')()
const eq = (a, b) => assert.strictEqual(a, b)
eq(M.legendFor("lopt", "mac"), "opt"); eq(M.legendFor("lcmd", "mac"), "cmd"); eq(M.legendFor("lctrl", "mac"), "ctrl")
eq(M.legendFor("lopt", ""), "opt")   // no read: Mac legends, as before
eq(M.legendFor("lopt", "windows"), "Super"); eq(M.legendFor("lcmd", "windows"), "alt"); eq(M.legendFor("rcmd", "windows"), "alt gr"); eq(M.legendFor("lctrl", "windows"), "ctrl")
eq(M.legendFor("kq", "windows"), "Q"); eq(M.legendFor("nope", "windows"), "")
// top row follows the Fn inversion read from the keyboard
eq(M.legendFor("bt1", "mac", false), "F1\nBT1"); eq(M.legendFor("play", "mac", false), "F10\nPlay"); eq(M.legendFor("vdn", "mac", false), "F12\nV-")
eq(M.legendFor("bt1", "mac", true), "BT1\nF1"); eq(M.legendFor("dict", "windows", true), "Dict\nF6")
eq(M.legendFor("bt1", "mac", null), "BT1"); eq(M.legendFor("bt1", "mac"), "BT1")   // not read: media label only
for (const f of [true, false, null]) { eq(M.legendFor("esc", "mac", f), "esc"); eq(M.legendFor("tr", "mac", f), "Moon"); eq(M.legendFor("vup", "mac", f), "V+"); eq(M.legendFor("kq", "mac", f), "Q") }
console.log("mxkeys_os_check: ok")
