import QtQuick
import Quickshell.Io
import qs.Commons

// "Needs setup" strip of the open device page, from `rigset-setup check` (one device's entry in `info`).
// ONE button per device: it runs every missing automatic requirement in ONE polkit prompt (one password). Before the click the strip says
// what it will do ("It will: install lsp-plugins-lv2, give Rigset access to the Blue Yeti Nano."). While it runs the button shows progress
// on itself. When it is done the card re-checks and goes away by itself. A failure is one plain sentence and "Retry" on the same button.
// A requirement with no automatic fix (an AUR package) is named with its command; with only those left the one button copies the command.
// `level`: required = the device does not work without it; optional = a feature gets worse (`degrades` says which).
// Nothing here needs a new login (the manifests use uaccess udev rules, not groups); a group step would say so.
Item {
  id: n
  property var info: null                 // {device, name, ok, steps: [{id, what{en,es}, level, ok, kind, does{en,es}, degrades?{en,es}, command?, relogin?, logged}]}
  property var detected: []               // setup ids of every device that is here now: a shared step is undone only when no other lists it
  property bool active: false
  readonly property string helper: Th.helper("rigset-setup")
  readonly property var todo: info && info.steps ? info.steps.filter(s => !s.ok) : []
  readonly property var auto: todo.filter(s => s.kind !== "manual")
  readonly property var manual: todo.filter(s => s.kind === "manual")
  readonly property var needed: todo.filter(s => s.level === "required")
  readonly property bool manualOnly: todo.length > 0 && auto.length === 0
  readonly property bool canUndo: !!info && todo.length === 0 && !!info.steps && info.steps.some(s => s.logged)
  property string state: ""               // "" | applying | saved | failed
  property string msg: ""
  property bool hold: false               // keeps the strip a moment after a good run so the Done mark is seen
  property bool relogin: false
  signal changed()
  objectName: "setupNote"
  anchors.fill: parent
  function loc(o) {
    if (!o) return ""
    const es = Th.lang === "es" || (Th.lang === "" && Qt.locale().name.indexOf("es") === 0)
    return es ? o.es : o.en
  }
  function list(a) { return a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " " + Th.t("and") + " " + a[a.length - 1] }
  function json(t) { try { return JSON.parse(t) } catch (e) { return ({}) } }
  readonly property string title: needed.length > 0
    ? Th.t("Needs setup: %1").arg(needed.map(s => loc(s.what)).join(", "))
    : Th.t("Works better with setup: %1").arg(todo.filter(s => s.degrades).map(s => loc(s.degrades)).join(", "))
  readonly property string plan: manualOnly
    ? Th.t("This cannot be installed from here. Run: %1").arg(manual.map(s => s.command).join(" && "))
    : Th.t("It will %1.").arg(list(auto.map(s => loc(s.does)))) + (manual.length > 0 ? " " + Th.t("Also run yourself: %1").arg(manual.map(s => s.command).join(" && ")) : "")
  function reason(r) {
    const bad = (r.steps || []).find(s => !s.ok) || ({})
    if (bad.code === "polkit_dismissed") return Th.t("Cancelled. Nothing was changed.")
    if (bad.code === "download_failed") return Th.t("The download failed. Check your connection, then retry.")
    if (bad.code === "still_failing") return bad.error && bad.error.indexOf("no permission") === 0 ? Th.t("Still blocked: %1").arg(String(bad.error).slice(0, 110)) : Th.t("The change did not take effect yet. Retry.")
    if (bad.code === "manual") return Th.t("This needs a package that cannot be installed from here. Run: %1").arg(bad.command || "")
    if (bad.code === "shared_in_use") return Th.t("Another device still needs this.")
    return Th.t("Setup stopped: %1").arg(String(bad.error || "").slice(0, 110) || Th.t("unknown error"))
  }
  function done(text, undoing) {
    const r = json(text)
    relogin = !undoing && (r.steps || []).some(s => s.relogin)
    if (r.ok) {
      state = "saved"
      msg = (r.skipped && r.skipped.length > 0) ? Th.t("Skipped: %1").arg(r.skipped.map(s => loc(s.degrades)).join(", ")) : ""
      hold = true; holdT.interval = (relogin || msg !== "") ? 7000 : 1500; holdT.restart()
    } else { state = "failed"; msg = reason(r) }
    n.changed()                          // a new scan: the strip is gone by itself once every check passes
  }
  function run() {
    if (!info || proc.running) return
    if (manualOnly) { copy.command = ["wl-copy", manual[0].command]; copy.running = true; state = "saved"; msg = Th.t("Command copied."); hold = true; holdT.interval = 3000; holdT.restart(); return }
    state = "applying"; msg = ""; proc.undoing = false
    proc.command = ["python3", "-I", helper, "apply", info.device]
    proc.running = true
  }
  function undo() {
    if (!info || proc.running) return
    state = "applying"; msg = ""; proc.undoing = true
    proc.command = ["python3", "-I", helper, "undo", info.device, "--detected", detected.join(",")]
    proc.running = true
  }
  Process { id: copy }
  Process {
    id: proc
    property bool undoing: false
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: n.done(text, proc.undoing) }
    onExited: function(code) { if (n.state === "applying") { n.state = "failed"; n.msg = Th.t("Setup stopped: %1").arg(Th.t("unknown error")) } }
  }
  Timer { id: holdT; interval: 1500; onTriggered: { n.hold = false; n.state = ""; n.msg = ""; n.relogin = false } }

  Surf {
    id: strip
    visible: n.active && (n.todo.length > 0 || n.hold)
    width: Math.min(760, parent.width - 48)
    height: Math.max(64, col.implicitHeight + 28)
    x: Math.round((parent.width - width) / 2)
    y: parent.height - height - 18
    fillAlpha: 1
    z: 5
    Rectangle {
      x: 14; anchors.verticalCenter: parent.verticalCenter; width: 36; height: 36; radius: 18; color: Th.fa(0.07)
      Icon { anchors.centerIn: parent; name: "shield"; size: 18; color: Th.fg2 }
    }
    Column {
      id: col
      x: 62; anchors.verticalCenter: parent.verticalCenter; spacing: 3
      width: parent.width - 62 - btn.width - 32
      PText {
        width: parent.width; px: 13.5; font.weight: Font.DemiBold; wrapMode: Text.WordWrap; elide: Text.ElideNone
        text: n.todo.length > 0 ? n.title : (n.relogin ? Th.t("Setup done") : Th.t("Done"))
      }
      PText {
        width: parent.width; px: 12; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone
        color: n.state === "failed" ? Th.urgent : Th.mu
        text: n.state === "failed" ? n.msg
            : n.relogin ? Th.t("Log out and log in again: the new group counts only after that.")
            : (n.state === "saved" && n.msg !== "") ? n.msg
            : n.todo.length > 0 ? n.plan : ""
      }
    }
    Btn {
      id: btn
      anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter
      primary: true; icon: n.manualOnly ? "copy" : "shield"
      text: n.state === "applying" ? Th.t("Setting up…") : (n.state === "failed" ? Th.t("Retry") : (n.manualOnly ? Th.t("Copy command") : Th.t("Set up")))
      enabledState: n.state !== "applying" && n.todo.length > 0
      applyState: n.state === "applying" ? "applying" : (n.state === "saved" ? "saved" : (n.state === "failed" ? "failed" : "")); applyMsg: n.msg
      onClicked: n.run()
      onRetry: n.run()
    }
  }
  PText {
    id: undoLink
    visible: n.active && n.canUndo && !n.hold
    objectName: "undoSetup"
    anchors.right: parent.right; anchors.rightMargin: 24; anchors.bottom: parent.bottom; anchors.bottomMargin: 10
    text: Th.t("Undo setup"); px: 11; color: undoArea.containsMouse ? Th.fg2 : Th.mu; font.weight: Font.Normal; font.underline: undoArea.containsMouse
    Hit { name: Th.t("Undo setup"); id: undoArea; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: n.undo() }
  }
}
