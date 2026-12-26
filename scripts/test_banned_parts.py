#!/usr/bin/env python3
"""Negative test for scripts/check_banned_parts.py.

Each case copies the repo to a temp dir, plants one defect in a checked BOM and asserts
that the checker exits non-zero and names the banned part. A clean copy must pass, and a
banned part inside an excluded ordered-snapshot/archive path must only be reported.
"""
import csv
import io
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
TARGET_BOM = 'pcb-v2/fab/bom.csv'
EXCLUDED_BOM = 'pcb/fab/bom.csv'
HEADER = "Comment,Designator,Footprint,LCSC Part #\n"

CASES = [
    ("HRO TYPE-C-31-M-12 / C165948", "TYPE-C-31-M-12,J_USB,USB_C_Receptacle_HRO_TYPE-C-31-M-12,C165948", "C165948"),
    ("LCSC C165948 only, lower case with spaces", "USB4105-GF-A,J_USB,USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal, c 165948 ", "C165948"),
    ("MPN TYPE-C-31-M-12 only, spaced and lower case", "type c 31 m 12,J_USB,USB_C_Receptacle,C3020560", "TYPE-C-31-M-12"),
    ("MPN in footprint only", "USB-C,J_USB,USB_C_Receptacle_HRO_TYPE-C-31-M-12,C3020560", "TYPE-C-31-M-12"),
    ("SHOU HAN copy C2765186 labelled USB4105-GF-A", "USB4105-GF-A,J_USB,USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal,C2765186", "C2765186"),
    ("AMS1117 spaced lower case", "ams 1117-3.3,U9,SOT-223,C6186", "AMS1117"),
]


def copy_repo(td):
    dst = pathlib.Path(td) / "repo"
    shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(".git", "__pycache__", "node_modules"))
    return dst


def run_checker(dst):
    r = subprocess.run([sys.executable, str(dst / "scripts" / "check_banned_parts.py")],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def adapt_row(path, row):
    """Map the 4-column fixture row onto this BOM's own column order (LCSC column name differs per repo)."""
    if not path.exists():
        return row
    with path.open(newline="", encoding="utf-8-sig") as f:
        fields = next(csv.reader(f), [])
    comment, des, fp, lcsc = next(csv.reader([row]))
    vals = {"comment": comment, "designator": des, "footprint": fp}
    out = []
    for name in fields:
        key = (name or "").strip().lower()
        if "lcsc" in key:
            out.append(lcsc)
        else:
            out.append(vals.get(key, "1" if key in ("qty", "quantity") else ""))
    buf = io.StringIO()
    csv.writer(buf, lineterminator="").writerow(out)
    return buf.getvalue()


def append_row(path, row):
    row = adapt_row(path, row)
    raw = path.read_bytes()
    nl = b"\r\n" if b"\r\n" in raw else b"\n"
    if raw and not raw.endswith(nl):
        raw += nl
    path.write_bytes(raw + row.encode() + nl)


def plant(dst, rel, row):
    p = dst / rel
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(HEADER, encoding="utf-8")
    append_row(p, row)


def main():
    ok = True
    with tempfile.TemporaryDirectory() as td:
        rc, out = run_checker(copy_repo(td))
        good = rc == 0
        print(("[PASS] " if good else "[FAIL] ") + "banned-parts negative test: clean copy passes" + ("" if good else "\n" + out[-800:]))
        ok &= good
    for name, row, expect in CASES:
        with tempfile.TemporaryDirectory() as td:
            dst = copy_repo(td)
            plant(dst, TARGET_BOM, row)
            rc, out = run_checker(dst)
            good = rc != 0 and "Banned part detected" in out and expect in out
            print(("[PASS] " if good else "[FAIL] ") + f"banned-parts negative test: {name} " + ("correctly rejected" if good else f"NOT rejected\n{out[-800:]}"))
            ok &= good
    if EXCLUDED_BOM:
        with tempfile.TemporaryDirectory() as td:
            dst = copy_repo(td)
            plant(dst, EXCLUDED_BOM, CASES[0][1])
            rc, out = run_checker(dst)
            good = rc == 0 and "EXCLUDED (report only)" in out
            print(("[PASS] " if good else "[FAIL] ") + "banned-parts negative test: banned part in excluded ordered/archive path is reported, not failed" + ("" if good else "\n" + out[-800:]))
            ok &= good
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
