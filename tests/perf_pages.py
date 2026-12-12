#!/usr/bin/env python3
"""Manual tool: creation time and memory of every device page, offscreen quickshell (its own instance, never the live shell).
Usage: tests/perf_pages.py [--all]
Default: create, then destroy, one page at a time (what a lazy panel costs per switch).
--all: keep every page alive at once (what the old panel built at open).
Prints one line per page: ms to create, ms the synchronous part of switching to it (active=true) takes."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import json, os, re, subprocess, sys, tempfile, time

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
PAGES = [("Q3Page", {"e": {"id": "q3", "name": "Keychron Q3", "kind": "keyboard"}}),
         ("YetiPage", {"e": {"id": "yeti", "name": "Yeti Nano", "kind": "mic"}}),
         ("Xm4Page", {"e": {"id": "xm4", "name": "WH-1000XM4", "kind": "headphones", "address": "00:11:22:33:44:55"}}),
         ("Atm50Page", {"e": {"id": "atm", "name": "LE_ATH-M50xBT2", "kind": "headphones", "address": "00:11:22:33:44:56"}}),
         ("MonitorPage", {"e": {"id": "mon", "name": "MPG 321UX", "kind": "monitor"}}),
         ("SettingsPage", {}), ("SystemAudioPage", {}),
         ("HuaweiFreeBudsProPage", {"e": {"id": "huawei-freebuds-pro", "name": "FreeBuds Pro", "kind": "headphones"}}),
         ("Dh747BcornePage", {"e": {"id": "dh747-bcorne", "name": "DH747 BCORNE", "kind": "keyboard"}}),
         ("DevRoute", {"e": {"id": "m", "name": "MX Master 3", "kind": "mouse", "link": "bluetooth"}}),
         ("CardView", {})]

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var pages: @@PAGES@@
  property bool all: @@ALL@@
  Component.onCompleted: {
    var host = Qt.createQmlObject('import QtQuick; Item { width: 1128; height: 748 }', sr, "host")
    for (var p of pages) {
      var t0 = Date.now()
      var c = Qt.createComponent("qml/" + p[0] + ".qml", Component.PreferSynchronous)
      if (c.status !== 1) { console.log("RESULT " + p[0] + " status=" + c.status + " " + c.errorString()); continue }
      var o = c.createObject(host, p[1])
      var ms = Date.now() - t0
      var t1 = Date.now(); var sw = -1
      if (o && o.active !== undefined) { o.active = true; sw = Date.now() - t1; o.active = false }
      console.log("RESULT " + p[0] + " create_ms=" + ms + " activate_ms=" + sw)
      if (!all && o) o.destroy()
    }
    Qt.callLater(function() { Qt.quit() })
  }
}
'''


def main():
    d = tempfile.mkdtemp(prefix="qml-perf.", dir="/dev/shm")
    for x in ("Commons", "Ui", "services"):
        os.symlink(f"{SHELL}/{x}", f"{d}/{x}")
    os.symlink(f"{ROOT}/qml", f"{d}/qml")
    os.symlink(f"{ROOT}/js", f"{d}/js")
    os.symlink(f"{ROOT}/assets", f"{d}/assets")
    open(f"{d}/shell.qml", "w").write(QML.replace("@@PAGES@@", json.dumps(PAGES)).replace("@@ALL@@", "true" if "--all" in sys.argv else "false"))
    pr = subprocess.Popen(["quickshell", "-p", f"{d}/shell.qml"], env=qs_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    peak = 0
    while pr.poll() is None:
        try:
            peak = max(peak, int(re.search(r"VmRSS:\s+(\d+)", open(f"/proc/{pr.pid}/status").read()).group(1)) // 1024)
        except (OSError, AttributeError):
            pass
        time.sleep(0.05)
    out = re.sub(r"\x1b\[[0-9;]*m", "", pr.stdout.read()) + f"\nRESULT peak_rss_mb={peak}"
    print("\n".join(l.split("RESULT ", 1)[1] for l in out.splitlines() if "RESULT " in l))


main()
