"""Render, offscreen, fake helpers only (no device, no clipboard, no settings file of the user):
  settings : the Rigset Settings page with its gear in the top bar
  card     : the New device card with its "Request support" button
Usage: python3 -I tests/render_settings.py settings|card|e2e|lang OUT.png      Prints RESULT lines (the tests read them)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import json, os, re, shutil, subprocess, sys, tempfile, threading

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"

STUB = r'''#!/usr/bin/env python3
import json, os, sys
S = os.environ["STUB_DIR"]
def st():
    try: return json.load(open(S + "/st.json"))
    except Exception: return {"copied": False, "newdev": True, "language": "", "ignored": [{"id": "i1", "name": "Orbit Buds Pro"}, {"id": "i2", "name": "Acme Dock 9 Headset With A Very Long Name"}, {"id": "i3", "name": "Orbit Pad"}]}
def save(d): json.dump(d, open(S + "/st.json", "w"))
a = sys.argv[1:]; d = st(); c = a[0] if a else ""
if c == "newdev":
    print(json.dumps({"ok": True, "issue_url": "https://example.org/acme/rigset/issues/new", "newdev": d["newdev"], "registered": [], "ignored": d["ignored"],
        "devices": [{"id": "d1", "name": "Acme Buds X2", "kind": "headphones", "link": "bluetooth", "offer": True}]}))
elif c == "newdev-request":
    print(json.dumps({"ok": True, "url": "https://example.org/acme/rigset/issues/new"}))
elif c == "prefs":
    print(json.dumps({"ok": True, "prefs": {"newdev": d["newdev"], "language": d["language"]}, "ignored": d["ignored"]}))
elif c == "prefs-set" and ((a[1] == "newdev" and a[2] not in ("on", "off")) or (a[1] == "language" and a[2] not in ("auto", "en", "es")) or a[1] not in ("newdev", "language")):
    print(json.dumps({"ok": False, "error": "The request was not valid"}))   # same refusals as helpers/prefs.py
elif c == "prefs-set":
    d[a[1]] = (a[2] == "on") if a[1] == "newdev" else ("" if a[2] == "auto" else a[2]); save(d)
    print(json.dumps({"ok": True, "prefs": {"newdev": d["newdev"], "language": d["language"]}}))
elif c == "newdev-unignore":
    d["ignored"] = [x for x in d["ignored"] if x["id"] != a[1]]; save(d); print(json.dumps({"ok": True}))
else:
    print(json.dumps({"ok": False, "error": "fake helper"}))
'''

HEAD = r'''
import QtQuick
import QtQuick.Window
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var win: null
  property var card: null
  function find(it, name) { if (it.objectName === name) return it; for (var i = 0; i < it.children.length; i++) { var r = find(it.children[i], name); if (r) return r } return null }
  function vis(it) { for (var a = it; a; a = a.parent) if (!a.visible) return false; return true }
  function shot(out, then) { win.contentItem.grabToImage(function(r) { console.log("RESULT saved=" + r.saveToFile(out)); then() }) }
'''

SETTINGS = HEAD + r'''
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick.Window; Window { width: 1128; height: 804; visible: true; color: "#14151c" }', sr, "w")
    var bg = Qt.createQmlObject('import QtQuick; import "qml"; Rectangle { width: 1128; height: 804; color: Th.bg1 }', win.contentItem, "a")
    var rc = Qt.createComponent("qml/DevRail.qml")
    if (rc.status !== 1) { console.log("RESULT load " + rc.errorString()); Qt.quit(); return }
    rc.createObject(bg, { devs: [{ id: "m", kind: "mouse", short: "Orbit Mouse", name: "Orbit Mouse" }], cur: "settings", st: ({}), z: 2, width: 1128 })
    var pc = Qt.createComponent("qml/SettingsPage.qml")
    if (pc.status !== 1) { console.log("RESULT load " + pc.errorString()); Qt.quit(); return }
    var p = pc.createObject(bg, { y: 56, active: true })
    t1.start()
  }
  Timer { id: t1; interval: 1200; onTriggered: {
    var kids = sr.win.contentItem.children[0].children
    console.log("RESULT gear=" + (sr.find(sr.win.contentItem, "gearButton") !== null))
    sr.shot("@OUT@", function() { console.log("RESULT DONE"); Qt.quit() }) } }
}
'''

CARD = HEAD + r'''
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick.Window; Window { width: 340; height: 300; visible: true; color: "#15151a" }', sr, "w")
    var cc = Qt.createComponent("qml/NewDevCard.qml")
    if (cc.status !== 1) { console.log("RESULT load " + cc.errorString()); Qt.quit(); return }
    card = cc.createObject(win.contentItem, { x: 10, y: 10, width: 261, height: 270, active: true })
    t0.start()
  }
  Timer { id: t0; interval: 900; onTriggered: {
    var b = find(card, "requestBtn")
    console.log("RESULT request visible=" + (b !== null && vis(b)) + " text=" + (b ? b.text.replace(/ /g, "_") : "none") + " old=" + (find(card, "wireBtn") !== null || find(card, "copyBtn") !== null))
    sr.shot("@OUT@", function() { console.log("RESULT DONE"); Qt.quit() }) } }
}
'''


E2E = HEAD + r'''
  property var pg: null
  property int step: 0
  function walk(it, fn) { if (fn(it)) return it; for (var i = 0; i < it.children.length; i++) { var r = walk(it.children[i], fn); if (r) return r } return null }
  function inner(row, sig) { return walk(row, function(x) { return x !== row && typeof x[sig] === "function" }) }
  function snap(tag) { console.log("RESULT " + tag + " ignored=" + pg.ignored.length + " newdev=" + pg.prefs.newdev + " lang=[" + pg.prefs.language + "] Th.lang=[" + Th.lang + "] title=" + Th.t("Settings") + " auto=" + (pg.prefs.autostart === undefined ? "gone" : "present")) }
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick.Window; Window { width: 1128; height: 804; visible: true; color: "#14151c" }', sr, "w")
    var bg = Qt.createQmlObject('import QtQuick; import "qml"; Rectangle { width: 1128; height: 804; color: Th.bg1 }', win.contentItem, "a")
    var pc = Qt.createComponent("qml/SettingsPage.qml")
    if (pc.status !== 1) { console.log("RESULT load " + pc.errorString()); Qt.quit(); return }
    pg = pc.createObject(bg, { y: 0, active: true })
    tk.start()
  }
  Timer { id: tk; interval: 2500; repeat: true; onTriggered: {
    var n = sr.step++
    if (n === 0) { sr.snap("start"); console.log("RESULT sections startrow=" + (sr.find(sr.pg, "newdevRow") !== null) + " langrow=" + (sr.find(sr.pg, "langRow") !== null) + " sessionText=" + (sr.walk(sr.pg, function(x) { return x.text !== undefined && /session/i.test(String(x.text)) }) !== null)); sr.find(sr.pg, "showAgain").clicked() }
    else if (n === 1) { sr.snap("showAgain"); sr.inner(sr.find(sr.pg, "newdevRow"), "toggled").toggled() }
    else if (n === 2) { sr.snap("newdevOff"); sr.inner(sr.find(sr.pg, "newdevRow"), "toggled").toggled() }
    else if (n === 3) { sr.snap("newdevOn"); sr.inner(sr.find(sr.pg, "langRow"), "picked").picked(2) }
    else if (n === 4) { sr.snap("langEs"); sr.inner(sr.find(sr.pg, "langRow"), "picked").picked(1) }
    else if (n === 5) { sr.snap("langEn"); sr.inner(sr.find(sr.pg, "langRow"), "picked").picked(0) }
    else if (n === 6) { sr.snap("langAuto"); sr.pg.read() }
    else { sr.snap("reread"); console.log("RESULT DONE"); Qt.quit() } } }
}
'''

LANG = HEAD + r'''
  property var pg: null
  function texts(it, acc) { if (it.text !== undefined && it.visible && String(it.text) !== "") acc.push(String(it.text)); for (var i = 0; i < it.children.length; i++) texts(it.children[i], acc); return acc }
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick.Window; Window { width: 700; height: 420; visible: true; color: "#14151c" }', sr, "w")
    var bg = Qt.createQmlObject('import QtQuick; import "qml"; Rectangle { width: 700; height: 420; color: Th.bg1 }', win.contentItem, "a")
    var pc = Qt.createComponent("qml/SettingsPage.qml")
    if (pc.status !== 1) { console.log("RESULT load " + pc.errorString()); Qt.quit(); return }
    pg = pc.createObject(bg, { y: 0, active: true })
    Th.lang = "en"
    t1.start()
  }
  Timer { id: t1; interval: 1000; onTriggered: { console.log("RESULT en texts=" + JSON.stringify(sr.texts(sr.pg, []))); sr.shot("@OUT@.en.png", function() { Th.lang = "es"; t2.start() }) } }
  Timer { id: t2; interval: 1000; onTriggered: { console.log("RESULT es texts=" + JSON.stringify(sr.texts(sr.pg, []))); sr.shot("@OUT@.es.png", function() { console.log("RESULT DONE"); Qt.quit() }) } }
}
'''


def run(mode, out):
    out = os.path.abspath(out)
    d = tempfile.mkdtemp(prefix="rs-settings.", dir="/dev/shm")
    lines = []
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("js", "assets", "shaders", "i18n"):
            if os.path.exists(os.path.join(ROOT, x)):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        shutil.copytree(os.path.join(ROOT, "qml"), os.path.join(d, "qml"))
        os.mkdir(os.path.join(d, "helpers"))
        for f in os.listdir(os.path.join(ROOT, "helpers")):      # every helper is a stub: nothing reaches a device
            if os.path.isfile(os.path.join(ROOT, "helpers", f)):
                p = os.path.join(d, "helpers", f)
                with open(p, "w") as fh:
                    fh.write(STUB)
                os.chmod(p, 0o755)
        with open(os.path.join(d, "qml", "DevicePhoto.qml"), "w") as fh:
            fh.write("import QtQuick\nItem { property url source\n property real tone: 0\n property bool blend: true\n property color tint: \"transparent\"\n property int fillMode: Image.PreserveAspectFit\n property bool asynchronous: false\n property int sourceWidth: 0\n property int sourceHeight: 0\n default property alias content: over.data\n Item { id: over; anchors.fill: parent } }\n")
        os.mkdir(os.path.join(d, "stub"))
        with open(os.path.join(d, "shell.qml"), "w") as fh:
            fh.write({"settings": SETTINGS, "card": CARD, "e2e": E2E, "lang": LANG}[mode].replace("@OUT@", out))
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"), STUB_DIR=os.path.join(d, "stub"))
        os.makedirs(env["HOME"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(120, proc.kill); t.start()
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw).rstrip()
                if "RESULT " in l or "ReferenceError" in l or "TypeError" in l:
                    lines.append(l)
                if "RESULT DONE" in l:
                    break
        finally:
            t.cancel(); proc.kill(); proc.wait()
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return lines
