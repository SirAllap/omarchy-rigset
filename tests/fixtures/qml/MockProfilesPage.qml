import QtQuick
import "../../../qml"

// ProfilesPage on a fake store: Acme Arena rule -> Gaming; the row shows the profile's default stage (800), same as the Gaming card.
Item {
  id: mk
  width: 600; height: 748
  property bool active: false
  property alias store: fake
  property alias page: pg
  QtObject {
    id: fake
    property bool live: true
    property bool auto: true
    property bool autoLive: true
    property int liveApp: 0
    property int cur: 1
    property int dpiMin: 100
    property var after: ({ mode: "previous", wait: 3, fsOnly: false })
    property var profiles: [{ dpi: 400, rate: 1 }, { dpi: 800, rate: 1 }, { dpi: 1600, rate: 1 }, { dpi: 400, rate: 2 }]
    property var apps: [{ name: "Acme Arena", match: "acmearena", cls: "acmearena", by: "class", enabled: true, profile: 1, dpi: 0, rate: 0, icon: "" }]
    property var windows: []
    property var autoPrev: ({ dpi: 800, rate: 1, onboard: true, prof: 0 })
    function selectProfile(i, q) {}
    property var winIcons: ({})
    function loadWindows() {}
    function ensureIcon(i) {}
    function setApp(i, k, v) {}
    function removeApp(i) {}
    function addApp() {}
    function setAuto(on) {}
    function setAfter(k, v) {}
    function clampDpi(v) { return v }
  }
  ProfilesPage { id: pg; width: 600; height: 748; st: fake; active: mk.active }
}
