import QtQuick
import QtQuick.Shapes

// Stroke icon on a 24 grid (the mockup's set), scaled to `size`.
Item {
  id: ic
  property string name: "mouse"
  property real size: 16
  property color color: Th.mu
  property real weight: 1.6
  readonly property var paths: ({"flat":"M3 12h18","command":"M15 6v12a3 3 0 1 0 3-3H6a3 3 0 1 0 3 3V6a3 3 0 1 0-3 3h12a3 3 0 1 0-3-3","command-fn":"M5 5h6v6H5z M5 5V3.5A1.5 1.5 0 1 0 3.5 5H5 M11 5h1.5A1.5 1.5 0 1 0 11 3.5V5 M5 11H3.5A1.5 1.5 0 1 0 5 12.5V11 M11 11v1.5A1.5 1.5 0 1 0 12.5 11H11","terminal":"M4 17l6-6-6-6 M12 19h8","terminal-fn":"M3 4l5 5-5 5 M10 14h3","laptop":"M20 16V7a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v9 M2 20h20 M2 20l1-4h18l1 4","phone":"M7 2h10a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1z M11 18h2","gamepad":"M6 11h4 M8 9v4 M15 12h.01 M18 10h.01 M17.3 5H6.7a4 4 0 0 0-3.9 3.1L1.4 15a3 3 0 0 0 5.3 2.3L8 15h8l1.3 2.3a3 3 0 0 0 5.3-2.3l-1.4-6.9A4 4 0 0 0 17.3 5z","note":"M9 18V5l12-2v13 M9 18a3 3 0 1 1-6 0a3 3 0 1 1 6 0z M21 16a3 3 0 1 1-6 0a3 3 0 1 1 6 0z","film":"M5 4h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z M7 4v16 M17 4v16 M3 9h4 M3 15h4 M17 9h4 M17 15h4","speaker-off":"M11 5 6 9H3v6h3l5 4z M22 9l-6 6 M16 9l6 6","speaker":"M11 5 6 9H3v6h3l5 4z M15.5 8.5a5 5 0 0 1 0 7 M18.5 5.5a9 9 0 0 1 0 13","headphones":"M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 18 0v7a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3","pause":"M8 5v14 M16 5v14","mic-off":"M2 2l20 20 M18.89 13.23A7 7 0 0 0 19 12v-2 M5 10v2a7 7 0 0 0 12 5 M15 9.34V5a3 3 0 0 0-5.68-1.33 M9 9v3a3 3 0 0 0 5.12 2.12 M12 19v3","bat":"M4 7h14a1.5 1.5 0 0 1 1.5 1.5v7A1.5 1.5 0 0 1 18 17H4a1.5 1.5 0 0 1-1.5-1.5v-7A1.5 1.5 0 0 1 4 7z M22 10.5v3","bt":"M7 7l10 10-5 5V2l5 5L7 17","rigset":"M7.2 9.7H21.2A7 7 0 0 0 7.2 9.7ZM2.8 14.3H16.8A7 7 0 0 1 2.8 14.3Z","monitor":"M5 4h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z M8 20h8 M12 16v4","swords":"M14.5 17.5 3 6V3h3l11.5 11.5 M13 19l6-6 M16 16l4 4 M19 21l2-2 M14.5 6.5 18 3h3v3l-3.5 3.5 M5 14l4 4 M7 17l-3 3 M3 19l2 2","target":"M20 12a8 8 0 1 1-16 0a8 8 0 1 1 16 0z M15 12a3 3 0 1 1-6 0a3 3 0 1 1 6 0z M12 2v4 M12 18v4 M2 12h4 M18 12h4","bolt":"M13 2 5 13h6l-1 9 8-11h-6z","mouse":"M12 2.5a6 6 0 0 1 6 6v7a6 6 0 0 1-12 0v-7a6 6 0 0 1 6-6z M12 2.5v6","layers":"M12 3l9 5-9 5-9-5z M3 13l9 5 9-5","chip":"M8 6h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z M9 2v3 M15 2v3 M9 19v3 M15 19v3 M2 9h3 M2 15h3 M19 9h3 M19 15h3","star":"M12 3l2.7 5.6 6.1.8-4.5 4.2 1.1 6-5.4-3-5.4 3 1.1-6-4.5-4.2 6.1-.8z","minus":"M6 12h12","plus":"M12 6v12 M6 12h12","search":"M17 11a6 6 0 1 1-12 0a6 6 0 1 1 12 0z M20 20l-4-4","kbd":"M4.5 6h15a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-15a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z M6 10h.01 M10 10h.01 M14 10h.01 M18 10h.01 M7 14h10","play":"M7 5v14l11-7z","check":"M5 12l5 5 9-10","dpi":"M4 18V9 M10 18V5 M16 18v-7 M21 18v-4","copy":"M10 8h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-8a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2z M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2","undo":"M9 14L4 9l5-5 M4 9h10a6 6 0 0 1 0 12h-3","moon":"M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z","shield":"M12 3L4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z","usb":"M12 17V5 M10 6l2-3 2 3z M14.5 19.5a2.5 2.5 0 1 1-5 0a2.5 2.5 0 1 1 5 0z M12 14l-6-3V8 M4.5 5h3v3h-3z M12 11l5-3 M18.5 6.5a1.5 1.5 0 1 1-3 0a1.5 1.5 0 1 1 3 0z","lock":"M6 11h12v9H6z M8.5 11V8a3.5 3.5 0 0 1 7 0v3","unlock":"M6 11h12v9H6z M8.5 11V8a3.5 3.5 0 0 1 6.9-1","external":"M14 4h6v6 M20 4l-9 9 M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5","plug":"M9 3v5 M15 3v5 M6 8h12v3a6 6 0 0 1-12 0z M12 17v4","wifi":"M5 12a10 10 0 0 1 14 0 M8.5 15.5a5 5 0 0 1 7 0 M12 19h.01","warn":"M12 3L2 20h20z M12 10v4 M12 17h.01","gear":"M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z M15 12a3 3 0 1 1-6 0a3 3 0 1 1 6 0z","help":"M21 12a9 9 0 1 1-18 0a9 9 0 1 1 18 0z M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 1-1 1.7 M12 17h.01","up":"M6 15l6-6 6 6","down":"M6 9l6 6 6-6","x":"M6 6l12 12 M18 6L6 18","rec":"M18 12a6 6 0 1 1-12 0a6 6 0 1 1 12 0z M13.5 12a1.5 1.5 0 1 1-3 0a1.5 1.5 0 1 1 3 0z","mic":"M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3z M5 11a7 7 0 0 0 14 0 M12 18v3 M9 21h6","eye":"M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z M15 12a3 3 0 1 1-6 0a3 3 0 1 1 6 0z","eyeoff":"M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z M15 12a3 3 0 1 1-6 0a3 3 0 1 1 6 0z M4 4l16 16","edit":"M4 20h4L19 9l-4-4L4 16z M13 7l4 4","waves":"M2 10v4 M6 6v12 M10 3v18 M14 7v10 M18 5v14 M22 10v4","hp-off":"M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 18 0v7a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3 M3 3l18 18"})
  width: size
  height: size
  Shape {
    width: 24
    height: 24
    scale: ic.size / 24
    transformOrigin: Item.TopLeft
    preferredRendererType: Shape.CurveRenderer
    ShapePath {
      strokeColor: ic.color
      fillColor: "transparent"
      strokeWidth: ic.weight
      capStyle: ShapePath.RoundCap
      joinStyle: ShapePath.RoundJoin
      PathSvg { path: ic.paths[ic.name] || "" }
    }
  }
}
