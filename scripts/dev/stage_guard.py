#!/usr/bin/env python3
"""stage_guard: refuse to record anything but the promo stage.

record-promo.sh --stage records a whole output. Before the recorder starts, and before every beat, this must say "ok": the window that has the
focus is the stage (its pid and title) or a throwaway window the script itself opened (--extra), and the stage window is fullscreen on the
dedicated special workspace of that monitor, so nothing of your desk (terminal, chat, bar) can be in the frame.
Exit 0 and "ok" when safe; exit 1 and "ABORT: why" on stderr otherwise (also when hyprctl fails or answers nonsense).

Usage: stage_guard.py PID [--title T] [--extra PID,PID] [--monitor NAME --workspace special:NAME] [--setup]
  --setup: only the active-window test (the window is still being moved and made fullscreen)."""
import argparse
import json
import subprocess
import sys

TITLE = "Rigset stage"


def is_fullscreen(c):
    f = c.get("fullscreen")
    return f is True or (isinstance(f, int) and not isinstance(f, bool) and f == 2)


def check(pid, title, extra, monitor, workspace, active, clients, monitors, setup=False, address=""):
    """-> (ok, why). Pure: the three hyprctl answers are passed in. With `address` the stage is that client (its pid may be a child of PID)."""
    if not isinstance(active, dict) or not active.get("pid"):
        return False, "no active window"
    ap = active["pid"]
    if address:
        if active.get("address") != address and ap not in extra:
            return False, "active window is %r (class %r, pid %s), not the stage" % (active.get("title"), active.get("class"), ap)
    elif ap == pid:
        if active.get("title") != title:
            return False, "active window has the stage's pid but title %r" % active.get("title")
    elif ap not in extra:
        return False, "active window is %r (class %r, pid %s), not the stage" % (active.get("title"), active.get("class"), ap)
    if setup:
        return True, "ok"
    me = [c for c in (clients if isinstance(clients, list) else []) if isinstance(c, dict) and (c.get("address") == address if address else c.get("pid") == pid and c.get("title") == title)]
    if not me:
        return False, "the stage window is not in the client list"
    c = me[0]
    if not is_fullscreen(c):
        return False, "the stage window is not fullscreen"
    if workspace and (c.get("workspace") or {}).get("name") != workspace:
        return False, "the stage window is on workspace %r, not %r" % ((c.get("workspace") or {}).get("name"), workspace)
    if monitor:
        m = next((m for m in (monitors if isinstance(monitors, list) else []) if isinstance(m, dict) and m.get("name") == monitor), None)
        if not m:
            return False, "monitor %s not found" % monitor
        if workspace and (m.get("specialWorkspace") or {}).get("name") != workspace:
            return False, "workspace %s is not the one shown on %s" % (workspace, monitor)
        if c.get("monitor") != m.get("id"):
            return False, "the stage window is not on %s" % monitor
    return True, "ok"


def hypr_json(what):
    r = subprocess.run(["hyprctl", "-j", what], capture_output=True, text=True, timeout=5)
    if r.returncode != 0:
        raise RuntimeError("hyprctl -j %s failed" % what)
    return json.loads(r.stdout or "null")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("pid", type=int)
    ap.add_argument("--title", default=TITLE)
    ap.add_argument("--extra", default="")
    ap.add_argument("--monitor", default="")
    ap.add_argument("--workspace", default="")
    ap.add_argument("--setup", action="store_true")
    ap.add_argument("--address", default="")
    a = ap.parse_args(argv)
    try:
        extra = {int(x) for x in a.extra.split(",") if x.strip()}
        active = hypr_json("activewindow")
        clients = None if a.setup else hypr_json("clients")
        monitors = None if a.setup or not a.monitor else hypr_json("monitors")
        ok, why = check(a.pid, a.title, extra, a.monitor, a.workspace, active, clients, monitors, a.setup, a.address)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
        ok, why = False, "cannot ask the compositor: %s" % e
    if ok:
        print("ok")
        return 0
    print("ABORT: " + why, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
