"""No overflow in a card, rendered offscreen (quickshell, fake data, no real device read):
 - no Text / Btn leaves its card's inner rect (card minus 16 px padding); a wide button wraps instead;
 - no text is elided ("...") or wider than its box;
 - no text overlaps the card's icon;
 - no two buttons / texts overlap, in every state (first view, long name, dongle, wide slot, ⋯ menu);
 - the content fits the card's height (needH <= height) at the height AllHome gives it;
 - ApplyMark: in every state, nothing a mark draws (ring, inline check/spinner, bar) leaves the box of the control that carries it
   (chips, switches, segmented buttons, buttons, sliders); the failed message is an ApplyNote in the layout flow, its rect never intersects a control.
Cases: the New device card at the narrowest tile width (All page, 1128 px panel: 261 px) with long names, in every state.
Set NEWDEV_PNG=<path> to also save the narrowest render, APPLYMARK_PNG=<path> to save the ApplyMark sheet (ATH chips idle/applying/saved/failed). Needs quickshell and /usr/share/omarchy/shell; skipped without them."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unittest

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
PAD = 16

QML = r'''
import QtQuick
import QtQuick.Window
import Quickshell
import "qml"
ShellRoot {
  id: sr
  readonly property real narrow: (1128 - 2 * 24 - 3 * 12) / 4      // AllHome.cw at the fixed panel width
  readonly property real rowH: (804 - 56 - 56 - 8 - 28 - 24) / 3     // AllHome.ch
  // every state of the card: one view (the request button), the ⋯ menu, a dongle, a long name, a wide slot
  property var cases: [
    { n: "newdev-first", name: "HUAWEI FreeBuds Pro", kind: "headphones", link: "bluetooth", w: narrow },
    { n: "newdev-first-long", name: "Some Very Long Wireless Gaming Headset Name 2000", kind: "headphones", link: "bluetooth", w: narrow },
    { n: "newdev-first-dongle", name: "Unifying Receiver", kind: "dongle", link: "usb", w: narrow },
    { n: "newdev-first-wide", name: "HUAWEI FreeBuds Pro", kind: "headphones", link: "bluetooth", w: 2 * narrow + 12 },
    { n: "newdev-menu-first", name: "Some Very Long Wireless Gaming Headset Name 2000", kind: "headphones", link: "bluetooth", w: narrow, menu: true },
    { n: "newdev-menu-short", name: "HUAWEI FreeBuds Pro", kind: "headphones", link: "bluetooth", w: narrow, menu: true }
  ]
  property int ci: 0
  property var card: null
  Window { id: win; visible: true; width: 600; height: 520; color: "#15151a" }
  Component { id: mk; NewDevCard { visible: true; active: false } }
  function box(it, root) { var p = it.mapToItem(root, 0, 0); return { x: p.x, y: p.y, w: it.width, h: it.height } }
  // effective visibility inside the card (the card's own `visible` is forced on)
  function shown(c, root) { for (var a = c; a && a !== root; a = a.parent) if (!a.visible || a.opacity < 0.05) return false; return true }
  function inBtn(c) { for (var a = c.parent; a; a = a.parent) if (a.primary !== undefined && a.px !== undefined && a.truncated === undefined) return true; return false }
  function audit(root, h) {
    var bad = [], icons = [], texts = [], blocks = [], n = 0
    function walk(it) {
      for (var k = 0; k < it.children.length; k++) {
        var c = it.children[k]
        if (!shown(c, root) || c.width <= 0 || c.height <= 0) continue
        if (c.weight !== undefined && c.size !== undefined && c.paths !== undefined) icons.push(c)
        var isText = c.truncated !== undefined && c.text !== undefined && c.text !== ""
        var isBtn = c.primary !== undefined && c.text !== undefined && c.px !== undefined && c.truncated === undefined
        if (isText || isBtn) {
          n++
          var b = box(c, root), nm = String(c.text).substring(0, 22).replace(/ /g, "_")
          if (b.x < padV - 0.5 || b.x + b.w > root.width - padV + 0.5) bad.push(nm + "@x" + Math.round(b.x) + "-" + Math.round(b.x + b.w))
          if (b.y + b.h > root.height - padV + 0.5 || b.y < padV - 0.5) bad.push(nm + "@y" + Math.round(b.y) + "-" + Math.round(b.y + b.h))
          if (isText) {
            if (c.truncated) bad.push(nm + "@elided")
            if (c.contentWidth > c.width + 0.5) bad.push(nm + "@wide" + Math.round(c.contentWidth))
            texts.push({ nm: nm, b: b })
          }
          if (!inBtn(c)) blocks.push({ nm: nm, b: b })
        }
        // a scroll area: its own box must sit in the card; what it scrolls may be taller, so it is not walked
        if (c.flickableDirection !== undefined) {
          var fb = box(c, root), fn = "scroll@y" + Math.round(fb.y)
          if (fb.x < padV - 0.5 || fb.x + fb.w > root.width - padV + 0.5 || fb.y < padV - 0.5 || fb.y + fb.h > root.height - padV + 0.5) bad.push(fn + "-out")
          blocks.push({ nm: fn, b: fb })
          continue
        }
        walk(c)
      }
    }
    walk(root)
    for (var q = 0; q < icons.length; q++) { var ib = box(icons[q], root); for (var i = 0; i < texts.length; i++) { var t = texts[i].b
      if (t.x < ib.x + ib.w - 0.5 && t.x + t.w > ib.x + 0.5 && t.y < ib.y + ib.h - 0.5 && t.y + t.h > ib.y + 0.5) bad.push(texts[i].nm + "@over-icon") } }
    // no two blocks (buttons, loose texts, scroll areas) may overlap
    for (var u = 0; u < blocks.length; u++) for (var v = u + 1; v < blocks.length; v++) { var A = blocks[u].b, B = blocks[v].b
      if (A.x < B.x + B.w - 0.5 && A.x + A.w > B.x + 0.5 && A.y < B.y + B.h - 0.5 && A.y + A.h > B.y + 0.5) bad.push(blocks[u].nm + "@over@" + blocks[v].nm) }
    return { n: n, bad: bad }
  }
  readonly property real padV: @@PAD@@
  Timer { id: tm; interval: 120; onTriggered: sr.step() }
  property int phase: 0
  function nextCase() {
    if (ci >= cases.length) { console.log("RESULT DONE"); Qt.quit(); return }
    var cs = cases[ci]
    card = mk.createObject(win.contentItem, { width: cs.w, height: rowH, found: [{ id: "d1", name: cs.name, kind: cs.kind, link: cs.link, offer: true }], issueUrl: "https://example.org/acme/rigset/issues/new" })
    card.menuOpen = !!cs.menu
    phase = 0
    tm.start()
  }
  function step() {
    var cs = cases[ci]
    // the height AllHome gives: one row, or two rows when the content needs more
    var h = card.needH > rowH ? 2 * rowH + 12 : rowH
    if (phase === 0) { card.height = h; phase = 1; tm.start(); return }
    var r = audit(card, h)
    if (card.needH > h + 0.5) r.bad.push("need" + Math.round(card.needH) + ">h" + Math.round(h))
    console.log("RESULT " + cs.n + " w=" + Math.round(card.width) + " h=" + Math.round(card.height) + " need=" + Math.round(card.needH) + " texts=" + r.n + " bad=[" + r.bad.join(",") + "]")
    if (ci === 0 && "@@PNG@@" !== "") card.grabToImage(function(res) { res.saveToFile("@@PNG@@"); card.destroy(); ci++; nextCase() })
    else { card.destroy(); ci++; nextCase() }
  }
  Component.onCompleted: nextCase()
}
'''

MARK_QML = r'''
import QtQuick
import QtQuick.Window
import Quickshell
import "qml"
ShellRoot {
  id: sr
  readonly property string longMsg: "Not saved: the device did not answer in time. Check the cable and try again, or press Retry to send the same value once more."
  property var states: ["idle", "applying", "saved", "failed"]
  property int si: 0
  property var ap: null
  property var rows: []
  Window { id: win; visible: true; width: 760; height: 4 * 150 + 120; color: "#14141a" }
  function shown(c, root) { for (var a = c; a && a !== root; a = a.parent) if (!a.visible || a.opacity < 0.05) return false; return true }
  // every ApplyMark: each shown part of it must sit inside its host's box. The failed message is an ApplyNote in the flow: its rect may not intersect any control.
  function audit(root) {
    var bad = [], marks = 0
    function walk(it) {
      for (var k = 0; k < it.children.length; k++) {
        var c = it.children[k]
        if (c.glyph !== undefined && c.badge !== undefined && c.state !== undefined) {
          if (c.state !== "") marks++
          var host = c.parent
          for (var j = 0; j < c.children.length; j++) {
            var p = c.children[j]
            if (!shown(p, root) || p.width <= 0 || p.height <= 0) continue
            var q = p.mapToItem(host, 0, 0)
            if (q.x < -0.5 || q.y < -0.5 || q.x + p.width > host.width + 0.5 || q.y + p.height > host.height + 0.5)
              bad.push(c.state + ":" + (p.objectName || "part") + "@" + Math.round(q.x) + "," + Math.round(q.y) + "+" + Math.round(p.width) + "x" + Math.round(p.height) + "/host" + Math.round(host.width) + "x" + Math.round(host.height))
          }
        }
        walk(c)
      }
    }
    walk(root)
    // failed notes (ApplyNote: has `shown`, objectName-less Item with a `message`) vs every control (the parent of an ApplyMark, or of a KitPills pill)
    var notes = [], ctls = []
    function walk2(it) {
      for (var k = 0; k < it.children.length; k++) {
        var c = it.children[k]
        if (c.shown !== undefined && c.message !== undefined && c.retry !== undefined && c.state !== undefined) { if (shown(c, root) && c.height > 0) notes.push(c) }
        else if (c.glyph !== undefined && c.badge !== undefined && c.state !== undefined) { if (it.width > 0 && shown(it, root)) ctls.push(it) }
        walk2(c)
      }
    }
    walk2(root)
    for (var i = 0; i < notes.length; i++) {
      var nb = notes[i].mapToItem(root, 0, 0), nw = notes[i].width, nh = notes[i].height
      // the text and Retry inside the note must stay in the note, too
      for (var j = 0; j < ctls.length; j++) {
        var cb = ctls[j].mapToItem(root, 0, 0)
        if (nb.x < cb.x + ctls[j].width && nb.x + nw > cb.x && nb.y < cb.y + ctls[j].height && nb.y + nh > cb.y)
          bad.push("note@" + Math.round(nb.x) + "," + Math.round(nb.y) + "+" + Math.round(nw) + "x" + Math.round(nh) + " over control@" + Math.round(cb.x) + "," + Math.round(cb.y) + "+" + Math.round(ctls[j].width) + "x" + Math.round(ctls[j].height))
      }
    }
    return { marks: marks, notes: notes.length, bad: bad }
  }
  Component.onCompleted: {
    ap = Qt.createComponent("qml/ApplyState.qml").createObject(win.contentItem, { savedMs: 600000, failMs: 600000 })
    for (var s = 0; s < 4; s++) {
      var st = states[s], key = "k" + s
      var col = Qt.createQmlObject('import QtQuick; import "qml"; Column { spacing: 14; width: 720 }', win.contentItem, "col")
      col.x = 20; col.y = 10 + s * 150
      Qt.createQmlObject('import QtQuick; import "qml"; PText { text: "' + st.toUpperCase() + '"; color: Th.dim; px: 11; font.weight: Font.DemiBold; font.letterSpacing: 2 }', col, "h")
      var a = st === "idle" ? "" : st
      Qt.createQmlObject('import QtQuick; import "qml"; KitPills { width: 720; key: "' + key + '"; ap: sr.ap; tone: Th.athBase; write: function(n, v, d) { return true }; model: ["Flat", "Gaming", "Movie", "Music"]; values: [0, 1, 2, 3]; value: 1 }', col, "pills")
      Qt.createQmlObject('import QtQuick; import "qml"; Row { spacing: 18; Tog { on: true; tone: Th.athBase; applyState: "' + a + '"; applyMsg: "Not saved" }'
        + ' Seg { model: ["A", "B", "C"]; index: 1; tone: Th.athBase; applyState: "' + a + '"; applyMsg: "Not saved" }'
        + ' Btn { text: "Apply"; applyState: "' + a + '"; applyMsg: "Not saved" }'
        + ' ASlider { width: 200; from: 0; to: 10; value: 4; tone: Th.athBase; applyState: "' + a + '"; applyMsg: "Not saved" } }', col, "row")
      Qt.createQmlObject('import QtQuick; import "qml"; ApplyNote { width: 720; state: sr.ap.state("' + key + '"); message: sr.ap.msg("' + key + '"); onRetry: sr.ap.retry("' + key + '") }', col, "note")
      if (st === "applying") { ap.begin(key) }
      if (st === "saved") { ap.begin(key); ap.ok(key) }
      if (st === "failed") { ap.begin(key); ap.fail(key, longMsg) }
    }
    tm.start()
  }
  Timer { id: tm; interval: 700; onTriggered: {
    var r = audit(win.contentItem)
    console.log("RESULT marks=" + r.marks + " notes=" + r.notes + " bad=[" + r.bad.join(",") + "]")
    if ("@@MKPNG@@" !== "") win.contentItem.grabToImage(function(res) { res.saveToFile("@@MKPNG@@"); console.log("RESULT DONE"); Qt.quit() })
    else { console.log("RESULT DONE"); Qt.quit() } } }
}
'''


def run_cases(qml=None):
    d = tempfile.mkdtemp(prefix="no-overflow.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write((qml or QML).replace("@@PAD@@", str(PAD)).replace("@@PNG@@", os.environ.get("NEWDEV_PNG", "")).replace("@@MKPNG@@", os.environ.get("APPLYMARK_PNG", "")))
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
        os.makedirs(env["HOME"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        timer = threading.Timer(90, proc.kill)
        timer.start()
        lines = []
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                if "RESULT " in l:
                    l = re.sub(r".*RESULT ", "", l).rstrip()
                    if l == "DONE":
                        break
                    lines.append(l)
        finally:
            timer.cancel()
            proc.kill()
            proc.wait()
        return lines
    finally:
        shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "needs quickshell + omarchy shell")
class NoOverflow(unittest.TestCase):
    def test_nothing_leaves_its_card(self):
        lines = run_cases()
        self.assertEqual(len(lines), 6, lines)
        bad = []
        for l in lines:
            self.assertNotRegex(l, r"texts=0 ", "nothing measured: " + l)
            m = re.search(r"bad=\[([^\]]*)\]", l)
            if m and m.group(1):
                bad.append(l)
        self.assertEqual(bad, [], "\n".join(bad))

    def test_apply_mark_stays_in_its_control(self):
        lines = run_cases(MARK_QML)
        self.assertEqual(len(lines), 1, lines)
        m = re.search(r"marks=(\d+) notes=(\d+) bad=\[([^\]]*)\]", lines[0])
        self.assertTrue(m and int(m.group(1)) >= 8 and int(m.group(2)) >= 2, "marks not measured: %s" % lines)
        self.assertEqual(m.group(3), "", "a mark or a failed message draws outside its control: " + lines[0])

    def test_app_profile_editor_with_the_picker_open_fits_the_card(self):
        """The full card with the Acme Arena editor open, action picker open on a button, scrolled to the end
        (tests/render_prox_gamecfg.py): the header is below the tab bar (ends y 54), the body stops above the footer hints,
        the picker is fully reachable and not cut, nothing is elided."""
        import json
        import sys
        out = os.path.join(tempfile.mkdtemp(prefix="editor-png.", dir="/dev/shm"), "editor.png")
        try:
            r = subprocess.run([sys.executable, os.path.join(ROOT, "tests", "render_prox_gamecfg.py"), out], capture_output=True, text=True, timeout=150)
            line = next((l for l in r.stdout.splitlines() if l.startswith("METRICS ")), None)
            self.assertTrue(line, "editor not measured: " + (r.stdout + r.stderr)[-600:])
            m = json.loads(line[len("METRICS "):])
            self.assertTrue(m["pickerShown"], m)
            self.assertGreaterEqual(m["headerY"], 56, "the editor header overlaps the tab bar: %s" % m)
            self.assertLessEqual(m["flickBottom"], m["footerY"] - 8, "the editor runs under the footer hints: %s" % m)
            self.assertLessEqual(m["pickerBottom"], m["flickBottom"], "the picker is cut by the footer: %s" % m)
            self.assertGreaterEqual(m["pickerTop"], m["flickTop"], "the picker is scrolled out of the area: %s" % m)
            self.assertEqual(m["bad"], [], m)
        finally:
            shutil.rmtree(os.path.dirname(out), ignore_errors=True)

    def test_picker_fits_every_category_in_the_editor(self):
        """Editor with the action picker open in each category (Mouse functions, Keyboard key with a captured key, Media):
        no child outside the picker rect, the whole picker inside the scroll area (nothing clipped)."""
        import json
        import sys
        for cat in ("mouse", "key", "media"):
            out = os.path.join(tempfile.mkdtemp(prefix="picker-png.", dir="/dev/shm"), "p.png")
            try:
                r = subprocess.run([sys.executable, os.path.join(ROOT, "tests", "render_prox_gamecfg.py"), out, cat], capture_output=True, text=True, timeout=150)
                line = next((l for l in r.stdout.splitlines() if l.startswith("METRICS ")), None)
                self.assertTrue(line, cat + " not measured: " + (r.stdout + r.stderr)[-600:])
                m = json.loads(line[len("METRICS "):])
                self.assertEqual(m["cat"], cat, m)
                self.assertTrue(m["pickerShown"], "%s: the picker is not open when the editor opens: %s" % (cat, m))
                self.assertEqual(m["sel0"], 3, "the editor must open on button 4: %s" % m)
                self.assertEqual(m["capturing"], cat == "key", "%s: key capture must listen exactly while the Keyboard key category is shown: %s" % (cat, m))
                self.assertEqual(m["outside"], [], "%s: a child draws outside the picker: %s" % (cat, m))
                self.assertLessEqual(m["pickerBottom"], m["flickBottom"], "%s: the picker is clipped by the scroll area: %s" % (cat, m))
                self.assertGreaterEqual(m["pickerTop"], m["flickTop"], "%s: the picker is scrolled out: %s" % (cat, m))
            finally:
                shutil.rmtree(os.path.dirname(out), ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
