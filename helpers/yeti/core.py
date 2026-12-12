"""yeti-ctl shared plumbing: card/unit constants, dry-run switch, run(), raw source lookup."""
import json, os, re, signal, subprocess, sys, array, math, time, wave, collections, datetime, operator, random, struct, fcntl, select, shutil
import common  # noqa: E402  (shared plumbing, next to this file)

CARD = common.devices()["yeti"]["card"]
HOME = os.path.expanduser("~")
CONF = os.path.join(HOME, ".config/pipewire/yeti-profiles.conf")  # legacy profile sources (read only: the profile list)
LOGIN_UNIT = "rigset-voice.service"  # login unit of the Rigset Voice chain (state dir yeti-voice.conf)
UNIT = os.path.join(HOME, ".config/systemd/user", LOGIN_UNIT)
WANTS = os.path.join(os.path.dirname(UNIT), "default.target.wants", LOGIN_UNIT)
MARK = "# managed by io.github.sirallap.rigset (yeti-ctl)"
UNIT_TEXT = (MARK + "\n[Unit]\nDescription=Rigset Voice (PipeWire filter-chain source)\n"
             "After=pipewire.service wireplumber.service\n\n[Service]\n"
             "ExecStart=/usr/bin/pipewire -c %h/.local/state/io.github.sirallap.rigset/yeti-voice.conf\nRestart=on-failure\n\n"
             "[Install]\nWantedBy=default.target\n")
OLD_UNIT = os.path.join(os.path.dirname(UNIT), "yeti-profiles.service")  # retired login unit (old voice chain)
OLD_WANTS = os.path.join(os.path.dirname(UNIT), "default.target.wants", "yeti-profiles.service")
SNAP_DIR = os.path.join(HOME, ".local/state/rigset-snapshots")
DRY = False
ENTRY = ""  # path of the yeti-ctl entry script (set by it; units re-run it)


out = common.out


def sh(cmd, timeout=5):
    """stdout of a short read-only command; "" when it cannot run or hangs."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def run(cmd, write=False):
    """Run a command; in dry-run a write is only recorded."""
    if write and DRY:
        DRYLOG.append(" ".join(cmd))
        return 0, ""
    return common.run(cmd, 10)


DRYLOG = []

def clamp(v, lo, hi):
    return max(lo, min(hi, v))




STATE_DIR = common.STATE_DIR
RAW_SOURCE_PREFIX = "alsa_input.usb-Blue_Microphones_Yeti_Nano"


def raw_source():
    """The Yeti Nano capture source, found by name prefix (the USB serial in the full name differs per unit)."""
    try:
        txt = sh(["pactl", "list", "short", "sources"])
    except OSError:
        txt = ""
    for l in txt.splitlines():
        parts = l.split("\t")
        if len(parts) > 1 and parts[1].startswith(RAW_SOURCE_PREFIX):
            return parts[1]
    return RAW_SOURCE_PREFIX
AUTO_UNIT = "yeti-autogain"
