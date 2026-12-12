"""rigset-setup with fakes: no pkexec, no root, no network, no device. Commands go to a recorder, /etc is a temp dir, sysfs/dev are temp dirs."""
import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile

from helpers_load import load

rs = load("rigset-setup")


def put(p, t):
    with open(p, "w") as fh:
        fh.write(t)


def get(p):
    with open(p) as fh:
        return fh.read()


def zipped(member, data):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(member, data)
    return b.getvalue()


class Fake:
    """run() + elevate() + fetch(): record everything. The pkexec call is answered by running the root side in-process on the temp root."""

    def __init__(self):
        self.cmds, self.pkexec, self.installed, self.groups, self.rc = [], [], set(), ["wheel"], 0
        self.setup, self.blob, self.fetch_error, self.fetched = None, b"", None, []
        self.root_fail = None       # pkg name whose install fails

    def run(self, argv, timeout=0):
        self.cmds.append(list(argv))
        if argv[:2] == ["pacman", "-Qq"]:
            return (0 if argv[2] in self.installed else 1), ""
        if argv[:2] == ["pacman", "-S"]:
            if self.root_fail and self.root_fail in argv:
                return 1, "target not found: " + self.root_fail
            self.installed.update(argv[4:])
        if argv[0] == "usermod":
            self.groups.append(argv[2])
        if argv[0] == "id":
            return 0, " ".join(self.groups)
        return 0, ""

    def elevate(self, argv, timeout=0):
        assert argv[0] == "pkexec", argv
        self.pkexec.append(list(argv))
        if self.rc:
            return self.rc, ""
        a = argv[argv.index("_root") + 1:]
        if a[0] == "apply-all":
            r = self.setup.root_apply_all(a[1], [x for x in a[3].split(",") if x], a[2], "tester")
        else:
            assert a[0] == "undo-all", a
            r = self.setup.root_undo_all(json.loads(a[2]), a[1])
        return 0, json.dumps(r) + "\n"

    def fetch(self, url, timeout=0):
        self.fetched.append(url)
        if self.fetch_error:
            raise OSError(self.fetch_error)
        return self.blob


def T(t):
    return {"en": t, "es": "es " + t}


def req(id, check, apply, shared=None, level="required"):
    d = {"id": id, "what": T("what " + id), "check": check, "apply": apply, "level": level,
         "undo": "none" if apply["kind"] == "manual" else "log"}
    if shared:
        d["shared_key"] = shared
    if level == "optional":
        d["degrades"] = T("feature of " + id)
    return d


def frag(dest, src, **kw):
    return {"kind": "file", "files": [{"dest": "/etc/udev/rules.d/" + dest, "source": src}], "trigger": ["hidraw"], **kw}


def doc(device, reqs):
    return {"device": device, "name": "Dev " + device, "requirements": reqs}


def mk(tmp, docs, fake=None, sysfs=None, devdir=None):
    mdir = os.path.join(tmp, "m")
    os.makedirs(os.path.join(mdir, "udev"), exist_ok=True)
    for d in docs:
        put(os.path.join(mdir, d["device"] + ".requirements.json"), json.dumps(d))
    for f, t in (("udev/a.rules", "A\n"), ("udev/b.rules", "B\n")):
        put(os.path.join(mdir, f), t)
    fake = fake or Fake()
    os.makedirs(os.path.join(tmp, "etc/udev/rules.d"), exist_ok=True)
    s = rs.Setup(manifests=mdir, state_dir=os.path.join(tmp, "state"), root=tmp, run=fake.run, elevate=fake.elevate,
                 sysfs=sysfs or os.path.join(tmp, "sys"), devdir=devdir or os.path.join(tmp, "dev"), user="tester",
                 fetch=fake.fetch, sleep=lambda x: None, home=os.path.join(tmp, "home"))
    fake.setup = s
    return s, fake


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp()

    def rules(self, n):
        return os.path.join(self.t, "etc/udev/rules.d", n)


class OnePrompt(Base):
    def man(self):
        return [doc("dev1", [
            req("udev-a", ["@which", "nope-x"], frag("61-sirallap-rigset-a.rules", "udev/a.rules")),
            req("udev-b", ["@which", "nope-x"], frag("61-sirallap-rigset-b.rules", "udev/b.rules")),
            req("pkg-foo", ["@pkg", "foo"], {"kind": "pkg", "pkgs": ["foo"]}, level="optional"),
        ])]

    def test_all_missing_requirements_run_under_one_pkexec(self):
        s, f = mk(self.t, self.man())
        s.p_which = lambda n: all(os.path.exists(self.rules(x)) for x in ("61-sirallap-rigset-a.rules", "61-sirallap-rigset-b.rules"))
        r = s.apply("dev1")
        self.assertTrue(r["ok"], r)
        self.assertEqual(len(f.pkexec), 1, "one password for the whole device")
        self.assertEqual(f.pkexec[0][:4], ["pkexec", "/usr/bin/python3", "-I", f.pkexec[0][3]])
        self.assertIn("apply-all", f.pkexec[0])
        self.assertEqual(f.pkexec[0][-1], "udev-a,udev-b,pkg-foo")
        self.assertEqual(get(self.rules("61-sirallap-rigset-a.rules")), "A\n")
        self.assertEqual(get(self.rules("61-sirallap-rigset-b.rules")), "B\n")
        self.assertIn(["pacman", "-S", "--needed", "--noconfirm", "foo"], f.cmds)
        self.assertEqual(sum(1 for c in f.cmds if c[:3] == ["udevadm", "control", "--reload-rules"]), 1, "udev reloaded once")
        self.assertEqual([e["step"] for e in s.read_log()], ["udev-a", "udev-b", "pkg-foo"])

    def test_nothing_missing_is_a_noop_without_a_prompt(self):
        s, f = mk(self.t, [doc("d", [req("p", ["@which", "sh"], frag("61-sirallap-rigset-a.rules", "udev/a.rules"))])])
        r = s.apply("d")
        self.assertEqual((r["ok"], r["steps"]), (True, []))
        self.assertEqual(f.pkexec, [])
        self.assertFalse(os.path.exists(s.log_path))

    def test_settled_check_waits_for_udev_and_then_fails_plainly(self):
        s, f = mk(self.t, self.man()[:1] and [doc("d", [req("a", ["@which", "nope-x"], frag("61-sirallap-rigset-a.rules", "udev/a.rules"))])])
        sleeps = []
        s.sleep = sleeps.append
        r = s.apply("d")
        self.assertEqual(r["steps"][0]["code"], "still_failing")
        self.assertEqual(len(sleeps), 8)

    def test_trigger_is_change_then_settle_and_failure_names_the_nodes(self):
        s, f = mk(self.t, [doc("d", [req("a", ["@hidraw-any-writable", "046D:C52B", "^MX"], frag("61-sirallap-rigset-a.rules", "udev/a.rules"))])])
        s.sleep = lambda x: None
        s.p_hidraw_any_writable = lambda ids, n: (setattr(s, "why", "no permission on /dev/hidraw12 (root:0 600): the udev rule did not tag them"), False)[1]
        r = s.apply("d")
        self.assertEqual(r["steps"][0]["code"], "still_failing")
        self.assertIn("/dev/hidraw12", r["steps"][0]["error"])
        trig = [c for c in f.cmds if c[:2] == ["udevadm", "trigger"]]
        self.assertTrue(trig and all("--action=change" in c for c in trig), trig)
        self.assertLess(f.cmds.index(trig[-1]), f.cmds.index(["udevadm", "settle", "--timeout=5"]))

    def test_polkit_dismissed_changes_nothing(self):
        s, f = mk(self.t, self.man())
        f.rc = 126
        r = s.apply("dev1")
        self.assertFalse(r["ok"])
        self.assertEqual({x["code"] for x in r["steps"]}, {"polkit_dismissed"})
        self.assertFalse(os.path.exists(s.log_path))
        self.assertFalse(os.path.exists(self.rules("61-sirallap-rigset-a.rules")))

    def test_a_failing_package_stops_the_run_keeps_the_log_true_and_retry_works(self):
        s, f = mk(self.t, self.man())
        f.root_fail = "foo"
        s.p_which = lambda n: all(os.path.exists(self.rules(x)) for x in ("61-sirallap-rigset-a.rules", "61-sirallap-rigset-b.rules"))
        r = s.apply("dev1")
        self.assertFalse(r["ok"])
        bad = [x for x in r["steps"] if not x["ok"]]
        self.assertEqual([x["id"] for x in bad], ["pkg-foo"])
        self.assertIn("could not install foo", bad[0]["error"])
        self.assertEqual([e["step"] for e in s.read_log()], ["udev-a", "udev-b"], "what was done is logged")
        f.root_fail = None
        r = s.apply("dev1")        # Retry on the same button
        self.assertTrue(r["ok"], r)
        self.assertEqual(f.pkexec[-1][-1], "pkg-foo", "Retry runs only what is still missing")


class RootSide(Base):
    def one(self, **extra):
        return [doc("dev1", [req("udev-a", ["@which", "nope-x"], frag("61-sirallap-rigset-a.rules", "udev/a.rules", **extra))])]

    def test_idempotent_and_backup_of_a_replaced_file(self):
        s, f = mk(self.t, self.one())
        bk = os.path.join(self.t, "bk"); os.makedirs(bk)
        s.root_apply("dev1", "udev-a", bk, "tester")
        before = len(f.cmds)
        again = s.root_apply("dev1", "udev-a", bk, "tester")
        self.assertEqual((again["entry"]["files_written"], again["entry"]["files_replaced"]), ([], []))
        self.assertEqual(len(f.cmds), before, "second run changes nothing and runs no udevadm")
        put(self.rules("61-sirallap-rigset-a.rules"), "hand edited\n")
        rep = s.root_apply("dev1", "udev-a", bk, "tester")["entry"]["files_replaced"][0]
        self.assertEqual(get(rep["backup"]), "hand edited\n")
        self.assertEqual(get(self.rules("61-sirallap-rigset-a.rules")), "A\n")

    def test_undo_restores_what_the_log_says_with_one_prompt(self):
        s, f = mk(self.t, self.one())
        os.makedirs(s.backup_dir)
        put(self.rules("61-sirallap-rigset-a.rules"), "old\n")
        e = s.root_apply("dev1", "udev-a", s.backup_dir, "tester")["entry"]
        e.update(device="dev1", step="udev-a", ts=1)
        s.append_log(e)
        r = s.undo("dev1")
        self.assertTrue(r["ok"], r)
        self.assertEqual(len(f.pkexec), 1)
        self.assertEqual(get(self.rules("61-sirallap-rigset-a.rules")), "old\n")
        self.assertEqual(s.active(), [])
        self.assertEqual(s.undo("dev1")["steps"], [{"id": "udev-a", "ok": True, "noop": True}])

    def test_undo_removes_a_file_it_created(self):
        s, f = mk(self.t, self.one())
        os.makedirs(s.backup_dir)
        e = s.root_apply("dev1", "udev-a", s.backup_dir, "tester")["entry"]
        e.update(device="dev1", step="udev-a", ts=1)
        s.append_log(e)
        s.undo("dev1")
        self.assertFalse(os.path.exists(self.rules("61-sirallap-rigset-a.rules")))

    def test_old_serallap_fragment_is_replaced_and_undo_restores_it(self):
        s, f = mk(self.t, self.one())
        os.makedirs(s.backup_dir)
        put(self.rules("61-serallap-rigset-a.rules"), "old name\n")
        e = s.root_apply("dev1", "udev-a", s.backup_dir, "tester")["entry"]
        self.assertEqual(get(self.rules("61-sirallap-rigset-a.rules")), "A\n")
        self.assertFalse(os.path.exists(self.rules("61-serallap-rigset-a.rules")))
        s.root_undo(e, s.backup_dir)
        self.assertEqual(get(self.rules("61-serallap-rigset-a.rules")), "old name\n")

    def test_legacy_file_goes_only_after_all_fragments_exist(self):
        lg = {"path": "/etc/udev/rules.d/61-serallap-rigset.rules", "after_all": ["/etc/udev/rules.d/61-sirallap-rigset-a.rules", "/etc/udev/rules.d/61-sirallap-rigset-b.rules"]}
        m = [doc("d", [req("a", ["@which", "nope-x"], frag("61-sirallap-rigset-a.rules", "udev/a.rules", legacy=lg)),
                       req("b", ["@which", "nope-x"], frag("61-sirallap-rigset-b.rules", "udev/b.rules", legacy=lg))])]
        s, f = mk(self.t, m)
        os.makedirs(s.backup_dir)
        put(self.rules("61-serallap-rigset.rules"), "legacy\n")
        s.root_apply("d", "a", s.backup_dir, "tester")
        self.assertTrue(os.path.exists(self.rules("61-serallap-rigset.rules")))
        eb = s.root_apply("d", "b", s.backup_dir, "tester")["entry"]
        self.assertFalse(os.path.exists(self.rules("61-serallap-rigset.rules")))
        self.assertTrue(eb["files_replaced"][0]["removed"])
        s.root_undo(eb, s.backup_dir)
        self.assertEqual(get(self.rules("61-serallap-rigset.rules")), "legacy\n")

    def test_root_refuses_paths_outside_our_fragments(self):
        for dest in ("/etc/passwd", "/etc/udev/rules.d/99-evil.rules", "/etc/udev/rules.d/../../passwd"):
            d = self.one()
            d[0]["requirements"][0]["apply"]["files"][0]["dest"] = dest
            s, f = mk(tempfile.mkdtemp(), d)
            if dest in s.load().get("dev1", {}).get("requirements", [{}])[0:0]:
                pass
            # the schema already rejects the manifest: nothing loads, nothing can run as root
            self.assertEqual(s.load(), {}, dest)
        s, f = mk(tempfile.mkdtemp(), self.one())
        os.makedirs(s.backup_dir)
        self.assertFalse(s.root_undo({"files_written": ["/etc/passwd"], "files_replaced": []}, s.backup_dir)["ok"])
        e = {"files_written": [], "files_replaced": [{"path": "/etc/udev/rules.d/61-sirallap-rigset-a.rules", "backup": "/etc/shadow", "removed": True}]}
        self.assertFalse(s.root_undo(e, s.backup_dir)["ok"])


class Kinds(Base):
    def test_pkg_installs_only_missing_and_undo_removes_only_those(self):
        s, f = mk(self.t, [doc("d", [req("pkg", ["@pkg", "foo"], {"kind": "pkg", "pkgs": ["foo", "bar"]})])])
        f.installed.add("bar")
        r = s.apply("d")
        self.assertTrue(r["ok"], r)
        self.assertEqual(s.read_log()[0]["pkgs_installed"], ["foo"])
        s.undo("d")
        self.assertIn(["pacman", "-Rns", "--noconfirm", "foo"], f.cmds)

    def test_group_says_relogin_and_undo_removes_it(self):
        s, f = mk(self.t, [doc("d", [req("grp", ["@in-group", "input"], {"kind": "group", "group": "input"})])])
        r = s.apply("d")
        self.assertTrue(r["ok"] and r["steps"][0]["relogin"], r)
        self.assertIn(["usermod", "-aG", "input", "tester"], f.cmds)
        f.groups.remove("input")
        s.undo("d")
        self.assertIn(["gpasswd", "-d", "tester", "input"], f.cmds)

    def test_manual_required_is_reported_never_pkexec_optional_is_skipped(self):
        d = doc("d", [req("aur", ["@which", "nope-x"], {"kind": "manual", "command": "yay -S thing"}),
                      req("nice", ["@which", "nope-y"], {"kind": "manual", "command": "run-me"}, level="optional")])
        s, f = mk(self.t, [d])
        r = s.apply("d")
        self.assertEqual([(x["id"], x["code"], x["command"]) for x in r["steps"]], [("aur", "manual", "yay -S thing")])
        self.assertEqual([x["id"] for x in r["skipped"]], ["nice"])
        self.assertFalse(r["ok"])
        self.assertEqual(f.pkexec, [])

    def test_bad_manifest_is_skipped(self):
        bad = {"device": "bad", "name": "Bad", "requirements": [{"id": "x"}]}
        s, f = mk(self.t, [bad, doc("ok", []), doc("alsook", [])])
        self.assertEqual(sorted(s.load()), ["alsook", "ok"])

    def test_empty_list_is_valid_and_shows_no_requirements(self):
        s, f = mk(self.t, [doc("none", [])])
        c = s.check()["devices"][0]
        self.assertEqual((c["device"], c["ok"], c["steps"]), ("none", True, []))
        self.assertEqual(s.apply("none")["steps"], [])

    def test_check_carries_level_degrades_and_the_plan_phrase(self):
        d = doc("d", [req("pkg", ["@which", "nope-x"], {"kind": "pkg", "pkgs": ["foo", "bar"]}, level="optional"),
                      req("udev", ["@which", "nope-x"], frag("61-sirallap-rigset-a.rules", "udev/a.rules"))])
        s, f = mk(self.t, [d])
        c = s.check()["devices"][0]
        self.assertFalse(c["ok"], "a required requirement is missing")
        by = {x["id"]: x for x in c["steps"]}
        self.assertEqual(by["pkg"]["level"], "optional")
        self.assertEqual(by["pkg"]["degrades"]["en"], "feature of pkg")
        self.assertEqual(by["pkg"]["does"], {"en": "install foo, bar", "es": "instalar foo, bar"})
        self.assertEqual(by["udev"]["does"]["en"], "give Rigset access to the Dev d")


class UserLevel(Base):
    """A requirement with no package: a checked download into the home dir. No pkexec, no password."""
    BLOB = b"\x7fELF fake plugin"

    def man(self, sha=None):
        z = zipped("pack/ladspa/lib.so", self.BLOB)
        self.zip = z
        dl = {"url": "https://example.invalid/pack.zip", "sha256": sha or hashlib.sha256(z).hexdigest(), "member": "pack/ladspa/lib.so", "dest": "~/.local/lib/ladspa/lib.so"}
        return [doc("d", [req("rnn", ["@file", "~/.local/lib/ladspa/lib.so"], {"kind": "user", "download": dl}, level="optional")])]

    def test_downloads_verifies_writes_and_logs_without_pkexec(self):
        s, f = mk(self.t, self.man())
        f.blob = self.zip
        r = s.apply("d")
        self.assertTrue(r["ok"], r)
        self.assertEqual(f.pkexec, [])
        dest = os.path.join(self.t, "home/.local/lib/ladspa/lib.so")
        with open(dest, "rb") as fh:
            self.assertEqual(fh.read(), self.BLOB)
        self.assertTrue(os.access(dest, os.X_OK))
        self.assertEqual(s.read_log()[0]["user_files_written"], [dest])
        self.assertEqual(s.read_log()[0]["step"], "rnn")

    def test_wrong_checksum_writes_nothing(self):
        s, f = mk(self.t, self.man(sha="0" * 64))
        f.blob = self.zip
        r = s.apply("d")
        self.assertEqual((r["ok"], r["steps"][0]["code"]), (False, "download_failed"))
        self.assertIn("checksum", r["steps"][0]["error"])
        self.assertFalse(os.path.exists(os.path.join(self.t, "home/.local/lib/ladspa/lib.so")))

    def test_offline_is_one_plain_failure(self):
        s, f = mk(self.t, self.man())
        f.fetch_error = "Temporary failure in name resolution"
        r = s.apply("d")
        self.assertEqual((r["ok"], r["steps"][0]["code"]), (False, "download_failed"))
        self.assertIn("download failed", r["steps"][0]["error"])

    def test_undo_removes_the_file_without_pkexec(self):
        s, f = mk(self.t, self.man())
        f.blob = self.zip
        s.apply("d")
        r = s.undo("d")
        self.assertTrue(r["ok"], r)
        self.assertEqual(f.pkexec, [])
        self.assertFalse(os.path.exists(os.path.join(self.t, "home/.local/lib/ladspa/lib.so")))

    def test_replaced_user_file_is_backed_up_and_restored_on_undo(self):
        s, f = mk(self.t, self.man())
        f.blob = self.zip
        dest = os.path.join(self.t, "home/.local/lib/ladspa/lib.so")
        os.makedirs(os.path.dirname(dest))
        put(dest, "mine")
        seen = []
        s.p_file = lambda p: bool(seen) and os.path.exists(dest)     # the first check says "missing" (e.g. a broken file), then it is there
        orig = s.user_apply
        s.user_apply = lambda st: (seen.append(1), orig(st))[1]
        r = s.apply("d")
        self.assertTrue(r["ok"], r)
        self.assertEqual(s.read_log()[0]["files_replaced"][0]["path"], dest)
        with open(dest, "rb") as fh:
            self.assertEqual(fh.read(), self.BLOB)
        self.assertTrue(s.undo("d")["ok"])
        self.assertEqual(get(dest), "mine")


class Shared(Base):
    def man(self):
        pk = {"kind": "pkg", "pkgs": ["lsp"]}
        return [doc("yeti", [req("pkg-lsp", ["@pkg", "lsp"], pk, "pkg:lsp", "optional")]),
                doc("audio", [req("pkg-lsp", ["@pkg", "lsp"], pk, "pkg:lsp", "optional")])]

    def test_first_device_runs_it_second_never_prompts(self):
        s, f = mk(self.t, self.man())
        self.assertTrue(s.apply("yeti")["ok"])
        self.assertEqual(len(f.pkexec), 1)
        self.assertEqual(s.apply("audio")["steps"], [])
        self.assertEqual(len(f.pkexec), 1)
        self.assertEqual(s.read_log()[0]["shared_key"], "pkg:lsp")

    def test_undo_waits_while_another_detected_device_lists_it(self):
        s, f = mk(self.t, self.man())
        s.apply("yeti")
        r = s.undo("yeti", detected=["yeti", "audio"])
        self.assertEqual((r["ok"], r["steps"][0]["code"], r["steps"][0]["used_by"]), (False, "shared_in_use", ["audio"]))
        self.assertEqual(len(s.active()), 1)
        self.assertTrue(s.undo("audio", detected=["audio"])["ok"])
        self.assertEqual(s.active(), [])


class Probes(Base):
    def test_rule_current_needs_the_shipped_stamp(self):
        s, f = mk(self.t, [])
        put(os.path.join(s.manifests, "udev/a.rules"), "# rigset-rule-version: 2\nA\n")
        dest = "/etc/udev/rules.d/61-sirallap-rigset-a.rules"
        self.assertFalse(s.p_rule_current(dest, "udev/a.rules"), "no installed file")
        put(s.root + dest, "A\n")
        self.assertFalse(s.p_rule_current(dest, "udev/a.rules"))
        self.assertIn("outdated", s.why)
        put(s.root + dest, "# rigset-rule-version: 1\nA\n")
        self.assertFalse(s.p_rule_current(dest, "udev/a.rules"))
        put(s.root + dest, "# rigset-rule-version: 2\nA\n")
        self.assertTrue(s.p_rule_current(dest, "udev/a.rules"))
        self.assertTrue(s.p_rule_current(dest, "udev/b.rules"), "source without a stamp: nothing to check")

    def test_hidraw_and_input_probes_on_a_fake_sysfs(self):
        sysf, dev = os.path.join(self.t, "sys"), os.path.join(self.t, "dev")
        os.makedirs(os.path.join(dev, "input"))

        def node(n, hid_id, name):
            d = os.path.join(sysf, "class/hidraw", n, "device"); os.makedirs(d)
            put(os.path.join(d, "uevent"), "HID_ID=%s\nHID_NAME=%s\n" % (hid_id, name))
            p = os.path.join(dev, n); put(p, ""); return p
        a = node("hidraw3", "0003:0000046D:0000C52B", "Logi Receiver")
        b = node("hidraw5", "0005:00000000:00000000", "MX Master 3")
        s, f = mk(self.t, [], sysfs=sysf, devdir=dev)
        if os.geteuid() == 0:
            self.skipTest("root can open anything")
        os.chmod(a, 0o000); os.chmod(b, 0o000)
        self.assertFalse(s.p_hidraw_writable("046D:C52B,046D:C534"))
        self.assertTrue(s.p_hidraw_writable("046D:0AB1"))
        self.assertFalse(s.p_hidraw_ble_writable("^MX Master 3"))
        self.assertTrue(s.p_hidraw_ble_writable("^MX Keys"))
        os.chmod(a, 0o666); os.chmod(b, 0o666)
        self.assertTrue(s.p_hidraw_writable("046D:C52B"))
        self.assertTrue(s.p_hidraw_ble_writable("^MX Master 3"))
        os.chmod(a, 0o000); os.chmod(b, 0o000)
        self.assertFalse(s.p_hidraw_any_writable("046D:C52B", "^MX Master 3"))
        self.assertIn("no permission on", s.why); self.assertIn("hidraw5", s.why)
        os.chmod(b, 0o666)          # BLE node ok, receiver node dead (mouse off): the mouse is usable
        self.assertTrue(s.p_hidraw_any_writable("046D:C52B", "^MX Master 3"))
        os.chmod(a, 0o666); os.chmod(b, 0o000)
        self.assertFalse(s.p_hidraw_any_writable("046D:C52B", "^MX Master 3"), "mouse on Bluetooth: a writable receiver node must not hide the blocked BLE node")
        self.assertIn("hidraw5", s.why); self.assertNotIn("hidraw3", s.why)
        shutil.rmtree(os.path.join(sysf, "class/hidraw/hidraw5"))
        self.assertTrue(s.p_hidraw_any_writable("046D:C52B", "^MX Master 3"), "no BLE node: the receiver node decides")
        os.chmod(b, 0o666); node("hidraw5", "0005:00000000:00000000", "MX Master 3"); os.chmod(b, 0o000)
        self.assertTrue(s.p_hidraw_any_writable("046D:0AB1", "^Nope"), "no node of this device = nothing to do")
        os.chmod(a, 0o666); os.chmod(b, 0o666)
        d = os.path.join(sysf, "class/input/event7/device"); os.makedirs(d)
        put(os.path.join(d, "name"), "Yeti Knob\n")
        ev = os.path.join(dev, "input/event7"); put(ev, ""); os.chmod(ev, 0o000)
        self.assertFalse(s.p_input_readable("Yeti Knob"))
        os.chmod(ev, 0o660)
        self.assertTrue(s.p_input_readable("Yeti Knob"))


if __name__ == "__main__":
    unittest.main()
