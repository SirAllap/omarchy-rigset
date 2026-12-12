#!/usr/bin/env python3
"""Profiles page with no PRO X: the store's `after` is empty, so the 'Only if' toggle must still get a bool
(no "Unable to assign [undefined] to bool"). Runs ProfilesPage offscreen with a stub store."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, re, shutil, subprocess, tempfile, threading, unittest

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  function run() {
    const st = Qt.createQmlObject('import QtQuick; QtObject { property var after: ({}); property var windows: []; property var apps: []; property var profiles: []; property var ap: ({}); property var liveApp: ({}); property bool autoLive: false; property var autoPrev: ({}); property string cur: ""; property var ruleView: ({}); property var winIcons: ({}); function loadWindows() {} function selectProfile(i) {} function setApp() {} function setAfter(k, v) {} }', sr, "st")
    const win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 700; height: 600 }', sr, "win")
    const c = Qt.createComponent("qml/ProfilesPage.qml")
    if (c.status !== 1) { console.log("RESULT " + c.errorString()); Qt.quit(); return }
    c.createObject(win.contentItem, { st: st, active: true, after: true, width: 600, height: 560 })
    tm.start()
  }
  Timer { id: tm; interval: 800; onTriggered: { console.log("RESULT DONE"); Qt.quit() } }
  Component.onCompleted: run()
}
'''


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the omarchy shell is not installed")
class ProfilesNoProx(unittest.TestCase):
    def test_after_empty_gives_no_undefined_to_bool(self):
        d = tempfile.mkdtemp(prefix="profnp.", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
        try:
            for x in ("Commons", "Ui", "services"):
                os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
            for x in ("qml", "js", "assets", "shaders", "i18n", "helpers"):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
            with open(os.path.join(d, "shell.qml"), "w") as f:
                f.write(QML)
            env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
            proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            t = threading.Timer(60, proc.kill)
            t.start()
            done, bad = False, []
            try:
                for raw in proc.stdout:
                    l = re.sub(r"\x1b\[[0-9;]*m", "", raw).rstrip()
                    if "RESULT DONE" in l:
                        done = True
                        break
                    if "Unable to assign" in l or "RESULT " in l:
                        bad.append(l)
            finally:
                t.cancel()
                proc.kill()
                proc.wait()
            self.assertTrue(done, "page did not load: %s" % bad)
            self.assertEqual([b for b in bad if "Unable to assign" in b], [], "ProfilesPage binding warning")
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
