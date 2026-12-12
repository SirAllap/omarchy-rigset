"""No floating bubble in any page: no qml file defines or calls toast, and none instantiates a floating notification.
Feedback lives on the clicked control (ApplyState: applying / saved / failed with the full error + Retry).
The desktop OSDs that live outside the panel (profile OSD, mic-mute OSD) are the only files allowed
to hold the bubble, and only BarWidget / MicMute may instantiate them. Run: python3 -I tests/test_no_toast.py"""
import os, re, unittest

HERE = os.path.dirname(os.path.realpath(__file__))
QML = os.path.join(HERE, "..", "qml")
OSD = {"Toast.qml", "ToastBadge.qml", "BubbleShape.qml", "MicMute.qml", "Store.qml", "qmldir"}
FLOATING = re.compile(r"\b(ToastBadge|Toast|BubbleShape)\s*\{")


def files():
    return sorted(f for f in os.listdir(QML) if f.endswith(".qml") or f == "qmldir")


def read(f):
    with open(os.path.join(QML, f), encoding="utf-8") as fh:
        return fh.read()


class NoToast(unittest.TestCase):
    def test_no_page_defines_or_calls_toast(self):
        for f in files():
            if f in OSD:
                continue
            for n, line in enumerate(read(f).splitlines(), 1):
                self.assertIsNone(re.search(r"toast", line, re.I), "%s:%d %s" % (f, n, line.strip()[:100]))

    def test_no_page_instantiates_a_floating_notification(self):
        for f in files():
            if f in OSD:
                continue
            self.assertIsNone(FLOATING.search(read(f)), f)

    def test_no_floating_overlay_window_for_notices(self):
        # PanelWindow / PopupWindow = a floating overlay. Allowed: Toast (profile OSD), MicMute (mic-mute OSD),
        # TipCard (hover tooltip, not a notice). Anything else, e.g. a connect pill, fails here.
        allowed = {"Toast.qml", "MicMute.qml", "TipCard.qml"}
        win = re.compile(r"\b(PanelWindow|PopupWindow)\s*\{")
        root = os.path.join(HERE, "..")
        names = [os.path.join(QML, f) for f in files()] + [os.path.join(root, f) for f in os.listdir(root) if f.endswith(".qml")]
        for path in names:
            if os.path.basename(path) in allowed:
                continue
            with open(path, encoding="utf-8") as fh:
                self.assertIsNone(win.search(fh.read()), os.path.basename(path))
        self.assertFalse(os.path.exists(os.path.join(QML, "ConnToast.qml")))
        self.assertNotIn("ConnToast", read("qmldir"))

    def test_the_frame_has_no_toast_api(self):
        d = read("DeviceFrame.qml")
        for word in ("function toast", "toastAcc", "toastAt", "ToastBadge"):
            self.assertNotIn(word, d)
        self.assertNotIn("toast", read("FrameMetrics.qml").lower())

    def test_failed_mark_carries_the_error_inline(self):
        m = read("ApplyNote.qml")   # the failed message + Retry live in the layout flow (ApplyNote), not over the control
        self.assertIn("n.message", m)
        self.assertIn("Th.t(\"Retry\")", m)


if __name__ == "__main__":
    unittest.main()
