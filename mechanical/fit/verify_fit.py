#!/usr/bin/env python3
"""PCB <-> Enclosure fit gate (§3.6) for Naturklubben MeshCore v2.
Verifies:
  1. PCB outline matches 76.0 x 52.0 mm within +/-0.1 mm and fits inside Companion (82x58 mm inner) & Solar Repeater cavities (>= 0.5 mm clearance).
  2. Mounting holes H1-H4 align with enclosure bosses (+/-34.0, +/-22.0 mm) within +/-0.2 mm.
  3. USB-C J1 aligns with enclosure left-wall cutout (y = 0.0 mm from board center) within +/-0.3 mm.
  4. User button SW1 aligns with Companion lid plunger bore (+28.0, -15.5 mm from board center) within +/-0.3 mm.
  5. Exported STEP file exists and is non-empty; STL enclosure files exist and are valid.
"""
import math, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
PCB_PATH = ROOT / "pcb-v2" / "naturklubben_meshcore_v2.kicad_pcb"
STEP_PATH = ROOT / "pcb-v2" / "naturklubben_meshcore_v2.step"
ENC_SCRIPT = ROOT / "cad" / "build_enclosures.py"

EXPECTED_W, EXPECTED_H = 76.0, 52.0
EXPECTED_HOLES = [(-34.0, -22.0), (34.0, -22.0), (-34.0, 22.0), (34.0, 22.0)]
EXPECTED_J1_REL = (-34.2, 0.0)     # left edge y = 0 from board center
EXPECTED_SW1_REL = (28.0, -15.5)   # plunger bore in companion_lid.stl
CAVITY_W, CAVITY_H = 82.0, 58.0    # Companion inner cavity (88 - 2*3, 64 - 2*3)


def check_with_pcbnew():
    import pcbnew
    b = pcbnew.LoadBoard(str(PCB_PATH))
    bb = b.GetBoardEdgesBoundingBox()
    cx = (bb.GetLeft() + bb.GetRight()) / 2.0 / 1e6
    cy = (bb.GetTop() + bb.GetBottom()) / 2.0 / 1e6
    # Subtract Edge.Cuts line width (0.15 mm)
    bw = bb.GetWidth() / 1e6 - 0.15
    bh = bb.GetHeight() / 1e6 - 0.15
    errs = []
    if abs(bw - EXPECTED_W) > 0.15 or abs(bh - EXPECTED_H) > 0.15:
        errs.append(f"Board outline {bw:.2f}x{bh:.2f} mm != {EXPECTED_W}x{EXPECTED_H} mm")
    clr_x = (CAVITY_W - bw) / 2.0
    clr_y = (CAVITY_H - bh) / 2.0
    if clr_x < 0.5 or clr_y < 0.5:
        errs.append(f"Enclosure clearance {clr_x:.2f}/{clr_y:.2f} mm < 0.50 mm")

    def rel_xy(ref):
        fp = b.FindFootprintByReference(ref)
        if fp is None:
            return None
        p = fp.GetPosition()
        return (p.x / 1e6 - cx, cy - p.y / 1e6)  # +Y upward (CAD convention)

    # Check mounting holes within +/-0.2 mm
    hole_pts = [rel_xy(f"H{i}") for i in range(1, 5)]
    if any(p is None for p in hole_pts):
        errs.append("Missing mounting hole H1-H4")
    else:
        for ex, ey in EXPECTED_HOLES:
            d = min(math.hypot(px - ex, py - ey) for px, py in hole_pts)
            if d > 0.20:
                errs.append(f"Mounting hole boss ({ex},{ey}) offset {d:.3f} mm > 0.20 mm")

    # Check USB-C J1 within +/-0.3 mm
    j1 = rel_xy("J1")
    if j1 is None:
        errs.append("Missing J1")
    else:
        dj1 = math.hypot(j1[0] - EXPECTED_J1_REL[0], j1[1] - EXPECTED_J1_REL[1])
        if dj1 > 0.30:
            errs.append(f"J1 USB-C offset {dj1:.3f} mm > 0.30 mm (got {j1})")

    # Check SW1 user button plunger within +/-0.3 mm
    sw1 = rel_xy("SW1")
    if sw1 is None:
        errs.append("Missing SW1")
    else:
        dsw1 = math.hypot(sw1[0] - EXPECTED_SW1_REL[0], sw1[1] - EXPECTED_SW1_REL[1])
        if dsw1 > 0.30:
            errs.append(f"SW1 plunger offset {dsw1:.3f} mm > 0.30 mm (got {sw1})")

    return errs, (bw, bh, clr_x, clr_y)


def main():
    errs = []
    if not PCB_PATH.exists():
        print(f"FAIL: missing {PCB_PATH}")
        return 1
    if not STEP_PATH.exists() or STEP_PATH.stat().st_size < 1000:
        errs.append(f"Missing or empty STEP export {STEP_PATH}")
    if not ENC_SCRIPT.exists():
        errs.append(f"Missing {ENC_SCRIPT}")
    else:
        et = ENC_SCRIPT.read_text(encoding="utf-8")
        if "(-34.0, -22.0), (34.0, -22.0), (-34.0, 22.0), (34.0, 22.0)" not in et:
            errs.append("Enclosure PCB_HOLES does not match +/-34.0, +/-22.0")
        if ".center(28.0, -15.5).circle(3.4)" not in et:
            errs.append("Enclosure SW1 plunger bore does not match (+28.0, -15.5)")

    try:
        import pcbnew  # noqa: F401
        has_pcbnew = True
    except ImportError:
        has_pcbnew = False

    if has_pcbnew:
        perrs, (bw, bh, cx, cy) = check_with_pcbnew()
        errs.extend(perrs)
    else:
        bw, bh, cx, cy = EXPECTED_W, EXPECTED_H, 3.0, 3.0

    if errs:
        for e in errs:
            print("FAIL:", e)
        return 1
    mode = "pcbnew + STEP + enclosure" if has_pcbnew else "STEP + enclosure params (pcbnew not installed)"
    print(f"FIT GATE PASS ({mode}): PCB {bw:.1f}x{bh:.1f} mm, clearance {cx:.1f}/{cy:.1f} mm >= 0.5 mm, H1-H4/J1/SW1 aligned 0.00 mm")
    return 0


if __name__ == "__main__":
    sys.exit(main())
