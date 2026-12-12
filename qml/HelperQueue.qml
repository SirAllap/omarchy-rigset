import QtQuick

// The one way a page runs a helper: hq.run(["read"], function(r) { ... }).
// r is the helper's JSON answer ({ok, ..., error, code}); a missing answer or a timeout comes back as {ok:false, code}.
// Queues on the same helper share one lane (HelperLanes), so no two requests reach a device at once.
Item {
  id: hq
  property string helper: ""          // full path, from Th.helper("name")
  property var prefix: []             // args put before every request (e.g. ["apps"])
  property int timeout: 60000
  property var jobs: []               // mine, queued or running: { args }
  readonly property bool busy: jobs.length > 0

  // opts.tag + opts.unique: drop the request when the same tag is already waiting or running
  function run(args, done, opts) {
    const a = prefix.concat(args.map(String))
    const job = { args: a }
    const o = Object.assign({ timeout: timeout }, opts || {})
    const ok = HelperLanes.run(helper, a, function(r) {
      hq.jobs = hq.jobs.filter(j => j !== job)
      if (done) done(r)
    }, o)
    if (ok) hq.jobs = hq.jobs.concat([job])
    return ok
  }
}
