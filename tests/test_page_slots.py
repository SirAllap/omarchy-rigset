"""Lazy device pages: built on first need (or warm-up for a present device), reads start after the first frame."""
import os
import re
import unittest

Q = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "qml")


def read(n):
    return open(os.path.join(Q, n)).read()


class PageSlots(unittest.TestCase):
    def setUp(self):
        self.panel = read("RigsetPanel.qml")

    def test_every_device_page_is_a_slot(self):
        for pid in ("q3page", "yetipage", "xm4page", "atmpage", "monpage", "setpage", "syspage", "fbppage", "bcpage"):
            self.assertRegex(self.panel, r"PageSlot \{ id: %s; y: 56; want: root\.is\w+; warm: " % pid)
        for cls in ("Q3Page", "YetiPage", "Xm4Page", "Atm50Page", "MonitorPage", "SettingsPage", "SystemAudioPage", "HuaweiFreeBudsProPage", "Dh747BcornePage"):
            self.assertNotRegex(self.panel, r"^\s*%s \{ id:" % cls, cls)

    def test_slot_is_sticky_and_hides_with_want(self):
        s = read("PageSlot.qml")
        self.assertIn("onNeedChanged: if (need) built = true", s)
        self.assertIn("active: built", s)
        self.assertIn("visible: want", s)
        self.assertIn("PageSlot 1.0 PageSlot.qml", read("qmldir"))

    def test_absent_device_page_is_never_warmed(self):
        for pid in ("q3page", "yetipage", "atmpage", "monpage", "fbppage", "bcpage"):
            line = [l for l in self.panel.splitlines() if "id: %s;" % pid in l][0]
            self.assertRegex(line, r"warm: root\.warmN > \d && root\.deviceList\.some\(")

    def test_reads_wait_for_the_first_frame(self):
        self.assertIn("Timer { id: settleT; interval: 90; onTriggered: root.settled = true }", self.panel)
        self.assertGreaterEqual(len(re.findall(r"active: visible && root\.opened && root\.settled", self.panel)), 7)
        self.assertIn("active: visible && root.settled;", self.panel)
        self.assertIn("settled = false; settleT.restart()", self.panel)

    def test_page_view_never_null(self):
        self.assertRegex(self.panel, r"readonly property var pageView: .*\.item.* \|\| page\b")


class IdleWork(unittest.TestCase):
    """What used to run with the panel closed (found by scripts/dev/bench.py)."""

    def test_rail_reads_the_sink_only_while_the_panel_is_open(self):
        r = read("DevRail.qml")
        self.assertNotIn("Component.onCompleted: FxState.outUse(true)", r)
        self.assertIn("onOpenChanged: syncRead()", r)
        self.assertIn("open: root.opened;", read("RigsetPanel.qml"))

    def test_failed_probe_waits_before_asking_again(self):
        p = read("ModeProbe.qml")
        self.assertNotIn("asked[e.id] = false", p)
        self.assertIn("Date.now() + 30000", p)

    def test_idle_serve_process_stops(self):
        h = read("HelperLanes.qml")
        self.assertIn("function idleStop(ln)", h)
        self.assertIn("ln.idle.restart()", h)
        self.assertIn("ln.idle.stop()", h)

    def test_missing_game_file_is_polled_slowly(self):
        self.assertIn("running: !st.bcFile.loaded; interval: 30000", read("FxState.qml"))


if __name__ == "__main__":
    unittest.main()
