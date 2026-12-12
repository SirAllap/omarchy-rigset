"""An app/game profile inherits NOTHING (product rule). Fails when:
 - any code reads a named profile to fill an app profile (no base, no "Based on", no "same as X", no "changed" label, no fallback);
 - a rule offers a named-profile choice;
 - one click deletes (the row has no x; the editor's Delete only asks, the confirm button deletes);
 - the editor lacks DPI / report rate / the five buttons.
Behaviour runs against the fake rigset-ctl of test_prox_gamecfg: no HID, no real mouse."""
import json
import os
import re
import unittest

import test_prox_gamecfg as g

ROOT = g.base.ROOT


def read(rel):
    with open(os.path.join(ROOT, rel)) as f:
        return f.read()


class NothingIsInherited(unittest.TestCase):
    def test_no_base_anywhere_in_the_app_profile_code(self):
        for rel in ("qml/Store.qml", "qml/RuleEditor.qml", "qml/ProfilesPage.qml"):
            t = read(rel)
            for bad in ("baseView", "baseName", "Based on", "same as", "Reset to", "ruleReset", "Runs the", "sameDpis", "sameRate", "sameButton", "copyFrom"):
                self.assertNotIn(bad, t, "%s still has %r" % (rel, bad))
            self.assertNotIn('Th.t("changed")', t, rel)
        self.assertNotIn("copyFrom", read("helpers/rigset-ctl"))

    def test_only_the_one_time_migration_reads_a_named_profile(self):
        store = read("qml/Store.qml")
        body = store[store.index("function legacyCopy"):store.index("// goLive") if "// goLive" in store else None]
        # every read of an app's profile outside legacyCopy is a bug
        outside = store.replace(store[store.index("function legacyCopy"):store.index("function legacyCopy") + 900], "")
        self.assertFalse(re.search(r"apps\[[^\]]*\]\.profile|\ba\.profile\b|modelData\.profile", outside), "an app profile reads a named profile")
        for rel in ("qml/ProfilesPage.qml", "qml/RuleEditor.qml", "qml/CardView.qml"):
            self.assertFalse(re.search(r"apps\[[^\]]*\]\.profile|modelData\.profile|\ba\.profile\b", read(rel)), rel)
        self.assertIn("a.profile", body)

    def test_a_rule_offers_no_named_profile_choice(self):
        ed, page = read("qml/RuleEditor.qml"), read("qml/ProfilesPage.qml")
        self.assertNotIn("Th.names", ed)
        self.assertNotIn("profile:", re.sub(r"//.*", "", ed))
        lst = read("qml/AppsGamesList.qml")         # the rows are drawn by the shared list
        rows = lst[lst.index("model: gl.apps"):lst.index("// hint while only the starter rule")]
        self.assertNotIn("Th.names", rows)
        self.assertNotIn('"profile"', rows)
        self.assertNotIn("setApp(ruleSel, \"profile\"", page)


class DeleteNeedsTheConfirm(unittest.TestCase):
    def test_no_x_on_the_row_and_one_click_never_deletes(self):
        page, ed, store = read("qml/ProfilesPage.qml"), read("qml/RuleEditor.qml"), read("qml/Store.qml")
        self.assertNotIn("removeRule", page)
        self.assertNotIn("removeApp", page)
        self.assertNotIn('name: "x"', page)
        self.assertEqual(ed.count("removeApp"), 1)
        m = re.search(r'Btn \{ id: delBtn[^\n]*\n', ed)
        self.assertTrue(m and "removeApp" not in m.group(0) and "confirmDel = true" in m.group(0), "the Delete button must only ask")
        yes = re.search(r'Btn \{ objectName: "deleteyes"[^\n]*\n', ed)
        self.assertTrue(yes and "removeApp" in yes.group(0))
        self.assertIn("Delete the %1 profile? Its DPI and buttons are lost.", ed)
        self.assertIn('objectName: "deleteno"', ed)
        self.assertNotRegex(re.sub(r"//[^\n]*", "", ed), r"Toast|toast|Popup|Dialog|Modal")
        self.assertEqual(len(re.findall(r"removeApp\(", page + ed)), 1)
        self.assertIn("function removeApp", store)


class EditorHasEverything(unittest.TestCase):
    def test_dpi_rate_and_five_buttons(self):
        ed = read("qml/RuleEditor.qml")
        for need in ('Th.t("DPI")', 'Th.t("Report rate")', '"1000 Hz"', "Th.t(\"One DPI\")", 'Th.t("Stages")', "ActionPicker", "model: 5"):
            self.assertIn(need, ed)
        for n in ("Left click", "Right click", "Middle click", "Back (side button 4)", "Forward (side button 5)"):
            self.assertIn(n, ed)

    def test_header_is_below_the_tabs_and_the_body_stops_above_the_footer(self):
        ed = read("qml/RuleEditor.qml")
        self.assertRegex(ed, r"Btn \{ id: back; y: 64")           # the tab bar ends at y 54
        self.assertIn("readonly property real bodyBottom: 694", ed)   # the footer hints start at 709
        self.assertIn("Flickable", ed)


@g.ok
class Behaviour(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        steps = '''
    function() { st.refreshAll() }, function() { },
    function() {
      st.addApp("acmearena", "Acme Arena", 0, "")
      var a = st.apps[0], v = st.ruleView(0)
      say("new", { keys: Object.keys(a), cfg: JSON.stringify(a.cfg), slot: a.slot, viewKeys: Object.keys(v) })
      var old = { name: "Old", match: "old", cls: "old", by: "class", icon: "", profile: 1, enabled: true, dpi: 0, rate: 0, slot: -1,
                  cfg: { dpi: null, stage: -1, rate: 0, buttons: { "3": { kind: "key", mod: 0, key: 9 } } } }
      st.apps = st.normApps([old])
      var o = st.apps[0]
      say("migrated", { keys: Object.keys(o), cfg: JSON.stringify(o.cfg), slot: o.slot })
      st.slots[1].dpi = [100, 100, 100, 100, 100]     // the named profile changes later ...
      say("after", { dpi: JSON.stringify(st.ruleView(0).dpis) }) },                     // ... the app profile does not follow
'''
        cls.lines, cls.raw, cls.state = g.run(steps)

    def test_new_profile_defaults(self):
        n = g.snap(self.lines, "new")
        cfg = json.loads(n["cfg"])
        self.assertEqual((cfg["dpi"], cfg["stage"], cfg["rate"], n["slot"]), ([800] * 5, 0, 1, 4), self.raw[-600:])
        self.assertEqual([cfg["buttons"][str(i)]["name"] for i in range(5)], ["left", "right", "middle", "back", "forward"])
        self.assertNotIn("profile", n["keys"])
        self.assertNotIn("base", n["viewKeys"])

    def test_old_rule_with_a_base_becomes_its_own_full_copy_once(self):
        m = g.snap(self.lines, "migrated")
        self.assertNotIn("profile", m["keys"])
        cfg = json.loads(m["cfg"])
        self.assertEqual((cfg["dpi"], cfg["stage"], cfg["rate"], m["slot"]), ([400, 800, 1600, 3200, 6400], 0, 1, 4), self.raw[-600:])
        self.assertEqual(cfg["buttons"]["3"], {"kind": "key", "mod": 0, "key": 9})
        self.assertEqual(cfg["buttons"]["0"]["name"], "left")
        self.assertEqual(json.loads(g.snap(self.lines, "after")["dpi"]), [400, 800, 1600, 3200, 6400])


if __name__ == "__main__":
    unittest.main()
