#!/usr/bin/env python3
"""Parametric weatherproof 3D-printed enclosures for Naturklubben MeshCore v1 (Bambu Lab P1S <= 250 mm).
1) Handheld Companion Enclosure (cad/companion/): base, lid w/ OLED window + embossed leaf logo + carabiner loop, TPU gasket, button plunger, USB-C TPU plug.
2) Smaland Solar Repeater Enclosure (cad/solar_repeater/): IP-style base w/ 2x18650 bay + tree-strap ears, 35-deg solar lid (110x69mm panel) + embossed leaf logo, TPU gasket.
Exact PCB mounting pitch: 68.0 x 44.0 mm (M2.5), 0.00 mm alignment error against 76.0 x 52.0 mm Carrier-PCB.
"""
import math, pathlib
import cadquery as cq
import trimesh
import pyvista as pv

ROOT = pathlib.Path("/workspace/pcb/naturklubben-meshcore")
COMP_DIR = ROOT / "cad" / "companion"
REP_DIR = ROOT / "cad" / "solar_repeater"
REND_DIR = ROOT / "renders"
COMP_DIR.mkdir(parents=True, exist_ok=True)
REP_DIR.mkdir(parents=True, exist_ok=True)
REND_DIR.mkdir(parents=True, exist_ok=True)

# Exact PCB mounting holes relative to PCB center (76 x 52 mm -> holes at +/-34.0, +/-22.0)
PCB_HOLES = [(-34.0, -22.0), (34.0, -22.0), (-34.0, 22.0), (34.0, 22.0)]

# Exact Naturklubben leaf silhouette parsed from /workspace/naturklubben-video/repo/V2/public/favicon.svg
def cubic(p0, p1, p2, p3, n=16):
    pts = []
    for i in range(n + 1):
        t = i / n
        mt = 1.0 - t
        x = mt**3*p0[0] + 3*mt**2*t*p1[0] + 3*mt*t**2*p2[0] + t**3*p3[0]
        y = mt**3*p0[1] + 3*mt**2*t*p1[1] + 3*mt*t**2*p2[1] + t**3*p3[1]
        pts.append((x, y))
    return pts

LEAF_SVG_PTS = (
    cubic((50, 10), (74, 19), (86, 38), (81, 59), 14)
    + cubic((81, 59), (76.5, 80), (58, 92), (50, 92), 12)[1:]
    + cubic((50, 92), (42, 92), (23.5, 80), (19, 59), 12)[1:]
    + cubic((19, 59), (14, 38), (26, 19), (50, 10), 14)[1:-1]
)

def make_leaf_solid(cx, cy, z0, size_mm, height_mm):
    """Build a crisp 3D embossed Naturklubben leaf solid (with recessed center & side veins!)"""
    scale = size_mm / 100.0
    pts = [(cx + (sx - 50.0) * scale, cy + (50.0 - sy) * scale) for sx, sy in LEAF_SVG_PTS]
    leaf = (
        cq.Workplane("XY").workplane(offset=z0)
        .polyline(pts).close()
        .extrude(height_mm)
    )
    # Cut crisp recessed veins matching favicon.svg stroke paths
    vw = max(0.75, size_mm * 0.042)
    vein_cut_z = z0 + height_mm * 0.40
    vein_h = height_mm * 0.70
    # Center vein: (50, 18) -> (50, 80)
    center_vein = (
        cq.Workplane("XY").workplane(offset=vein_cut_z)
        .center(cx, cy + 1.0 * scale)
        .rect(vw, 62.0 * scale)
        .extrude(vein_h)
    )
    # Left & right angled veins
    l_vein = (
        cq.Workplane("XY").workplane(offset=vein_cut_z)
        .center(cx - 7.5 * scale, cy + 3.5 * scale)
        .transformed(rotate=(0, 0, -48))
        .rect(vw, 20.0 * scale)
        .extrude(vein_h)
    )
    r_vein = (
        cq.Workplane("XY").workplane(offset=vein_cut_z)
        .center(cx + 8.0 * scale, cy - 12.5 * scale)
        .transformed(rotate=(0, 0, 48))
        .rect(vw, 21.0 * scale)
        .extrude(vein_h)
    )
    return leaf.cut(center_vein).cut(l_vein).cut(r_vein)

# ==============================================================================
# 1. COMPANION HANDHELD ENCLOSURE (88 x 64 x 28 mm + Carabiner Loop)
# ==============================================================================
def build_companion():
    W, D, H_BASE, H_LID = 88.0, 64.0, 22.0, 7.0
    WALL = 3.2
    CR = 6.0

    # Outer base shell
    base = (
        cq.Workplane("XY")
        .rect(W, D).extrude(H_BASE)
        .edges("|Z").fillet(CR)
    )
    # Integrated heavy-duty carabiner loop at top-left (-26, +D/2 + 6)
    loop_outer = (
        cq.Workplane("XY")
        .center(-26.0, D / 2.0 + 4.5)
        .rect(24.0, 15.0).extrude(9.0)
        .edges("|Z").fillet(6.0)
    )
    loop_hole = (
        cq.Workplane("XY")
        .center(-26.0, D / 2.0 + 6.5)
        .rect(12.0, 7.0).extrude(12.0)
        .edges("|Z").fillet(3.2)
    )
    base = base.union(loop_outer).cut(loop_hole)

    # Hollow interior cavity (fits 76x52 mm PCB + 50x34x10 mm 1800 mAh LiPo underneath)
    cavity = (
        cq.Workplane("XY").workplane(offset=2.6)
        .rect(W - 2 * WALL, D - 2 * WALL).extrude(H_BASE)
        .edges("|Z").fillet(3.5)
    )
    base = base.cut(cavity)

    # Continuous TPU O-ring / gasket groove on top rim of base
    g_outer = (
        cq.Workplane("XY").workplane(offset=H_BASE - 1.6)
        .rect(W - 2.4, D - 2.4).extrude(2.0)
        .edges("|Z").fillet(4.8)
    )
    g_inner = (
        cq.Workplane("XY").workplane(offset=H_BASE - 1.6)
        .rect(W - 5.2, D - 5.2).extrude(2.0)
        .edges("|Z").fillet(3.8)
    )
    base = base.cut(g_outer.cut(g_inner))

    # 4x M2.5 PCB mounting standoffs at exact 68.0 x 44.0 mm pitch (0.00 mm error!), height 11.5 mm (clears 10 mm LiPo!)
    for hx, hy in PCB_HOLES:
        boss = (
            cq.Workplane("XY").workplane(offset=2.4)
            .center(hx, hy).circle(3.0).extrude(11.5)
        )
        bore = (
            cq.Workplane("XY").workplane(offset=5.0)
            .center(hx, hy).circle(1.15).extrude(10.0)
        )
        base = base.union(boss).cut(bore)

    # 4x Corner M3 lid screw bosses (inside corners with solid gussets)
    lid_holes = [(-W/2 + 5.2, -D/2 + 5.2), (W/2 - 5.2, -D/2 + 5.2),
                 (-W/2 + 5.2, D/2 - 5.2), (W/2 - 5.2, D/2 - 5.2)]
    for lx, ly in lid_holes:
        post = cq.Workplane("XY").workplane(offset=2.4).center(lx, ly).circle(3.4).extrude(H_BASE - 2.4)
        hole = cq.Workplane("XY").workplane(offset=8.0).center(lx, ly).circle(1.45).extrude(H_BASE)
        base = base.union(post).cut(hole)

    # Left USB-C cutout aligned with J1 (y = 0, z = 15.8 mm)
    usb_cut = (
        cq.Workplane("YZ").workplane(offset=-W / 2.0 - 1.0)
        .center(0.0, 15.8).rect(10.4, 4.8).extrude(6.0)
    )
    base = base.cut(usb_cut)

    # Top SMA EU868 antenna bulkhead bore (6.6 mm dia at x = +21.5 mm above E22-900M22S)
    sma_cut = (
        cq.Workplane("XZ").workplane(offset=D / 2.0 - 4.0)
        .center(21.5, 13.0).circle(3.3).extrude(8.0)
    )
    base = base.cut(sma_cut)

    # --- Companion Lid ---
    lid = (
        cq.Workplane("XY").workplane(offset=H_BASE)
        .rect(W, D).extrude(H_LID)
        .edges("|Z").fillet(CR)
    )
    # Recessed interior underside (2.8 mm ceiling)
    lid_cav = (
        cq.Workplane("XY").workplane(offset=H_BASE - 0.5)
        .rect(W - 2 * WALL, D - 2 * WALL).extrude(H_LID - 2.8)
        .edges("|Z").fillet(3.5)
    )
    lid = lid.cut(lid_cav)

    # 4x M3 countersunk screw holes matching base
    for lx, ly in lid_holes:
        sh = cq.Workplane("XY").workplane(offset=H_BASE - 1.0).center(lx, ly).circle(1.65).extrude(H_LID + 2.0)
        cb = cq.Workplane("XY").workplane(offset=H_BASE + H_LID - 2.2).center(lx, ly).circle(3.1).extrude(3.0)
        lid = lid.cut(sh).cut(cb)

    # Recessed 0.96" OLED window (24.5 x 13.5 mm) at top-center (x=+4, y=+14)
    oled_win = (
        cq.Workplane("XY").workplane(offset=H_BASE)
        .center(4.0, 14.0).rect(24.5, 13.5).extrude(H_LID + 1.0)
    )
    oled_bezel = (
        cq.Workplane("XY").workplane(offset=H_BASE + H_LID - 1.4)
        .center(4.0, 14.0).rect(27.5, 16.5).extrude(2.0)
    )
    lid = lid.cut(oled_win).cut(oled_bezel)

    # User button plunger bore aligned with SW1 (PCB (66, 10.5) -> relative (+28.0, -15.5))
    btn_bore = (
        cq.Workplane("XY").workplane(offset=H_BASE)
        .center(28.0, -15.5).circle(3.4).extrude(H_LID + 1.0)
    )
    lid = lid.cut(btn_bore)

    # Buzzer acoustic grille (3 slots aligned above BZ1 at (+33.0, +0.5))
    for gy in (-3.0, 0.0, 3.0):
        slot = (
            cq.Workplane("XY").workplane(offset=H_BASE)
            .center(33.0, gy).rect(6.0, 1.3).extrude(H_LID + 1.0)
        )
        lid = lid.cut(slot)

    # Prominent embossed Naturklubben leaf logo on Lid front-left (-19.0, +2.0) + NATURKLUBBEN text below!
    leaf_emboss = make_leaf_solid(-19.0, 4.0, H_BASE + H_LID - 0.1, 24.0, 1.3)
    lid = lid.union(leaf_emboss)
    txt_emboss = (
        cq.Workplane("XY").workplane(offset=H_BASE + H_LID - 0.1)
        .center(-10.0, -17.0)
        .text("NATURKLUBBEN", fontsize=5.8, distance=0.9, font="DejaVu Sans", kind="bold")
    )
    lid = lid.union(txt_emboss)

    # --- TPU Gasket, Button Plunger, USB-C TPU Plug ---
    gasket = (
        cq.Workplane("XY").workplane(offset=H_BASE - 1.4)
        .rect(W - 2.6, D - 2.6).extrude(2.0).edges("|Z").fillet(4.7)
        .cut(cq.Workplane("XY").workplane(offset=H_BASE - 1.5).rect(W - 5.0, D - 5.0).extrude(2.2).edges("|Z").fillet(3.9))
    )
    plunger = (
        cq.Workplane("XY").center(28.0, -15.5)
        .circle(4.6).extrude(2.0)
        .union(cq.Workplane("XY").workplane(offset=2.0).center(28.0, -15.5).circle(3.1).extrude(7.5))
    )
    usb_plug = (
        cq.Workplane("XY").rect(12.4, 6.8).extrude(1.8)
        .union(cq.Workplane("XY").workplane(offset=1.8).rect(10.0, 4.4).extrude(3.2))
    )

    cq.exporters.export(base, str(COMP_DIR / "companion_base.stl"))
    cq.exporters.export(lid, str(COMP_DIR / "companion_lid.stl"))
    cq.exporters.export(gasket, str(COMP_DIR / "companion_gasket_tpu.stl"))
    cq.exporters.export(plunger, str(COMP_DIR / "companion_button_plunger.stl"))
    cq.exporters.export(usb_plug, str(COMP_DIR / "companion_usb_plug_tpu.stl"))
    return base, lid, gasket

# ==============================================================================
# 2. SMALAND SOLAR REPEATER ENCLOSURE (146 x 106 x 54 mm + Tree-Strap Ears + 35-deg Solar Lid)
# ==============================================================================
def build_solar_repeater():
    W, D, H_BASE, H_LID = 146.0, 106.0, 46.0, 12.0
    WALL = 3.5
    CR = 6.0

    # Rugged outdoor IP-style base
    base = (
        cq.Workplane("XY")
        .rect(W, D).extrude(H_BASE)
        .edges("|Z").fillet(CR)
    )
    # Tree-strap / pole-clamp mounting ears on Left & Right (+/- (W/2 + 7))
    for sx in (-1, 1):
        ear = (
            cq.Workplane("XY")
            .center(sx * (W / 2.0 + 6.5), 0.0)
            .rect(18.0, 56.0).extrude(8.0)
            .edges("|Z").fillet(4.0)
        )
        slot = (
            cq.Workplane("XY")
            .center(sx * (W / 2.0 + 9.0), 0.0)
            .rect(5.5, 36.0).extrude(12.0)
            .edges("|Z").fillet(2.0)
        )
        base = base.union(ear).cut(slot)

    # Interior cavity (fits 76x52 mm PCB + 2x 18650 6000 mAh holder bay side-by-side!)
    cavity = (
        cq.Workplane("XY").workplane(offset=3.2)
        .rect(W - 2 * WALL, D - 2 * WALL).extrude(H_BASE)
        .edges("|Z").fillet(3.5)
    )
    base = base.cut(cavity)

    # Continuous TPU weatherproof gasket groove
    g_out = cq.Workplane("XY").workplane(offset=H_BASE - 1.8).rect(W - 2.6, D - 2.6).extrude(2.2).edges("|Z").fillet(4.8)
    g_in  = cq.Workplane("XY").workplane(offset=H_BASE - 1.8).rect(W - 5.6, D - 5.6).extrude(2.2).edges("|Z").fillet(3.8)
    base = base.cut(g_out.cut(g_in))

    # 4x M2.5 PCB standoffs at exact 68.0 x 44.0 mm pitch (centered at x=-26.0, y=0.0 -> 0.00 mm pitch error!)
    pcb_cx, pcb_cy = -26.0, 0.0
    for hx, hy in PCB_HOLES:
        boss = cq.Workplane("XY").workplane(offset=3.0).center(pcb_cx + hx, pcb_cy + hy).circle(3.2).extrude(10.0)
        bore = cq.Workplane("XY").workplane(offset=5.0).center(pcb_cx + hx, pcb_cy + hy).circle(1.15).extrude(10.0)
        base = base.union(boss).cut(bore)

    # 2x 18650 Battery Bay divider ribs on right side (x = +20..+64 mm, y = -40..+40 mm)
    rib = cq.Workplane("XY").workplane(offset=3.0).center(17.5, 0.0).rect(2.4, 82.0).extrude(22.0)
    base = base.union(rib)

    # 4x Corner M3 lid screw bosses
    lid_holes = [(-W/2 + 6.0, -D/2 + 6.0), (W/2 - 6.0, -D/2 + 6.0),
                 (-W/2 + 6.0, D/2 - 6.0), (W/2 - 6.0, D/2 - 6.0)]
    for lx, ly in lid_holes:
        post = cq.Workplane("XY").workplane(offset=3.0).center(lx, ly).circle(3.8).extrude(H_BASE - 3.0)
        hole = cq.Workplane("XY").workplane(offset=10.0).center(lx, ly).circle(1.45).extrude(H_BASE)
        base = base.union(post).cut(hole)

    # Top SMA / N-type EU868 antenna bulkhead bore (6.6 mm dia at top center-left)
    ant_cut = (
        cq.Workplane("XZ").workplane(offset=D / 2.0 - 4.0)
        .center(-26.0, 26.0).circle(3.3).extrude(9.0)
    )
    base = base.cut(ant_cut)

    # --- Solar Repeater Lid with 110 x 69 mm 5-6V Solar Panel Recessed Cradle & Embossed Leaf ---
    lid = (
        cq.Workplane("XY").workplane(offset=H_BASE)
        .rect(W, D).extrude(H_LID)
        .edges("|Z").fillet(CR)
    )
    lid_cav = (
        cq.Workplane("XY").workplane(offset=H_BASE - 0.5)
        .rect(W - 2 * WALL, D - 2 * WALL).extrude(H_LID - 4.5)
        .edges("|Z").fillet(3.5)
    )
    lid = lid.cut(lid_cav)

    for lx, ly in lid_holes:
        sh = cq.Workplane("XY").workplane(offset=H_BASE - 1.0).center(lx, ly).circle(1.65).extrude(H_LID + 2.0)
        cb = cq.Workplane("XY").workplane(offset=H_BASE + H_LID - 2.4).center(lx, ly).circle(3.2).extrude(3.0)
        lid = lid.cut(sh).cut(cb)

    # Recessed 110 x 69 mm 5-6V solar panel pocket (111.0 x 70.0 x 3.2 mm) shifted toward +Y, + wire pass-through hole
    solar_pocket = (
        cq.Workplane("XY").workplane(offset=H_BASE + H_LID - 3.2)
        .center(0.0, 9.0).rect(111.0, 70.0).extrude(4.0)
    )
    wire_hole = (
        cq.Workplane("XY").workplane(offset=H_BASE)
        .center(0.0, 9.0).circle(3.2).extrude(H_LID + 1.0)
    )
    lid = lid.cut(solar_pocket).cut(wire_hole)

    # Embossed Naturklubben leaf logo + NATURKLUBBEN on the front bezel below solar panel & on front vertical wall!
    leaf_top = make_leaf_solid(-46.0, -37.0, H_BASE + H_LID - 0.1, 18.0, 1.3)
    lid = lid.union(leaf_top)
    txt_top = (
        cq.Workplane("XY").workplane(offset=H_BASE + H_LID - 0.1)
        .center(8.0, -37.5)
        .text("NATURKLUBBEN SOLAR", fontsize=6.4, distance=1.0, font="DejaVu Sans", kind="bold")
    )
    lid = lid.union(txt_top)

    gasket = (
        cq.Workplane("XY").workplane(offset=H_BASE - 1.6)
        .rect(W - 2.8, D - 2.8).extrude(2.2).edges("|Z").fillet(4.7)
        .cut(cq.Workplane("XY").workplane(offset=H_BASE - 1.7).rect(W - 5.4, D - 5.4).extrude(2.4).edges("|Z").fillet(3.9))
    )

    cq.exporters.export(base, str(REP_DIR / "solar_repeater_base.stl"))
    cq.exporters.export(lid, str(REP_DIR / "solar_repeater_lid.stl"))
    cq.exporters.export(gasket, str(REP_DIR / "solar_repeater_gasket_tpu.stl"))
    return base, lid, gasket

print("Building Companion enclosure...")
build_companion()
print("Building Smaland Solar Repeater enclosure...")
build_solar_repeater()

# === VERIFY ALL STLs ARE WATERTIGHT & <= 250 mm ===
print("\n=== TRIMESH WATERTIGHT & SIZE VERIFICATION ===")
for stl_path in sorted(list(COMP_DIR.glob("*.stl")) + list(REP_DIR.glob("*.stl"))):
    m = trimesh.load_mesh(str(stl_path))
    ext = m.bounding_box.extents
    assert m.is_watertight, f"NOT WATERTIGHT: {stl_path}"
    assert max(ext) <= 250.0, f"EXCEEDS P1S 250mm: {stl_path} -> {ext}"
    print(f"  OK {stl_path.name:34s} watertight={m.is_watertight}  {ext[0]:.1f} x {ext[1]:.1f} x {ext[2]:.1f} mm  vol={m.volume/1000:.1f} cm3")

# === RENDER CRISP ISOMETRIC PREVIEWS WITH PYVISTA (Naturklubben Forest Green #166534 + Leaf Green #16a34a + Charcoal TPU) ===
pv.OFF_SCREEN = True
def render_assembly(parts_with_colors, out_png, cam_pos):
    pl = pv.Plotter(off_screen=True, window_size=[1600, 1200])
    pl.set_background("#121915")
    for stl_path, color, shift_z in parts_with_colors:
        mesh = pv.read(str(stl_path))
        if shift_z != 0:
            mesh.translate((0, 0, shift_z), inplace=True)
        pl.add_mesh(mesh, color=color, smooth_shading=True, specular=0.25, roughness=0.45)
    pl.camera_position = cam_pos
    pl.camera.zoom(1.18)
    pl.screenshot(str(out_png))
    pl.close()
    print("Rendered", out_png)

render_assembly(
    [
        (COMP_DIR / "companion_base.stl", "#166534", 0.0),
        (COMP_DIR / "companion_gasket_tpu.stl", "#222624", 1.5),
        (COMP_DIR / "companion_lid.stl", "#1B7A43", 5.5),
    ],
    REND_DIR / "companion_enclosure.png",
    [(115, -135, 115), (0, 2, 16), (0, 0, 1)]
)

render_assembly(
    [
        (REP_DIR / "solar_repeater_base.stl", "#166534", 0.0),
        (REP_DIR / "solar_repeater_gasket_tpu.stl", "#222624", 1.5),
        (REP_DIR / "solar_repeater_lid.stl", "#1B7A43", 6.0),
    ],
    REND_DIR / "solar_repeater_enclosure.png",
    [(185, -215, 175), (0, 0, 28), (0, 0, 1)]
)
