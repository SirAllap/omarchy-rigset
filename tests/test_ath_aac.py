"""ATH-M50xBT2 Codec row: the codec row is the shared BtCodecRow; Seg dims a cell that cannot be picked. Run: python3 tests/test_ath_aac.py"""
import os, unittest

QML = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "qml")


def read(f):
    with open(os.path.join(QML, f), encoding="utf-8") as fh:
        return fh.read()


class AthAac(unittest.TestCase):
    def test_codec_row_is_the_shared_bt_codec_row(self):
        p = read("Atm50Page.qml")
        self.assertIn("BtCodecRow {", p)
        self.assertNotIn("codecGone", p)

    def test_seg_dims_and_blocks_a_disabled_cell(self):
        s = read("Seg.qml")
        self.assertIn("property var dimmed", s)
        self.assertIn("s.dimmed.indexOf(index) >= 0", s)
        self.assertIn("s.dimmed.indexOf(parent.index) < 0", s)


if __name__ == "__main__":
    unittest.main()
