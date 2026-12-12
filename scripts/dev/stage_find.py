#!/usr/bin/env python3
"""stage_find: print the address of the promo stage window.

The window belongs to quickshell, which may be a child of the pid stage.py printed, so a client counts when its title is exactly the stage title
AND its pid is that pid or one of its descendants (/proc/<pid>/task/*/children). Polls `hyprctl -j clients` up to --timeout seconds.
Exit 0 + "0x.." on stdout; exit 1 on timeout, with (class, title, pid) of every client descending from PID on stderr.

Usage: stage_find.py PID [--title T] [--timeout S]"""
import argparse
import glob
import json
import subprocess
import sys
import time

TITLE = "Rigset stage"


def descendants(pid, proc="/proc"):
    """pid and every process below it."""
    seen, todo = set(), [pid]
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        for f in glob.glob("%s/%d/task/*/children" % (proc, p)):
            try:
                todo += [int(x) for x in open(f).read().split()]
            except (OSError, ValueError):
                pass
    return seen


def find(clients, pids, title=TITLE):
    """-> address of the first client titled exactly `title` whose pid is in pids, else None."""
    for c in clients if isinstance(clients, list) else []:
        if isinstance(c, dict) and c.get("title") == title and c.get("pid") in pids and c.get("address"):
            return c["address"]
    return None


def related(clients, pids):
    return [(c.get("class"), c.get("title"), c.get("pid")) for c in clients if isinstance(c, dict) and c.get("pid") in pids]


def hypr_clients():
    r = subprocess.run(["hyprctl", "-j", "clients"], capture_output=True, text=True, timeout=5)
    if r.returncode != 0:
        raise RuntimeError("hyprctl -j clients failed")
    return json.loads(r.stdout or "[]")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("pid", type=int)
    ap.add_argument("--title", default=TITLE)
    ap.add_argument("--timeout", type=float, default=10)
    a = ap.parse_args(argv)
    end, clients, pids = time.monotonic() + a.timeout, [], {a.pid}
    while True:
        pids = descendants(a.pid)
        try:
            clients = hypr_clients()
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
            print("stage_find: cannot ask the compositor: %s" % e, file=sys.stderr)
        addr = find(clients, pids, a.title)
        if addr:
            print(addr)
            return 0
        if time.monotonic() >= end:
            break
        time.sleep(0.2)
    print("ABORT: no client titled %r under pid %d. Clients of that process tree (class, title, pid):" % (a.title, a.pid), file=sys.stderr)
    for row in related(clients, pids) or [("(none)", "", "")]:
        print("  %s" % (row,), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
