"""The format of helpers/<device>.requirements.json (docs/requirements.md). Standard library only: the runner (rigset-setup),
the tests and the new-device CI gate (tests/ci/check_new_device.py) all call validate().

  {"device": "<id>", "name": "<plain name>", "requirements": [ {id, what, check, apply, undo, level, shared_key?, degrades?} ]}

An empty list is valid and means "this device needs nothing on the host": the file is still required, so "none" is explicit.
"""
import re

LEVELS = ("required", "optional")
KINDS = ("file", "pkg", "user", "group", "manual")
ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SHARED = re.compile(r"^(pkg|udev|group|file):[A-Za-z0-9._+-]+$")
PKG = re.compile(r"^[a-z0-9@._+-]+$")
# s[ie]rallap: the old serallap- names stay valid so Set-up can find, replace and undo them; new fragments must be sirallap- (see _apply)
RULE = re.compile(r"^6[01]-s[ie]rallap-[a-z0-9._-]+\.rules$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _text2(v, what, errs):
    if not (isinstance(v, dict) and all(isinstance(v.get(k), str) and v.get(k).strip() for k in ("en", "es"))):
        errs.append("%s must be {\"en\": text, \"es\": text}" % what)


def _check_ok(c):
    rows = c if (isinstance(c, list) and c and isinstance(c[0], list)) else [c]
    return isinstance(c, list) and bool(c) and all(isinstance(a, list) and a and all(isinstance(x, str) for x in a) for a in rows)


def _apply(a, p, errs):
    if not isinstance(a, dict) or a.get("kind") not in KINDS:
        errs.append("%s.apply.kind must be one of %s" % (p, ", ".join(KINDS)))
        return
    k = a["kind"]
    if k == "file":
        fs = a.get("files")
        if not (isinstance(fs, list) and fs):
            errs.append("%s.apply.files must be a non-empty list of {dest, source}" % p)
            return
        for f in fs:
            d = f.get("dest", "") if isinstance(f, dict) else ""
            if not (d.startswith("/etc/udev/rules.d/") and RULE.match(d.rsplit("/", 1)[-1]) and "-sirallap-" in d):
                errs.append("%s.apply.files dest must be /etc/udev/rules.d/6[01]-sirallap-<name>.rules (got %r)" % (p, d))
            if not (isinstance(f, dict) and isinstance(f.get("source"), str) and f["source"]):
                errs.append("%s.apply.files source must name a file under helpers/" % p)
    elif k == "pkg":
        if not (isinstance(a.get("pkgs"), list) and a["pkgs"] and all(isinstance(x, str) and PKG.match(x) for x in a["pkgs"])):
            errs.append("%s.apply.pkgs must be a list of package names" % p)
    elif k == "user":
        d = a.get("download")
        ok = isinstance(d, dict) and all(isinstance(d.get(x), str) and d[x] for x in ("url", "sha256", "member", "dest"))
        if not ok or not d["url"].startswith("https://") or not SHA256.match(d["sha256"]) or not d["dest"].startswith("~/"):
            errs.append("%s.apply.download needs https url, sha256 (64 hex), member and dest under ~/" % p)
    elif k == "group":
        if not (isinstance(a.get("group"), str) and re.match(r"^[a-z_][a-z0-9_-]*$", a["group"])):
            errs.append("%s.apply.group must be a group name (prefer a uaccess udev rule: a group needs a new login)" % p)
    elif k == "manual":
        if not (isinstance(a.get("command"), str) and a["command"].strip()):
            errs.append("%s.apply.command must say what the user runs" % p)


def validate(doc, device=None):
    """List of error strings; empty = valid. device: the id the file name promises."""
    errs = []
    if not isinstance(doc, dict):
        return ["the file must be a JSON object"]
    if not (isinstance(doc.get("device"), str) and ID.match(doc["device"])):
        errs.append("device must be an id like mx-master")
    elif device and doc["device"] != device:
        errs.append("device %r does not match the file name %r" % (doc["device"], device))
    if not (isinstance(doc.get("name"), str) and doc["name"].strip()):
        errs.append("name must be the plain device name")
    rs = doc.get("requirements")
    if not isinstance(rs, list):
        return errs + ["requirements must be a list (an empty list says: no host needs)"]
    seen = set()
    for i, r in enumerate(rs):
        p = "requirements[%d]" % i
        if not isinstance(r, dict):
            errs.append(p + " must be an object")
            continue
        rid = r.get("id")
        if not (isinstance(rid, str) and ID.match(rid)):
            errs.append(p + ".id must be an id like udev-mx-master")
        elif rid in seen:
            errs.append("%s.id %r is used twice" % (p, rid))
        seen.add(rid)
        _text2(r.get("what"), p + ".what", errs)
        if not _check_ok(r.get("check")):
            errs.append(p + ".check must be an argv list (or a list of them), exit 0 = ok")
        _apply(r.get("apply"), p, errs)
        if r.get("level") not in LEVELS:
            errs.append(p + ".level must be required or optional")
        if r.get("level") == "optional":
            _text2(r.get("degrades"), p + ".degrades (what gets worse without it)", errs)
        if r.get("undo") not in ("log", "none"):
            errs.append(p + ".undo must be log or none")
        elif isinstance(r.get("apply"), dict) and r["apply"].get("kind") == "manual" and r["undo"] != "none":
            errs.append(p + ".undo must be none for a manual requirement")
        elif isinstance(r.get("apply"), dict) and r["apply"].get("kind") in ("file", "pkg", "user", "group") and r["undo"] != "log":
            errs.append(p + ".undo must be log for an automatic requirement")
        if "shared_key" in r and not (isinstance(r["shared_key"], str) and SHARED.match(r["shared_key"])):
            errs.append(p + ".shared_key must look like pkg:name or udev:name")
    return errs
