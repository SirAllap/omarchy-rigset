import QtQuick

// Thin 3 px scroll indicator for an inner Flickable or GridView (same look as
// the one in DeviceFrame). Put it next to `target`, in the same parent.
Rectangle {
  id: cue
  property Flickable target: null
  readonly property bool over: !!target && target.contentHeight > target.height + 1
  visible: over && target.visible
  x: over ? target.x + target.width - width - 1 : 0
  y: over ? target.y + target.height * target.visibleArea.yPosition : 0
  width: 3
  height: over ? Math.max(24, target.height * target.visibleArea.heightRatio) : 0
  radius: 1.5
  color: Th.fa(0.25)
}
