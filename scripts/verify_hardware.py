#!/usr/bin/env python3
"""Deterministic hardware verification for Naturklubben MeshCore v2:
  - 1-to-1 BOM <-> CPL match (excluding board-only footprints like Jensen_Logo)
  - Banned-parts check (pcb-parts-never-use-swap-list)
  - MPN <-> footprint sanity check
  - Formal BLE RF keepout & mounting-hole copper keepout presence in .kicad_pcb
  - Branding check (NATURKLUBBEN + v2 present; forbidden spelled-out name absent)
"""
import csv, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
V2 = ROOT / "pcb-v2"
BOM = V2 / "fab" / "bom.csv"
CPL = V2 / "fab" / "cpl.csv"
PCB = V2 / "naturklubben_meshcore_v2.kicad_pcb"

BANNED = ["AMS1117", "CH340", "LM2596", "ESP8266", "ATMEGA328", "DHT11", "DHT22", "HC-05", "HC-06", "SIM800", "SIM900", "Y5V", "Z5U", "ACS712"]


def main():
    errs = []
    bom_rows = list(csv.DictReader(BOM.open(encoding="utf-8-sig")))
    cpl_rows = list(csv.DictReader(CPL.open(encoding="utf-8-sig")))

    bom_refs = set()
    for r in bom_rows:
        comment = r["Comment"].upper()
        fp = r["Footprint"].upper()
        for b in BANNED:
            if b in comment:
                errs.append(f"Banned part '{b}' found in BOM: {r}")
        if "SS14" in comment and "SOD-123" in fp:
            errs.append(f"SS14 uses SMA, not SOD-123: {r}")
        if "SS34" in comment and "SMA" not in fp:
            errs.append(f"SS34 must use SMA footprint: {r}")
        for d in re.split(r"[,\s]+", r["Designator"].strip()):
            if d:
                bom_refs.add(d)

    cpl_refs = {r["Designator"].strip() for r in cpl_rows}
    if bom_refs != cpl_refs:
        errs.append(f"BOM <-> CPL mismatch: {bom_refs ^ cpl_refs}")
    if "LOGO1" in bom_refs or "LOGO1" in cpl_refs:
        errs.append("Board-only Jensen logo LOGO1 must be excluded from BOM and CPL")

    pcb_txt = PCB.read_text(encoding="utf-8")
    if "BLE_ANTENNA_KEEPOUT" not in pcb_txt:
        errs.append("Missing formal BLE_ANTENNA_KEEPOUT RULE_AREA zone")
    for i in range(1, 5):
        if f"H{i}_HARDWARE_KEEPOUT" not in pcb_txt:
            errs.append(f"Missing H{i}_HARDWARE_KEEPOUT RULE_AREA zone")
    if "Jensen_Logo_6mm" not in pcb_txt:
        errs.append("Missing Jensen raster-J logo footprint")
    if "EU868 MESHCORE v2" not in pcb_txt:
        errs.append("Missing 'EU868 MESHCORE v2' version silkscreen")
    for fid in ("FID1", "FID2", "FID3"):
        if f'"{fid}"' not in pcb_txt:
            errs.append(f"Missing global fiducial {fid}")
    if "Fiducial_1mm_Mask2mm" not in pcb_txt:
        errs.append("Fiducials must be Fiducial_1mm_Mask2mm (1 mm copper, 2 mm mask)")
    if "NATURKLUBBEN" not in pcb_txt:
        errs.append("Missing 'NATURKLUBBEN' branding silkscreen")
    # Ensure forbidden spelled-out organization name never appears
    if re.search(r"byens\s+tr[æa]nings|btg", pcb_txt, re.I):
        errs.append("Forbidden branding text found in PCB")

    try:
        import pcbnew
        b = pcbnew.LoadBoard(str(PCB))
        u3 = b.FindFootprintByReference("U3")
        ep = [p for p in u3.Pads() if p.GetNumber() == "9"][0]
        bb = ep.GetBoundingBox()
        n = 0
        for tr in b.GetTracks():
            if tr.GetClass() == "PCB_VIA" and tr.GetNetname() == "GND":
                q = tr.GetPosition()
                if bb.GetLeft() <= q.x <= bb.GetRight() and bb.GetTop() <= q.y <= bb.GetBottom():
                    n += 1
        if n < 4:
            errs.append(f"U3 TP4056 exposed pad has only {n} thermal vias (need >= 4)")
        for fp in b.GetFootprints():
            if fp.GetLayer() != pcbnew.F_Cu and not fp.GetReference().startswith("H"):
                errs.append(f"{fp.GetReference()} is not on top")
    except ImportError:
        print("WARN pcbnew not installed: U3 thermal-via count and top-side check skipped")

    if errs:
        for e in errs:
            print("FAIL:", e)
        return 1
    print(f"HARDWARE VERIFY PASS: {len(bom_refs)} SMT parts 1:1 BOM<->CPL, 0 banned parts, RF & H1-H4 keepouts + Jensen logo + v2 silk verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
