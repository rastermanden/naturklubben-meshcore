#!/usr/bin/env python3
"""Banned-parts gate: normalized MPN/footprint text + LCSC numbers, every BOM in the repo.

Why this exists: earlier checks only regex-matched the BOM "Comment" and never read the
LCSC column, so the banned HRO TYPE-C-31-M-12 (LCSC C165948) passed as "0 banned parts".
Reference implementation: rastermanden/selvklar PR #16.

Matching:
- MPN text is compared per cell, case-insensitively and ignoring every non-alphanumeric
  separator, so "type c 31 m 12", "HRO_TYPE-C-31-M-12" and "TYPE/C.31.M.12" all match.
- LCSC numbers are compared with the banned codes after removing spaces, '-', '_' and '.',
  in LCSC columns ("LCSC Part #", "JLCPCB/LCSC Ref", ...) and as standalone tokens in any
  other column. Comma- and semicolon-delimited BOMs are both read; '*.csv' is matched
  case-insensitively.

Ordered snapshots and archives are excluded explicitly (see EXCLUDED below) and only
reported, because ordered files must stay byte-identical.
"""
import csv
import hashlib
import io
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# path prefix or exact file (relative to repo root) -> reason it is excluded
EXCLUDED = {
    "pcb/fab/bom.csv": "ordered Naturklubben MeshCore v1 carrier (JLCPCB W2026122006260315, tag ordered/W2026122006260315); its HRO J1 is reported, not failed, and never edited",



}

# excluded file -> sha256 it must still have to stay excluded; if the file changed it is an
# active edit and is checked normally (banned parts then fail).
EXCLUDED_SHA256 = {

}

BANNED_MPNS = [
    ("TYPE-C-31-M-12", "HRO TYPE-C-31-M-12 USB-C receptacle (owner swap: GCT USB4105-GF-A, LCSC C3020560)"),
    ("CH340", "CH340 USB-UART"),
    ("AMS1117", "AMS1117 LDO"),
]

BANNED_LCSC = {
    "C165948": "HRO TYPE-C-31-M-12 USB-C receptacle (owner swap: GCT USB4105-GF-A, LCSC C3020560)",
    "C2765186": "SHOU HAN TYPE-C 16PIN 2MD(073) copy, not genuine GCT USB4105-GF-A (use C3020560)",
}


def norm_text(s):
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())


def norm_lcsc(s):
    return re.sub(r"[\s\-_.]", "", s or "").upper()


def lcsc_codes(value, whole_cell):
    v = (value or "").upper()
    if whole_cell:
        parts = re.split(r"[,;/]+", v.strip())
        return [norm_lcsc(p) for p in parts if p.strip()]
    return [norm_lcsc(m) for m in re.findall(r"(?<![A-Z0-9])C[\s\-_.]*\d+(?![0-9])", v)]


def banned_part_hits(cells, lcsc_cells):
    """cells: text cell values; lcsc_cells: values from LCSC columns."""
    hits = []
    for cell in cells:
        nt = norm_text(cell)
        for mpn, desc in BANNED_MPNS:
            if norm_text(mpn) in nt and desc not in hits:
                hits.append(desc)
    codes = []
    for value in lcsc_cells:
        codes += lcsc_codes(value, True)
        codes += lcsc_codes(value, False)
    for cell in cells:
        codes += lcsc_codes(cell, False)
    for code in codes:
        for banned, desc in BANNED_LCSC.items():
            label = f"{desc} [LCSC {banned}]"
            if code == banned and label not in hits:
                hits.append(label)
    return hits


def excluded_reason(rel):
    for prefix, reason in EXCLUDED.items():
        if rel == prefix or rel.startswith(prefix.rstrip("/") + "/"):
            return reason
    return None


def bom_files(root):
    out = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() != ".csv":
            continue
        rel = p.relative_to(root).as_posix()
        if rel.startswith(".git/") or "/node_modules/" in "/" + rel:
            continue
        if "bom" in p.name.lower():
            out.append(p)
    return out


def scan(path):
    hits = []
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    first = text.splitlines()[0] if text.splitlines() else ""
    delim = ";" if first.count(";") > first.count(",") else ","
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    rows = list(reader)
    if not rows:
        return hits
    fields = [(c or "").strip() for c in rows[0]]
    lcsc_idx = [i for i, c in enumerate(fields) if "lcsc" in c.lower()]
    skip_idx = [i for i, c in enumerate(fields) if c.lower() in ("designator", "designators", "qty", "quantity", "reference", "ref")]
    des_idx = next((i for i, c in enumerate(fields) if c.lower() in ("designator", "designators", "reference", "ref")), None)
    for row in rows[1:]:
        if not any((c or "").strip() for c in row):
            continue
        cells = [row[i] for i in range(len(row)) if i not in lcsc_idx and i not in skip_idx]
        lcsc_cells = [row[i] for i in lcsc_idx if i < len(row)]
        des = row[des_idx] if des_idx is not None and des_idx < len(row) else "?"
        for desc in banned_part_hits(cells, lcsc_cells):
            hits.append((des, f"{desc}: {des} -> {' '.join(c.strip() for c in cells if c.strip())} [{' '.join(lcsc_cells)}]"))
    return hits


def main():
    errors = []
    checked = 0
    excluded_seen = 0
    files = bom_files(ROOT)
    for p in files:
        rel = p.relative_to(ROOT).as_posix()
        hits = scan(p)
        reason = excluded_reason(rel)
        pinned = EXCLUDED_SHA256.get(rel)
        if reason and pinned and hashlib.sha256(p.read_bytes()).hexdigest() != pinned:
            print(f"NOTE: {rel} is listed as an ordered snapshot but its sha256 changed; checking it normally")
            reason = None
        if reason:
            excluded_seen += 1
            for _, h in hits:
                print(f"EXCLUDED (report only) {rel}: Banned part {h} -- {reason}")
            continue
        checked += 1
        for _, h in hits:
            errors.append(f"Banned part detected in {rel} ({h})")
    if not files:
        errors.append("Banned-parts check found no BOM files (expected at least one *bom*.csv)")
    for e in errors:
        print("FAIL:", e)
    if errors:
        return 1
    print(f"BANNED-PARTS CHECK PASS: {checked} BOM file(s) checked (normalized MPN + LCSC), "
          f"{excluded_seen} excluded ordered/archive BOM file(s) reported only")
    return 0


if __name__ == "__main__":
    sys.exit(main())
