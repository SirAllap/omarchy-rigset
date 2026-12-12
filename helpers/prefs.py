"""Rigset's own settings page: a small file in the state folder. Keys: newdev (show new-device cards),
language ("" = follow the system, else "en" / "es"). Nothing here touches a device."""
import os

import autoreg
import common

PREFS_FILE = os.path.join(common.STATE_DIR, "prefs.json")
DEFAULTS = {"newdev": True, "language": ""}
LANGS = ("", "en", "es")


def read():
    d = autoreg._read_json(PREFS_FILE, {})
    out = dict(DEFAULTS)
    if isinstance(d.get("newdev"), bool):
        out["newdev"] = d["newdev"]
    if d.get("language") in LANGS:
        out["language"] = d["language"]
    return out


def set_pref(key, value):
    """value comes as text from the command line. Returns (ok, error)."""
    if key not in DEFAULTS:
        return False, "unknown setting: " + key
    p = read()
    if key == "language":
        value = "" if value == "auto" else value
        if value not in LANGS:
            return False, "language must be one of: auto, en, es"
        p[key] = value
    else:
        if value not in ("on", "off"):
            return False, "%s must be on or off" % key
        p[key] = value == "on"
    return (True, "") if autoreg._write_json(PREFS_FILE, p) else (False, "io: cannot write the settings")


def status():
    return {"ok": True, "prefs": read(), "ignored": autoreg.state_read()["ignored"]}
