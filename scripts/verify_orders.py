#!/usr/bin/env python3
"""Ordered-board compatibility gate.

For every docs/orders/*.md containing a json "order-manifest" block, check:
  1. the snapshot tag exists in this repo and points at the recorded commit
     (and, when reachable, the PCB tag in an external repo);
  2. every enclosure/3D file listed for the ordered revision still exists, is
     non-empty and (STEP/STL) contains real geometry;
  3. every compatibility parameter string is still present in its source file.
Rule (Martin, 22 Dec 2026): later changes must never break the ordered board's
enclosure files. New revisions get their own variants.
"""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
fails = []

def git(*a):
    r = subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)
    return r.returncode, r.stdout.strip()

def tag_commit_local(tag):
    rc, out = git("rev-parse", "--verify", "-q", tag + "^{commit}")
    if rc != 0:
        git("fetch", "-q", "--tags", "origin")
        rc, out = git("rev-parse", "--verify", "-q", tag + "^{commit}")
    return out if rc == 0 else None

def tag_commit_remote(repo, tag):
    r = subprocess.run(["git", "ls-remote", "https://github.com/%s.git" % repo, "refs/tags/%s^{}" % tag, "refs/tags/%s" % tag],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return "UNREACHABLE"
    lines = [l.split() for l in r.stdout.splitlines() if l.strip()]
    peeled = [h for h, ref in lines if ref.endswith("^{}")]
    return (peeled or [h for h, _ in lines] or [None])[0]

def geometry_ok(p):
    if p.suffix.lower() == ".step":
        return b"ADVANCED_FACE" in p.read_bytes() or b"MANIFOLD_SOLID_BREP" in p.read_bytes()
    if p.suffix.lower() == ".stl":
        data = p.read_bytes()
        if data[:5] == b"solid" and b"facet" in data[:2000]:
            return True
        return len(data) > 84 and int.from_bytes(data[80:84], "little") > 0
    return p.stat().st_size > 0

manifests = sorted((ROOT / "docs" / "orders").glob("*.md")) if (ROOT / "docs" / "orders").exists() else []
for md in manifests:
    m = re.search(r"```json order-manifest\s*\n(.*?)\n```", md.read_text(), re.S)
    if not m:
        fails.append("%s: missing json order-manifest block" % md.name); continue
    man = json.loads(m.group(1)); oid = man["order_id"]
    snap = man["snapshot"]
    got = tag_commit_local(snap["tag"])
    if not got or not got.startswith(snap["commit"]):
        fails.append("%s: tag %s -> %s, expected %s" % (oid, snap["tag"], got, snap["commit"]))
    pcb = man.get("pcb_snapshot")
    if pcb and pcb.get("repo") and pcb["repo"] != man.get("repo"):
        rem = tag_commit_remote(pcb["repo"], pcb["tag"])
        if rem == "UNREACHABLE":
            print("WARN %s: cannot reach %s to check %s (private repo without token?)" % (oid, pcb["repo"], pcb["tag"]))
        elif not rem or not rem.startswith(pcb["commit"]):
            fails.append("%s: %s tag %s -> %s, expected %s" % (oid, pcb["repo"], pcb["tag"], rem, pcb["commit"]))
    for f in man.get("required_files", []):
        p = ROOT / f
        if not p.exists():
            fails.append("%s: required file removed: %s" % (oid, f))
        elif not geometry_ok(p):
            fails.append("%s: required file empty/no geometry: %s" % (oid, f))
    for c in man.get("required_params", []):
        p = ROOT / c["file"]
        if not p.exists() or not re.search(c["regex"], p.read_text(errors="ignore"), re.M):
            fails.append("%s: param %r no longer in %s" % (oid, c["regex"], c["file"]))
    print("order %s: checked %d files, %d params" % (oid, len(man.get("required_files", [])), len(man.get("required_params", []))))

if fails:
    print("ORDER COMPATIBILITY GATE FAILED:"); [print("  - " + f) for f in fails]; sys.exit(1)
print("ORDER COMPATIBILITY GATE PASSED (%d order manifests)" % len(manifests))
