"""Child env for offscreen quickshell runs: a WHITELIST of the host env, so no session var (WAYLAND_DISPLAY, DISPLAY,
HYPRLAND_INSTANCE_SIGNATURE, XDG_SESSION_*...) reaches Qt and turns its banners into QML warnings. Extras win."""
import os

KEEP = ("PATH", "HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR", "XDG_RUNTIME_DIR", "SHELL", "TERM")


def qs_env(**extra):
    env = {k: os.environ[k] for k in KEEP if k in os.environ}
    env["QT_QPA_PLATFORM"] = "offscreen"
    env.update(extra)
    return env
