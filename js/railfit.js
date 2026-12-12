.pragma library

// How the device tab strip fits the room left of the speaker and gear buttons.
// items: [{ sep, full, compact }] (the selected tab has compact == full: it always keeps its name).
// Returns { compact, scroll, total }: compact = non-selected tabs drop to icon only; scroll = still too wide.
function total(items, spacing, key) {
  let w = 0
  for (let i = 0; i < items.length; i++) w += items[i][key] + (i ? spacing : 0)
  return w
}
function fit(items, spacing, avail) {
  const full = total(items, spacing, "full")
  if (full <= avail) return { compact: false, scroll: false, total: full }
  const c = total(items, spacing, "compact")
  return { compact: true, scroll: c > avail, total: c }
}
