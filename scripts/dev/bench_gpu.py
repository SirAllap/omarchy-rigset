#!/usr/bin/env python3
"""GPU bench (manual, not a test): the whole plugin in its own quickshell on a real Wayland compositor and the real GPU.
Never touches the live shell or a device: private HOME/XDG dirs, fake helpers and fixture device scan (from bench.py),
and its own compositor (headless sway on the render node, 1920x1080@60) unless WAYLAND_DISPLAY + RIG_GPU_RUNTIME point to one.
Prints per tab switch (cold/warm): frames swapped in the 700 ms after the switch, longest gap, gaps over 45 ms
("dropped"), and the GPU time of the plugin process (DRM fdinfo, the process's own share, not the desk's load).
Also: panel open idle, GPU busy % of the process and frames per second. Use scripts/dev/bench_gpu.sh."""
import argparse
import glob
import json
import os
import re
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import bench  # noqa: E402

BUDGET_IDLE_GPU_PCT = 2.0
RUNTIME = os.environ.get("RIG_GPU_RUNTIME", "")
DISPLAY = os.environ.get("WAYLAND_DISPLAY", "wayland-1")

QML = bench.SHELL_QML.split("  function frame(done)")[0].replace("  property string shot: \"\"\n", "") + r'''
  property var stamps: []
  property var win: null
  function sweep(tag, ids, i, done) {
    if (i >= ids.length) { done(); return }
    stamps = []
    var t0 = Date.now()
    panel.dev = ids[i]
    var syncMs = Date.now() - t0
    after(700, function() {
      var s = stamps.slice(), mx = 0, over = 0
      for (var k = 1; k < s.length; k++) { var g = s[k] - s[k - 1]; if (g > mx) mx = g; if (g > 45) over++ }
      mark("SW " + tag + " " + ids[i] + " " + s.length + " " + syncMs + " " + (s.length ? s[0] - t0 : -1) + " " + mx + " " + over)
      after(300, function() { sweep(tag, ids, i + 1, done) })
    })
  }
  function idleAll(ids, i, done) {
    if (i >= ids.length) { done(); return }
    panel.dev = ids[i]
    after(2500, function() {
      stamps = []
      mark("IDLE_START " + ids[i])
      mark("RUNNING " + ids[i] + " " + JSON.stringify(timers()))
      after(@@IDLE@@ * 1000, function() { mark("IDLE_END " + ids[i] + " " + stamps.length); idleAll(ids, i + 1, done) })
    })
  }
  Component.onCompleted: {
    var c = Qt.createComponent("BarWidget.qml", Component.PreferSynchronous)
    if (c.status !== 1) { mark("ERROR " + c.errorString()); Qt.quit(); return }
    var host = Qt.createQmlObject('import Quickshell; FloatingWindow { visible: true; implicitWidth: 200; implicitHeight: 40 }', sr)
    bw = c.createObject(host.contentItem)
    if (!bw) { mark("ERROR no BarWidget"); Qt.quit(); return }
    after(4000, openPanel)
  }
  function openPanel() {
    walk(bw, [sr], function(o) { if (o.deviceList !== undefined && o.dev !== undefined) panel = o; if (o.loadedContent !== undefined) popup = o })
    if (!panel || !popup) { mark("ERROR panel not found"); Qt.quit(); return }
    bw.open()
    if ("warmN" in panel) panel.warmN = -100000
    after(1500, function() {
      win = popup.loadedContent.Window.window
      win.frameSwapped.connect(function() { stamps.push(Date.now()) })
      var ids = ["all"].concat(panel.deviceList.map(function(e) { return e.id })).concat(["sysaudio", "settings"])
      var only = "@@DEVS@@"
      if (only !== "") ids = ids.filter(function(x) { return x === "all" || only.split(",").indexOf(x) >= 0 })
      mark("DEVICES " + JSON.stringify(ids))
      panel.dev = "all"
      after(4000, function() {
        if (@@NOSWEEP@@) { idleAll(ids, 0, function() { mark("DONE") }); return }
        mark("SWEEP_START cold")
        sweep("cold", ids, 0, function() { mark("SWEEP_END cold"); panel.dev = "all"; after(3000, function() {
          mark("SWEEP_START warm")
          sweep("warm", ids, 0, function() { mark("SWEEP_END warm"); panel.dev = "all"; after(3000, function() {
            idleAll(ids, 0, function() { mark("DONE") }) }) }) }) })
      })
    })
  }
}
'''


def drm_ns(pid):
    """Sum of GPU engine time (ns) of the process, one count per DRM client."""
    seen, tot = set(), 0
    for p in glob.glob(f"/proc/{pid}/fdinfo/*"):
        try:
            t = open(p).read()
        except OSError:
            continue
        m = re.search(r"drm-client-id:\s+(\d+)", t)
        if not m or m.group(1) in seen:
            continue
        seen.add(m.group(1))
        tot += sum(int(x) for x in re.findall(r"drm-engine-(?:gfx|compute|render)\S*:\s+(\d+) ns", t))
    return tot


def card_busy():
    try:
        return int(open(glob.glob("/sys/class/drm/card*/device/gpu_busy_percent")[0]).read())
    except (OSError, IndexError, ValueError):
        return None


def run(idle_s, sweep, devs=""):
    res = {"sw": {"cold": {}, "warm": {}}, "timing": [], "gpu": {}, "idle": {}, "running": {}}
    env_extra = {"QT_QPA_PLATFORM": "wayland", "WAYLAND_DISPLAY": DISPLAY, "QSG_RENDER_TIMING": "1", "QT_LOGGING_RULES": "qt.scenegraph.time.*=true;qt.scenegraph.general=true", "XDG_RUNTIME_DIR": RUNTIME}
    snap = {}
    orig = bench.env_for

    def env_for(d):
        e = orig(d)
        e.update(env_extra)
        e["XDG_RUNTIME_DIR"] = RUNTIME
        return e

    bench.env_for = env_for

    def mark(m, pid):
        kind, _, rest = m.partition(" ")
        if kind == "SWEEP_START" or kind == "IDLE_START":
            snap[kind + rest] = (drm_ns(pid), time.time())
        elif kind == "SWEEP_END":
            a, t = snap["SWEEP_START" + rest]
            res["gpu"][rest] = {"proc_gpu_pct": round((drm_ns(pid) - a) / 1e7 / (time.time() - t), 2)}
        elif kind == "IDLE_END":
            dev, n = rest.split()
            a, t = snap["IDLE_START" + dev]
            dt = time.time() - t
            res["idle"][dev] = {"proc_gpu_pct": round((drm_ns(pid) - a) / 1e7 / dt, 2), "fps": round(int(n) / dt, 1)}
        elif kind == "SW":
            tag, dev, n, sync, first, mx, over = rest.split()
            res["sw"][tag][dev] = {"frames": int(n), "sync_ms": int(sync), "first_ms": int(first), "max_gap_ms": int(mx), "dropped": int(over)}
        elif kind == "RUNNING":
            dev, js = rest.split(" ", 1)
            res["running"][dev] = json.loads(js)
        elif kind == "DEVICES":
            res["devices"] = json.loads(rest)
        elif kind == "ERROR":
            res["error"] = rest

    with tempfile.TemporaryDirectory(prefix="rigset-gpubench.", dir="/dev/shm") as d:
        bench.build(d)
        if os.environ.get("RIG_GPU_STRACE"):  # debug: syscalls of the second quickshell (files opened at a switch)
            open(f"{d}/bin/quickshell", "w").write('#!/bin/sh\nexec strace -f -tt -e trace=openat,execve,write -o "%s" /usr/bin/quickshell "$@"\n' % os.environ["RIG_GPU_STRACE"])
            os.chmod(f"{d}/bin/quickshell", 0o755)
        log = bench.run_shell(d, QML.replace("@@IDLE@@", str(idle_s)).replace("@@DEVS@@", devs).replace("@@NOSWEEP@@", "false" if sweep else "true"), mark, 240 + 12 * idle_s)
    if os.environ.get("RIG_GPU_LOG"):
        open(os.environ["RIG_GPU_LOG"], "w").write("\n".join(log))
    res["timing"] = {"%s %s" % k: v for k, v in timing_stats(log).items()}
    if "error" in res or not res["idle"]:
        raise RuntimeError("did not finish: %s\n%s" % (res.get("error"), "\n".join(log[-30:])))
    return res


def timing_stats(log):
    """QSG_RENDER_TIMING lines, cut at each 'MARK SW' line (one tab switch each): per switch the worst frame
    'sync / render / swap' (render thread, ms) and the worst 'polish' (GUI thread, QML polish), plus the same over the idle part."""
    seg, out, tag = {"sync": 0, "render": 0, "swap": 0, "polish": 0, "n": 0}, {}, None
    for l in log:
        m = re.search(r"MARK SW (\w+) (\S+) ", l)
        if m:
            out[(m.group(1), m.group(2))] = seg
            seg = {"sync": 0, "render": 0, "swap": 0, "polish": 0, "n": 0}
            continue
        m = re.search(r"frame rendered in (\d+)ms, sync=(\d+), render=(\d+), swap=(\d+)", l)
        if m:
            seg["n"] += 1
            for k, v in zip(("sync", "render", "swap"), m.groups()[1:]):
                seg[k] = max(seg[k], int(v))
        m = re.search(r"Frame prepared, polish=(\d+) ms", l)
        if m:
            seg["polish"] = max(seg["polish"], int(m.group(1)))
    out[("idle", "")] = seg
    return out


def report(res):
    out = []
    if res["sw"]["cold"]:
        out += ["| Switch to | cold: assign ms / first frame ms / frames / max gap ms / gaps > 45 ms | warm: same |", "|---|---|---|"]
        f = lambda x: "-" if not x else f"{x['sync_ms']} / {x['first_ms']} / {x['frames']} / {x['max_gap_ms']} / {x['dropped']}"
        for dev in res["devices"]:
            out.append(f"| {dev} | {f(res['sw']['cold'].get(dev))} | {f(res['sw']['warm'].get(dev))} |")
        out += ["", "Window 700 ms after the switch. Gaps are counted between swapped frames only (a page that stops animating is not a drop); a 30 fps animation is 33 ms, not a drop.", ""]
        for k, v in res["gpu"].items():
            out.append(f"GPU, whole {k} sweep: plugin process {v['proc_gpu_pct']} % busy")
        out += ["", "Worst frame per switch (cold + warm, ms): sync / render / swap on the render thread, polish on the GUI thread. Swap waits for the compositor.", "", "| Switch to | cold sync/render/swap, polish | warm sync/render/swap, polish |", "|---|---|---|"]
        t = res["timing"]
        g = lambda x: "-" if not x else f"{x['sync']}/{x['render']}/{x['swap']}, {x['polish']}"
        for dev in res["devices"]:
            out.append(f"| {dev} | {g(t.get('cold ' + dev))} | {g(t.get('warm ' + dev))} |")
        out.append("")
    out += ["| Panel open, idle on | plugin GPU % | frames/s |", "|---|---|---|"]
    out += [f"| {d} | {v['proc_gpu_pct']} | {v['fps']} |" for d, v in res["idle"].items()]
    out += ["", "Timers and animations running with the panel open (what keeps frames coming):"]
    out += [f"- {d}: {', '.join(sorted(set(v))) or 'none'}" for d, v in res["running"].items()]
    return "\n".join(out)


def broken(res):
    out = []
    for tag in ("cold", "warm"):
        for dev, v in res["sw"][tag].items():
            if v["dropped"] > 0:
                out.append(f"{tag} switch to {dev}: {v['dropped']} gaps over 45 ms (max {v['max_gap_ms']} ms)")
    for dev, v in res["idle"].items():
        if v["proc_gpu_pct"] >= BUDGET_IDLE_GPU_PCT:
            out.append(f"panel open idle on {dev}: plugin GPU {v['proc_gpu_pct']} % >= {BUDGET_IDLE_GPU_PCT} %")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--idle", type=int, default=4, help="seconds of idle per tab")
    ap.add_argument("--devs", default="", help="comma list of tab ids (default all)")
    ap.add_argument("--no-sweep", action="store_true", help="only the idle table")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not RUNTIME or not os.path.exists(f"{RUNTIME}/{DISPLAY}"):
        sys.exit("no Wayland socket: use scripts/dev/bench_gpu.sh (starts a headless compositor) or set RIG_GPU_RUNTIME and WAYLAND_DISPLAY")
    res = run(a.idle, not a.no_sweep, a.devs)
    print(json.dumps(res, indent=1) if a.json else report(res))
    bad = broken(res)
    for l in bad:
        print("BUDGET BROKEN: " + l, file=sys.stderr)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
