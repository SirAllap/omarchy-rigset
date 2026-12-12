import QtQuick
import qs.Commons
import QtQuick.Controls
import "../js/modetone.js" as MT
import "../js/railfit.js" as RF

// Device switcher: All, then mice, then keyboards.
Item {
  id: rail
  required property var devs
  required property string cur
  required property var st
  signal pick(string id)
  // the chosen sound output (default sink) and which tile or the System audio button carries the "Sound here" marker
  readonly property string outId: MT.outputOwner(FxState.outSink, rail.devs)
  // the sink is read once a second only while the panel is open (the panel keeps its content after a close)
  property bool open: true
  property bool reading: false
  function syncRead() { if (rail.open === rail.reading) return; rail.reading = rail.open; FxState.outUse(rail.open) }
  onOpenChanged: syncRead()
  Component.onCompleted: syncRead()
  Component.onDestruction: if (rail.reading) FxState.outUse(false)
  height: 56
  readonly property var items: {
    if (!rail.devs) return [{ id: "all", label: Th.t("All"), icon: "layers" }]
    const m = [{ id: "all", label: Th.t("All"), icon: "layers" }]
    for (const k of ["mouse", "keyboard", "mic", "headphones", "monitor"]) {
      const g = (rail.devs || []).filter(e => e.kind === k)
      if (!g.length) continue
      m.push({ sep: true })
      for (const e of g) m.push({ id: e.id, label: e.short, icon: k === "mouse" ? "mouse" : (k === "mic" ? "mic" : (k === "headphones" ? "headphones" : (k === "monitor" ? "monitor" : "kbd"))), e: e })
    }
    return m
  }
  Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Th.fa(0.06) }
  // the strip lives in the room left of the speaker (40) and gear (40) buttons: never under them
  readonly property real stripW: rail.width - 22 - (22 + 44 + 40 + 12)
  readonly property var fitInfo: {
    const a = []
    for (let i = 0; i < strip.children.length; i++) {
      const c = strip.children[i]
      if (c && c.fullW !== undefined) a.push({ sep: c.sep, full: c.fullW, compact: c.compactW })
    }
    return RF.fit(a, strip.spacing, rail.stripW)
  }
  readonly property bool compact: fitInfo.compact
  Flickable {
    id: fl
    x: 22; y: 0; width: rail.stripW; height: 56; clip: true
    contentWidth: strip.width; contentHeight: 56
    flickableDirection: Flickable.HorizontalFlick; boundsBehavior: Flickable.StopAtBounds
    // keep the chosen tab in view
    function reveal(it) { if (it.x < contentX) contentX = it.x; else if (it.x + it.width > contentX + width) contentX = it.x + it.width - width }
    WheelHandler { acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad; onWheel: function(e) { const d = e.angleDelta.x || e.angleDelta.y; fl.contentX = Math.max(0, Math.min(fl.contentWidth - fl.width, fl.contentX - d)) } }
    Row {
      id: strip
      y: 11; spacing: 4
      Repeater {
        model: rail.items
        Item {
          id: it
          required property var modelData
          readonly property bool sep: !!modelData.sep
          readonly property bool on: !sep && modelData.id === rail.cur
          readonly property bool showLabel: on || !rail.compact
          readonly property real fullW: sep ? 17 : lab.implicitWidth + 44
          readonly property real compactW: sep ? 17 : (on ? fullW : 40)
          width: sep ? 17 : (showLabel ? fullW : 40); height: 34
          onOnChanged: if (on) fl.reveal(it)
          Rectangle { visible: it.sep; anchors.centerIn: parent; width: 1; height: 18; color: Th.fa(0.12) }
          Rectangle {
            visible: !it.sep; anchors.fill: parent; radius: 10
            color: it.on ? Th.fa(0.08) : (ma.containsMouse ? Th.fa(0.04) : "transparent")
            border.width: it.on ? 1 : 0; border.color: Th.fa(0.1)
            Behavior on color { ColorAnimation { duration: Style.duration(140) } }
          }
          Row {
            visible: !it.sep; anchors.centerIn: parent; spacing: 8
            Icon { name: it.sep ? "mouse" : it.modelData.icon; size: 15; color: it.on ? Th.c : Th.mu; anchors.verticalCenter: parent.verticalCenter }
            PText { id: lab; visible: it.showLabel; text: it.sep ? "" : it.modelData.label; px: 13.5; color: it.on ? Th.fg : Th.mu; anchors.verticalCenter: parent.verticalCenter }
          }
          Hit { name: it.sep ? "" : it.modelData.label; role: Accessible.PageTab; checked: it.on; id: ma; anchors.fill: parent; enabled: !it.sep; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: rail.pick(it.modelData.id) }
          ToolTip { visible: ma.containsMouse && !it.sep && !it.showLabel; text: it.sep ? "" : it.modelData.label; delay: 300 }
        }
      }
    }
  }
  // soft fade where the strip is cut off
  Rectangle {
    visible: fl.contentX > 1; x: 22; y: 0; width: 26; height: 56; z: 1
    gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Th.bg1 } GradientStop { position: 1; color: "transparent" } }
  }
  Rectangle {
    visible: fl.contentX < fl.contentWidth - fl.width - 1; x: 22 + rail.stripW - 26; y: 0; width: 26; height: 56; z: 1
    gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: "transparent" } GradientStop { position: 1; color: Th.bg1 } }
  }
  // System audio: not a device, so it sits apart at the far right, icon only
  Item {
    id: sys
    readonly property bool on: rail.cur === "sysaudio"
    anchors.right: parent.right; anchors.rightMargin: 22 + 44; y: 11; width: 40; height: 34
    Rectangle {
      anchors.fill: parent; radius: 10
      color: sys.on ? Th.fa(0.08) : (sma.containsMouse ? Th.fa(0.04) : "transparent")
      border.width: sys.on ? 1 : 0; border.color: Th.fa(0.1)
      Behavior on color { ColorAnimation { duration: Style.duration(140) } }
    }
    readonly property bool here: rail.outId === "sysaudio"   // PC audio (or any output with no tile) is the chosen sound output
    Rectangle { visible: sys.here; anchors.fill: parent; radius: 10; color: Qt.alpha(Th.c, 0.12); border.width: 1; border.color: Qt.alpha(Th.c, 0.7) }
    Icon { name: "speaker"; size: 17; color: sys.on || sys.here ? Th.c : Th.mu; anchors.centerIn: parent }
    Rectangle { visible: sys.here; width: 7; height: 7; radius: 3.5; color: Th.c; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 3 }
    Hit { name: Th.t("System audio"); role: Accessible.PageTab; checked: sys.on; id: sma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: rail.pick("sysaudio") }
  }
  // Settings: the gear at the far right, next to the volume icon
  Item {
    id: gear
    readonly property bool on: rail.cur === "settings"
    anchors.right: parent.right; anchors.rightMargin: 22; y: 11; width: 40; height: 34
    Rectangle {
      anchors.fill: parent; radius: 10
      color: gear.on ? Th.fa(0.08) : (gma.containsMouse ? Th.fa(0.04) : "transparent")
      border.width: gear.on ? 1 : 0; border.color: Th.fa(0.1)
      Behavior on color { ColorAnimation { duration: Style.duration(140) } }
    }
    Icon { name: "gear"; size: 17; color: gear.on ? Th.c : Th.mu; anchors.centerIn: parent }
    Hit { name: Th.t("Settings"); role: Accessible.PageTab; checked: gear.on; id: gma; objectName: "gearButton"; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: rail.pick("settings") }
  }
}
