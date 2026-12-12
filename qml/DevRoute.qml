import QtQuick

// MX ROUTING. Drop-in for DevPage in RigsetPanel: same properties and functions
// (e, active, tab, tabStep, setTab, key). MX Master 3 and MX Keys Mini over Bluetooth
// get their own page; every other device still gets DevPage, untouched.
Item {
  id: rt
  property var e: ({})
  property bool active: false
  width: 1128; height: 748
  readonly property bool mxm: e.link === "bluetooth" && /MX Master 3/i.test(e.name || "")
  readonly property bool mxk: e.link === "bluetooth" && /MX Keys/i.test(e.name || "")
  readonly property var cur: mxm && lm.item ? lm.item : (mxk && lk.item ? lk.item : basicPage)
  readonly property int tab: cur.tab
  function tabStep(d) { cur.tabStep(d) }
  function setTab(i) { cur.setTab(i) }
  function key(k) { cur.key(k) }

  DevPage { id: basicPage; visible: rt.cur === basicPage; active: rt.active && rt.cur === basicPage; e: rt.e }
  Loader { id: lm; active: rt.mxm; sourceComponent: Component { MxMasterPage { e: rt.e; active: rt.active } } }
  Loader { id: lk; active: rt.mxk; sourceComponent: Component { MxKeysPage { e: rt.e; active: rt.active } } }
}
