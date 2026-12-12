.pragma library
// The ONE write flow of the control kit (qml/Kit*.qml), whatever the device. It drives the page's ApplyState:
//   idle -> applying (at the click) -> saved (the device answered ok; fades by itself) | failed (red + Retry, ap.retry(key) runs it again)
// write(value, done): the page's function. It returns true when it took the write, false when it refused it (nothing happens: the mark clears).
// It calls done(ok, message) when the device answered. No device name lives here.
function send(ap, key, write, value) {
  var again = function () { send(ap, key, write, value) }
  ap.begin(key, again)
  var taken = write(value, function (ok, msg) { if (ok) ap.ok(key); else ap.fail(key, msg) })
  if (taken === false) { ap.clear(key); return false }
  return true
}
