#!/usr/bin/env python3
"""New-device PR gate. Runs in CI (.github/workflows/new-device.yml) and locally.

    python3 tests/ci/check_new_device.py --detect            # prints true/false
    python3 tests/ci/check_new_device.py [--base origin/main] [--head HEAD] [--repo .]

A new-device PR adds qml/*Page.qml AND helpers/*-ctl, or changes helpers/devices.json (the registry of ids).
Then nine checks run; each is pass/fail with a plain reason. The summary goes to stdout and to
$GITHUB_STEP_SUMMARY. Exit 0 = all pass (or not a device PR), 1 = a check failed. No bot comment is posted.
"""
import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HELPERS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "helpers")
sys.path.insert(0, HELPERS_DIR)
import requirements_schema  # noqa: E402  (the one definition of a valid requirements file)

REQ_FILE = r"helpers/([a-z0-9][a-z0-9-]*)\.requirements\.json"
UDEV_FILE = r"helpers/udev/6[01]-sirallap-[a-z0-9._-]+\.rules"
ROUTING = ("qml/Devices.qml", "qml/AllHome.qml", "qml/RigsetPanel.qml")
# Files where a device may only ADD lines (no removed line): one-line registrations and strings.
ADD_ONLY = ("qml/qmldir", "qml/DevArt.qml", "js/photobox.js", "i18n/en.json", "i18n/es.json", "helpers/devices.json")
DENY = re.compile(r"\b(firmware|dfu|dfu-util|bootloader|(factory|hard|soft)[ _-]?reset|reset|unpair|pair|pairing)\b", re.I)
MAC = re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f:])")
MAC_FAKE = ("AA:BB:CC", "00:11:22", "11:22:33", "12:34:56", "DE:AD:BE", "00:00:00", "FF:FF:FF")
SINK_ADDR = re.compile(r"(bluez_(?:output|input|card|sink|source)\.[0-9A-Fa-f]{2}[_:][0-9A-Fa-f_:]+|alsa_(?:output|input)\.usb-\S*[0-9A-Fa-f]{8,})")
SERIAL = re.compile(r"""(?i)\b(serial(?:[ _-]?(?:number|no))?|s/n|uniq)\b["']?\s*[:=]\s*["']?(?!["']?\s*$)([A-Za-z0-9._-]{5,})""")
HOME = re.compile(r"/(?:home|Users)/[A-Za-z0-9_.-]+")
TT = re.compile(r"""Th\.t\(\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')""")


def run(cmd, cwd, env=None, timeout=1800):
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def git(repo, *a):
    rc, out = run(["git", *a], repo)
    if rc:
        raise SystemExit("git %s failed: %s" % (" ".join(a), out.strip()[:300]))
    return out


class Change:
    """What the PR changes: files with status, added lines per file, file text at head."""

    def __init__(self, repo, base, head):
        self.repo, self.base, self.head = repo, base, head
        self.status = {}
        for ln in git(repo, "diff", "--name-status", "--no-renames", "%s...%s" % (base, head)).splitlines():
            st, _, path = ln.partition("\t")
            self.status[path] = st[0]
        self.added_lines, self.removed_lines = {}, {}
        for path in self.status:
            a, r = [], []
            for ln in git(repo, "diff", "-U0", "--no-renames", "%s...%s" % (base, head), "--", path).splitlines():
                if ln.startswith("+") and not ln.startswith("+++"):
                    a.append(ln[1:])
                elif ln.startswith("-") and not ln.startswith("---"):
                    r.append(ln[1:])
            self.added_lines[path], self.removed_lines[path] = a, r

    def new(self, pattern):
        return sorted(p for p, s in self.status.items() if s == "A" and re.fullmatch(pattern, p))

    def show(self, path):
        rc, out = run(["git", "show", "%s:%s" % (self.head, path)], self.repo)
        return out if rc == 0 else ""

    def show_bytes(self, path):
        return subprocess.run(["git", "show", "%s:%s" % (self.head, path)], cwd=self.repo, capture_output=True).stdout

    def messages(self):
        return git(self.repo, "log", "--format=%an %ae %s%n%b", "%s..%s" % (self.base, self.head))

    def text_added(self, path):
        """Lines this PR adds to path (all lines for a new file)."""
        return self.added_lines.get(path, [])


def is_device_pr(ch):
    pages = ch.new(r"qml/[A-Za-z0-9_]+Page\.qml")
    helpers = ch.new(r"helpers/[A-Za-z0-9_.-]+-ctl")
    return bool((pages and helpers) or "helpers/devices.json" in ch.status)


# ---------- the nine checks: each returns (ok, reason) ----------

def c_scope(ch):
    pages = ch.new(r"qml/[A-Za-z0-9_]+Page\.qml")
    helpers = ch.new(r"helpers/[A-Za-z0-9_.-]+-ctl")
    tests = ch.new(r"tests/(test_[A-Za-z0-9_]+\.py|fixtures/.+)")
    reqs = ch.new(REQ_FILE) + ch.new(UDEV_FILE)       # what the device needs on the host: its requirements file and its udev fragment
    bad = []
    for p, s in sorted(ch.status.items()):
        if p in pages or p in helpers or p in tests or p in reqs or p.startswith("assets/"):
            continue
        if p in ROUTING:
            continue
        if p in ADD_ONLY:
            if ch.removed_lines[p]:
                bad.append("%s (removes %d existing line(s); only adding is allowed)" % (p, len(ch.removed_lines[p])))
            continue
        bad.append("%s (not a device file)" % p)
    for p in pages + helpers:
        if ch.status[p] != "A":
            bad.append(p)
    if bad:
        return False, "files outside the device scope: " + "; ".join(bad)
    return True, "only device files changed (%d files)" % len(ch.status)


def c_privacy(ch):
    hits = []
    for p in sorted(ch.status):
        if ch.status[p] == "D":
            continue
        for n, ln in enumerate(ch.text_added(p), 1):
            for m in MAC.finditer(ln):
                if not m.group(0).upper().replace("-", ":").startswith(MAC_FAKE):
                    hits.append("%s: MAC/Bluetooth address %s" % (p, m.group(0)))
            if SINK_ADDR.search(ln):
                hits.append("%s: sink name with an address" % p)
            if SERIAL.search(ln):
                hits.append("%s: serial number" % p)
            if HOME.search(ln):
                hits.append("%s: personal path %s" % (p, HOME.search(ln).group(0)))
    if hits:
        return False, "; ".join(sorted(set(hits))[:8])
    return True, "no MAC, serial, home path or sink address in added lines"


def c_qmldir_and_load(ch):
    pages = ch.new(r"qml/[A-Za-z0-9_]+Page\.qml")
    qd = ch.show("qml/qmldir")
    missing = [os.path.basename(p)[:-4] for p in pages if not re.search(r"^%s [0-9.]+ %s\.qml\s*$" % ((re.escape(os.path.basename(p)[:-4]),) * 2), qd, re.M)]
    if missing:
        return False, "qml/qmldir has no line for: " + ", ".join(missing)
    return None, ""  # continue with the scripts (need the work tree at head)


def need_tool(cmd):
    return subprocess.run(["sh", "-c", "command -v " + cmd], capture_output=True).returncode == 0


def c_load(ch, tree):
    r = c_qmldir_and_load(ch)
    if r[0] is False:
        return r
    if not need_tool("quickshell") or not os.path.isdir("/usr/share/omarchy/shell"):
        return False, "cannot run qml_load_check.sh: quickshell or /usr/share/omarchy/shell is missing on this runner"
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    for script in ("tests/qml_qmldir_check.sh", "tests/qml_load_check.sh"):
        rc, out = run(["sh", script], tree, env)
        if rc:
            return False, "%s exit %d: %s" % (script, rc, tail(out))
    return True, "qmldir has the page; qml_qmldir_check.sh and qml_load_check.sh exit 0"


def tail(out, n=3):
    lines = [l for l in out.strip().splitlines() if l.strip()]
    return " | ".join(lines[-n:])[:400]


def clean_env(home):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", HOME=home, XDG_CONFIG_HOME=home + "/c", XDG_STATE_HOME=home + "/s",
               XDG_DATA_HOME=home + "/d", XDG_CACHE_HOME=home + "/k", XDG_RUNTIME_DIR=home + "/r")
    return env


def c_tests(ch, tree, home, results):
    tests = ch.new(r"tests/test_[A-Za-z0-9_]+\.py")
    if not tests:
        results["dev_out"] = ""
        return False, "the PR adds no tests/test_*.py for the device"
    env = clean_env(home)
    outs = []
    for t in tests:
        rc, out = run([sys.executable, "-m", "unittest", "-v", t], tree, env)
        outs.append(out)
        if rc:
            results["dev_out"] = "\n".join(outs)
            return False, "device test %s failed: %s" % (t, tail(out))
    results["dev_out"] = "\n".join(outs)
    rc, out = run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"], tree, env)
    if rc:
        return False, "full unittest suite failed: " + tail(out)
    return True, "device test (%s) and the whole suite pass, offscreen, on stubs" % ", ".join(os.path.basename(t) for t in tests)


def c_no_write(ch, results):
    out = results.get("dev_out", "")
    miss = []
    for name, what in (("test_no_write_on_open", "no write on open"), ("test_absent_when_off", "absent when the helper says not found")):
        ok = re.search(r"^%s .*\.\.\. ok$" % name, out, re.M)
        if not ok:
            miss.append(what)
    if miss:
        return False, "device test does not run/pass: " + ", ".join(miss) + " (use the kit's templates/_lib/harness.py tests)"
    return True, "test_no_write_on_open and test_absent_when_off ran and passed"


def png_info(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    w, h, depth, ctype = struct.unpack(">IIBB", data[16:26])
    alpha = ctype in (4, 6) or (ctype == 3 and b"tRNS" in data[:4096])
    return w, h, alpha


def c_photo(ch):
    assets = ch.new(r"assets/.+")
    if not assets:
        return False, "no new photo under assets/ (one 1024x1024 PNG with alpha is required)"
    bad, good = [], []
    for p in assets:
        info = png_info(ch.show_bytes(p)) if p.lower().endswith(".png") else None
        if info is None:
            bad.append("%s is not a PNG" % p)
        elif info[:2] != (1024, 1024):
            bad.append("%s is %dx%d, need 1024x1024" % (p, info[0], info[1]))
        elif not info[2]:
            bad.append("%s has no alpha channel" % p)
        else:
            good.append(p)
    if bad:
        return False, "; ".join(bad)
    return True, "%s: 1024x1024 PNG with alpha" % ", ".join(good)


def jkeys(text):
    try:
        return set(json.loads(text))
    except ValueError:
        return None


def c_i18n(ch):
    en, es = jkeys(ch.show("i18n/en.json")), jkeys(ch.show("i18n/es.json"))
    if en is None or es is None:
        return False, "i18n/en.json or i18n/es.json is not valid JSON"
    used = set()
    for p in ch.status:
        if p.endswith(".qml") and ch.status[p] != "D":
            for ln in ch.text_added(p):
                for m in TT.finditer(ln):
                    s = m.group(1)
                    used.add(bytes(s[1:-1], "utf-8").decode("unicode_escape") if "\\" in s else s[1:-1])
    problems = []
    for k in sorted(used):
        where = [n for n, ks in (("en", en), ("es", es)) if k not in ks]
        if where:
            problems.append("%r missing in %s" % (k, "+".join(where)))
    for p, other, n in (("i18n/en.json", es, "es.json"), ("i18n/es.json", en, "en.json")):
        for ln in ch.text_added(p):
            m = re.match(r'\s*"((?:[^"\\]|\\.)*)"\s*:', ln)
            if m:
                k = json.loads('"%s"' % m.group(1))
                if k not in other:
                    problems.append("%r added to %s but not to %s" % (k, p, n))
    if problems:
        return False, "; ".join(problems[:6]) + (" (+%d more)" % (len(problems) - 6) if len(problems) > 6 else "")
    return True, "%d new string(s) present in en.json and es.json" % len(used)


def c_denylist(ch):
    helpers = ch.new(r"helpers/[A-Za-z0-9_.-]+-ctl")
    if not helpers:
        return False, "no new helpers/*-ctl to scan"
    hits = []
    for p in helpers:
        for n, ln in enumerate(ch.text_added(p), 1):
            if ln.strip().startswith(("#", "//")):
                continue
            m = DENY.search(re.sub(r"\s#.*$", "", ln))
            if m:
                hits.append("%s:%d `%s`" % (p, n, m.group(0)))
    if hits:
        return False, "forbidden word in helper (firmware/DFU/bootloader/reset/pair): " + "; ".join(hits[:6])
    return True, "no firmware, DFU, bootloader, reset or pair command in the helper"


def _todo_strings(v, path=""):
    if isinstance(v, str):
        return [path] if "TODO" in v else []
    if isinstance(v, dict):
        return [x for k, x2 in v.items() for x in _todo_strings(x2, path + "." + k)]
    if isinstance(v, list):
        return [x for i, x2 in enumerate(v) for x in _todo_strings(x2, "%s[%d]" % (path, i))]
    return []


def c_requirements(ch):
    """The PR ships helpers/<id>.requirements.json (docs/requirements.md): valid, no TODO left, its udev fragments present. [] is valid: 'no host needs' must be said."""
    files = sorted(p for p, st in ch.status.items() if st != "D" and re.fullmatch(REQ_FILE, p))
    if not files:
        return False, "no helpers/<id>.requirements.json in the PR (a device with no host needs still ships one with an empty list)"
    bad = []
    for p in files:
        did = re.fullmatch(REQ_FILE, p).group(1)
        try:
            doc = json.loads(ch.show(p))
        except ValueError as e:
            bad.append("%s: not JSON (%s)" % (p, str(e)[:60]))
            continue
        bad += ["%s: %s" % (p, e) for e in requirements_schema.validate(doc, did)[:4]]
        bad += ["%s: TODO left at %s" % (p, x) for x in _todo_strings(doc)[:3]]
        for r in (doc.get("requirements") if isinstance(doc, dict) and isinstance(doc.get("requirements"), list) else []):
            for f in (r.get("apply", {}).get("files", []) if isinstance(r, dict) and isinstance(r.get("apply"), dict) else []):
                src = f.get("source", "") if isinstance(f, dict) else ""
                if src and not ch.show("helpers/" + src):
                    bad.append("%s: fragment helpers/%s is not in the PR" % (p, src))
    if bad:
        return False, "; ".join(bad[:6])
    return True, "valid: %s" % ", ".join(files)


CHECKS = (
    "Only device-scoped files changed",
    "No personal data",
    "qmldir has the page; qml_load_check.sh exits 0",
    "Device test and whole suite pass",
    "No write on open; absent when helper not found",
    "Photo asset 1024x1024 PNG with alpha",
    "New strings in en.json and es.json",
    "Helper has no firmware/DFU/bootloader/reset/pair",
    "Device requirements file is valid",
)


FIXES = (
    "Move unrelated changes to their own PR; keep only the device's page, helper, test, asset and one-line registrations.",
    "Remove the address, serial or home path; use a fake value such as AA:BB:CC:00:11:22 in tests.",
    "Add `<Page> 1.0 <Page>.qml` to qml/qmldir, fix the QML error, run `sh tests/qml_load_check.sh`.",
    "Run `python3 -m unittest -v tests/test_<name>_page.py` and fix the failing test; then the whole suite.",
    "Build the test on templates/_lib/harness.py (Kit): it brings test_no_write_on_open and test_absent_when_off.",
    "Run scripts/dev/photo-prep; save a 1024x1024 PNG with alpha under assets/.",
    "Add each missing key to both i18n/en.json and i18n/es.json.",
    "Remove the firmware/DFU/bootloader/reset/pair call; read-only probes and one write per user action only.",
    "Add helpers/<id>.requirements.json from templates/<kit>/requirements.template.json (docs/requirements.md): valid schema, no TODO, its udev fragment in helpers/udev/. No host needs = an empty list.",
)


def render(results):
    """results: list of nine (ok, reason). Returns (markdown, number failed)."""
    lines = ["## New-device check", "", "| Check | Result | Why | How to fix |", "|-------|--------|-----|------------|"]
    failed = 0

    def cell(t):
        return t.replace("|", "/").replace("\n", " ")

    for i, (name, fix, (ok, why)) in enumerate(zip(CHECKS, FIXES, results), 1):
        failed += not ok
        lines.append("| %d. %s | %s | %s | %s |" % (i, name, "pass" if ok else "**FAIL**", cell(why), "-" if ok else cell(fix)))
    lines += ["", "**%s**" % ("All 9 checks pass." if not failed else "%d of 9 checks failed." % failed)]
    return "\n".join(lines) + "\n", failed


def main():
    ap = argparse.ArgumentParser(
        description="Gate for new-device PRs: nine checks, each pass/fail with a reason and a fix.",
        epilog="Exit 0: all pass, or not a device PR. Exit 1: a check failed. Exit 2: bad arguments or git error. "
               "Needs quickshell + /usr/share/omarchy/shell for check 3. See docs/ci.md.")
    ap.add_argument("--base", default="origin/main", help="base ref of the PR (default origin/main)")
    ap.add_argument("--head", default="HEAD", help="head ref of the PR (default HEAD)")
    ap.add_argument("--repo", default=os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))),
                    help="repo root (default: this checkout)")
    ap.add_argument("--detect", action="store_true", help="only print true/false: is this a new-device PR")
    a = ap.parse_args()
    repo = os.path.realpath(a.repo)
    ch = Change(repo, a.base, a.head)
    dev = is_device_pr(ch)
    if a.detect:
        print("true" if dev else "false")
        return 0
    if not dev:
        print("Skipped: not a new-device PR.")
        return 0
    results = {}
    home = tempfile.mkdtemp(prefix="newdev-home.")
    # Tests need the PR content: use a detached worktree at head so the user's tree is never touched.
    tree = tempfile.mkdtemp(prefix="newdev-tree.")
    git(repo, "worktree", "add", "--detach", "--force", tree, a.head)
    try:
        out = [c_scope(ch), c_privacy(ch), c_load(ch, tree), c_tests(ch, tree, home, results)]
        out += [c_no_write(ch, results), c_photo(ch), c_i18n(ch), c_denylist(ch), c_requirements(ch)]
    finally:
        run(["git", "worktree", "remove", "--force", tree], repo)
        shutil.rmtree(home, ignore_errors=True)
    text, failed = render(out)
    sys.stdout.write(text)
    sf = os.environ.get("GITHUB_STEP_SUMMARY")
    if sf:
        with open(sf, "a") as f:
            f.write(text)
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit as e:  # git errors raise SystemExit(str): exit 2 with the message
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            sys.exit(2)
        raise
