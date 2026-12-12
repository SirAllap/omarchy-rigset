#!/usr/bin/env python3
"""Benchmark: the whole plugin (BarWidget + panel) in its own offscreen quickshell, with fake devices and fake helpers.
Never touches a device or the live shell: private HOME / XDG dirs, every helper in the temp copy is a fake, and the
device scan reads a fixture. Usage: scripts/dev/bench.py [--idle SECONDS] [--json] . Exit 1 = a budget is broken.

Not real here: GPU/compositor (software offscreen), the real helpers' device I/O, Omarchy's layer-shell popup
(replaced by a plain window)."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
SHELL = "/usr/share/omarchy/shell"
SLOW_TIMER_MS = 10000  # a timer slower than this is a poll, not a tick: listed, not counted
BUDGETS = {"warm_ms": 100, "cold_ms": 250, "closed_idle_cpu_pct": 1.0, "closed_timers": 0,  # timers under SLOW_TIMER_MS
    "rss_growth_mb": 20}

BLOCK = 'I: Bus=%s Vendor=%s Product=%s Version=0111\nN: Name="%s"\nP: Phys=%s\nH: Handlers=%s\n'
SCAN = "\n@@@\n".join([
    BLOCK % ("0003", "3434", "0121", "Keychron Q3", "usb-1/input0", "kbd event1") + "\n"
    + BLOCK % ("0005", "046d", "b023", "MX Master 3", "aa:bb", "mouse0 event2"),
    "Audio\n Sources:\n  * 50. Blue Microphones Yeti Nano [vol: 1.00]\n Filters:\n",
    "",
    '{"devices":[{"name":"WH-1000XM4","address":"00:11:22:33:44:55","battery":70}]}',
    '{"devices":[{"id":"ath","name":"LE_ATH-M50xBT2","address":"00:11:22:33:44:56","battery":50}]}',
    '{"found":true,"model":"MPG321UX OLED","bus":1,"brightness":60,"usb":true}',
    "",
    '{"found":true,"address":"00:11:22:33:44:57","battery":80}',
    '{"devices":[]}',
    '{"found":true}',
])
# the Yeti's input node: without it the audio list has no mic to match
SCAN = SCAN.replace("\n@@@\n", "\n" + BLOCK % ("0003", "046d", "0ab7", "Blue Microphones Yeti Nano", "usb-2/input0", "kbd event3") + "\n@@@\n", 1)

FAKE_HELPER = '''#!/usr/bin/python3
import sys, time
if any(a in ("watch", "serve", "run", "guard", "monitor", "meter", "subscribe", "listen") for a in sys.argv[1:]):
    time.sleep(3600)
print('{"ok": true}')
'''

PANEL_STUB = '''import QtQuick
import Quickshell
// bench stand-in for the layer-shell popup: same contract (content built on first open and kept)
FloatingWindow {
  id: root
  property Item anchorItem: null
  property var owner: null
  property var bar: null
  property bool open: false
  property int margin: 0
  property int padding: 0
  property bool centerOnBar: false
  property var borderSpec: null
  property Item focusTarget: null
  property int contentWidth: 1130
  property int contentHeight: 806
  property Component content: null
  property bool requested: false
  readonly property Item loadedContent: loader.item
  function fittedContentWidth(w) { return w }
  function fittedContentHeight(h) { return h }
  visible: open
  implicitWidth: 1130
  implicitHeight: 806
  onOpenChanged: if (open) requested = true
  Loader { id: loader; width: 1130; height: 806; active: root.requested; sourceComponent: root.content }
}
'''

SHELL_QML = r'''
import QtQuick
import QtQuick.Window
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var bw: null
  property var panel: null
  property var popup: null
  property string shot: ""
  function mark(s) { console.log("MARK " + s) }
  function walk(o, seen, f) {
    if (!o || typeof o !== "object" || seen.indexOf(o) >= 0 || seen.length > 40000) return
    seen.push(o); f(o)
    var lists = [o.data, o.children]
    for (var l of lists) { var n = 0; try { n = l ? l.length : 0 } catch (e) { n = 0 } if (typeof n === "number") for (var i = 0; i < n; i++) walk(l[i], seen, f) }
    for (var k in o) { if (k === "parent" || k === "data" || k === "children") continue; var v; try { v = o[k] } catch (e) { continue }
      if (v && typeof v === "object" && /\(0x[0-9a-f]+/.test(String(v))) walk(v, seen, f) }
  }
  function timers() {
    var out = []
    var roots = [bw, FxState, Q3Theme, Dh747Theme, KbLayout, HelperLanes]
    try { for (var r of roots) walk(r, [sr], function(o) {
      var t = String(o)
      if (/^QQmlTimer/.test(t) && o.running) out.push(o.interval + (o.repeat ? "r" : "") + " in " + String(o.parent).split("(")[0])
      else if (/Animation|Animator/.test(t) && o.running === true) out.push("0 animation " + t.split("(")[0] + " in " + String(o.parent).split("(")[0] + " loops=" + o.loops)
    }) } catch (e) { out.push("walk failed: " + e) }
    return out
  }
  function after(ms, f) { var t = Qt.createQmlObject('import QtQuick; Timer {}', sr); t.interval = ms; t.triggered.connect(function() { t.destroy(); f() }); t.start() }
  // first frame = the next frame the window swaps after the change. done(ui, total): ui = polish + scene-graph sync (QML
  // work, the same on any GPU), total = until the frame is swapped (software raster here: an upper bound, not a GPU number)
  function frame(done) {
    var t0 = Date.now(), w = popup.loadedContent.Window.window, fired = false, ui = -1
    var s = function() { if (ui < 0) ui = Date.now() - t0 }
    var f = function() { if (fired) return; fired = true; w.afterSynchronizing.disconnect(s); w.frameSwapped.disconnect(f); var tg = Date.now(); popup.loadedContent.grabToImage(function(r) { if (sr.shot !== "") r.saveToFile(sr.shot); done(ui, Date.now() - t0, Date.now() - tg) }) }
    w.afterSynchronizing.connect(s); w.frameSwapped.connect(f)
    popup.loadedContent.update()
    after(3000, function() { if (!fired) { fired = true; w.afterSynchronizing.disconnect(s); w.frameSwapped.disconnect(f); done(-1, -1, -1) } })
  }
  function sweep(tag, ids, i, done) {
    if (i >= ids.length) { done(); return }
    var t0 = Date.now()
    panel.dev = ids[i]
    shot = "@@SHOTS@@" !== "" && tag === "cold" ? "@@SHOTS@@/" + ids[i] + ".png" : ""
    frame(function(ui, total, grab) { mark("FRAME " + tag + " " + ids[i] + " " + ui + " " + total + " " + grab); after(500, function() { sweep(tag, ids, i + 1, done) }) })
  }
  function churn(ids, i, done) {
    if (i >= @@CHURN@@) { done(); return }
    if (i % 10 === 0) mark("RSS churn" + i)
    panel.dev = ids[i % ids.length]
    frame(function(ui, total) { after(60, function() { churn(ids, i + 1, done) }) })
  }
  Component.onCompleted: {
    var c = Qt.createComponent("BarWidget.qml", Component.PreferSynchronous)
    if (c.status !== 1) { mark("ERROR " + c.errorString()); Qt.quit(); return }
    var host = Qt.createQmlObject('import Quickshell; FloatingWindow { visible: true; implicitWidth: 200; implicitHeight: 40 }', sr)
    bw = c.createObject(host.contentItem)
    if (!bw) { mark("ERROR no BarWidget"); Qt.quit(); return }
    after(5000, closed)
  }
  function closed() {
    mark("CLOSED_START")
    after(@@IDLE@@ * 1000, function() { mark("CLOSED_END"); mark("TIMERS fresh " + JSON.stringify(timers())); openPanel() })
  }
  function openPanel() {
    walk(bw, [sr], function(o) { if (o.deviceList !== undefined && o.dev !== undefined) panel = o; if (o.loadedContent !== undefined) popup = o })
    if (!panel || !popup) { mark("ERROR panel not found"); Qt.quit(); return }
    var t0 = Date.now()
    bw.open()
    if ("warmN" in panel) panel.warmN = -100000  /* no idle warm-up: the first visit of each page is cold */
    frame(function(ui, total) { mark("OPEN " + total); after(4000, function() {
      var ids = ["all"].concat(panel.deviceList.map(function(e) { return e.id })).concat(["sysaudio", "settings"])
      mark("DEVICES " + JSON.stringify(ids))
      sweep("cold", ids, 0, function() { sweep("warm", ids, 0, function() {
        mark("RSS before_churn"); after(1000, function() { churn(ids, 0, function() { after(2000, function() {
          mark("RSS after_churn"); after(500, function() {
            bw.close(); after(25000, function() { /* 25 s: the idle serve processes stop (20 s) before the window opens */ mark("REOPENED_START"); after(@@IDLE@@ * 1000, function() {
              mark("REOPENED_END"); mark("TIMERS closed " + JSON.stringify(timers())); mark("DONE"); Qt.quit() }) }) }) }) }) }) }) })
    }) })
  }
}
'''


def build(d):
    """A throw-away copy of the plugin with fakes in place of everything that could reach a device."""
    for x in ("Commons", "services"):
        os.symlink(f"{SHELL}/{x}", f"{d}/{x}")
    os.mkdir(f"{d}/Ui")
    for f in os.listdir(f"{SHELL}/Ui"):
        if f != "KeyboardPanel.qml":
            os.symlink(f"{SHELL}/Ui/{f}", f"{d}/Ui/{f}")
    open(f"{d}/Ui/KeyboardPanel.qml", "w").write(PANEL_STUB)
    for x in ("js", "assets", "shaders", "i18n"):
        os.symlink(f"{ROOT}/{x}", f"{d}/{x}")
    shutil.copytree(f"{ROOT}/qml", f"{d}/qml")
    shutil.copy(f"{ROOT}/BarWidget.qml", d)
    # layer-shell windows cannot exist offscreen: keep all their logic, drop only the window
    for n in ("Toast", "MicMute"):
        p = f"{d}/qml/{n}.qml"
        s = open(p).read().replace("PanelWindow {", "Item {", 1)
        s = re.sub(r"^  (screen|color|exclusionMode|anchors\.bottom|margins\.bottom|mask|WlrLayershell\.\w+):.*\n", "", s, flags=re.M)
        open(p, "w").write(s)
    os.mkdir(f"{d}/helpers")
    for f in os.listdir(f"{ROOT}/helpers"):
        src = f"{ROOT}/helpers/{f}"
        if f.endswith(".json"):
            shutil.copy(src, f"{d}/helpers/{f}")
        elif os.path.isfile(src):
            open(f"{d}/helpers/{f}", "w").write("" if f.endswith(".sh") else FAKE_HELPER)
            os.chmod(f"{d}/helpers/{f}", 0o755)
    os.mkdir(f"{d}/bin")
    open(f"{d}/scan.txt", "w").write(SCAN)
    shims = {"sh": f'#!/bin/bash\ncase "$2" in */proc/bus/input/devices*) exec cat "{d}/scan.txt";; esac\nexec /bin/sh "$@"\n'}
    for n in ("hyprctl", "wpctl", "pactl", "udevadm", "systemctl", "pw-dump", "pw-link", "pw-cli", "bluetoothctl", "busctl", "ddcutil", "notify-send", "amixer", "pw-record", "parec"):
        shims[n] = '#!/bin/sh\ncase "$*" in *monitor*|*subscribe*) exec sleep 3600;; esac\necho "{}"\n'
    for n, body in shims.items():
        open(f"{d}/bin/{n}", "w").write(body)
        os.chmod(f"{d}/bin/{n}", 0o755)
    for x in ("home", "state", "config", "run", "cache"):
        os.mkdir(f"{d}/{x}", 0o700)


def env_for(d):
    return {"PATH": f"{d}/bin:/usr/bin:/bin", "HOME": f"{d}/home", "XDG_STATE_HOME": f"{d}/state", "XDG_CONFIG_HOME": f"{d}/config",
            "XDG_RUNTIME_DIR": f"{d}/run", "XDG_CACHE_HOME": f"{d}/cache", "QT_QPA_PLATFORM": "offscreen", "LANG": "C.UTF-8"}


TICK = os.sysconf("SC_CLK_TCK")


def procs(root_pid):
    """{pid: (cpu_seconds, rss_mb, cmdline)} for root_pid and every descendant."""
    stat = {}
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                f = open(f"/proc/{p}/stat").read().rsplit(") ", 1)[1].split()
                stat[int(p)] = f
            except OSError:
                pass
    tree = [root_pid]
    for pid in tree:
        tree += [c for c, f in stat.items() if int(f[1]) == pid]
    out = {}
    for pid in tree:
        try:
            f = stat[pid]
            rss = re.search(r"VmRSS:\s+(\d+)", open(f"/proc/{pid}/status").read())
            cmd = open(f"/proc/{pid}/cmdline").read().replace("\0", " ").strip()
            # cutime/cstime: short-lived helpers that already exited are billed to their parent
            out[pid] = (sum(int(x) for x in f[11:15]) / TICK, int(rss.group(1)) / 1024 if rss else 0, cmd)
        except (OSError, KeyError):
            pass
    return out


def run_shell(d, qml, on_mark, timeout):
    open(f"{d}/shell.qml", "w").write(qml)
    pr = subprocess.Popen(["quickshell", "-p", f"{d}/shell.qml"], env=env_for(d), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    killer = threading.Timer(timeout, lambda: os.killpg(pr.pid, 9))
    killer.start()
    log = []
    try:
        for line in pr.stdout:
            line = re.sub(r"\x1b\[[0-9;]*m", "", line.rstrip("\n"))
            log.append(line)
            if "MARK " in line:
                on_mark(line.split("MARK ", 1)[1], pr.pid)
                if line.endswith("MARK DONE"):
                    break
    finally:
        killer.cancel()
        try:
            os.killpg(pr.pid, 9)
        except ProcessLookupError:
            pass
        pr.wait()
    return log


def idle(a, b, seconds, pid):
    """CPU % of the whole tree between two snapshots, RSS of quickshell, and the helpers alive at the end."""
    cpu = sum(v[0] - a.get(k, (0,))[0] for k, v in b.items()) / seconds * 100
    kids = [v for k, v in b.items() if k != pid]
    by = sorted(((v[0] - a.get(k, (0,))[0]) / seconds * 100, "quickshell" if k == pid else re.sub(r"\S*/", "", v[2])[:40]) for k, v in b.items())[::-1]
    return {"cpu_pct": round(cpu, 2), "cpu_by": [f"{n} {c:.2f}%" for c, n in by[:3] if c >= 0.005], "rss_mb": round(b[pid][1]), "children": len(kids),
            "children_rss_mb": round(sum(v[1] for v in kids)), "commands": sorted({re.sub(r"\S*/", "", v[2])[:60] for v in kids})}


def helper_floor():
    """RSS of each real long-running helper after import only (never runs it, never touches a device)."""
    code = ("import importlib.machinery as m,importlib.util as u,sys,re;p=sys.argv[1];sys.path.insert(0,p.rsplit('/',1)[0]);"
            "l=m.SourceFileLoader('h',p);x=u.module_from_spec(u.spec_from_loader('h',l));l.exec_module(x);"
            "print(re.search(r'VmRSS:\\s+(\\d+)',open('/proc/self/status').read()).group(1))")
    out = {}
    for n in ("rigset-ctl", "yeti-ctl"):
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code, f"{ROOT}/helpers/{n}"], capture_output=True, text=True, timeout=30,
                           env={"PATH": "/usr/bin", "HOME": tempfile.gettempdir()})
        out[n] = round(int(r.stdout) / 1024, 1) if r.returncode == 0 else None
    return out


def measure(idle_s=30, shots="", churn=150):
    base = "/dev/shm" if os.path.isdir("/dev/shm") else None
    res = {"switch_ms": {"cold": {}, "warm": {}}, "switch_total_ms": {"cold": {}, "warm": {}}, "switch_grab_ms": {"cold": {}, "warm": {}}, "errors": []}
    with tempfile.TemporaryDirectory(prefix="rigset-bench.", dir=base) as d:
        build(d)
        snap, rss = {}, {}

        def mark(m, pid):
            kind, _, rest = m.partition(" ")
            if kind in ("CLOSED_START", "REOPENED_START"):
                snap[kind] = (procs(pid), time.time())
            elif kind in ("CLOSED_END", "REOPENED_END"):
                a, t = snap[kind.replace("END", "START")]
                res["closed_fresh" if kind == "CLOSED_END" else "closed_after_use"] = idle(a, procs(pid), time.time() - t, pid)
            elif kind == "OPEN":
                res["open_ms"] = int(rest)
            elif kind == "DEVICES":
                res["devices"] = json.loads(rest)
            elif kind == "FRAME":
                tag, dev, ui, total, grab = rest.split()
                res["switch_ms"][tag][dev] = int(ui)
                res["switch_total_ms"][tag][dev] = int(total)
                res["switch_grab_ms"][tag][dev] = int(grab)
            elif kind == "RSS":
                rss[rest] = procs(pid)[pid][1]
            elif kind == "TIMERS":
                tag, js = rest.split(" ", 1)
                res["timers_" + tag] = json.loads(js)
            elif kind == "ERROR":
                res["errors"].append(rest)

        log = run_shell(d, SHELL_QML.replace("@@IDLE@@", str(idle_s)).replace("@@SHOTS@@", shots).replace("@@CHURN@@", str(churn)), mark, 150 + 2 * idle_s)
        if "closed_after_use" not in res or res["errors"]:
            raise RuntimeError("benchmark did not finish: %s\n%s" % (res["errors"], "\n".join(log[-40:])))
        # RSS wobbles +-15 MB with the allocator and the software raster: a leak is a trend. Least-squares slope of the
        # samples (one per 10 switches), scaled to 50 switches.
        tr = [v for k, v in sorted(rss.items(), key=lambda kv: int(kv[0][5:]) if kv[0].startswith("churn") else 0) if k.startswith("churn")]
        mx = (len(tr) - 1) / 2
        my = sum(tr) / len(tr)
        slope = sum((i - mx) * (v - my) for i, v in enumerate(tr)) / sum((i - mx) ** 2 for i in range(len(tr)))
        res["rss_growth_mb"] = round(slope * 5, 1)
        res["rss_trace_mb"] = [round(v) for v in tr]
        res["qml_warnings"] = sum(1 for x in log if re.search(r"(TypeError|ReferenceError)", x))

        # the same quickshell with no plugin: what to subtract to get Rigset's own share
        def mark0(m, pid):
            if m == "A":
                snap["A"] = (procs(pid), time.time())
            elif m == "DONE":
                a, t = snap["A"]
                res["empty_shell"] = idle(a, procs(pid), time.time() - t, pid)

        run_shell(d, 'import QtQuick\nimport Quickshell\nShellRoot { FloatingWindow { visible: true }\n'
                     '  Timer { running: true; interval: 3000; onTriggered: console.log("MARK A") }\n'
                     '  Timer { running: true; interval: %d; onTriggered: console.log("MARK DONE") } }\n' % (3000 + 1000 * min(idle_s, 10)), mark0, 60 + idle_s)
    res["helper_import_rss_mb"] = helper_floor()
    return res


def fast(timers):
    """Timers that tick faster than SLOW_TIMER_MS (an entry that is not 'interval ...' is a walk failure: counted)."""
    return [t for t in timers if not re.match(r"\d+", t) or int(re.match(r"\d+", t).group()) < SLOW_TIMER_MS]


def broken(res):
    """The budgets this run breaks, as readable lines."""
    out = []
    for tag in ("warm", "cold"):
        for dev, ms in res["switch_ms"][tag].items():
            if ms < 0 or ms > BUDGETS[tag + "_ms"]:
                out.append(f"{tag} switch to {dev}: {ms} ms > {BUDGETS[tag + '_ms']} ms")
    for k in ("closed_fresh", "closed_after_use"):
        cpu = res[k]["cpu_pct"] - res["empty_shell"]["cpu_pct"]
        if cpu > BUDGETS["closed_idle_cpu_pct"]:
            out.append(f"{k}: Rigset idle CPU {cpu:.2f} % > {BUDGETS['closed_idle_cpu_pct']} %")
    for k in ("timers_fresh", "timers_closed"):
        if len(fast(res[k])) > BUDGETS["closed_timers"]:
            out.append(f"{k}: {len(fast(res[k]))} timers under {SLOW_TIMER_MS // 1000} s running with the panel closed: {fast(res[k])}")
    if res["rss_growth_mb"] >= BUDGETS["rss_growth_mb"]:
        out.append(f"RSS growth after 50 switches {res['rss_growth_mb']} MB >= {BUDGETS['rss_growth_mb']} MB")
    return out


def report(res):
    e = res["empty_shell"]
    out = ["| Panel closed | Fresh | After use | Empty shell |", "|---|---|---|---|"]
    for label, k in (("CPU % (whole process tree)", "cpu_pct"), ("quickshell RSS MB", "rss_mb"), ("child processes", "children"), ("children RSS MB (fakes)", "children_rss_mb")):
        out.append(f"| {label} | {res['closed_fresh'][k]} | {res['closed_after_use'][k]} | {e[k]} |")
    out.append("| timers running (all / under 10 s) | " + " | ".join(f"{len(res[k])} / {len(fast(res[k]))}" for k in ("timers_fresh", "timers_closed")) + " | 0 |")
    out += ["", f"Panel open, first frame: {res['open_ms']} ms.", "", "| Switch to | cold ms: UI (to swap) | warm ms: UI (to swap) |", "|---|---|---|"]
    out += [f"| {d} | {res['switch_ms']['cold'].get(d)} ({res['switch_total_ms']['cold'].get(d)}) | {res['switch_ms']['warm'].get(d)} ({res['switch_total_ms']['warm'].get(d)}) |" for d in res["devices"]]
    out += ["", f"RSS growth per 50 switches (slope over 150): {res['rss_growth_mb']} MB, samples {res['rss_trace_mb']}.",
            f"Child processes while closed: {', '.join(res['closed_after_use']['commands']) or 'none'}",
            f"Real helper RSS after import only: {res['helper_import_rss_mb']}",
            f"CPU while closed, by process (after use): {res['closed_after_use']['cpu_by']}",
            f"Timers closed: {res['timers_closed']}", f"QML TypeError/ReferenceError lines: {res['qml_warnings']}"]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--idle", type=int, default=30)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--shots", default="", help="folder: one PNG of each page (cold visit), to see what was measured")
    a = ap.parse_args()
    res = measure(a.idle, os.path.abspath(a.shots) if a.shots else "")
    print(json.dumps(res, indent=1) if a.json else report(res))
    bad = broken(res)
    for line in bad:
        print("BUDGET BROKEN: " + line, file=sys.stderr)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
