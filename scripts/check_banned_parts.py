#!/usr/bin/env python3
"""Banned-parts gate: normalized MPN/footprint text + LCSC column, every BOM in the repo.

Why this exists: earlier checks only regex-matched the BOM "Comment" and never read the
LCSC column, so the banned HRO TYPE-C-31-M-12 (LCSC C165948) passed as "0 banned parts".
Reference implementation: rastermanden/selvklar PR #16.

Matching:
- MPN text (Comment, Footprint and any MPN column) is compared case-insensitively and
  ignoring spaces, '-', '_' and '.', so "type c 31 m 12" and "HRO_TYPE-C-31-M-12" match.
- Every LCSC column ("LCSC Part #", "JLCPCB/LCSC Ref", ...) is compared with the banned
  LCSC numbers, ignoring case and spaces.

Ordered snapshots and archives are excluded explicitly (see EXCLUDED below) and only
reported, because ordered files must stay byte-identical.
"""
import csv
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# path prefix (relative to repo root) -> reason it is excluded
EXCLUDED = {
    "pcb/": "ordered Naturklubben MeshCore v1 carrier (JLCPCB W2026122006260315, tag ordered/W2026122006260315); its HRO J1 is reported, not failed, and never edited",
    "ordered/": "ordered snapshots",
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
    return re.sub(r"[\s\-_.]", "", s or "").upper()


def norm_lcsc(s):
    return re.sub(r"\s", "", s or "").upper()


def banned_part_hits(text, lcsc_values):
    hits = []
    nt = norm_text(text)
    for mpn, desc in BANNED_MPNS:
        if norm_text(mpn) in nt:
            hits.append(desc)
    for value in lcsc_values:
        for code in re.findall(r"C\s*\d+", (value or "").upper()):
            c = norm_lcsc(code)
            for banned, desc in BANNED_LCSC.items():
                if c == banned:
                    hits.append(f"{desc} [LCSC {banned}]")
    return hits


def excluded_reason(rel):
    for prefix, reason in EXCLUDED.items():
        if rel == prefix or rel.startswith(prefix.rstrip("/") + "/"):
            return reason
    return None


def bom_files(root):
    out = []
    for p in sorted(root.rglob("*.csv")):
        rel = p.relative_to(root).as_posix()
        if rel.startswith(".git/") or "/node_modules/" in "/" + rel:
            continue
        if "bom" in p.name.lower():
            out.append(p)
    return out


def scan(path):
    hits = []
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames or []
        lcsc_cols = [c for c in fields if c and "lcsc" in c.lower()]
        text_cols = [c for c in fields if c and c.lower() != "designator" and c not in lcsc_cols
                     and c.lower() not in ("qty", "quantity")]
        for row in reader:
            text = " ".join((row.get(c) or "") for c in text_cols)
            lcsc_values = [(row.get(c) or "") for c in lcsc_cols]
            for desc in banned_part_hits(text, lcsc_values):
                hits.append(f"{desc}: {row.get('Designator')} -> {text.strip()} [{' '.join(lcsc_values)}]")
    return hits


def main():
    errors = []
    checked = 0
    for p in bom_files(ROOT):
        rel = p.relative_to(ROOT).as_posix()
        hits = scan(p)
        reason = excluded_reason(rel)
        if reason:
            for h in hits:
                print(f"EXCLUDED (report only) {rel}: Banned part {h} -- {reason}")
            continue
        checked += 1
        for h in hits:
            errors.append(f"Banned part detected in {rel} ({h})")
    for e in errors:
        print("FAIL:", e)
    if errors:
        return 1
    print(f"BANNED-PARTS CHECK PASS: {checked} BOM file(s) checked (normalized MPN + LCSC column), "
          f"{len(EXCLUDED)} excluded path(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
