import unittest
from unittest import mock

from helpers_load import load

bt = load("bt-ctl")
audio = load("audio-ctl")
ADDR = "00:11:22:33:44:55"
CARD = {"name": "bluez_card.00_11_22_33_44_55", "active_profile": "a2dp-sink-ldac", "profiles": {
    "off": {"available": True}, "a2dp-sink-ldac": {"available": True}, "a2dp-sink-aac": {"available": True},
    "a2dp-sink-sbc": {"available": True}, "a2dp-sink-sbc_xq": {"available": True}, "a2dp-sink-aptx": {"available": False},
    "headset-head-unit": {"available": True}}}
SINK = {"name": "bluez_output.00_11_22_33_44_55.1", "latency": 0, "configured_latency": 125000, "properties": {"api.bluez5.codec": "ldac"}}


class Cards(unittest.TestCase):
    def test_profiles_sorted_by_latency_and_filtered(self):
        c = bt.read_card(ADDR, [CARD])
        self.assertEqual([p["id"] for p in c["profiles"]], ["sbc", "sbc_xq", "aac", "ldac"])
        self.assertEqual(c["profiles"][1]["label"], "SBC-XQ")
        self.assertEqual(bt.lowest_latency(c["profiles"])["id"], "sbc")
        self.assertIsNone(bt.read_card("11:22:33:44:55:66", [CARD]))

    def test_active_codec_missing_from_card_is_listed(self):
        card = dict(CARD, active_profile="a2dp-sink", profiles={k: v for k, v in CARD["profiles"].items() if k != "a2dp-sink-ldac"})
        with mock.patch.object(bt, "info", return_value={"connected": True, "name": "x", "battery": 50, "services": []}), \
                mock.patch.object(bt, "pactl_json", return_value=[card]), mock.patch.object(bt, "sink_of", return_value=SINK), \
                mock.patch.object(bt, "state", return_value={}), mock.patch.object(bt, "firmware", return_value=""), \
                mock.patch.object(bt, "remember"):
            r = bt.status(ADDR)
        self.assertEqual(r["active"], "ldac")
        self.assertEqual([c["id"] for c in r["codecs"]], ["sbc", "sbc_xq", "aac", "ldac"])
        self.assertEqual([c["id"] for c in r["codecs"] if c["active"]], ["ldac"])
        self.assertEqual(r["lowlat"]["target"], "sbc")

    def _status(self, card):
        with mock.patch.object(bt, "info", return_value={"connected": True, "name": "x", "battery": 50, "services": []}), \
                mock.patch.object(bt, "pactl_json", return_value=[card]), mock.patch.object(bt, "sink_of", return_value=SINK), \
                mock.patch.object(bt, "state", return_value={}), mock.patch.object(bt, "firmware", return_value=""), \
                mock.patch.object(bt, "remember"):
            return bt.status(ADDR)

    def test_bare_a2dp_sink_is_the_ldac_chip_after_switching_to_sbc_xq(self):
        # live bug: pactl lists a2dp-sink ("... codec LDAC") but the chips showed only SBC, SBC-XQ, AAC once SBC-XQ was active
        card = {"name": CARD["name"], "active_profile": "a2dp-sink-sbc_xq", "profiles": {
            "off": {"available": True}, "a2dp-sink": {"available": True, "description": "High Fidelity Playback (A2DP Sink, codec LDAC)"},
            "a2dp-sink-aac": {"available": True, "description": "High Fidelity Playback (A2DP Sink, codec AAC)"},
            "a2dp-sink-sbc": {"available": True}, "a2dp-sink-sbc_xq": {"available": True}, "headset-head-unit": {"available": True}}}
        sink = dict(SINK, properties={"api.bluez5.codec": "sbc-xq"})
        with mock.patch.object(bt, "info", return_value={"connected": True, "name": "x", "battery": 50, "services": []}), \
                mock.patch.object(bt, "pactl_json", return_value=[card]), mock.patch.object(bt, "sink_of", return_value=sink), \
                mock.patch.object(bt, "state", return_value={}), mock.patch.object(bt, "firmware", return_value=""), mock.patch.object(bt, "remember"):
            r = bt.status(ADDR)
        self.assertEqual([c["id"] for c in r["codecs"]], ["sbc", "sbc_xq", "aac", "ldac"])
        self.assertEqual([c["id"] for c in r["codecs"] if c["active"]], ["sbc_xq"])
        self.assertTrue(r["ldac"]["offered"])
        self.assertEqual(bt.read_card(ADDR, [card])["profiles"][-1]["profile"], "a2dp-sink")   # going back switches to that profile
        # other wordings of the description, and a bare profile that names no codec
        for d, want in (("High Fidelity Playback (A2DP Sink, codec aptX HD)", "aptx_hd"), ("Reproducción (Receptor A2DP, códec LDAC)", "ldac"), ("A2DP Sink", "")):
            self.assertEqual(bt.codec_of_card_profile("a2dp-sink", {"description": d}), want)

    def test_active_bare_a2dp_sink_reads_as_ldac(self):
        card = dict(CARD, active_profile="a2dp-sink", profiles={"a2dp-sink": {"available": True, "description": "High Fidelity Playback (A2DP Sink, codec LDAC)"},
                                                              "a2dp-sink-sbc": {"available": True}})
        c = bt.read_card(ADDR, [card])
        self.assertEqual((c["active_id"], [p["id"] for p in c["profiles"]]), ("ldac", ["sbc", "ldac"]))

    def test_latency_measured(self):
        self.assertEqual(bt.latency_ms(SINK), 125)
        self.assertIsNone(bt.latency_ms(dict(SINK, configured_latency=0)))
        self.assertIsNone(bt.latency_ms(None))

    def test_latency_from_pw_dump(self):
        # hand-written pw-dump shape (no PipeWire in the build sandbox): 1024/48000 buffer (21 ms) + 150 ms transport/codec delay
        def node(state, ns=150000000):
            return [{"type": "PipeWire:Interface:Node", "info": {"state": state, "props": {"node.name": "bluez_output.00_11_22_33_44_55.1", "node.latency": "1024/48000"},
                     "params": {"ProcessLatency": [{"quantum": 0.0, "rate": 0, "ns": ns}]}}}]
        self.assertEqual(bt.pw_latency_ms(ADDR, node("running")), 171)
        self.assertIsNone(bt.pw_latency_ms(ADDR, node("idle")))
        self.assertEqual(bt.pw_latency_ms(ADDR, node("running", 0)), 21)
        self.assertIsNone(bt.pw_latency_ms("11:22:33:44:55:66", node("running")))

    def test_latency_dict_shapes(self):
        # pw-dump / pactl give the latency as a struct, not a number (this crashed `status` with a TypeError)
        self.assertEqual(bt.latency_ms(dict(SINK, latency={"actual": 0, "configured": 40000}, configured_latency=0)), 40)
        self.assertEqual(bt.latency_ms(dict(SINK, configured_latency={"min": 20000, "max": 180000})), 180)
        self.assertEqual(bt.latency_ms(dict(SINK, configured_latency={"min": 0, "max": 0}, latency={"actual": 0})), None)
        self.assertIsNone(bt.latency_ms(dict(SINK, configured_latency="x", latency=None)))

    def test_service_names(self):
        u = ["0000110b-0000-1000-8000-00805f9b34fb", "0000180f-0000-1000-8000-00805f9b34fb", "0000180f-0000-1000-8000-00805f9b34fb", "df21fe2c-2515-4fdb-8886-f12c4d67927c"]
        self.assertEqual(bt.service_names(u), ["Audio sink", "Battery"])

    def test_bad_address_refused(self):
        self.assertFalse(bt.valid("x; rm -rf"))
        self.assertTrue(bt.valid(ADDR))


class Switch(unittest.TestCase):
    def test_failed_switch_restores_old_profile(self):
        calls = []

        def fake_run(cmd, timeout=10, merge=True, cwd=None):
            calls.append(cmd)
            return 0, ""
        with mock.patch.object(bt, "run", fake_run), mock.patch.object(bt, "read_card", return_value={"active": "a2dp-sink-ldac", "profiles": []}), \
                mock.patch.object(bt, "sink_of", return_value=SINK), mock.patch.object(bt, "holder_of", return_value=""), mock.patch.object(bt, "SETTLE_S", 0.1), mock.patch.object(bt.time, "sleep", lambda s: None):
            ok, err = bt.switch(ADDR, "a2dp-sink-sbc", "a2dp-sink-ldac")
        self.assertFalse(ok)
        self.assertIn("did not switch", err)
        self.assertEqual(calls[0][-1], "a2dp-sink-sbc")
        self.assertEqual(calls[-1][-1], "a2dp-sink-ldac")   # restored

    def test_status_marks_codecs_another_device_holds(self):
        # XM4-like card (SBC, SBC-XQ, AAC) while a second Bluetooth sink already runs AAC: the AAC chip comes with its holder from the start
        card = {"name": "bluez_card.11_22_33_44_55_66", "active_profile": "a2dp-sink-sbc", "profiles": {
            "off": {"available": True}, "a2dp-sink-sbc": {"available": True}, "a2dp-sink-sbc_xq": {"available": True},
            "a2dp-sink": {"available": True, "description": "High Fidelity Playback (A2DP Sink, codec AAC)"}}}
        other = {"name": "bluez_output.AA_BB_CC_00_11_22.1", "properties": {"api.bluez5.codec": "aac", "device.description": "Acme Buds"}}
        mine = dict(SINK, name="bluez_output.11_22_33_44_55_66.1", properties={"api.bluez5.codec": "sbc"})
        with mock.patch.object(bt, "info", return_value={"connected": True, "name": "x", "battery": 50, "services": []}), \
                mock.patch.object(bt, "pactl_json", side_effect=lambda w: [card] if w == "cards" else [mine, other]), \
                mock.patch.object(bt, "sink_of", return_value=mine), mock.patch.object(bt, "state", return_value={}), \
                mock.patch.object(bt, "firmware", return_value=""), mock.patch.object(bt, "remember"):
            r = bt.status("11:22:33:44:55:66")
        self.assertEqual({c["id"]: c["holder"] for c in r["codecs"]}, {"sbc": "", "sbc_xq": "", "aac": "Acme Buds"})
        self.assertEqual(bt.holders("11:22:33:44:55:66", [mine, other]), {"aac": "Acme Buds"})

    def _two(self, fail_second=False):
        """Two headphones on fake PipeWire state: mine (SBC active, offers SBC/SBC-XQ/AAC) and Acme Buds (AAC active, offers SBC/SBC-XQ/AAC)."""
        S = {"11:22:33:44:55:66": {"name": "Mine", "offers": ["sbc", "sbc_xq", "aac"], "active": "sbc"},
             "AA:BB:CC:00:11:22": {"name": "Acme Buds", "offers": ["sbc", "sbc_xq", "aac"], "active": "aac"}}
        calls = []

        def card(addr, cards=None):
            d = S[addr.upper()]
            return {"card": "c", "active": "a2dp-sink-" + d["active"], "active_id": d["active"],
                    "profiles": [{"id": c, "profile": "a2dp-sink-" + c, "label": bt.LABEL[c]} for c in d["offers"]]}

        def sinks():
            return [{"name": "bluez_output.%s.1" % a.replace(":", "_"), "properties": {"api.bluez5.codec": d["active"], "device.description": d["name"]}} for a, d in S.items()]

        def switch(addr, profile, was):
            calls.append((addr, profile))
            if fail_second and addr == "11:22:33:44:55:66":
                return False, "the headphones did not switch to " + profile
            S[addr]["active"] = profile.replace("a2dp-sink-", "")
            return True, ""
        return S, calls, card, sinks, switch

    def _swap(self, fail_second):
        S, calls, card, sinks, switch = self._two(fail_second)
        with mock.patch.object(bt, "read_card", side_effect=card), mock.patch.object(bt, "pactl_json", side_effect=lambda w: sinks()), \
                mock.patch.object(bt, "switch", side_effect=switch), mock.patch.object(bt, "status", side_effect=lambda a: {"ok": True, "address": a}), \
                mock.patch.object(bt, "out") as o:
            bt.swap_codec("11:22:33:44:55:66", "aac")
        return S, calls, bt.common.tag(o.call_args[0][0])

    def test_status_says_where_the_holder_would_go(self):
        S, calls, card, sinks, switch = self._two()
        with mock.patch.object(bt, "read_card", side_effect=card), mock.patch.object(bt, "pactl_json", side_effect=lambda w: sinks()):
            e = bt.held_extra(bt.holder_devs("11:22:33:44:55:66")["aac"], "aac")
        # Acme Buds holds AAC; the other holds SBC, so its best free codec is SBC-XQ
        self.assertEqual(e, {"holder_addr": "AA:BB:CC:00:11:22", "holder_best": "SBC-XQ"})

    def test_swap_moves_the_other_device_first_then_switches_this_one(self):
        S, calls, r = self._swap(False)
        self.assertEqual(calls, [("AA:BB:CC:00:11:22", "a2dp-sink-sbc_xq"), ("11:22:33:44:55:66", "a2dp-sink-aac")])
        self.assertEqual((S["11:22:33:44:55:66"]["active"], S["AA:BB:CC:00:11:22"]["active"]), ("aac", "sbc_xq"))
        self.assertEqual(r["moved"], {"name": "Acme Buds", "address": "AA:BB:CC:00:11:22", "codec": "SBC-XQ"})

    def test_swap_failure_puts_the_other_device_back(self):
        S, calls, r = self._swap(True)
        self.assertFalse(r["ok"])
        self.assertTrue(r["restored"])
        self.assertEqual(calls[-1], ("AA:BB:CC:00:11:22", "a2dp-sink-aac"))   # the other device is back on the codec it held
        self.assertEqual((S["11:22:33:44:55:66"]["active"], S["AA:BB:CC:00:11:22"]["active"]), ("sbc", "aac"))

    def test_firmware_read_once_even_when_empty(self):
        with mock.patch.object(bt, "info", return_value={"connected": True, "name": "x", "battery": 50, "services": []}), \
                mock.patch.object(bt, "pactl_json", return_value=[CARD]), mock.patch.object(bt, "sink_of", return_value=SINK), \
                mock.patch.object(bt, "state", return_value={ADDR: {"fw_tried": True}}), \
                mock.patch.object(bt, "firmware", side_effect=AssertionError("asked again")), mock.patch.object(bt, "remember"):
            bt.status(ADDR)

    def test_failed_switch_names_the_device_holding_the_codec(self):
        other = {"name": "bluez_output.AA_BB_CC_DD_EE_FF.1", "properties": {"api.bluez5.codec": "aac", "device.description": "WH-1000XM4"}}
        with mock.patch.object(bt, "run", lambda cmd, timeout=10, merge=True, cwd=None: (0, "")), \
                mock.patch.object(bt, "read_card", return_value={"active": "a2dp-sink-ldac", "profiles": []}), mock.patch.object(bt, "sink_of", return_value=SINK), \
                mock.patch.object(bt, "pactl_json", return_value=[SINK, other]), mock.patch.object(bt, "SETTLE_S", 0.1), mock.patch.object(bt.time, "sleep", lambda s: None):
            ok, err = bt.switch(ADDR, "a2dp-sink-aac", "a2dp-sink-ldac")
        self.assertFalse(ok)
        self.assertIn("WH-1000XM4", err)
        self.assertIn("AAC", err)

    def test_codec_in_use_has_its_own_code_and_fields(self):
        err = "AAC is in use by WH-1000XM4: disconnect it or pick another codec"
        with mock.patch.object(bt, "read_card", return_value={"active": "a2dp-sink-ldac", "profiles": [{"id": "aac", "profile": "a2dp-sink-aac"}]}), \
                mock.patch.object(bt, "switch", return_value=(False, err)), mock.patch.object(bt, "out") as o:
            bt.set_codec(ADDR, "aac")
        d = bt.common.tag(o.call_args[0][0])
        self.assertEqual((d["code"], d["codec"], d["holder"]), ("codec_busy", "AAC", "WH-1000XM4"))

    def test_whole_switch_fits_in_the_ui_wait(self):
        self.assertLessEqual(bt.SETTLE_S + 3 + 2, 6)   # pactl set + settle + restore

    def test_good_switch_no_restore(self):
        calls = []
        with mock.patch.object(bt, "run", lambda cmd, timeout=10, merge=True, cwd=None: (calls.append(cmd), (0, ""))[1]), \
                mock.patch.object(bt, "read_card", return_value={"active": "a2dp-sink-sbc", "profiles": []}), mock.patch.object(bt, "sink_of", return_value=SINK):
            ok, err = bt.switch(ADDR, "a2dp-sink-sbc", "a2dp-sink-ldac")
        self.assertTrue(ok)
        self.assertEqual(len(calls), 1)

    def test_ldac_failure_puts_old_value_back(self):
        calls = []

        def fake_run(cmd, timeout=10, merge=True, cwd=None):
            calls.append(cmd)
            return (1, "refused") if "hq" in cmd[-1] else (0, "")
        with mock.patch.object(bt, "run", fake_run), mock.patch.object(bt, "pw_device_id", return_value=7), mock.patch.object(bt, "sink_of", return_value=SINK), \
                mock.patch.object(bt, "state", return_value={ADDR: {"ldac": "sq"}}), mock.patch.object(bt, "status", return_value={"ok": True}), mock.patch.object(bt, "out") as o:
            bt.set_ldac(ADDR, "hq")
        self.assertIn('"sq"', calls[-1][-1])
        self.assertFalse(o.call_args[0][0]["ok"])


class OpenEq(unittest.TestCase):
    def test_m50x_is_not_bypassed_nor_locked(self):
        with mock.patch.object(audio, "sink_alias", return_value="LE_ATH-M50xBT2"):
            self.assertTrue(audio.open_eq("bluez_output.00_11_22_33_44_55.1"))
            self.assertEqual(audio.bypass_reason("bluez_output.00_11_22_33_44_55.1"), "")
            with mock.patch.object(audio, "hp_device", return_value="bluez_output.00_11_22_33_44_55.1"):
                self.assertFalse(audio.lock_state({"shape": {}})["locked"])

    def test_other_bluetooth_stays_locked(self):
        with mock.patch.object(audio, "sink_alias", return_value="WH-1000XM4"), mock.patch.object(audio, "pactl_json", return_value=[]):
            self.assertEqual(audio.bypass_reason("bluez_output.AA_BB_CC_DD_EE_FF.1"), "bluetooth")
            with mock.patch.object(audio, "hp_device", return_value="bluez_output.AA_BB_CC_DD_EE_FF.1"):
                self.assertTrue(audio.lock_state({"shape": {}})["locked"])


if __name__ == "__main__":
    unittest.main()
