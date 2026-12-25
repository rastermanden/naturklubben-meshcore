#!/usr/bin/env python3
"""Pure-Python (no pcbnew) checks for Naturklubben MeshCore v2, so KiCad-less CI verifies them too.

Checks on pcb-v2/naturklubben_meshcore_v2.kicad_pcb by parsing the S-expressions:
  - every footprint is on F.Cu (all parts on top), except nothing is allowed on B.Cu
  - "EU868 MESHCORE v2" text exists on F.SilkS and the Jensen logo graphics are on F.SilkS
  - FID1..FID3 exist, on F.Cu, Fiducial_1mm_Mask2mm, centres >= 3 mm from the edge, asymmetric,
    outside the BLE keepout, and absent from bom.csv / cpl.csv
  - U3 exposed pad contains >= 4 GND vias
  - U1 (ProMicro nRF52840) is rotated so its BLE antenna end (pins 12/13, opposite USB-C) faces
    the BLE_ANTENNA_KEEPOUT, and the keepout area has no tracks/vias on F.Cu or B.Cu
  - ordered v1 files (pcb/, cad/) are unchanged vs origin/main when git history is available
"""
import csv, math, os, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PCB = ROOT / "pcb-v2" / "naturklubben_meshcore_v2.kicad_pcb"
BOM = ROOT / "pcb-v2" / "fab" / "bom.csv"
CPL = ROOT / "pcb-v2" / "fab" / "cpl.csv"


def seg_hits_rect(p, q, rect):
    """Liang-Barsky: True if segment p-q intersects the axis-aligned rect (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = rect
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if pp == 0:
            if qq < 0:
                return False
        else:
            r = qq / pp
            if pp < 0:
                if r > t1:
                    return False
                t0 = max(t0, r)
            else:
                if r < t0:
                    return False
                t1 = min(t1, r)
    return True


def blocks(text, head):
    """Yield top-level-ish s-expression blocks starting with '(head'."""
    out = []
    for m in re.finditer(r"\(" + head + r"[\s\n]", text):
        i = m.start()
        depth = 0
        for j in range(i, len(text)):
            c = text[j]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    out.append(text[i:j + 1])
                    break
    return out


def at(block):
    m = re.search(r"\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?", block)
    return (float(m.group(1)), float(m.group(2)), float(m.group(3) or 0)) if m else None


def layer(block):
    m = re.search(r'\(layer\s+"([^"]+)"\)' , block)
    return m.group(1) if m else None


def main():
    errs = []
    t = PCB.read_text(encoding="utf-8")
    fps = blocks(t, "footprint")
    refs = {}
    for fp in fps:
        m = re.search(r'\(property\s+"Reference"\s+"([^"]+)"' , fp)
        if m:
            refs[m.group(1)] = fp

    # all parts on top
    for ref, fp in refs.items():
        if layer(fp) != "F.Cu":
            errs.append(f"{ref} is on {layer(fp)}, not top (F.Cu)")

    # version + logo on top silkscreen
    texts = blocks(t, "gr_text")
    if not any("EU868 MESHCORE v2" in x and layer(x) == "F.SilkS" for x in texts):
        errs.append("'EU868 MESHCORE v2' is not on the top silkscreen (F.SilkS)")
    logo = refs.get("LOGO1")
    if not logo or "Jensen_Logo" not in logo:
        errs.append("Jensen raster-J logo footprint LOGO1 missing")
    elif layer(logo) != "F.Cu" or not re.search(r'\(fp_(?:poly|line|circle|rect|arc)[\s\S]*?\(layer\s+"F\.SilkS"\)', logo):
        errs.append("Jensen logo is not on the top silkscreen")

    # board outline
    xs, ys = [], []
    for e in blocks(t, "gr_line") + blocks(t, "gr_arc") + blocks(t, "gr_rect"):
        if layer(e) == "Edge.Cuts":
            for m in re.finditer(r"\((?:start|end|mid)\s+([-\d.]+)\s+([-\d.]+)\)", e):
                xs.append(float(m.group(1))); ys.append(float(m.group(2)))
    L, R, T, B = min(xs), max(xs), min(ys), max(ys)

    # zones / keepouts
    zones = blocks(t, "zone")
    keep = None
    for z in zones:
        if '"BLE_ANTENNA_KEEPOUT"' in z:
            pts = [(float(a), float(b)) for a, b in re.findall(r"\(xy\s+([-\d.]+)\s+([-\d.]+)\)", z)]
            keep = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
    if keep is None:
        errs.append("BLE_ANTENNA_KEEPOUT zone missing")

    # fiducials
    bom_refs, cpl_refs = set(), set()
    for r in csv.DictReader(BOM.open(encoding="utf-8-sig")):
        bom_refs |= {d for d in re.split(r"[,\s]+", r["Designator"].strip()) if d}
    for r in csv.DictReader(CPL.open(encoding="utf-8-sig")):
        cpl_refs.add(r["Designator"].strip())
    fids = []
    for ref in ("FID1", "FID2", "FID3"):
        fp = refs.get(ref)
        if not fp:
            errs.append(f"Missing global fiducial {ref}")
            continue
        if "Fiducial_1mm_Mask2mm" not in fp:
            errs.append(f"{ref} is not Fiducial_1mm_Mask2mm")
        if layer(fp) != "F.Cu":
            errs.append(f"{ref} is not on top")
        x, y, _ = at(fp)
        fids.append((x, y))
        edge = min(x - L, R - x, y - T, B - y)
        if edge < 3.0:
            errs.append(f"{ref} centre is {edge:.2f} mm from the board edge (< 3 mm)")
        if keep and keep[0] - 1.0 <= x <= keep[2] + 1.0 and keep[1] - 1.0 <= y <= keep[3] + 1.0:
            errs.append(f"{ref} is inside/next to the BLE antenna keepout")
        if ref in bom_refs or ref in cpl_refs:
            errs.append(f"{ref} must not be in BOM/CPL")
    if len(fids) == 3:
        (ax, ay), (bx, by), (cx, cy) = fids
        area = abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2
        if area < 50:
            errs.append("Fiducials are (almost) collinear")
        # asymmetric: 180 deg rotation about board centre must not map the set onto itself
        mx, my = (L + R) / 2, (T + B) / 2
        rot = [(2 * mx - x, 2 * my - y) for x, y in fids]
        if all(min(math.hypot(rx - x, ry - y) for x, y in fids) < 0.5 for rx, ry in rot):
            errs.append("Fiducial pattern is symmetric under 180 deg rotation")

    # vias
    netnames = dict(re.findall(r'\(net\s+(\d+)\s+"([^"]+)"\)', t))
    vias = []
    for v in blocks(t, "via"):
        a = at(v)
        n = re.search(r'\(net\s+(\d+)(?:\s+"([^"]+)")?\)', v)
        name = ""
        if n:
            name = n.group(2) or netnames.get(n.group(1), "")
        vias.append((a[0], a[1], name))

    # U3 EP thermal vias
    u3 = refs.get("U3")
    if u3:
        fx, fy, frot = at(u3)
        ep = None
        for p in blocks(u3, "pad"):
            if p.startswith('(pad "9"'):
                ep = p
        if ep:
            px, py, prot = at(ep)
            sz = re.search(r"\(size\s+([-\d.]+)\s+([-\d.]+)\)", ep)
            w, h = float(sz.group(1)), float(sz.group(2))
            ang = math.radians(frot)
            ax = fx + px * math.cos(ang) + py * math.sin(ang)
            ay = fy - px * math.sin(ang) + py * math.cos(ang)
            tot = math.radians(frot + prot)
            hw = (abs(w * math.cos(tot)) + abs(h * math.sin(tot))) / 2
            hh = (abs(w * math.sin(tot)) + abs(h * math.cos(tot))) / 2
            n = sum(1 for x, y, net in vias if net == "GND" and ax - hw <= x <= ax + hw and ay - hh <= y <= ay + hh)
            if n < 4:
                errs.append(f"U3 TP4056 exposed pad has only {n} thermal vias (need >= 4)")
        else:
            errs.append("U3 exposed pad 9 not found")

    # U1 orientation: pins 12/13 (antenna end) must be the end nearest the keepout
    u1 = refs.get("U1")
    if u1 and keep:
        fx, fy, frot = at(u1)
        pins = {}
        for p in blocks(u1, "pad"):
            m = re.match(r'\(pad\s+"(\d+)"', p)
            if m:
                px, py, _ = at(p)
                ang = math.radians(frot)
                pins[m.group(1)] = (fx + px * math.cos(ang) + py * math.sin(ang), fy - px * math.sin(ang) + py * math.cos(ang))
        if "1" in pins and "12" in pins:
            kx, ky = (keep[0] + keep[2]) / 2, (keep[1] + keep[3]) / 2
            d_ant = math.hypot(pins["12"][0] - kx, pins["12"][1] - ky)
            d_usb = math.hypot(pins["1"][0] - kx, pins["1"][1] - ky)
            if d_ant >= d_usb:
                errs.append("U1 BLE antenna end (pins 12/13) does not face BLE_ANTENNA_KEEPOUT (keepout is at the USB-C end)")
        else:
            errs.append("U1 pins 1/12 not found for antenna-end check")
    if keep:
        for s in blocks(t, "segment"):
            pts = [(float(a), float(b)) for a, b in re.findall(r"\((?:start|end)\s+([-\d.]+)\s+([-\d.]+)\)", s)]
            if len(pts) == 2 and seg_hits_rect(pts[0], pts[1], keep):
                errs.append("Track crosses BLE_ANTENNA_KEEPOUT")
                break
        for s in blocks(t, "arc"):
            pts = [(float(a), float(b)) for a, b in re.findall(r"\((?:start|end|mid)\s+([-\d.]+)\s+([-\d.]+)\)", s)]
            if any(keep[0] < x < keep[2] and keep[1] < y < keep[3] for x, y in pts):
                errs.append("Arc inside BLE_ANTENNA_KEEPOUT")
                break
        # vias: centre inside, or via copper (radius) reaching into the keepout
        for v in blocks(t, "via"):
            a = at(v)
            sz = re.search(r"\(size\s+([-\d.]+)\)", v)
            r = float(sz.group(1)) / 2 if sz else 0.3
            if a and seg_hits_rect(a, a, (keep[0] - r, keep[1] - r, keep[2] + r, keep[3] + r)):
                errs.append("Via inside BLE_ANTENNA_KEEPOUT")
                break
        # footprint pads (e.g. SMD/PTH copper) inside the keepout
        for ref, fp in refs.items():
            fx, fy, frot = at(fp)
            ang = math.radians(frot)
            for pd in blocks(fp, "pad"):
                pa = at(pd)
                if not pa:
                    continue
                px = fx + pa[0] * math.cos(ang) + pa[1] * math.sin(ang)
                py = fy - pa[0] * math.sin(ang) + pa[1] * math.cos(ang)
                if keep[0] < px < keep[2] and keep[1] < py < keep[3]:
                    errs.append(f"Pad of {ref} inside BLE_ANTENNA_KEEPOUT")
                    break

    # ordered v1 unchanged vs origin/main
    try:
        base = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--verify", "-q", "origin/main"], capture_output=True, text=True)
        if base.returncode == 0:
            d = subprocess.run(["git", "-C", str(ROOT), "diff", "--quiet", "origin/main", "--", "pcb", "cad"])
            if d.returncode != 0:
                errs.append("Ordered v1 files under pcb/ or cad/ differ from origin/main")
        else:
            if os.environ.get("CI"):
                errs.append("origin/main not available in CI: ordered v1 diff check could not run")
            else:
                print("WARN origin/main not available: ordered v1 diff check skipped")
    except OSError:
        print("WARN git not available: ordered v1 diff check skipped")

    if errs:
        for e in errs:
            print("FAIL:", e)
        return 1
    print("LAYOUT RULES PASS (pure python): all parts top, v2 text + Jensen logo on F.SilkS, 3 asymmetric top fiducials, U3 EP thermal vias >= 4, U1 antenna end faces BLE keepout, keepout copper-free, ordered v1 unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
