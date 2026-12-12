import QtQuick
import Quickshell.Io
import qs.Commons

// Page of a device without full controls, laid out like the G PRO card:
// hero stage on the left, section tabs and a big headline on the right.
// Keychron Q3 has its own page (Q3Page.qml), the Blue Yeti Nano too (YetiPage.qml);
// any other keyboard or mouse gets this basic page: battery, connection and
// device info, all read passively.
Item {
  id: pg
  property var e: ({})
  property bool active: false
  property int tab: defaultTab
  width: 1128; height: 748
  readonly property string linkText: e.link === "bluetooth" ? "Bluetooth" : (e.link === "receiver" ? Th.t("Receiver") : "USB")
  readonly property string linkIcon: e.link === "bluetooth" ? "bt" : (e.link === "receiver" ? "wifi" : "usb")
  readonly property var pw: e.power || null
  readonly property var lvl: ({ "Full": 100, "High": 80, "Normal": 50, "Low": 15, "Critical": 5 })
  readonly property int batPct: pw ? (pw.pct >= 0 ? pw.pct : (lvl[pw.level] || -1)) : -1
  readonly property bool batExact: !!pw && pw.pct >= 0
  readonly property string powerText: !pw ? Th.t("No battery \u00b7 cable powered")
    : pw.state === "full" ? Th.t("Charged \u00b7 cable")
    : pw.state === "charging" ? Th.t("Charging")
    : (batPct >= 0 && batPct <= 5 ? Th.t("Battery critical") : (batPct >= 0 && batPct <= 15 ? Th.t("Battery low") : Th.t("On battery")))
  readonly property color batTone: !pw ? Th.mu : (pw.state !== "battery" ? Th.good : (batPct <= 5 ? Th.urgent : (batPct <= 15 ? Th.warn : Th.fg)))
  readonly property color tone: Th.neutral   // no modes: same neutral tint as its tile
  readonly property var tabs: [ { ic: "bat", n: "Battery", on: true }, { ic: "chip", n: "Device", on: true } ]
  readonly property int defaultTab: 0
  readonly property int infoTab: 1
  readonly property bool overview: tab === 0
  function tabStep(d) { let i = tab; for (let k = 0; k < tabs.length; k++) { i = (i + d + tabs.length) % tabs.length; if (tabs[i].on) { tab = i; return } } }
  function setTab(i) { if (i >= 0 && i < tabs.length && tabs[i].on) tab = i }
  readonly property string eid: e.id || ""
  // no keys on this page
  function key(k) { }

  // ---- device info (passive sysfs reads)
  property string fw: ""
  onActiveChanged: if (active) readSys()
  onEidChanged: { tab = defaultTab; if (active) readSys() }
  function readSys() {
    if (!e.vid || sysProc.running) return
    sysProc.command = ["sh", "-c", "for d in /sys/bus/usb/devices/*/; do if [ -f $d/idVendor ] && [ \"$(cat $d/idVendor)\" = " + e.vid + " ] && [ \"$(cat $d/idProduct)\" = " + e.pid + " ]; then echo \"$(cat $d/product 2>/dev/null) \u00b7 bcd $(cat $d/bcdDevice 2>/dev/null) \u00b7 USB $(cat $d/version 2>/dev/null | tr -d ' ')\"; break; fi; done"]
    sysProc.running = true
  }
  Process { id: sysProc; stdout: StdioCollector { waitForEnd: true; onStreamFinished: pg.fw = String(text).trim() } }

  // ---- the shared device frame: photo, tabs, status, headline, hints
  DeviceFrame {
    id: fr
    e: pg.e; tone: pg.tone; tabs: pg.tabs; tab: pg.tab
    cap1: String(pg.e.name || "").replace(/^Logitech /i, "").toUpperCase()
    cap2: pg.linkText.toUpperCase() + (pg.pw ? " · " + Th.t("BATTERY") : "")
    onTabPick: function(i) { pg.setTab(i) }
    statusKind: pg.batExact ? "battery" : "chip"
    batteryPct: pg.batExact ? pg.batPct : -1
    batteryCharging: !!pg.pw && pg.pw.state === "charging"
    statusIcon: pg.linkIcon
    statusText: pg.linkText
    statusTone: Th.good

    // headline
    listMode: !pg.overview
    eyebrow: pg.tab === pg.infoTab ? Th.t("DEVICE") : String(pg.e.name || "").replace(/^Logitech /i, "").toUpperCase()
    eyebrowMeta: pg.tab === pg.infoTab ? Th.t("Read from the kernel and BlueZ") : pg.powerText
    numValue: pg.batExact ? Math.max(0, pg.batPct) : -1
    numText: pg.batExact ? "" : (pg.pw ? Th.t(pg.pw.level || "–") : Th.t("Wired"))
    numColor: pg.batTone
    unit: pg.batExact ? "% " + Th.t("BATTERY") : ""

    // control rows (same style as Report rate)
    Item {
      visible: pg.overview; width: 600; height: FrameMetrics.row(1) + FrameMetrics.rowH + 8
      Item {
        y: FrameMetrics.row(0); width: 600; height: FrameMetrics.rowH
        PText { y: 8; width: FrameMetrics.labelW; text: Th.t("Power"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
        Row { x: FrameMetrics.ctlX; y: 6; spacing: 8
          Icon { name: !pg.pw ? "plug" : (pg.pw.state === "charging" ? "bolt" : (pg.pw.state === "full" ? "plug" : "bat")); size: 18; color: pg.batTone; anchors.verticalCenter: parent.verticalCenter }
          PText { text: pg.powerText; color: Th.fg2; px: 13; font.weight: Font.Normal; anchors.verticalCenter: parent.verticalCenter } }
      }
      Item {
        y: FrameMetrics.row(1); width: 600; height: FrameMetrics.rowH
        PText { y: 8; width: FrameMetrics.labelW; text: Th.t("Connection"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
        Row { x: FrameMetrics.ctlX; y: 6; spacing: 8
          Icon { name: pg.linkIcon; size: 18; color: Th.good; anchors.verticalCenter: parent.verticalCenter }
          PText { text: pg.linkText + " · " + Th.t("connected"); color: Th.fg2; px: 13; font.weight: Font.Normal; anchors.verticalCenter: parent.verticalCenter } }
      }
    }

    // device info rows
    Item {
      visible: pg.tab === pg.infoTab; width: 600; height: FrameMetrics.listRow(5)
      InfoRows {
        y: FrameMetrics.listRow(0)
        rows: [
          [Th.t("Model"), pg.e.name || "–"],
          [Th.t("Connection"), pg.linkText],
          [Th.t("Battery"), pg.pw ? (pg.batExact ? pg.batPct + " %" : Th.t(pg.pw.level)) : "–"],
          [Th.t("Power"), pg.powerText],
          [Th.t("Vendor : product"), (pg.e.vid || "–") + " : " + (pg.e.pid || "–")]
        ]
      }
    }
  }
}
