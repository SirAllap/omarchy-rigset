"""PRO X page: stage marker, chip and knob come only from the device read, never from a remembered stage.

Fake mouse: slot default-stage byte says stage 4 (2400), the mouse runs 1500 (stage 3). The page must show stage index 2 / dpi 1500."""
import json
import shutil
import unittest

import test_prox_optimistic as base

INIT = {"cur": 1, "dpi": 1500, "rate": 1, "slots": [{"rate": 1, "stage": 3, "shift": 0, "dpi": [400, 800, 1500, 2400, 6400], "buttons": []} for _ in range(4)]}
SEQ = '''import QtQuick
import Quickshell
ShellRoot { Component.onCompleted: {
  var c = Qt.createComponent("qml/Store.qml")
  var st = c.createObject(null, {})
  var n = 0
  var clk = Qt.createQmlObject('import QtQuick; Timer { interval: 100; repeat: true; running: true }', st)
  clk.triggered.connect(function() {
    n++
    if (n === 1) st.refresh()
    if (n === 10) { st.wantRead = true; st.pump() }
    if (n === 20) { console.log("RESULT stage=" + st.stage + " dpi=" + st.dpi + " shown=" + st.stages[st.stage]); Qt.quit() }
  })
} }
'''


@unittest.skipUnless(shutil.which("quickshell"), "quickshell missing")
class StageFromDevice(unittest.TestCase):
    def test_marker_follows_device(self):
        old_q, old_f = base.QML, base.FAKE
        base.QML = SEQ
        base.FAKE = old_f.replace('except Exception: return {', 'except Exception: return json.loads(os.environ["FAKE_INIT"]) if os.environ.get("FAKE_INIT") else {', 1)
        try:
            lines, raw = base.run_scenario(fake_ms="50", extra_env={"FAKE_INIT": json.dumps(INIT)})
        finally:
            base.QML, base.FAKE = old_q, old_f
        self.assertIn("stage=2 dpi=1500 shown=1500", lines, raw[-1200:])


if __name__ == "__main__":
    unittest.main()
