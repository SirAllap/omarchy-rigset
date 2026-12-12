pragma Singleton
import QtQuick

// Geometry of the G PRO card (CardView, Hero, Battery, PerfPage, DevicePage),
// copied here so DeviceFrame lays every other device out on the same grid.
// The PRO X files are the reference and are never edited: if one of these
// numbers changes there, change it here on purpose (see README of the frame).
QtObject {
  // card
  readonly property int cardW: 1128
  readonly property int cardH: 748
  readonly property int colX: 484                 // right column origin
  readonly property int colW: 600

  // header row: switcher, tabs and the right-hand status item share one control height and one centre line
  readonly property int hdrY: 20
  readonly property int ctlH: 34
  readonly property int ctlRadius: 10
  readonly property int hdrCy: hdrY + ctlH / 2    // 37

  // tabs (CardView tabBar)
  readonly property int tabY: hdrY
  readonly property int tabH: ctlH
  readonly property int tabW: 480
  readonly property int tabSpacing: 4
  readonly property int tabPad: 28
  readonly property int tabIcon: 15
  readonly property real tabPx: 13.5
  readonly property int tabRadius: ctlRadius

  // top-left switcher pill (CardView pillRow)
  readonly property int swX: 26
  readonly property int swY: hdrY
  readonly property int swH: ctlH
  readonly property int swRadius: ctlRadius
  readonly property int swPillH: ctlH - 8         // 4 px inset inside the box
  readonly property int swPillRadius: 7
  readonly property int swInset: 4
  readonly property int swPillPad: 22
  readonly property int swIcon: 16
  readonly property real swPx: 13

  // top-right status: Battery and Chip are one control high, centred on the header line
  readonly property int statusY: hdrY
  readonly property int statusH: ctlH
  readonly property int chipH: ctlH
  readonly property int chipY: hdrY

  // photo stage (Hero): centred on x 242, 290 wide at top 72 on tab 0, 250 at 96 elsewhere
  readonly property int heroCx: 242
  readonly property int heroWPerf: 290
  readonly property int heroTopPerf: 72
  readonly property int heroWTab: 250
  readonly property int heroTopTab: 96
  readonly property real heroRatio: 852 / 440

  // engraved caption
  readonly property int capY1: 672
  readonly property int capY2: 694
  readonly property int capW: 380
  readonly property real capPx1: 11
  readonly property real capPx2: 10.5
  readonly property real capSp1: 0.32
  readonly property real capSp2: 0.2
  readonly property real capA1: 0.62
  readonly property real capA2: 0.55

  // eyebrow (accent label + meta line)
  readonly property int eyebrowX: 2
  readonly property int eyebrowY: 86              // the kicker: ONE y on every tab of every page (hero and list tabs alike)
  readonly property real eyebrowPx: 12
  readonly property real eyebrowLs: 0.72

  // big numeral (PerfPage): Odo 188 Medium, item x -10 y 120 h 190, Odo y -10
  readonly property int numX: -10
  readonly property int numY: 120
  readonly property int numH: 190
  readonly property int numPx: 188
  readonly property int numOdoY: -10
  readonly property real numBase: 0.9135          // baseline of Inter, in em, from the top of its 1.1 em box
  readonly property int unitPx: 22
  readonly property real unitLs: 3.08
  readonly property int unitGap: 4
  readonly property real unitY: numOdoY + numPx * numBase - unitPx * 0.969

  // body: control rows (label column 86 wide, control at x 100, pitch 50, rows 34 high)
  readonly property int rowFirst: 352             // PerfPage ruler
  readonly property int rowPitch: 50
  readonly property int rowH: 34
  readonly property int labelW: 86
  readonly property int ctlX: 100
  readonly property int hintY: 9                  // right-hand hint text inside a row
  readonly property real labelPx: 12.5
  readonly property real hintPx: 12

  // body viewport: scrolls, nothing else does
  readonly property int bodyTop: 330              // with a numeral
  readonly property int listTop: 110              // list pages
  readonly property int bodyBottom: 700

  // key / value list (DevicePage)
  readonly property int listFirst: 118
  readonly property int listRowH: 38
  readonly property int listLabelW: 150
  readonly property int listValueX: 150

  // footer hints
  readonly property int hintsRight: 36
  readonly property int hintsY: 748 - 22 - 17
  readonly property int hintsSpacing: 18
  readonly property real hintsPx: 11


  // y of control row i, and of list row i, inside the body slot
  function row(i) { return rowFirst - bodyTop + rowPitch * i }
  function listRow(i) { return listFirst - listTop + listRowH * i }
  // card y -> body slot y
  function b(y) { return y - bodyTop }
  function l(y) { return y - listTop }
}
