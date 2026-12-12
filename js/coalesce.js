.pragma library
// Write coalescing for live sliders: at most one write per `gap` ms, latest value wins.
// wait(now, last, gap, force) -> ms to hold the write back (0 = send now).
function wait(now, last, gap, force) {
  if (force || !(last > 0)) return 0
  return Math.max(0, gap - (now - last))
}
