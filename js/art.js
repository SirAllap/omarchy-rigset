.pragma library

// Seeded helpers for the profile art (deterministic, so rest frames never change).
function rng(seed) {
  let s = seed
  return function() { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646 }
}

function stars(n, seed) {
  const r = rng(seed)
  const out = []
  for (let i = 0; i < n; i++) out.push([r() * 500, r() * 380, 1 + r() * 1.8, 0.25 + r() * 0.5])
  return out
}

// SVG path of the precision ticks (minor or major), centre (cx, cy)
function ticks(cx, cy, major) {
  let d = ""
  for (let a = 0; a < 360; a += 5) {
    const isMajor = a % 30 === 0
    if (isMajor !== major) continue
    const r0 = 200, r1 = isMajor ? 218 : 208, rad = a * Math.PI / 180
    d += "M" + (cx + Math.cos(rad) * r0).toFixed(2) + " " + (cy + Math.sin(rad) * r0).toFixed(2) +
         "L" + (cx + Math.cos(rad) * r1).toFixed(2) + " " + (cy + Math.sin(rad) * r1).toFixed(2)
  }
  return d
}

function grid(cx) {
  let d = ""
  for (let i = -14; i <= 14; i++) {
    const x0 = cx + i * 70 * 4 / 134, x1 = cx + i * 70 * 122 / 134
    d += "M" + x0.toFixed(1) + " 630L" + x1.toFixed(1) + " 748"
  }
  for (let j = 0; j < 7; j++) {
    const y = 630 + Math.pow(j / 6, 1.7) * 118
    d += "M0 " + y.toFixed(1) + "L1128 " + y.toFixed(1)
  }
  return d
}

// Midpoint-displaced bolt as an array of {x, y}
function bolt(x0, y0, x1, y1, seed) {
  const r = rng(seed)
  const pts = [{ x: x0, y: y0 }]
  function sub(a, b, off, d) {
    if (d === 0) { pts.push(b); return }
    const m = { x: (a.x + b.x) / 2 + (r() - 0.5) * off, y: (a.y + b.y) / 2 + (r() - 0.5) * off * 0.4 }
    sub(a, m, off / 2, d - 1)
    sub(m, b, off / 2, d - 1)
  }
  sub({ x: x0, y: y0 }, { x: x1, y: y1 }, Math.hypot(x1 - x0, y1 - y0) * 0.35, 5)
  return pts
}
