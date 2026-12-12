.pragma library

// Pure helpers of the All screen: grid packing, drop target, saved layout.
// Sizes: S 1x1, W 2x1, T 1x2, L 2x2, F full row (4x1) cells.
var SPAN = { S: [1, 1], W: [2, 1], T: [1, 2], L: [2, 2], F: [4, 1] }

// First fit, row by row. ids in order; returns { pos: { id: {c, r, w, h} }, rows }.
function pack(ids, sizes, cols, canGrow) {
  var occ = []
  var pos = {}
  var rows = 0
  function free(x, y, w, h) {
    for (var j = y; j < y + h; j++) for (var i = x; i < x + w; i++) if (occ[j] && occ[j][i]) return false
    return true
  }
  for (var n = 0; n < ids.length; n++) {
    var id = ids[n]
    var s = SPAN[sizes[id]] || SPAN.S
    var w = Math.min(s[0], cols), h = s[1]
    var done = false
    for (var y = 0; !done; y++) {
      for (var x = 0; x + w <= cols && !done; x++) {
        if (!free(x, y, w, h)) continue
        for (var j = y; j < y + h; j++) { if (!occ[j]) occ[j] = []; for (var i = x; i < x + w; i++) occ[j][i] = true }
        pos[id] = { c: x, r: y, w: w, h: h }
        rows = Math.max(rows, y + h)
        done = true
      }
    }
  }
  // a hole that no later tile could take (a row with one free cell and only wide tiles left) reads as a
  // broken layout: let a width-adaptive tile (canGrow) on its left grow into it. Edit mode passes no canGrow,
  // so the saved sizes stay what the user picked.
  if (canGrow) {
    for (var m = 0; m < ids.length; m++) {
      var p = pos[ids[m]]
      if (!p || !canGrow(ids[m])) continue
      while (p.c + p.w < cols && p.r + p.h <= rows && free(p.c + p.w, p.r, 1, p.h)) {
        for (var q = p.r; q < p.r + p.h; q++) occ[q][p.c + p.w] = true
        p.w++
      }
    }
  }
  return { pos: pos, rows: rows }
}

// ---- Auto layout
// items: [{ id, kb }] in priority order (the first one is the hero). Picks every tile's size so the
// first-fit pack of `pack()` leaves no hole: 3 rows (the panel height) when the tiles can fill them, more
// rows (the panel scrolls) when there are many. Pure and deterministic: same items, same sizes.
// Search order prefers: hero Large, the rest Tall / Wide / Small before Large / Full. Keyboards never S or T.
var AUTO_HERO = ["L", "F", "W", "T", "S"]
var AUTO_REST = ["T", "W", "S", "L", "F"]

function autoSizes(items, cols, rows) {
  var n = items.length
  var out = {}
  if (!n) return out
  var tries = []
  if (n > rows * cols) { for (var a = Math.ceil(n / cols); a < Math.ceil(n / cols) + 4; a++) tries.push(a) }
  else { for (var b = rows; b >= 1; b--) tries.push(b); for (var c = rows + 1; c <= rows + 3; c++) tries.push(c) }
  var budget
  for (var t = 0; t < tries.length; t++) {
    var R = tries[t]
    budget = 40000
    var occ = [], pick = []
    for (var y = 0; y < R; y++) { occ.push([]); for (var x = 0; x < cols; x++) occ[y].push(false) }
    var ok = (function dfs(i, left) {
      if (i === n) return left === 0
      if (budget-- <= 0) return false
      var rest = n - i - 1
      var pref = i === 0 ? AUTO_HERO : AUTO_REST
      for (var k = 0; k < pref.length; k++) {
        var key = pref[k]
        if (items[i].kb && (key === "S" || key === "T")) continue
        var sp = SPAN[key], w = Math.min(sp[0], cols), h = sp[1], area = w * h
        if (left - area < rest || left - area > rest * 4) continue
        var at = null
        for (var yy = 0; yy + h <= R && !at; yy++) for (var xx = 0; xx + w <= cols && !at; xx++) {
          var fits = true
          for (var j = yy; j < yy + h && fits; j++) for (var q = xx; q < xx + w; q++) if (occ[j][q]) { fits = false; break }
          if (fits) at = [xx, yy]
        }
        if (!at) continue
        for (var j2 = at[1]; j2 < at[1] + h; j2++) for (var q2 = at[0]; q2 < at[0] + w; q2++) occ[j2][q2] = true
        pick[i] = key
        var r = dfs(i + 1, left - area)
        for (var j3 = at[1]; j3 < at[1] + h; j3++) for (var q3 = at[0]; q3 < at[0] + w; q3++) occ[j3][q3] = false
        if (r) return true
      }
      return false
    })(0, R * cols)
    if (ok) { for (var m = 0; m < n; m++) out[items[m].id] = pick[m]; return out }
  }
  // no exact fit (very odd mix): every tile Small, a keyboard Wide; pack()'s canGrow closes the last row
  for (var z = 0; z < n; z++) out[items[z].id] = items[z].kb ? "W" : "S"
  return out
}

// pixel rect of a cell span
function rect(p, cw, ch, gap) {
  return { x: p.c * (cw + gap), y: p.r * (ch + gap), w: p.w * cw + (p.w - 1) * gap, h: p.h * ch + (p.h - 1) * gap }
}

// Order of ids with dragId inserted where the packed tile lands nearest the pointer (px, py, grid pixels).
// cur = the order of the previous call; a small bonus for it stops flicker between equal slots.
function dropOrder(ids, dragId, sizes, cols, cw, ch, gap, px, py, cur) {
  var rest = ids.filter(function(x) { return x !== dragId })
  var best = null, bd = 1e18
  for (var i = 0; i <= rest.length; i++) {
    var arr = rest.slice()
    arr.splice(i, 0, dragId)
    var r = rect(pack(arr, sizes, cols).pos[dragId], cw, ch, gap)
    var dx = r.x + r.w / 2 - px, dy = r.y + r.h / 2 - py
    var d = dx * dx + dy * dy
    if (cur && cur.indexOf(dragId) === i) d -= 900
    if (d < bd) { bd = d; best = arr }
  }
  return best
}

// Saved order of every id ever seen, with the present ones in their new order. Absent ids stay
// right after the id that preceded them, so a device that comes back finds its place.
function mergeOrder(old, present) {
  var out = present.slice()
  for (var i = 0; i < old.length; i++) {
    var id = old[i]
    if (out.indexOf(id) >= 0) continue
    var prev = i > 0 ? old[i - 1] : null
    var at = prev === null ? 0 : out.indexOf(prev) + 1
    out.splice(at, 0, id)
  }
  return out
}

function parse(text) {
  var lay = { order: [], sizes: {}, hidden: [], auto: true }
  try {
    var d = JSON.parse(text)
    if (d.auto === false) lay.auto = false
    if (Array.isArray(d.order)) lay.order = d.order.filter(function(x) { return typeof x === "string" })
    if (Array.isArray(d.hidden)) lay.hidden = d.hidden.filter(function(x) { return typeof x === "string" })
    if (d.sizes && typeof d.sizes === "object") for (var k in d.sizes) if (SPAN[d.sizes[k]]) lay.sizes[k] = d.sizes[k]
  } catch (e) { }
  return lay
}

function serialize(lay) { return JSON.stringify({ v: 1, auto: lay.auto !== false, order: lay.order, sizes: lay.sizes, hidden: lay.hidden }, null, 1) + "\n" }
