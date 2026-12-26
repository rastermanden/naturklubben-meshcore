#!/usr/bin/env python3
"""Negative test for scripts/check_banned_parts.py.

Each case copies the repo to a temp dir, plants one defect in a checked BOM and asserts
that the checker exits non-zero with a FAIL line that names both that BOM and the banned
part. A clean copy must pass, and a banned part planted in an excluded ordered-snapshot or
archive BOM must be reported on an EXCLUDED line for that file without failing.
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
TARGET_MAY_BE_CREATED = False  # True only where main has no checked BOM (all BOMs are ordered snapshots)
EXCLUDED_BOM = 'pcb/fab/bom.csv'
HEADER = "Comment,Designator,Footprint,LCSC Part #\n"
MARK = "JBANNEDTEST"

CASES = [
    # (name, comment, footprint, lcsc, expected text on the FAIL line)
    ("HRO TYPE-C-31-M-12 / C165948", "TYPE-C-31-M-12", "USB_C_Receptacle_HRO_TYPE-C-31-M-12", "C165948", "C165948"),
    ("LCSC C165948 only, lower case with spaces", "USB4105-GF-A", "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", " c 165948 ", "C165948"),
    ("LCSC C-165948 with hyphen", "USB4105-GF-A", "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", "C-165948", "C165948"),
    ("MPN TYPE-C-31-M-12 only, spaced and lower case", "type c 31 m 12", "USB_C_Receptacle", "C3020560", "TYPE-C-31-M-12"),
    ("MPN TYPE/C.31.M.12 with slash separator", "TYPE/C.31.M.12", "USB_C_Receptacle", "C3020560", "TYPE-C-31-M-12"),
    ("MPN in footprint only", "USB-C", "USB_C_Receptacle_HRO_TYPE-C-31-M-12", "C3020560", "TYPE-C-31-M-12"),
    ("SHOU HAN copy C2765186 labelled USB4105-GF-A", "USB4105-GF-A", "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", "C2765186", "C2765186"),
    ("AMS1117 spaced lower case", "ams 1117-3.3", "SOT-223", "C6186", "AMS1117"),
    ("CH340", "CH340C", "SOIC-16", "C84681", "CH340"),
]


def copy_repo(td):
    dst = pathlib.Path(td) / "repo"
    shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(".git", "__pycache__", "node_modules"), symlinks=True)
    return dst


def run_checker(dst):
    r = subprocess.run([sys.executable, str(dst / "scripts" / "check_banned_parts.py")],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def make_row(path, comment, fp, lcsc):
    with path.open(newline="", encoding="utf-8-sig") as f:
        sample = f.read(4096)
    first = sample.splitlines()[0] if sample.splitlines() else ""
    delim = ";" if first.count(";") > first.count(",") else ","
    fields = next(csv.reader([first], delimiter=delim), [])
    vals = {"comment": comment, "value": comment, "designator": MARK, "designators": MARK, "footprint": fp}
    out = []
    for name in fields:
        key = (name or "").strip().lower()
        if "lcsc" in key:
            out.append(lcsc)
        else:
            out.append(vals.get(key, "1" if key in ("qty", "quantity") else ""))
    buf = io.StringIO()
    csv.writer(buf, delimiter=delim, lineterminator="").writerow(out)
    return buf.getvalue()


def plant(path, comment, fp, lcsc, allow_create):
    if not path.exists():
        if not allow_create:
            raise FileNotFoundError(str(path))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(HEADER, encoding="utf-8")
    row = make_row(path, comment, fp, lcsc)
    raw = path.read_bytes()
    nl = b"\r\n" if b"\r\n" in raw else b"\n"
    if raw and not raw.endswith(nl):
        raw += nl
    path.write_bytes(raw + row.encode() + nl)


def report(good, msg, out=""):
    print(("[PASS] " if good else "[FAIL] ") + "banned-parts negative test: " + msg + ("" if good else "\n" + out[-800:]))
    return good


def main():
    ok = True
    with tempfile.TemporaryDirectory() as td:
        rc, out = run_checker(copy_repo(td))
        ok &= report(rc == 0, "clean copy passes", out)
    for name, comment, fp, lcsc, expect in CASES:
        with tempfile.TemporaryDirectory() as td:
            dst = copy_repo(td)
            try:
                plant(dst / TARGET_BOM, comment, fp, lcsc, TARGET_MAY_BE_CREATED)
            except FileNotFoundError:
                ok &= report(False, f"{name}: target BOM {TARGET_BOM} missing")
                continue
            rc, out = run_checker(dst)
            fail_lines = [l for l in out.splitlines() if l.startswith("FAIL:")]
            good = rc != 0 and any(TARGET_BOM in l and expect in l and MARK in l for l in fail_lines)
            ok &= report(good, f"{name} " + ("correctly rejected" if good else "NOT rejected on a FAIL line for " + TARGET_BOM), out)
    if EXCLUDED_BOM:
        with tempfile.TemporaryDirectory() as td:
            dst = copy_repo(td)
            plant(dst / EXCLUDED_BOM, "USB4105-GF-A", "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", "C2765186", True)
            rc, out = run_checker(dst)
            good = rc == 0 and any(l.startswith("EXCLUDED (report only) " + EXCLUDED_BOM) and MARK in l for l in out.splitlines())
            ok &= report(good, "planted banned part in excluded ordered/archive BOM is reported, not failed", out)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
