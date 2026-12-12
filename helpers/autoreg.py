"""Autoreg: find devices Rigset does not know, remember them, and offer a prefilled device-request issue.

Read only: it never writes to a device and never changes the default sink.
Pure parsers (parse_*, detect) take text, so tests run with fake devices and no hardware.
"""
import json
import os
import re
import time
import urllib.parse

import common

REGISTRY_FILE = os.path.join(common.STATE_DIR, "registry.json")
SETUP_FILE = os.path.join(common.STATE_DIR, "autoreg.json")  # {"dismissed": [id], "ignored": [{id, name}]}
KINDS = ("headphones", "speaker", "keyboard", "mouse", "mic", "gamepad", "dongle", "other")
# Rule: only an external device on bluetooth or usb is offered. pci / platform / i2c / ps2 never.
_ICON_KIND = {"audio-headphones": "headphones", "audio-headset": "headphones", "audio-card": "speaker",
              "audio-speakers": "speaker", "audio-input-microphone": "mic", "input-keyboard": "keyboard",
              "input-mouse": "mouse", "input-gaming": "gamepad"}
# the wiring kits (templates/<kit>/, docs/wiring.md): each comes from a page we already ship, with its sub-kind rule below.
# kit -> (key of the hero numeral, page it comes from = the page to compare with, what it is)
KIT_INFO = {
    "mouse-gaming": ("dpi", "the PRO X page (qml/CardView.qml)", "gaming mouse"),
    "mouse-productivity": ("dpi", "qml/MxMasterPage.qml", "productivity mouse"),
    "keyboard-mechanical": ("layer", "qml/Q3Page.qml", "mechanical keyboard (QMK/VIA)"),
    "keyboard-productivity": ("battery", "qml/MxKeysPage.qml", "productivity keyboard"),
    "headphones-anc": ("battery", "qml/Xm4Page.qml", "noise-cancelling headphones"),
    "headphones-plain": ("battery", "qml/Atm50Page.qml", "plain Bluetooth headphones"),
    "microphone": ("gain", "qml/YetiPage.qml", "USB microphone"),
    "monitor": ("brightness", "qml/MonitorPage.qml", "monitor (DDC/CI)"),
    "generic": ("battery", "qml/DevPage.qml", "other device"),
}
# sub-kind rules (a first guess from the name and the link; confirm it with a read-only probe)
GAMING_MOUSE_RX = re.compile(r"\b(?:g\d{3}|g pro|pro x|superlight|razer|deathadder|viper|basilisk|naga|steelseries|rival|aerox|glorious|model [oid]|zowie|hyperx|pulsefire|corsair|"
                             r"scimitar|harpoon|ironclaw|gaming|lightspeed|finalmouse|pulsar|endgame)\b", re.I)
OFFICE_MOUSE_RX = re.compile(r"\b(?:mx (?:master|anywhere|ergo|vertical)|master \d|anywhere|ergo|lift|pebble|signature|magic mouse|office|travel|wireless mouse)\b", re.I)
ANC_RX = re.compile(r"wh-?1000|wf-?1000|\bxm\d|quietcomfort|\bqc ?\d|noise|\banc\b|airpods (?:pro|max)|momentum|jabra elite|elite \d|bose|buds? ?(?:pro|\d)|liberty|soundcore|space one|"
                    r"px\d|studio pro|wh-ch|wh-xb|nc\b", re.I)
MECH_KB_RX = re.compile(r"keychron|\bq\d\b|\bk\d{1,2}\b|nuphy|ducky|akko|gmmk|wooting|drop |\bvia\b|\bqmk\b|\bvial\b|lemokey|royal kludge|\brk\d|mechanical|mchose|epomaker|ergodox|moonlander|planck|preonic|lily58|corne|sofle", re.I)
VIA_DESC = b"\x06\x60\xff\x09\x61"   # HID usage page 0xFF60, usage 0x61: the raw HID channel of QMK/VIA


def descriptor_has_via(desc):
    """True when a HID report descriptor (bytes) holds the QMK/VIA raw HID usage (0xFF60 / 0x61). Pure."""
    return VIA_DESC in bytes(desc)


def via_present(vid, pid, root="/sys/class/hidraw"):
    """Read only: does any hidraw node of vid:pid carry the VIA/QMK usage in its report descriptor? True / False, or None when no node can be read (the name decides then)."""
    vid, pid = str(vid or "").lower().lstrip("0"), str(pid or "").lower().lstrip("0")
    if not vid or not pid:
        return None
    try:
        nodes = sorted(os.listdir(root))
    except OSError:
        return None
    seen = False
    for n in nodes:
        try:
            with open(os.path.join(root, n, "device", "uevent")) as f:
                m = re.search(r"^HID_ID=[0-9a-fA-F]+:0*([0-9a-fA-F]+):0*([0-9a-fA-F]+)\s*$", f.read(), re.M)
            if not m or m.group(1).lower() != vid or m.group(2).lower() != pid:
                continue
            with open(os.path.join(root, n, "device", "report_descriptor"), "rb") as f:
                seen = True
                if descriptor_has_via(f.read()):
                    return True
        except OSError:
            continue
    return False if seen else None


def kit_for(dev, via=None):
    """The wiring kit of a detected device: (kit, reason). The kind picks the family, the sub-kind picks the member.
    via: True/False when the VIA/QMK probe was made (None = not known: the name decides)."""
    kind, name = dev.get("kind", "other"), str(dev.get("name", ""))
    if kind == "mouse":
        if GAMING_MOUSE_RX.search(name) and not OFFICE_MOUSE_RX.search(name):
            return "mouse-gaming", "the name looks like a gaming mouse"
        if OFFICE_MOUSE_RX.search(name) or dev.get("link") == "bluetooth":
            return "mouse-productivity", "office mouse name or Bluetooth multi-host link"
        return "mouse-gaming", "wired or receiver mouse with no office features in its name"
    if kind == "keyboard":
        if via is None and dev.get("via") is not None:
            via = dev["via"]
        if via is True:
            return "keyboard-mechanical", "its HID descriptor has the VIA/QMK raw channel"
        if via is False:
            return "keyboard-productivity", "no VIA/QMK raw channel found"
        if MECH_KB_RX.search(name):
            return "keyboard-mechanical", "the name looks like a QMK/VIA keyboard"
        return "keyboard-productivity", "no sign of QMK/VIA"
    if kind == "headphones":
        return ("headphones-anc", "the name looks like noise-cancelling headphones") if ANC_RX.search(name) else ("headphones-plain", "no noise-cancelling in the name")
    if kind == "mic":
        return "microphone", "microphone"
    if kind == "monitor":
        return "monitor", "monitor"
    return "generic", "kind %s has no kit of its own" % kind


# virtual nodes: never a device
VIRTUAL_RX = re.compile(r"rigset_|easyeffects|Cable_|sunshine|effect_|\.monitor$", re.I)
USB_ROOT = "/sys/bus/usb/devices"
# board lighting / RGB controllers and cooler hubs: HID on the USB bus, but not something to give a tile
BOARD_RX = re.compile(r"mystic light|\baura\b|rgb fusion|\bnzxt\b|lighting node|commander (?:core|pro)|icue|corsair .*hub|"
                      r"\brgb\b.*controller|led controller|\bargb\b", re.I)
PAD_RX = re.compile(r"\b(?:pad|gamepad|controller|joystick|joypad)\b", re.I)


def _read_json(path, default):
    try:
        with open(path) as f:
            d = json.load(f)
    except (OSError, ValueError):
        return default
    return d if isinstance(d, type(default)) else default


def _write_json(path, obj):
    try:
        common.ensure_state_dir()
        tmp = path + ".tmp%d" % os.getpid()
        with open(tmp, "w") as f:
            json.dump(obj, f, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


# ---- registry (one entry per device; a corrupt file reads as empty and never hides the built-ins)
def registry_read(path=None):
    rows = _read_json(path or REGISTRY_FILE, [])
    return [r for r in rows if isinstance(r, dict) and isinstance(r.get("id"), str) and r["id"]]


def registry_add(entry, path=None):
    """Add or update one device. Kind not in KINDS becomes "other". Returns the stored entry."""
    path = path or REGISTRY_FILE
    e = {"id": str(entry.get("id", "")), "kind": entry.get("kind") if entry.get("kind") in KINDS else "other",
         "name": str(entry.get("name", ""))[:80], "photo": str(entry.get("photo", "")),
         "seen": int(entry.get("seen") or time.time()), "source": "builtin" if entry.get("source") == "builtin" else "auto"}
    if not e["id"]:
        return None
    rows = [r for r in registry_read(path) if r["id"] != e["id"]] + [e]
    return e if _write_json(path, rows) else None


def registry_forget(dev_id, path=None):
    path = path or REGISTRY_FILE
    rows = registry_read(path)
    keep = [r for r in rows if r["id"] != dev_id]
    if len(keep) != len(rows):
        _write_json(path, keep)
    return len(rows) - len(keep)


def registry_seed(conn, table=None, path=None):
    """A fresh install has an empty registry: add every connected Bluetooth device a built-in page already supports
    (devices.json supported_bt name patterns), no hand step. conn: [(mac, name)]. Returns the ids added."""
    t = table if table is not None else common.devices()
    pats = t.get("supported_bt", [])
    have = {r["id"] for r in registry_read(path)}
    added = []
    for mac, name in conn:
        dev_id = "bt-" + mac.replace(":", "").lower()
        if dev_id in have or not any(re.search(rx, name, re.I) for rx in pats):
            continue
        if registry_add({"id": dev_id, "kind": "headphones", "name": name, "source": "builtin"}, path):
            added.append(dev_id)
    return added


def registry_live(rows=None, info=None):
    """Registered Bluetooth headphones that are connected now (read only): [{id, name, address, battery}].
    The id of a Bluetooth entry is bt-<12 hex digits of the address>."""
    if rows is None:
        _, bt = common.run(["bluetoothctl", "devices", "Connected"], timeout=5, merge=False)
        registry_seed(parse_bt_devices(bt))
        rows = registry_read()
    info = info or (lambda mac: common.run(["bluetoothctl", "info", mac], timeout=5, merge=False)[1])
    out = []
    for r in rows:
        m = re.fullmatch(r"bt-([0-9a-fA-F]{12})", r["id"])
        if r.get("kind") != "headphones" or not m:
            continue
        mac = ":".join(m.group(1)[i:i + 2] for i in range(0, 12, 2)).upper()
        i = parse_bt_info(info(mac))
        if i["connected"]:
            out.append({"id": r["id"], "name": r.get("name", ""), "address": mac, "battery": -1 if i["battery"] is None else i["battery"]})
    return out


# ---- parsers
def parse_bt_devices(text):
    """`bluetoothctl devices ...` -> [(mac, name)]"""
    return [(m.group(1).upper(), m.group(2).strip()) for m in re.finditer(r"^Device ((?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}) (.+)$", text, re.M)]


def parse_bt_info(text):
    """`bluetoothctl info <mac>` -> {icon, connected, battery}"""
    icon = re.search(r"Icon: (\S+)", text)
    bat = re.search(r"Battery Percentage: 0x[0-9a-fA-F]+ \((\d+)\)", text)
    mod = re.search(r"Modalias: (?:usb|bluetooth):v([0-9A-Fa-f]{4})p([0-9A-Fa-f]{4})", text)
    return {"icon": icon.group(1) if icon else "", "connected": bool(re.search(r"Connected: yes", text)),
            "battery": int(bat.group(1)) if bat else None,
            "vid": mod.group(1).upper() if mod else "", "pid": mod.group(2).upper() if mod else ""}


def parse_nodes(text, head):
    """`pactl list sinks|sources` -> [{name, desc, codec, bus, vid, pid}]. head: "Sink" or "Source"."""
    out = []
    for blk in re.split(r"\n(?=%s #)" % head, text):
        n = re.search(r"^\s*Name: (\S+)", blk, re.M)
        if not n:
            continue

        def prop(k):
            m = re.search(r'^\s*%s = "([^"]*)"' % re.escape(k), blk, re.M)
            return m.group(1).lower() if m else ""
        d = re.search(r"^\s*Description: (.+)$", blk, re.M)
        c = re.search(r'api\.bluez5\.codec = "([^"]+)"', blk)
        out.append({"name": n.group(1), "desc": d.group(1).strip() if d else "", "codec": c.group(1) if c else "",
                    "bus": prop("device.bus"), "vid": prop("device.vendor.id").replace("0x", ""),
                    "pid": prop("device.product.id").replace("0x", "")})
    return out


def parse_sinks(text):
    return parse_nodes(text, "Sink")


def parse_sources(text):
    return parse_nodes(text, "Source")


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")[:40] or "device"


def is_builtin(name, table=None):
    t = table if table is not None else common.devices()
    return any(re.search(rx, name, re.I) for rx in t.get("builtin_names", []))


def _bus(node):
    """pci / platform / usb / bluetooth ... from the node's own property, else from its name."""
    if node["bus"]:
        return node["bus"]
    if node["name"].startswith(("bluez_output.", "bluez_input.")):
        return "bluetooth"
    m = re.match(r"alsa_(?:output|input)\.(usb|pci|platform)", node["name"])
    return m.group(1) if m else ""


def _usb_name(u):
    mf, pr = u.get("manufacturer", "").strip(), u.get("product", "").strip()
    return pr if (not mf or pr.lower().startswith(mf.lower())) else (mf + " " + pr)


def _usb_kind(u, has_sink, has_src, name=""):
    if has_sink:
        return "headphones"
    if has_src:
        return "mic"
    prot = set(u.get("hid", []))
    if {"keyboard", "mouse"} <= prot:
        return "dongle"  # one receiver for a wireless keyboard + mouse: which device uses it is unknown
    if "keyboard" in prot:
        return "keyboard"
    if "mouse" in prot:
        return "mouse"
    # a HID with no keyboard or mouse interface is vendor-specific (board lighting, hubs): only a named pad is a device
    if u.get("hid_any") and PAD_RX.search(name):
        return "other"
    return ""


def detect(bt_connected, infos, sinks, registry, dismissed=(), table=None, sources=(), usb=(), ignored=(), has_page=None):
    """External devices Rigset does not know: Bluetooth connected ones and USB ones. One physical device = one row.

    bt_connected: [(mac, name)]; infos: {mac: parse_bt_info()}; sinks/sources: parse_sinks()/parse_sources();
    usb: parse_usb() (sysfs, with the udev removable flag); registry: registry_read().
    Skipped: built-in/internal (pci, platform, i2c bus; usb with removable=fixed), virtual nodes, hubs/dongles/cameras,
    board RGB/LED controllers (BOARD_RX, vendor-specific HID with no input interface), names in devices.json builtin_names. Row: id, name, kind, link, mac, sink, source, codec, battery, offer."""
    known = {r["id"] for r in registry} | set(ignored)  # ignored = "Not a device for Rigset": never offered again
    # has_page(name, vid, pid): True when a page of Rigset already serves this device. Default = the name patterns of devices.json
    skip = has_page or (lambda name, _vid, _pid: is_builtin(name, table))
    rows = []
    sinks = [s for s in sinks if not VIRTUAL_RX.search(s["name"]) and _bus(s) in ("bluetooth", "usb")]
    sources = [s for s in sources if not VIRTUAL_RX.search(s["name"]) and _bus(s) in ("bluetooth", "usb")]
    for mac, name in bt_connected:
        dev_id = "bt-" + mac.replace(":", "").lower()
        info = infos.get(mac, {})
        if dev_id in known or skip(name, info.get("vid", ""), info.get("pid", "")) or VIRTUAL_RX.search(name):
            continue
        pre = mac.replace(":", "_")
        sink = next((s for s in sinks if s["name"].startswith("bluez_output." + pre)), None)
        src = next((s for s in sources if s["name"].startswith("bluez_input." + pre)), None)
        kind = _ICON_KIND.get(info.get("icon", ""), "headphones" if sink else "mic" if src else "other")
        rows.append({"id": dev_id, "name": name, "kind": kind, "link": "bluetooth", "mac": mac,
                     "sink": sink["name"] if sink else "", "source": src["name"] if src else "",
                     "codec": sink["codec"] if sink else "", "battery": info.get("battery"),
                     "vid": info.get("vid", ""), "pid": info.get("pid", "")})
    for u in usb:
        if u.get("removable") == "fixed" or u.get("hub") or u.get("camera"):
            continue
        name = _usb_name(u)
        dev_id = "usb-%s%s" % (u.get("vid", ""), u.get("pid", ""))
        if dev_id in known or skip(name, u.get("vid", ""), u.get("pid", "")) or VIRTUAL_RX.search(name):
            continue
        mine = lambda n: n["bus"] == "usb" and n["vid"] == u.get("vid") and n["pid"] == u.get("pid") or \
            (not n["vid"] and slug(u.get("product", "")) in slug(n["name"]))  # noqa: E731
        sink = next((s for s in sinks if _bus(s) == "usb" and mine(s)), None)
        src = next((s for s in sources if _bus(s) == "usb" and mine(s)), None)
        kind = _usb_kind(u, bool(sink), bool(src), name)
        if not kind or (BOARD_RX.search(name) and not (sink or src)):
            continue
        rows.append({"id": dev_id, "name": name, "kind": kind, "link": "usb", "mac": "",
                     "sink": sink["name"] if sink else "", "source": src["name"] if src else "",
                     "codec": "", "battery": None, "vid": u.get("vid", ""), "pid": u.get("pid", ""), "vendor": u.get("manufacturer", "")})
    for r in rows:
        r["offer"] = r["id"] not in dismissed
    return rows


_UDEV_DIR = os.path.join(os.path.dirname(os.path.realpath(__file__)), "udev")
_supported_usb = None


def supported_usb_ids(udev_dir=None):
    """Exact "VVVV:PPPP" (upper case) of every USB/Bluetooth id the udev rules of helpers/udev/ name: the devices with a page. Never a wildcard."""
    global _supported_usb
    if udev_dir is None and _supported_usb is not None:
        return _supported_usb
    ids = set()
    try:
        names = sorted(os.listdir(udev_dir or _UDEV_DIR))
    except OSError:
        names = []
    for n in names:
        if n.endswith(".rules"):
            with open(os.path.join(udev_dir or _UDEV_DIR, n)) as f:
                ids.update("%s:%s" % (v.upper(), p.upper()) for v, p in re.findall(r"000[35]:([0-9A-Fa-f]{4}):([0-9A-Fa-f]{4})\.", f.read()) if v.strip("0"))
    if udev_dir is None:
        _supported_usb = ids
    return ids


def has_page(name, vid="", pid="", table=None, ids=None):
    """True when Rigset has a page for this device. An id the udev rules name decides (exact match). A Logitech
    device with a Bluetooth id is decided by its id alone (an MX Keys full size is not the MX Keys Mini). Otherwise a
    supported Bluetooth name pattern decides (devices.json supported_bt); the broad builtin_names patterns are not used. Pure."""
    t = table if table is not None else common.devices()
    ids = supported_usb_ids() if ids is None else ids
    key = ("%s:%s" % (vid, pid)).upper()
    if key in ids:
        return True
    if vid.upper() == "046D" and pid:
        return False
    lg = (t["logitech"]["master"]["name_re"], t["logitech"]["keys"]["name_re"])
    return any(re.search(rx, name, re.I) for rx in list(t.get("supported_bt", [])) + list(lg))


def unsupported(rows):
    """Input and audio devices Rigset sees and has no page for, for the quiet "Detected, not supported yet" row:
    [{id, name, kind, link, vid, pid}]. rows: detect(..., has_page=has_page). A Bluetooth "other" (a phone) is not input or audio."""
    return [{k: r.get(k, "") for k in ("id", "name", "kind", "link", "vid", "pid")} for r in rows if r["link"] == "usb" or r["kind"] != "other"]


def request_url(dev, upstream):
    """Prefilled device-request issue (template device_request.yml): name and VID:PID filled in. "" when there is no upstream repo."""
    if not upstream:
        return ""
    ids = "%s:%s" % (dev["vid"].upper(), dev["pid"].upper()) if dev.get("vid") and dev.get("pid") else ""
    q = {"template": "device_request.yml"}
    if dev.get("name"):
        q["device"] = dev["name"]
    if ids:
        q["usbid"] = ids
    return upstream.rstrip("/") + "/issues/new?" + urllib.parse.urlencode(q)



# ---- offer state: "Not now" hides a device until it disconnects and connects again
def state_read():
    d = _read_json(SETUP_FILE, {})
    return {"dismissed": [x for x in d.get("dismissed", []) if isinstance(x, str)],
            "ignored": [{"id": x["id"], "name": str(x.get("name", ""))} for x in d.get("ignored", [])
                        if isinstance(x, dict) and isinstance(x.get("id"), str)]}


def dismiss(dev_id):
    st = state_read()
    if dev_id not in st["dismissed"]:
        st["dismissed"].append(dev_id)
    return _write_json(SETUP_FILE, st)


def ignore(dev_id, name=""):
    """"Not a device for Rigset": permanent. Stays across reconnects until unignore()."""
    st = state_read()
    if not any(x["id"] == dev_id for x in st["ignored"]):
        st["ignored"].append({"id": dev_id, "name": name})
    return _write_json(SETUP_FILE, st)


def unignore(dev_id):
    st = state_read()
    st["ignored"] = [x for x in st["ignored"] if x["id"] != dev_id]
    return _write_json(SETUP_FILE, st)


def undismiss_all():
    """An explicit "Set it up" click brings back every "Not now" device."""
    st = state_read()
    if st["dismissed"]:
        st["dismissed"] = []
        return _write_json(SETUP_FILE, st)
    return True


def prune_dismissed(connected_ids):
    """A dismissed device that is no longer connected comes back next time it connects."""
    st = state_read()
    keep = [x for x in st["dismissed"] if x in connected_ids]
    if keep != st["dismissed"]:
        st["dismissed"] = keep
        _write_json(SETUP_FILE, st)
    return keep


# ---- system reads (read only)
def _sys(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def parse_usb(devs):
    """devs: [{vid, pid, manufacturer, product, removable, dclass, ifaces: [(class, protocol)]}] -> detect() input.
    class 09 hub, e0 wireless controller (bluetooth dongle) and 0e video (camera) are not devices to offer."""
    out = []
    for d in devs:
        cls = {c for c, _p in d.get("ifaces", [])} | {d.get("dclass", "")}
        hid = [p for c, p in d.get("ifaces", []) if c == "03"]
        out.append({"vid": d["vid"], "pid": d["pid"], "manufacturer": d.get("manufacturer", ""), "product": d.get("product", ""),
                    "removable": d.get("removable", "unknown"), "hub": bool(cls & {"09", "e0"}), "camera": "0e" in cls,
                    "hid_any": bool(hid), "hid": [{"01": "keyboard", "02": "mouse"}[p] for p in hid if p in ("01", "02")]})
    return out


def read_usb(root=USB_ROOT):
    devs = []
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return []
    for n in names:
        if not re.match(r"^\d+-[\d.]+$", n):
            continue
        base = os.path.join(root, n)
        ifaces = [(_sys(os.path.join(root, i, "bInterfaceClass")), _sys(os.path.join(root, i, "bInterfaceProtocol")))
                  for i in names if i.startswith(n + ":")]
        devs.append({"vid": _sys(base + "/idVendor"), "pid": _sys(base + "/idProduct"),
                     "manufacturer": _sys(base + "/manufacturer"), "product": _sys(base + "/product"),
                     "removable": _sys(base + "/removable") or "unknown", "dclass": _sys(base + "/bDeviceClass"), "ifaces": ifaces})
    return parse_usb(devs)


def scan(table=None):
    return scan_all(table)[0]


def scan_all(table=None):
    """(offers, unsupported): the New device offers, and every input/audio device with no page (one read of the system)."""
    _, bt = common.run(["bluetoothctl", "devices", "Connected"], timeout=5, merge=False)
    conn = parse_bt_devices(bt)
    registry_seed(conn, table)
    infos = {}
    for mac, _n in conn:
        _, t = common.run(["bluetoothctl", "info", mac], timeout=5, merge=False)
        infos[mac] = parse_bt_info(t)
    _, st = common.run(["pactl", "list", "sinks"], timeout=5, merge=False)
    _, so = common.run(["pactl", "list", "sources"], timeout=5, merge=False)
    sinks, sources, usb = parse_sinks(st), parse_sources(so), read_usb()
    st = state_read()
    ign = [x["id"] for x in st["ignored"]]
    prelim = detect(conn, infos, sinks, registry_read(), (), table, sources, usb, ign)
    dismissed = prune_dismissed({r["id"] for r in prelim})
    rows = detect(conn, infos, sinks, registry_read(), dismissed, table, sources, usb, ign)
    no_page = detect(conn, infos, sinks, registry_read(), (), table, sources, usb, ign, has_page=lambda n, v, p: has_page(n, v, p, table))
    return rows, unsupported(no_page)
