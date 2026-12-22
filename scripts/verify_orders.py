#!/usr/bin/env python3
"""Ordered-board compatibility gate.

For every docs/orders/*.md with a json "order-manifest" block, check:
  1. the snapshot tag exists in this repo and points at the recorded full commit SHA
     (and, when reachable, the PCB tag in an external repo);
  2. ordered fab files (gerbers/BOM/CPL) match their recorded sha256, read from the
     tag itself (same repo) or from the offline archive ($ORDERS_ARCHIVE);
  3. every enclosure/3D file listed for the ordered revision still exists and
     contains real geometry (STEP faces, valid ASCII/binary STL);
  4. every compatibility parameter regex still matches its source file.
Offline-safe: network/archive checks that cannot run print WARN and are skipped,
unless ORDERS_STRICT=1, which turns every skip into a failure.
Rule (Martin, 22 Dec 2026): later changes must never break the ordered board's
enclosure files. New revisions get their own variants.
"""
import hashlib, json, os, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STRICT = os.environ.get("ORDERS_STRICT") == "1"
ARCHIVE = Path(os.environ.get("ORDERS_ARCHIVE", "/cursor/stores/store-50c8197c-300a-4dc9-a98f-fe66c1edc8f9/orders"))
ENV = dict(os.environ, GIT_TERMINAL_PROMPT="0")
SHA40 = re.compile(r"^[0-9a-f]{40}$")
fails = []

def skip(msg):
    if STRICT:
        fails.append(msg)
    else:
        print("WARN " + msg)

def run(cmd, timeout=15, binary=False):
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, env=ENV, text=not binary)
        return r.returncode, (r.stdout if binary else r.stdout.strip())
    except (subprocess.TimeoutExpired, OSError):
        return -1, (b"" if binary else "")

def git(*a, **kw):
    return run(["git", "-C", str(ROOT), *a], **kw)

def tag_commit_local(tag):
    rc, out = git("rev-parse", "--verify", "-q", tag + "^{commit}")
    if rc != 0:
        git("fetch", "-q", "--tags", "origin", timeout=20)  # best effort, offline-safe
        rc, out = git("rev-parse", "--verify", "-q", tag + "^{commit}")
    return out if rc == 0 else None

def tag_commit_remote(repo, tag):
    rc, out = run(["git", "ls-remote", "https://github.com/%s.git" % repo,
                   "refs/tags/%s^{}" % tag, "refs/tags/%s" % tag], timeout=15)
    if rc != 0:
        return "UNREACHABLE"
    lines = [l.split() for l in out.splitlines() if l.strip()]
    peeled = [h for h, ref in lines if ref.endswith("^{}")]
    return (peeled or [h for h, _ in lines] or [None])[0]

def stl_ok(data):
    if len(data) >= 84:
        n = int.from_bytes(data[80:84], "little")
        if n > 0 and len(data) == 84 + 50 * n:
            return True
    return data.lstrip()[:5].lower() == b"solid" and b"facet normal" in data and b"endsolid" in data[-400:]

def geometry_ok(p):
    data = p.read_bytes()
    s = p.suffix.lower()
    if s == ".step":
        return b"ADVANCED_FACE" in data or b"MANIFOLD_SOLID_BREP" in data
    if s == ".stl":
        return stl_ok(data)
    return len(data) > 0

def check_sha(full, label, oid):
    if not SHA40.match(full or ""):
        fails.append("%s: %s commit must be a full 40-char SHA, got %r" % (oid, label, full))
        return False
    return True

manifests = sorted((ROOT / "docs" / "orders").glob("*.md")) if (ROOT / "docs" / "orders").exists() else []
for md in manifests:
    try:
        m = re.search(r"\x60{3}json order-manifest\s*\n(.*?)\n\x60{3}", md.read_text(encoding="utf-8"), re.S)
        if not m:
            fails.append("%s: missing json order-manifest block" % md.name); continue
        man = json.loads(m.group(1)); oid = man["order_id"]; snap = man["snapshot"]
    except (ValueError, KeyError, UnicodeDecodeError) as e:
        fails.append("%s: bad order-manifest (%s)" % (md.name, e)); continue
    if check_sha(snap.get("commit"), "snapshot", oid):
        got = tag_commit_local(snap["tag"])
        if got != snap["commit"]:
            fails.append("%s: tag %s -> %s, expected %s" % (oid, snap["tag"], got, snap["commit"]))
    pcb = man.get("pcb_snapshot")
    external = bool(pcb and pcb.get("repo") and pcb["repo"] != man.get("repo"))
    if external and check_sha(pcb.get("commit"), "pcb_snapshot", oid):
        rem = tag_commit_remote(pcb["repo"], pcb["tag"])
        if rem == "UNREACHABLE":
            skip("%s: cannot reach %s to check %s (offline/private?)" % (oid, pcb["repo"], pcb["tag"]))
        elif rem != pcb["commit"]:
            fails.append("%s: %s tag %s -> %s, expected %s" % (oid, pcb["repo"], pcb["tag"], rem, pcb["commit"]))
    for fh in man.get("fab_hashes", []):
        data = None
        if fh.get("tag_path") and not external:
            rc, out = git("show", "%s:%s" % (snap["tag"], fh["tag_path"]), binary=True)
            data = out if rc == 0 else None
        if data is None and fh.get("archive_path"):
            ap = ARCHIVE / oid / fh["archive_path"]
            data = ap.read_bytes() if ap.exists() else None
        name = fh.get("tag_path") or fh.get("archive_path")
        if data is None:
            skip("%s: no source to verify fab hash of %s" % (oid, name))
        elif hashlib.sha256(data).hexdigest() != fh["sha256"]:
            fails.append("%s: fab sha256 mismatch for %s" % (oid, name))
    for f in man.get("required_files", []):
        p = ROOT / f
        if not p.exists():
            fails.append("%s: required file removed: %s" % (oid, f))
        elif not geometry_ok(p):
            fails.append("%s: required file empty/no geometry: %s" % (oid, f))
    for c in man.get("required_params", []):
        p = ROOT / c["file"]
        if not p.exists() or not re.search(c["regex"], p.read_text(encoding="utf-8", errors="ignore"), re.M):
            fails.append("%s: param %r no longer in %s" % (oid, c["regex"], c["file"]))
    print("order %s: checked %d files, %d params, %d fab hashes" % (oid, len(man.get("required_files", [])),
          len(man.get("required_params", [])), len(man.get("fab_hashes", []))))

if fails:
    print("ORDER COMPATIBILITY GATE FAILED:")
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("ORDER COMPATIBILITY GATE PASSED (%d order manifests)" % len(manifests))
