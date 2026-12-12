"""Command dispatch for yeti-ctl."""
from yeti.core import *  # noqa: F401,F403  (stdlib names, constants, out, run, clamp)
from yeti import core
from yeti.alsa import amix, state, autostart, hpout_cmd, listen_cmd, migrate_old, pattern_cmd
from yeti.autogain import auto_cmd, meter, monitor, guard, probe, pwvol_cmd, test_cmd, watch
from yeti.knob import knob_cmd
from yeti.voice import voice_cmd
from yeti.check import check_cmd


def parse_flags(argv):
    """--key value and bare --flag -> (positional list, dict). Valued keys are the ones listed here."""
    valued = {"name", "source", "state-dir", "seconds", "fake", "fake-alsa", "fake-delay", "fake-pw", "ceiling", "pactl", "monitor-cmd", "probe-cmd", "record-cmd"}
    pos, fl, i = [], {}, 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--"):
            k = a[2:]
            if k in valued and i + 1 < len(argv):
                fl[k] = argv[i + 1]
                i += 1
            else:
                fl[k] = True
        else:
            pos.append(a)
        i += 1
    return pos, fl


def main(argv):
    if "--dry-run" in argv:
        core.DRY = True
        argv = [a for a in argv if a != "--dry-run"]
    pos, o = parse_flags(argv)
    cmd = pos[0] if pos else "read"
    arg = pos[1] if len(pos) > 1 else ""
    if cmd == "read":
        return out(state())
    if cmd == "meter":
        return meter(arg)
    if cmd == "check":
        return check_cmd(arg or "run")
    if cmd == "hpout":
        return hpout_cmd(arg)
    if cmd == "listen":
        return listen_cmd(arg)
    if cmd == "pattern":
        return pattern_cmd(arg)
    if cmd == "monitor":
        return monitor(o)
    if cmd == "autogain":
        return monitor(o, auto=True)
    if cmd == "guard":
        return guard(o)
    if cmd == "probe":
        return probe(o)
    if cmd == "watch":
        return watch(o)
    if cmd == "auto":
        return auto_cmd(o, arg)
    if cmd == "knob":
        return knob_cmd(o, arg)
    if cmd == "pwvol":
        return pwvol_cmd(o, arg)
    if cmd == "test":
        return test_cmd(o)
    if cmd == "voice":
        return voice_cmd(o, pos[1:])
    if cmd == "migrate":
        r = migrate_old()
        if core.DRY:
            r["dry_log"] = DRYLOG
        return out(r)
    if cmd == "autostart":
        if arg not in ("on", "off"):
            return out({"ok": False, "error": "autostart on|off"})
        return out(autostart(arg == "on"))
    try:
        if cmd == "gain":
            rc, txt = amix("Mic", "%d" % clamp(int(arg), 0, 33))
        elif cmd == "hp":
            rc, txt = amix("PCM", "%d" % clamp(int(arg), 0, 96))
        elif cmd == "mute" and arg in ("on", "off"):
            rc, txt = amix("Mic", "nocap" if arg == "on" else "cap")
        elif cmd == "hpmute" and arg in ("on", "off"):
            rc, txt = amix("PCM", "mute" if arg == "on" else "unmute")
        else:
            return out({"ok": False, "error": "unknown command"})
    except ValueError:
        return out({"ok": False, "error": "number expected"})
    r = state()
    if rc != 0:
        r["ok"] = False
        r["error"] = txt.strip()[:200]
    out(r)


if __name__ == "__main__":
    main(sys.argv[1:])
