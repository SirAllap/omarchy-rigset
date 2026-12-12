import QtQuick

// Keyboard drawn from a Vial-style key list, scaled to fit this item (aspect kept, centred). No device name lives here.
//   keys    [{ x, y, w, h, r, rx, ry, row, col, enc, dir }] in key units (1u = one key). x,y = top-left before rotation;
//           r = degrees around (rx, ry) (units, absolute); enc = encoder index or -1; dir 0/1 = the two halves of an encoder
//   labels  one string per key; "\n" splits a small top line from a big bottom line ("LT 3\nEsc")
//   marks   optional per-key state: "" | "applying" | "saved" | "failed"
Item {
  id: km
  property var keys: []
  property var labels: []
  property int selected: -1
  property var marks: []
  property color dotColor: Th.warn
  property var dots: []          // optional per-key bool: a small dot, bottom right (a key that differs, e.g. in the Game view)
  property real pad: 6
  signal picked(int index)

  // bounding box of every key corner, rotation included, in units
  readonly property var box: {
    var x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9
    for (var i = 0; i < keys.length; i++) {
      var k = keys[i], a = (k.r || 0) * Math.PI / 180, cs = Math.cos(a), sn = Math.sin(a)
      var rx = k.rx === undefined ? k.x : k.rx, ry = k.ry === undefined ? k.y : k.ry
      var cx = [k.x, k.x + k.w, k.x + k.w, k.x], cy = [k.y, k.y, k.y + k.h, k.y + k.h]
      for (var j = 0; j < 4; j++) {
        var dx = cx[j] - rx, dy = cy[j] - ry
        var px = rx + dx * cs - dy * sn, py = ry + dx * sn + dy * cs
        x0 = Math.min(x0, px); x1 = Math.max(x1, px); y0 = Math.min(y0, py); y1 = Math.max(y1, py)
      }
    }
    return keys.length ? { x: x0, y: y0, w: x1 - x0, h: y1 - y0 } : { x: 0, y: 0, w: 1, h: 1 }
  }
  // px per unit
  readonly property real u: Math.max(1, Math.min((width - 2 * pad) / box.w, (height - 2 * pad) / box.h))
  readonly property real ox: (width - box.w * u) / 2 - box.x * u
  readonly property real oy: (height - box.h * u) / 2 - box.y * u
  readonly property real gap: Math.max(1.5, u * 0.05)

  Repeater {
    model: km.keys.length
    delegate: Item {
      id: kd
      required property int index
      readonly property var k: km.keys[index]
      readonly property bool enc: k.enc !== undefined && k.enc >= 0
      readonly property bool sel: km.selected === index
      readonly property string mark: km.marks && km.marks[index] ? km.marks[index] : ""
      readonly property string lab: km.labels && km.labels[index] !== undefined ? String(km.labels[index]) : ""
      readonly property int nl: lab.indexOf("\n")
      readonly property string small: nl >= 0 ? lab.substring(0, nl) : ""
      readonly property string big: nl >= 0 ? lab.substring(nl + 1) : lab
      x: km.ox + k.x * km.u
      y: km.oy + k.y * km.u
      width: k.w * km.u
      height: k.h * km.u
      transform: Rotation {
        angle: kd.k.r || 0
        origin.x: ((kd.k.rx === undefined ? kd.k.x : kd.k.rx) - kd.k.x) * km.u
        origin.y: ((kd.k.ry === undefined ? kd.k.y : kd.k.ry) - kd.k.y) * km.u
      }
      Rectangle {
        id: cap
        x: km.gap / 2; y: km.gap / 2
        width: parent.width - km.gap; height: parent.height - km.gap
        // encoders are round knobs, keys are rounded rects
        radius: kd.enc ? Math.min(width, height) / 2 : Math.min(width, height) * 0.14
        color: kd.sel ? Qt.alpha(Th.c, 0.18) : (hov.containsMouse ? Th.fa(0.14) : Th.fa(kd.enc ? 0.09 : 0.06))
        border.width: kd.sel ? 2 : 1
        border.color: kd.sel ? Th.c : (hov.containsMouse ? Th.fa(0.4) : Th.fa(0.2))
        Behavior on color { ColorAnimation { duration: 90 } }
        // encoder half: a small notch on the side it turns to
        Rectangle {
          visible: kd.enc
          width: Math.max(3, cap.width * 0.09); height: width; radius: width / 2
          color: kd.sel ? Th.c : Th.mu
          anchors.verticalCenter: parent.verticalCenter
          x: kd.k.dir === 1 ? parent.width - width - cap.width * 0.07 : cap.width * 0.07
        }
        // legend: small line on top, big line below; both shrink to fit inside the cap, never overflow
        Column {
          anchors.centerIn: parent
          width: cap.width - (kd.enc ? cap.width * 0.34 : 6)
          spacing: 0
          PText {
            visible: kd.small !== ""
            width: parent.width; horizontalAlignment: Text.AlignHCenter
            text: kd.small; color: Th.mu
            px: Math.max(6, Math.min(cap.height * 0.24, 11))
            fontSizeMode: Text.Fit; minimumPointSize: 3
            height: Math.ceil(px * 1.2)
            elide: Text.ElideNone
          }
          PText {
            width: parent.width; horizontalAlignment: Text.AlignHCenter
            text: kd.big; color: kd.sel ? Th.c : Th.fg
            px: Math.max(7, Math.min(cap.height * (kd.small !== "" ? 0.34 : 0.4), 16))
            fontSizeMode: Text.Fit; minimumPointSize: 3
            height: Math.ceil(px * 1.2)
            elide: Text.ElideNone
          }
        }
        // differs-dot, bottom right
        Rectangle {
          visible: km.dots && km.dots[kd.index] === true
          width: 6; height: 6; radius: 3
          x: parent.width - width - 4; y: parent.height - height - 4
          color: km.dotColor
        }
        // apply state dot, top right
        Rectangle {
          visible: kd.mark !== ""
          width: 7; height: 7; radius: 3.5
          x: parent.width - width - 4; y: 4
          color: kd.mark === "saved" ? Th.good : (kd.mark === "failed" ? Th.urgent : Th.warn)
          SequentialAnimation on opacity {
            running: kd.mark === "applying"; loops: Animation.Infinite
            NumberAnimation { to: 0.35; duration: 450 }
            NumberAnimation { to: 1; duration: 450 }
          }
        }
      }
      // hit area follows the rotated item (MouseArea is inside the transform)
      Hit { name: kd.big !== "" ? kd.big : kd.small; role: Accessible.RadioButton; checked: kd.sel;
        id: hov
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: km.picked(kd.index)
      }
    }
  }
}
