#!/usr/bin/env python3
"""Generate KiCad 9 Carrier-PCB v2 (76.0 x 52.0 mm, 2-layer, Forest-Green soldermask,
1-sided Top SMT Economic PCBA) for Naturklubben MeshCore v2 (ProMicro nRF52840 + Ebyte E22-900M22S).

Fixes all pre-order check findings from v1 (JLCPCB W2026122006260315) while remaining 100%
mechanically drop-in compatible with the v1 Companion and Solar Repeater enclosures:
  - Design rules and all routed tracks >= 0.20 mm (0.20 mm clearance, 0.20 mm signal, 0.30 mm power)
  - Offset GND vias on all SMD passives (0 via-in-pad on passives; only U3 thermal EP)
  - Post-routing cleanup: 0 duplicate/overlapping segments, 0 single-layer vias, 0 dangling ends
  - Zero copper (including GND pour) under M2.5 mounting hardware (H1-H4, r=3.40 mm keepout)
  - Formal KiCad RULE_AREA BLE antenna keepout on F.Cu and B.Cu
  - Pin-1 / polarity silkscreen markers on all polarized connectors and modules (J1, J4, J5, J6, BZ1, U1, U2)
  - Board identity: NATURKLUBBEN + leaf logo, EU868 MESHCORE v2, and Jensen raster-J logo (F.SilkS)
"""
import json, math, pathlib, sys, pcbnew

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from pcb_router import GridRouter, cleanup_tracks_and_vias

PCB_PATH = ROOT / "naturklubben_meshcore_v2.kicad_pcb"
PRO_PATH = ROOT / "naturklubben_meshcore_v2.kicad_pro"
SYS_FP = "/usr/share/kicad/footprints"
JENSEN_FP = str(ROOT / "lib" / "Jensen_Logo.pretty")

NET_NAMES = [
    "GND", "VBUS", "SOLAR_IN", "VIN_CHG", "BAT_RAW", "VBAT", "+3V3", "VCC_GPS",
    "CC1", "CC2", "USB_DP_RAW", "USB_DM_RAW", "USB_DP", "USB_DM",
    "CHG_PROG", "CHG_STDBY", "CHG_STAT", "LED_CHRG_A", "LED_DONE_A", "RPP_G",
    "VBAT_ADC", "USER_BTN", "MCU_RST",
    "I2C_SCL", "I2C_SDA",
    "GPS_TX", "GPS_RX", "GPS_EN", "GPS_NGATE", "GPS_PGATE",
    "BUZZER_PWM", "BZ_GATE", "BZ_NEG",
    "LORA_RXEN", "LORA_DIO2_TXEN", "LORA_DIO1", "LORA_BUSY",
    "LORA_RST", "LORA_MISO", "LORA_MOSI", "LORA_SCK", "LORA_NSS",
]

net_defs = "\n".join(f'  (net {i+1} "{n}")' for i, n in enumerate(NET_NAMES))
min_pcb = f"""(kicad_pcb
  (version 20241229)
  (generator "naturklubben_meshcore_v2_gen")
  (generator_version "9.0")
  (general (thickness 1.6) (legacy_teardrops no))
  (paper "A4")
  (layers
    (0 "F.Cu" signal)
    (31 "B.Cu" signal)
    (32 "B.Adhes" user "B.Adhesive")
    (33 "F.Adhes" user "F.Adhesive")
    (34 "B.Paste" user)
    (35 "F.Paste" user)
    (36 "B.SilkS" user "B.Silkscreen")
    (37 "F.SilkS" user "F.Silkscreen")
    (38 "B.Mask" user)
    (39 "F.Mask" user)
    (44 "Edge.Cuts" user)
    (46 "B.CrtYd" user "B.Courtyard")
    (47 "F.CrtYd" user "F.Courtyard")
    (48 "B.Fab" user)
    (49 "F.Fab" user)
  )
  (setup
    (pad_to_mask_clearance 0.0)
    (allow_soldermask_bridges_in_footprints yes)
    (pcbplotparams (layerselection 0x00010fc_ffffffff) (plot_on_all_layers_selection 0x0000000_00000000))
  )
  (net 0 "")
{net_defs}
)
"""
PCB_PATH.write_text(min_pcb, encoding="utf-8")

def mm(v): return pcbnew.FromMM(float(v))
def pt(x, y): return pcbnew.VECTOR2I(mm(x), mm(y))

board = pcbnew.LoadBoard(str(PCB_PATH))
nets = {n.GetNetname(): n for n in board.GetNetsByName().values() if n.GetNetname()}

OX, OY = 100.0, 100.0
W, H = 76.0, 52.0
CR = 3.0

def bx(ux): return OX + ux
def by(uy): return OY + H - uy
def bpt(ux, uy): return pt(bx(ux), by(uy))

ds = board.GetDesignSettings()
ds.SetAuxOrigin(bpt(0, 0))
ds.SetGridOrigin(bpt(0, 0))
# >= 0.20 mm baseline design rules
ds.m_MinClearance = mm(0.20)
ds.m_TrackMinWidth = mm(0.20)
ds.m_HoleClearance = mm(0.20)
ds.m_CopperEdgeClearance = mm(0.30)
ds.m_ViasMinSize = mm(0.60)
ds.m_ViasMinAnnularWidth = mm(0.125)
ds.m_MinThroughDrill = mm(0.30)
ds.m_SilkClearance = mm(0.10)

# Board outline (Edge.Cuts with 3.0 mm rounded corners)
def add_edge_line(x1, y1, x2, y2):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(mm(0.15))
    s.SetStart(bpt(x1, y1))
    s.SetEnd(bpt(x2, y2))
    board.Add(s)

def add_edge_arc(cx, cy, r, a0_deg, a1_deg):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_ARC)
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(mm(0.15))
    am = (a0_deg + a1_deg) / 2.0
    s.SetArcGeometry(
        bpt(cx + r * math.cos(math.radians(a0_deg)), cy + r * math.sin(math.radians(a0_deg))),
        bpt(cx + r * math.cos(math.radians(am)), cy + r * math.sin(math.radians(am))),
        bpt(cx + r * math.cos(math.radians(a1_deg)), cy + r * math.sin(math.radians(a1_deg))),
    )
    board.Add(s)

add_edge_line(CR, 0, W - CR, 0)
add_edge_line(W, CR, W, H - CR)
add_edge_line(W - CR, H, CR, H)
add_edge_line(0, H - CR, 0, CR)
add_edge_arc(CR, CR, CR, 180, 270)
add_edge_arc(W - CR, CR, CR, 270, 360)
add_edge_arc(W - CR, H - CR, CR, 0, 90)
add_edge_arc(CR, H - CR, CR, 90, 180)

def add_pin1_dot(fp, abs_ux, abs_uy, radius=0.28):
    """Add a crisp non-overlapping F.SilkS pin-1 circle marker to footprint fp at board coords (ux, uy)."""
    c = pcbnew.PCB_SHAPE(fp)
    c.SetShape(pcbnew.SHAPE_T_CIRCLE)
    c.SetLayer(pcbnew.F_SilkS)
    c.SetWidth(mm(0.22))
    c.SetFilled(True)
    center = bpt(abs_ux, abs_uy)
    c.SetCenter(center)
    c.SetEnd(center + pt(radius, 0))
    fp.Add(c)

def load_fp(lib_dir, fp_name, ref, val, ux, uy, rot=0.0, pad_nets=None, hide_ref=False):
    fp = pcbnew.FootprintLoad(f"{SYS_FP}/{lib_dir}.pretty", fp_name)
    fp.SetReference(ref)
    fp.SetValue(val)
    fp.SetPosition(bpt(ux, uy))
    fp.SetOrientationDegrees(rot)
    fp.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.85), mm(0.85)))
    fp.Reference().SetTextThickness(mm(0.15))
    fp.Reference().SetVisible((not hide_ref) and (ref[0] in ("U", "J", "S", "B")))
    fp.Value().SetVisible(False)
    if pad_nets:
        for pad in fp.Pads():
            pn = pad.GetName()
            if pn in pad_nets and pad_nets[pn]:
                pad.SetNet(nets[pad_nets[pn]])
    board.Add(fp)
    return fp

def make_custom_fp(ref, val, ux, uy, rot=0.0, smd=True):
    fp = pcbnew.FOOTPRINT(board)
    fp.SetReference(ref)
    fp.SetValue(val)
    fp.SetAttributes(pcbnew.FP_SMD if smd else pcbnew.FP_THROUGH_HOLE)
    fp.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.85), mm(0.85)))
    fp.Reference().SetTextThickness(mm(0.15))
    fp.Value().SetVisible(False)
    board.Add(fp)
    fp.SetPosition(bpt(ux, uy))
    fp.SetOrientationDegrees(rot)
    return fp

def add_smd_pad(fp, num, lx, ly, pw, ph, net_name=None):
    pad = pcbnew.PAD(fp)
    pad.SetNumber(str(num))
    pad.SetShape(pcbnew.PAD_SHAPE_RECT)
    pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    pad.SetLayerSet(pad.SMDMask())
    pad.SetPosition(fp.GetPosition() + pt(lx, ly))
    pad.SetSize(pcbnew.VECTOR2I(mm(pw), mm(ph)))
    if net_name:
        pad.SetNet(nets[net_name])
    fp.Add(pad)

def add_tht_pad(fp, num, lx, ly, drill, size, net_name=None):
    pad = pcbnew.PAD(fp)
    pad.SetNumber(str(num))
    pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE if str(num) != "1" else pcbnew.PAD_SHAPE_RECT)
    pad.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
    pad.SetLayerSet(pad.PTHMask())
    pad.SetPosition(fp.GetPosition() + pt(lx, ly))
    pad.SetSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    pad.SetDrillSize(pcbnew.VECTOR2I(mm(drill), mm(drill)))
    if net_name:
        pad.SetNet(nets[net_name])
    fp.Add(pad)

def add_fp_silk_rect(fp, x1, y1, x2, y2):
    for a, b in [((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))]:
        s = pcbnew.PCB_SHAPE(fp)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(pcbnew.F_SilkS)
        s.SetWidth(mm(0.15))
        s.SetStart(fp.GetPosition() + pt(a[0], a[1]))
        s.SetEnd(fp.GetPosition() + pt(b[0], b[1]))
        fp.Add(s)

def add_keepout_rect(ux1, uy1, ux2, uy2, name="KEEPOUT"):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetZoneName(name)
    lset = pcbnew.LSET()
    lset.AddLayer(pcbnew.F_Cu)
    lset.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(lset)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowCopperPour(True)
    z.SetDoNotAllowPads(False)
    ol = z.Outline()
    ol.NewOutline()
    for px, py in [(ux1, uy1), (ux2, uy1), (ux2, uy2), (ux1, uy2)]:
        ol.Append(bpt(px, py))
    board.Add(z)

def add_keepout_circle(cx, cy, radius, name="HOLE_KO", n=32):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetZoneName(name)
    lset = pcbnew.LSET()
    lset.AddLayer(pcbnew.F_Cu)
    lset.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(lset)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowCopperPour(True)
    z.SetDoNotAllowPads(False)
    ol = z.Outline()
    ol.NewOutline()
    for k in range(n):
        a = 2.0 * math.pi * k / n
        ol.Append(bpt(cx + radius * math.cos(a), cy + radius * math.sin(a)))
    board.Add(z)

# === 1. MOUNTING HOLES (4x M2.5 at 68.0 x 44.0 mm pitch) + ZERO-COPPER HARDWARE KEEPOUTS ===
HOLE_POS = [(4.0, 4.0), (72.0, 4.0), (4.0, 48.0), (72.0, 48.0)]
HOLE_KO_R = 3.45  # > ISO 7089 M2.5 washer max radius 3.25 mm -> 0 copper under screw/washer/standoff
for idx, (mx, my) in enumerate(HOLE_POS, 1):
    load_fp("MountingHole", "MountingHole_2.7mm_M2.5", f"H{idx}", "M2.5", mx, my, hide_ref=True)
    add_keepout_circle(mx, my, HOLE_KO_R, name=f"H{idx}_HARDWARE_KEEPOUT")

# Formal BLE antenna keepout on ALL copper layers (F.Cu + B.Cu)
add_keepout_rect(19.5, 41.0, 38.5, 52.0, name="BLE_ANTENNA_KEEPOUT")

# === 2. PROMICRO nRF52840 SOCKET (U1 at 29.0, 24.5) ===
# v2: U1 rotated 180 deg so the ProMicro nRF52840 BLE chip antenna (opposite the USB-C end,
# i.e. the pin 12/13 end) faces the BLE_ANTENNA_KEEPOUT at the top board edge.
U1_ROT_180 = True

def u1_local(lx, ly):
    return (-lx, -ly) if U1_ROT_180 else (lx, ly)

u1 = make_custom_fp("U1", "ProMicro_nRF52840", 29.0, 24.5, rot=180.0 if U1_ROT_180 else 0.0, smd=False)
u1.Reference().SetVisible(False)
u1_left = [
    ("1", None), ("2", None), ("3", "GND"), ("4", "GND"),
    ("5", "LORA_RXEN"), ("6", "GPS_TX"), ("7", "GPS_RX"), ("8", "GPS_EN"),
    ("9", "USER_BTN"), ("10", "I2C_SCL"), ("11", "I2C_SDA"), ("12", "BUZZER_PWM"),
]
u1_right = [
    ("24", None), ("23", "GND"), ("22", "MCU_RST"), ("21", "+3V3"),
    ("20", "VBAT_ADC"), ("19", "LORA_BUSY"), ("18", "LORA_MISO"), ("17", "LORA_MOSI"),
    ("16", "LORA_NSS"), ("15", "LORA_SCK"), ("14", "LORA_DIO1"), ("13", "LORA_RST"),
]
for i, (pn, net) in enumerate(u1_left):
    add_tht_pad(u1, pn, *u1_local(-7.62, -13.97 + i * 2.54), 1.0, 1.70, net)
for i, (pn, net) in enumerate(u1_right):
    add_tht_pad(u1, pn, *u1_local(+7.62, -13.97 + i * 2.54), 1.0, 1.70, net)
add_fp_silk_rect(u1, -9.0, -16.5, 9.0, 16.5)
add_pin1_dot(u1, 39.0, 7.8, radius=0.30)  # Pin-1 dot outside bottom-right corner (U1 rotated 180 deg)

# === 3. EBYTE E22-900M22S (U2 at 59.5, 34.5, 14x20 mm, datasheet exact 22-pin stamp holes) ===
u2 = make_custom_fp("U2", "E22-900M22S", 59.5, 34.5, rot=0.0, smd=True)
ys_11 = [-8.00 + k * 1.27 for k in range(8)] + [6.46 + k * 1.27 for k in range(3)]
left_e22 = [
    ("12", "GND"), ("13", "LORA_DIO1"), ("14", "LORA_BUSY"), ("15", "LORA_RST"),
    ("16", "LORA_MISO"), ("17", "LORA_MOSI"), ("18", "LORA_SCK"), ("19", "LORA_NSS"),
    ("20", "GND"), ("21", None), ("22", "GND"),
]
right_e22 = [
    ("11", "GND"), ("10", "GND"), ("9", "+3V3"), ("8", "LORA_DIO2_TXEN"),
    ("7", "LORA_DIO2_TXEN"), ("6", "LORA_RXEN"), ("5", "GND"), ("4", "GND"),
    ("3", "GND"), ("2", "GND"), ("1", "GND"),
]
for (pn, net), ly in zip(left_e22, ys_11):
    add_smd_pad(u2, pn, -7.0, ly, 1.55, 0.78, net)
for (pn, net), ly in zip(right_e22, ys_11):
    add_smd_pad(u2, pn, +7.0, ly, 1.55, 0.78, net)
add_fp_silk_rect(u2, -5.6, -10.0, 5.6, 10.0)
add_pin1_dot(u2, 66.5, 23.8, radius=0.32)  # Pin-1 dot outside bottom-right pad (pad 1 at uy=25.5)

# === 4. USB-C (J1) ON LEFT EDGE (y=26.0) + ESD + CC1/CC2 ===
j1_fp = load_fp("Connector_USB", "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", "J1", "USB4105-GF-A", 3.8, 26.0, rot=270, pad_nets={
    "A1": "GND", "B1": "GND", "A12": "GND", "B12": "GND", "S1": "GND",
    "A4": "VBUS", "B4": "VBUS", "A9": "VBUS", "B9": "VBUS",
    "A5": "CC1", "B5": "CC2",
    "A6": "USB_DP_RAW", "B6": "USB_DP_RAW",
    "A7": "USB_DM_RAW", "B7": "USB_DM_RAW",
})
for g in list(j1_fp.GraphicalItems()):
    if g.GetLayer() == pcbnew.F_SilkS:
        j1_fp.Remove(g)
add_pin1_dot(j1_fp, 9.2, 29.3, radius=0.28)  # Pin-A1 orientation dot outside J1 pads

load_fp("Resistor_SMD", "R_0603_1608Metric", "R1", "5.1k", 12.0, 31.8, rot=90, pad_nets={"1": "CC1", "2": "GND"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R2", "5.1k", 14.8, 31.8, rot=90, pad_nets={"1": "CC2", "2": "GND"})
load_fp("Package_TO_SOT_SMD", "SOT-23-6", "U5", "USBLC6-2SC6", 13.6, 26.0, rot=0, pad_nets={
    "1": "USB_DP_RAW", "2": "GND", "3": "USB_DM_RAW", "4": "USB_DM", "5": "VBUS", "6": "USB_DP"
})
j6_fp = load_fp("Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical", "J6", "USB_DATA_TP", 18.2, 27.5, rot=0,
        pad_nets={"1": "USB_DP", "2": "USB_DM"}, hide_ref=True)
add_pin1_dot(j6_fp, 18.2, 29.3, radius=0.26)  # Pin-1 (D+) dot above J6.1

# === 5. SOLAR + USB OR-ING + TP4056 + BATTERY RPP + 3V3 LDO ===
j2_fp = load_fp("Connector_JST", "JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", "J2", "SOLAR_5-6V", 11.5, 44.5, rot=0,
        pad_nets={"1": "SOLAR_IN", "2": "GND"})
add_pin1_dot(j2_fp, 9.0, 46.8, radius=0.28)
j3_fp = load_fp("Connector_JST", "JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", "J3", "BAT_LIPO", 11.5, 6.5, rot=0,
        pad_nets={"1": "BAT_RAW", "2": "GND"})
add_pin1_dot(j3_fp, 9.0, 4.2, radius=0.28)

load_fp("Diode_SMD", "D_SMA", "D1", "SS34", 7.2, 36.5, rot=180, pad_nets={"1": "VIN_CHG", "2": "VBUS"})
load_fp("Diode_SMD", "D_SMA", "D2", "SS34", 16.0, 38.0, rot=0, pad_nets={"1": "VIN_CHG", "2": "SOLAR_IN"})

# TP4056 Charger
load_fp("Package_SO", "SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.29x3mm", "U3", "TP4056", 11.2, 15.2, rot=90, pad_nets={
    "1": "GND", "2": "CHG_PROG", "3": "GND", "4": "VIN_CHG",
    "5": "VBAT", "6": "CHG_STDBY", "7": "CHG_STAT", "8": "VIN_CHG", "9": "GND",
})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R3", "2.2k", 5.2, 16.5, rot=90, pad_nets={"1": "CHG_PROG", "2": "GND"})
load_fp("Capacitor_SMD", "C_0805_2012Metric", "C1", "10uF", 4.6, 11.8, rot=90, pad_nets={"1": "VIN_CHG", "2": "GND"})
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C2", "100nF", 7.4, 11.8, rot=90, pad_nets={"1": "VIN_CHG", "2": "GND"})
load_fp("Capacitor_SMD", "C_0805_2012Metric", "C3", "10uF", 17.5, 13.5, rot=90, pad_nets={"1": "VBAT", "2": "GND"})

# Charge LEDs
load_fp("Resistor_SMD", "R_0603_1608Metric", "R5", "1k", 17.5, 34.2, rot=0, pad_nets={"1": "VIN_CHG", "2": "LED_CHRG_A"})
load_fp("LED_SMD", "LED_0603_1608Metric", "D3", "LED_RED", 17.5, 31.6, rot=0, pad_nets={"1": "CHG_STAT", "2": "LED_CHRG_A"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R4", "1k", 17.5, 20.5, rot=180, pad_nets={"1": "VIN_CHG", "2": "LED_DONE_A"})
load_fp("LED_SMD", "LED_0805_2012Metric", "D4", "LED_GREEN", 13.5, 20.5, rot=0, pad_nets={"1": "CHG_STDBY", "2": "LED_DONE_A"})

# Battery RPP + 3.3V Low-Iq LDO along bottom (all >= 2.5 mm from bottom edge)
load_fp("Package_TO_SOT_SMD", "SOT-23", "Q1", "AO3401A", 19.5, 6.0, rot=0, pad_nets={"1": "RPP_G", "2": "VBAT", "3": "BAT_RAW"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R6", "100k", 24.5, 6.0, rot=0, pad_nets={"1": "RPP_G", "2": "GND"})

load_fp("Package_TO_SOT_SMD", "SOT-23", "U4", "XC6206P332MR", 30.5, 5.5, rot=0, hide_ref=True, pad_nets={"1": "GND", "2": "+3V3", "3": "VBAT"})
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C4", "1uF", 26.5, 3.6, rot=0, pad_nets={"1": "VBAT", "2": "GND"})
load_fp("Capacitor_SMD", "C_0805_2012Metric", "C5", "10uF", 35.5, 5.5, rot=0, pad_nets={"1": "+3V3", "2": "GND"})
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C6", "100nF", 39.5, 5.5, rot=0, pad_nets={"1": "+3V3", "2": "GND"})

# VBAT 1M/1M ADC Divider
load_fp("Resistor_SMD", "R_0603_1608Metric", "R7", "1M", 41.5, 22.0, rot=90, pad_nets={"1": "VBAT", "2": "VBAT_ADC"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R8", "1M", 44.5, 22.0, rot=90, pad_nets={"1": "VBAT_ADC", "2": "GND"})
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C7", "100nF", 47.5, 22.0, rot=90, pad_nets={"1": "VBAT_ADC", "2": "GND"})

# MCU & LoRa decoupling
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C8", "100nF", 41.5, 29.0, rot=90, pad_nets={"1": "+3V3", "2": "GND"})
load_fp("Capacitor_SMD", "C_0805_2012Metric", "C9", "10uF", 69.8, 39.5, rot=90, pad_nets={"1": "+3V3", "2": "GND"})
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C10", "100nF", 72.4, 39.5, rot=90, pad_nets={"1": "+3V3", "2": "GND"})

# === 6. OLED HEADER (J5) + I2C PULLUPS (Center-Top) ===
j5_fp = load_fp("Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical", "J5", "OLED_SSD1306", 43.0, 46.5, rot=90,
        pad_nets={"1": "GND", "2": "+3V3", "3": "I2C_SCL", "4": "I2C_SDA"})
add_pin1_dot(j5_fp, 43.0, 48.2, radius=0.28)  # Pin-1 (GND) dot above J5.1, clear of J5 ref
load_fp("Resistor_SMD", "R_0603_1608Metric", "R12", "4.7k", 41.5, 41.5, rot=0, pad_nets={"1": "+3V3", "2": "I2C_SCL"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R13", "4.7k", 46.0, 41.5, rot=0, pad_nets={"1": "+3V3", "2": "I2C_SDA"})

# === 7. GPS HEADER (J4) + HIGH-SIDE P-MOSFET SWITCH (Bottom-Center) ===
j4_fp = load_fp("Connector_PinHeader_2.54mm", "PinHeader_1x05_P2.54mm_Vertical", "J4", "GPS_ATGM336H", 40.5, 13.5, rot=90, hide_ref=True,
        pad_nets={"1": "VCC_GPS", "2": "GND", "3": "GPS_TX", "4": "GPS_RX"})
add_pin1_dot(j4_fp, 38.8, 13.5, radius=0.28)  # Pin-1 (VCC_GPS) dot left of J4.1
load_fp("Resistor_SMD", "R_0603_1608Metric", "R9", "10k", 43.5, 8.8, rot=0, pad_nets={"1": "GPS_EN", "2": "GPS_NGATE"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R10", "100k", 47.5, 8.8, rot=0, pad_nets={"1": "GPS_NGATE", "2": "GND"})
load_fp("Package_TO_SOT_SMD", "SOT-23", "Q3", "AO3400A", 52.0, 8.8, rot=0, pad_nets={"1": "GPS_NGATE", "2": "GND", "3": "GPS_PGATE"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R11", "100k", 56.5, 8.8, rot=0, pad_nets={"1": "+3V3", "2": "GPS_PGATE"})
load_fp("Package_TO_SOT_SMD", "SOT-23", "Q4", "AO3401A", 56.5, 4.8, rot=0, pad_nets={"1": "GPS_PGATE", "2": "+3V3", "3": "VCC_GPS"})
load_fp("Capacitor_SMD", "C_0805_2012Metric", "C11", "10uF", 44.5, 4.2, rot=0, pad_nets={"1": "VCC_GPS", "2": "GND"})
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C12", "100nF", 49.0, 4.2, rot=0, pad_nets={"1": "VCC_GPS", "2": "GND"})

# === 8. BUZZER DRIVER + HEADER (Right side) ===
bz1_fp = load_fp("Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical", "BZ1", "PIEZO_3V3", 71.0, 26.5, rot=0,
        pad_nets={"1": "+3V3", "2": "BZ_NEG"})
bz1_fp.Reference().SetVisible(False)
add_pin1_dot(bz1_fp, 69.3, 26.5, radius=0.28)  # Pin-1 (+3V3) dot left of BZ1.1
load_fp("Diode_SMD", "D_SOD-323", "D5", "1N5819WS", 71.5, 19.5, rot=90, pad_nets={"1": "+3V3", "2": "BZ_NEG"})
load_fp("Package_TO_SOT_SMD", "SOT-23", "Q2", "AO3400A", 66.5, 19.5, rot=0, pad_nets={"1": "BZ_GATE", "2": "GND", "3": "BZ_NEG"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R14", "100R", 61.5, 21.0, rot=0, pad_nets={"1": "BUZZER_PWM", "2": "BZ_GATE"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R15", "100k", 61.5, 18.5, rot=0, pad_nets={"1": "BZ_GATE", "2": "GND"})

# === 9. USER BUTTON (SW1 at 66.0, 10.5) & RESET BUTTON (SW2 at 58.0, 15.0) ===
def make_ts1187a(ref, val, ux, uy, net1, net2):
    fp = make_custom_fp(ref, val, ux, uy, rot=0.0, smd=True)
    add_smd_pad(fp, "1", -2.65, -1.85, 1.20, 0.90, net1)
    add_smd_pad(fp, "1", +2.65, -1.85, 1.20, 0.90, net1)
    add_smd_pad(fp, "2", -2.65, +1.85, 1.20, 0.90, net2)
    add_smd_pad(fp, "2", +2.65, +1.85, 1.20, 0.90, net2)
    add_fp_silk_rect(fp, -1.6, -2.55, 1.6, 2.55)
    return fp

make_ts1187a("SW1", "USER_BTN", 66.0, 10.5, "USER_BTN", "GND")
load_fp("Resistor_SMD", "R_0603_1608Metric", "R16", "10k", 66.0, 4.5, rot=0, pad_nets={"1": "+3V3", "2": "USER_BTN"})
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C13", "100nF", 61.5, 4.8, rot=0, pad_nets={"1": "USER_BTN", "2": "GND"})

make_ts1187a("SW2", "RESET_BTN", 58.0, 15.0, "MCU_RST", "GND")
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C14", "100nF", 58.0, 11.2, rot=0, pad_nets={"1": "MCU_RST", "2": "GND"})

# === 9b. OWNER LOGO: JENSEN RASTER-J (6 mm, F.SilkS, board-only, excluded from BOM/CPL) ===
logo_fp = pcbnew.FootprintLoad(JENSEN_FP, "Jensen_Logo_6mm")
logo_fp.SetReference("LOGO1")
logo_fp.SetValue("Jensen_Logo_6mm")
logo_fp.SetPosition(bpt(46.5, 34.0))
logo_fp.SetOrientationDegrees(0.0)
logo_fp.SetExcludedFromBOM(True)
logo_fp.SetExcludedFromPosFiles(True)
logo_fp.SetBoardOnly(True)
logo_fp.Reference().SetVisible(False)
logo_fp.Value().SetVisible(False)
board.Add(logo_fp)

# === 10. ROUTE ALL NETS WITH GRIDROUTER (>= 0.20 mm clearance & tracks, offset GND vias!) ===
keepouts = [
    (bx(19.5), by(52.0), bx(38.5), by(41.0), (0, 1)),  # BLE antenna keepout on F.Cu + B.Cu
]
for mx, my in HOLE_POS:
    keepouts.append((bx(mx), by(my), HOLE_KO_R, (0, 1)))  # Zero copper under M2.5 hardware

u3_fp = board.FindFootprintByReference("U3")
d4_fp = board.FindFootprintByReference("D4")

# Helper for clean manual F.Cu tracks (exact pad coordinates, >= 0.20 mm width)
def add_man_track(p1, p2, net_name, width=0.20, layer=pcbnew.F_Cu):
    tr = pcbnew.PCB_TRACK(board)
    tr.SetStart(p1); tr.SetEnd(p2)
    tr.SetWidth(mm(width)); tr.SetLayer(layer); tr.SetNet(nets[net_name])
    board.Add(tr)

# Pre-route J1 GND pads (A1/B12 at y=122.75 and A12/B1 at y=129.25) to J1.S1 shield THT pads
# going RIGHT first (x=108.6) then vertically to S1.y (121.68 / 130.32) then LEFT to S1.x (106.93),
# keeping > 1.2 mm clear of J1's NPTH alignment pegs at (106.40, 123.11 / 128.89)!
j1_pads = {pd.GetName(): pd.GetPosition() for pd in j1_fp.Pads() if pd.GetName() != "S1"}
j1_s1_pads = [pd.GetPosition() for pd in j1_fp.Pads() if pd.GetName() == "S1"]
manual_segs = []
def add_reg_seg(x1, y1, x2, y2, nname, w=0.20, lid=0):
    add_man_track(pt(x1, y1), pt(x2, y2), nname, w, pcbnew.F_Cu if lid == 0 else pcbnew.B_Cu)
    manual_segs.append((x1, y1, x2, y2, nname, w, lid))

for gname in ("A1", "A12"):
    gp = j1_pads[gname]
    gx0, gy0 = pcbnew.ToMM(gp.x), pcbnew.ToMM(gp.y)
    nearest_s1 = min(j1_s1_pads, key=lambda s: (s.x - gp.x)**2 + (s.y - gp.y)**2)
    sx, sy = pcbnew.ToMM(nearest_s1.x), pcbnew.ToMM(nearest_s1.y)
    x_turn = 108.8
    add_reg_seg(gx0, gy0, x_turn, gy0, "GND", 0.25)
    add_reg_seg(x_turn, gy0, x_turn, sy, "GND", 0.25)
    add_reg_seg(x_turn, sy, sx, sy, "GND", 0.25)

# Clean spread-out 0.20 mm F.Cu fanout from J1 fine-pitch pads (exact pad Y -> well-spaced endpoints >= 0.6 mm apart!)
# Pad Ys (mm, KiCad abs): A4/B9=123.55, A5=124.75, B7=125.25, A6=125.75, A7=126.25, B6=126.75, B5=127.75, A9/B4=128.45
j1_endpoints = {}
# A4 (VBUS top): straight to x=109.6 then UP to y=122.4 -> x=110.24
p = j1_pads["A4"]; px0, py0 = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
add_reg_seg(px0, py0, 109.6, py0, "VBUS", 0.20)
add_reg_seg(109.6, py0, 109.6, 122.4, "VBUS", 0.20)
j1_endpoints["A4"] = (109.6, 122.4)

# A9 (VBUS bot): straight to x=109.6 then DOWN to y=129.6
p = j1_pads["A9"]; px0, py0 = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
add_reg_seg(px0, py0, 109.6, py0, "VBUS", 0.20)
add_reg_seg(109.6, py0, 109.6, 129.6, "VBUS", 0.20)
j1_endpoints["A9"] = (109.6, 129.6)

# A5 (CC1): straight to x=110.24 then UP to y=123.6 -> x=111.0
p = j1_pads["A5"]; px0, py0 = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
add_reg_seg(px0, py0, 110.24, py0, "CC1", 0.20)
add_reg_seg(110.24, py0, 110.24, 123.6, "CC1", 0.20)
j1_endpoints["A5"] = (110.24, 123.6)

# B5 (CC2): straight to x=110.24 then DOWN to y=128.4
p = j1_pads["B5"]; px0, py0 = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
add_reg_seg(px0, py0, 110.24, py0, "CC2", 0.20)
add_reg_seg(110.24, py0, 110.24, 128.4, "CC2", 0.20)
j1_endpoints["B5"] = (110.24, 128.4)

# USB_DM_RAW: B7 (125.25) and A7 (126.25) -> bring out to x=109.4 / 110.0 and join at x=110.8, y=125.25?
# Better: B7 (125.25) -> x=110.8, y=125.25 -> UP to y=124.8 -> x=111.6; A7 (126.25) -> x=109.8 -> via to B.Cu -> join B7!
# Simplest & cleanest: fan out A6(125.75) & B6(126.75) and B7(125.25) & A7(126.25) to staggered well-spaced points!
# Wait: B7(125.25) -> x=109.8, A6(125.75) -> x=110.6, A7(126.25) -> x=109.8, B6(126.75) -> x=110.6!
# Even cleaner: bridge A7(126.25)->B7(125.25) on B.Cu? No, let GridRouter connect them from staggered endpoints:
# B7(125.25) -> (110.8, 125.25), A6(125.75) -> (111.6, 125.75), A7(126.25) -> (110.8, 126.25), B6(126.75) -> (111.6, 126.75)
# Wait: 125.25 and 126.25 are 1.00 mm apart (plenty of room for 0.20 mm track + 0.20 mm clearance!).
# And 125.75 passes between them at 0.50 mm pitch (0.30 mm gap between 0.20 mm tracks -> 0.30 mm > 0.20 mm!).
# Textbook 2-layer USB-C D+/D- fanout to U5 (USBLC6-2SC6 at x=113.8, y=126.0):
# U5.1 (USB_DP_RAW) at (112.6625, 125.05), U5.3 (USB_DM_RAW) at (112.6625, 126.95)
u5_fp = board.FindFootprintByReference("U5")
p_u5_1 = next(pd.GetPosition() for pd in u5_fp.Pads() if pd.GetName() == "1")
p_u5_3 = next(pd.GetPosition() for pd in u5_fp.Pads() if pd.GetName() == "3")
u5_1x, u5_1y = pcbnew.ToMM(p_u5_1.x), pcbnew.ToMM(p_u5_1.y)
u5_3x, u5_3y = pcbnew.ToMM(p_u5_3.x), pcbnew.ToMM(p_u5_3.y)
manual_vias = []
def add_reg_via(vx, vy, nname):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pt(vx, vy))
    v.SetWidth(pcbnew.F_Cu, mm(0.60))
    v.SetDrill(mm(0.30))
    v.SetNet(nets[nname])
    board.Add(v)
    manual_vias.append((vx, vy, nname))

# 1) A6 (125.75, DP) -> F.Cu straight to x=111.36 -> UP to u5_1y (125.05) -> RIGHT to U5.1
p = j1_pads["A6"]; px0, py0 = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
add_reg_seg(px0, py0, 111.36, py0, "USB_DP_RAW", 0.20, 0)
add_reg_seg(111.36, py0, 111.36, u5_1y, "USB_DP_RAW", 0.20, 0)
add_reg_seg(111.36, u5_1y, u5_1x, u5_1y, "USB_DP_RAW", 0.20, 0)

# 2) A7 (126.25, DM) -> F.Cu straight to x=111.36 -> DOWN to u5_3y (126.95) -> RIGHT to U5.3
p = j1_pads["A7"]; px0, py0 = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
add_reg_seg(px0, py0, 111.36, py0, "USB_DM_RAW", 0.20, 0)
add_reg_seg(111.36, py0, 111.36, u5_3y, "USB_DM_RAW", 0.20, 0)
add_reg_seg(111.36, u5_3y, u5_3x, u5_3y, "USB_DM_RAW", 0.20, 0)

# 3) B7 (125.25, DM) -> F.Cu to x=110.88 -> UP to y=124.16 -> via to B.Cu -> DOWN to y=127.68 -> RIGHT to x=111.36 -> via to F.Cu -> UP to u5_3y
p = j1_pads["B7"]; px0, py0 = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
add_reg_seg(px0, py0, 110.88, py0, "USB_DM_RAW", 0.20, 0)
add_reg_seg(110.88, py0, 110.88, 124.16, "USB_DM_RAW", 0.20, 0)
add_reg_via(110.88, 124.16, "USB_DM_RAW")
add_reg_seg(110.88, 124.16, 110.88, 127.68, "USB_DM_RAW", 0.20, 1)
add_reg_seg(110.88, 127.68, 111.68, 127.68, "USB_DM_RAW", 0.20, 1)
add_reg_via(111.68, 127.68, "USB_DM_RAW")
add_reg_seg(111.68, 127.68, 111.68, u5_3y, "USB_DM_RAW", 0.20, 0)

# 4) B6 (126.75, DP) -> F.Cu to x=110.88 -> DOWN to y=128.48 -> via to B.Cu -> LEFT to x=110.08 -> UP to y=124.32 -> RIGHT to x=111.36 -> via to F.Cu -> DOWN to u5_1y
p = j1_pads["B6"]; px0, py0 = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
add_reg_seg(px0, py0, 110.88, py0, "USB_DP_RAW", 0.20, 0)
add_reg_seg(110.88, py0, 110.88, 128.48, "USB_DP_RAW", 0.20, 0)
add_reg_via(110.88, 128.48, "USB_DP_RAW")
add_reg_seg(110.88, 128.48, 110.08, 128.48, "USB_DP_RAW", 0.20, 1)
add_reg_seg(110.08, 128.48, 110.08, 123.20, "USB_DP_RAW", 0.20, 1)
add_reg_seg(110.08, 123.20, 111.84, 123.20, "USB_DP_RAW", 0.20, 1)
add_reg_via(111.84, 123.20, "USB_DP_RAW")
add_reg_seg(111.84, 123.20, 111.84, u5_1y, "USB_DP_RAW", 0.20, 0)

# Clean offset GND via for U5.2 (between U5 pad columns -> down below U5 to 113.60, 128.16)
p_u5_2 = next(pd.GetPosition() for pd in u5_fp.Pads() if pd.GetName() == "2")
u5_2x, u5_2y = pcbnew.ToMM(p_u5_2.x), pcbnew.ToMM(p_u5_2.y)
add_reg_seg(u5_2x, u5_2y, 113.60, u5_2y, "GND", 0.22, 0)
add_reg_seg(113.60, u5_2y, 113.60, 128.16, "GND", 0.22, 0)
add_reg_via(113.60, 128.16, "GND")

# Direct clean F.Cu differential pair from U5.6/U5.4 to J6.1/J6.2
p_u5_6 = next(pd.GetPosition() for pd in u5_fp.Pads() if pd.GetName() == "6")
p_u5_4 = next(pd.GetPosition() for pd in u5_fp.Pads() if pd.GetName() == "4")
p_j6_1 = next(pd.GetPosition() for pd in j6_fp.Pads() if pd.GetName() == "1")
p_j6_2 = next(pd.GetPosition() for pd in j6_fp.Pads() if pd.GetName() == "2")
add_reg_seg(pcbnew.ToMM(p_u5_6.x), pcbnew.ToMM(p_u5_6.y), 116.80, pcbnew.ToMM(p_u5_6.y), "USB_DP", 0.20, 0)
add_reg_seg(116.80, pcbnew.ToMM(p_u5_6.y), 116.80, pcbnew.ToMM(p_j6_1.y), "USB_DP", 0.20, 0)
add_reg_seg(116.80, pcbnew.ToMM(p_j6_1.y), pcbnew.ToMM(p_j6_1.x), pcbnew.ToMM(p_j6_1.y), "USB_DP", 0.20, 0)
add_reg_seg(pcbnew.ToMM(p_u5_4.x), pcbnew.ToMM(p_u5_4.y), 116.80, pcbnew.ToMM(p_u5_4.y), "USB_DM", 0.20, 0)
add_reg_seg(116.80, pcbnew.ToMM(p_u5_4.y), 116.80, pcbnew.ToMM(p_j6_2.y), "USB_DM", 0.20, 0)
add_reg_seg(116.80, pcbnew.ToMM(p_j6_2.y), pcbnew.ToMM(p_j6_2.x), pcbnew.ToMM(p_j6_2.y), "USB_DM", 0.20, 0)
# Clean B.Cu exit for U5.5 (VBUS) so it never gets boxed in by U5.6/U5.4
p_u5_5 = next(pd.GetPosition() for pd in u5_fp.Pads() if pd.GetName() == "5")
add_reg_seg(pcbnew.ToMM(p_u5_5.x), pcbnew.ToMM(p_u5_5.y), 115.84, pcbnew.ToMM(p_u5_5.y), "VBUS", 0.25, 0)
add_reg_via(115.84, pcbnew.ToMM(p_u5_5.y), "VBUS")

# Bridge D1.1 -> D2.1 (VIN_CHG OR-ing cathodes) directly on F.Cu (single continuous island, 0 same-net sliver)
d1_fp = board.FindFootprintByReference("D1")
d2_fp = board.FindFootprintByReference("D2")
p_d1_1 = next(pd.GetPosition() for pd in d1_fp.Pads() if pd.GetName() == "1")
p_d2_1 = next(pd.GetPosition() for pd in d2_fp.Pads() if pd.GetName() == "1")
add_reg_seg(pcbnew.ToMM(p_d1_1.x), pcbnew.ToMM(p_d1_1.y), pcbnew.ToMM(p_d1_1.x), 115.52, "VIN_CHG", 0.30, 0)
add_reg_seg(pcbnew.ToMM(p_d1_1.x), 115.52, pcbnew.ToMM(p_d2_1.x), 115.52, "VIN_CHG", 0.30, 0)
add_reg_seg(pcbnew.ToMM(p_d2_1.x), 115.52, pcbnew.ToMM(p_d2_1.x), pcbnew.ToMM(p_d2_1.y), "VIN_CHG", 0.30, 0)

# Direct F.Cu connection for CHG_STDBY (U3.6 -> D4.1) and LED_DONE_A (D4.2 -> R4.2)
p_u3_6 = next(pd.GetPosition() for pd in u3_fp.Pads() if pd.GetName() == "6")
p_d4_1 = next(pd.GetPosition() for pd in d4_fp.Pads() if pd.GetName() == "1")
add_reg_seg(pcbnew.ToMM(p_u3_6.x), pcbnew.ToMM(p_u3_6.y), pcbnew.ToMM(p_u3_6.x), pcbnew.ToMM(p_d4_1.y), "CHG_STDBY", 0.20)
add_reg_seg(pcbnew.ToMM(p_u3_6.x), pcbnew.ToMM(p_d4_1.y), pcbnew.ToMM(p_d4_1.x), pcbnew.ToMM(p_d4_1.y), "CHG_STDBY", 0.20)

r4_fp = board.FindFootprintByReference("R4")
p_d4_2 = next(pd.GetPosition() for pd in d4_fp.Pads() if pd.GetName() == "2")
p_r4_2 = next(pd.GetPosition() for pd in r4_fp.Pads() if pd.GetName() == "2")
add_reg_seg(pcbnew.ToMM(p_d4_2.x), pcbnew.ToMM(p_d4_2.y), pcbnew.ToMM(p_r4_2.x), pcbnew.ToMM(p_r4_2.y), "LED_DONE_A", 0.20)

router = GridRouter(board, OX, OY, W, H, step=0.16, clearance=0.202, keepouts=keepouts)
for x1, y1, x2, y2, nname, w, lid in manual_segs:
    router.mark_segment(x1, y1, x2, y2, nname, w, lid)
for vx, vy, nname in manual_vias:
    router.via_set.add((round(vx, 3), round(vy, 3)))
    gx, gy = router.xy2g(vx, vy)
    router._mark_track_cell(0, gx, gy, nname, 0.30 + router.clearance + 0.16)
    router._mark_track_cell(1, gx, gy, nname, 0.30 + router.clearance + 0.16)
# Replace J1 pads with their clean fanout endpoints and drop coincident duplicates (B9==A4, B4==A9)
new_all_pads = []
for (ref, pnum, px, py, bw, bh, nname, layers) in router.all_pads:
    if (ref == "J1" and pnum in ("B9", "B4", "B12", "B1")) or (ref == "D2" and pnum == "1"):
        continue
    if ref == "U5" and pnum == "5":
        new_all_pads.append((ref, pnum, 115.84, 126.00, 0.25, 0.25, nname, [1]))
    elif ref == "J1" and pnum in j1_endpoints:
        ex, ey = j1_endpoints[pnum]
        new_all_pads.append((ref, pnum, ex, ey, 0.20, 0.20, nname, layers))
    else:
        new_all_pads.append((ref, pnum, px, py, bw, bh, nname, layers))
router.all_pads = new_all_pads
failed_gnd = router.connect_smd_gnd_vias(thermal_ep_pads={("U3", "9")}, skip_refs={"J1", "U5"}, track_width=0.22)
power_nets = {"VBUS", "SOLAR_IN", "VIN_CHG", "BAT_RAW", "VBAT", "+3V3", "VCC_GPS"}
failed_nets = router.route_all_nets(
    skip_nets=("GND", "CHG_STDBY", "LED_DONE_A", "USB_DP_RAW", "USB_DM_RAW", "USB_DP", "USB_DM"),
    power_nets=power_nets,
    default_width=0.20,
    power_width=0.30,
    net_widths={
        "USB_DP_RAW": 0.20, "USB_DM_RAW": 0.20, "CC1": 0.20, "CC2": 0.20,
        "USB_DP": 0.20, "USB_DM": 0.20, "VBUS": 0.25,
        "CHG_STDBY": 0.20, "CHG_STAT": 0.20, "USER_BTN": 0.20, "MCU_RST": 0.20,
    },
    priority_nets=[
        "CHG_PROG", "CC1", "CC2", "VBUS", "USB_DM", "USB_DP",
        "CHG_STAT", "I2C_SCL", "I2C_SDA",
        "SOLAR_IN", "VIN_CHG", "BAT_RAW", "VBAT", "+3V3", "VCC_GPS",
    ],
)
print("Failed GND vias:", failed_gnd)
print("Failed signal/power routes:", failed_nets)

# GCT USB4105-GF-A J1: pour-only keepouts around the two NPTH locating pegs so the B.Cu GND
# pour stays >= 0.25 mm from the peg holes (48-gon radius corrected for inscribed edges).
_peg_r = (0.325 + 0.25) / math.cos(math.pi / 48) + 0.01
for _i, _pd in enumerate([pd for pd in j1_fp.Pads() if pd.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH], 1):
    _z = pcbnew.ZONE(board)
    _z.SetIsRuleArea(True)
    _z.SetZoneName(f"J1_PEG_POUR_KEEPOUT_{_i}")
    _ls = pcbnew.LSET(); _ls.AddLayer(pcbnew.F_Cu); _ls.AddLayer(pcbnew.B_Cu)
    _z.SetLayerSet(_ls)
    _z.SetDoNotAllowTracks(False)
    _z.SetDoNotAllowVias(False)
    _z.SetDoNotAllowPads(False)
    _z.SetDoNotAllowCopperPour(True)
    _z.SetDoNotAllowFootprints(False)
    _ol = _z.Outline(); _ol.NewOutline()
    for _k in range(48):
        _a = 2.0 * math.pi * _k / 48
        _ol.Append(int(_pd.GetPosition().x + mm(_peg_r) * math.cos(_a)), int(_pd.GetPosition().y + mm(_peg_r) * math.sin(_a)))
    board.Add(_z)

# === 11. SOLID GND POUR ON B.Cu (respects BLE & H1-H4 RULE_AREA keepouts automatically!) ===
z = pcbnew.ZONE(board)
z.SetNet(nets["GND"])
z.SetLayer(pcbnew.B_Cu)
z.SetMinThickness(mm(0.20))
z.SetThermalReliefGap(mm(0.25))
z.SetThermalReliefSpokeWidth(mm(0.30))
z.SetLocalClearance(mm(0.20))
poly_pts = [
    (0.5, 0.5), (W - 0.5, 0.5), (W - 0.5, H - 0.5),
    (38.5, H - 0.5), (38.5, 41.0), (19.5, 41.0), (19.5, H - 0.5),
    (0.5, H - 0.5),
]
ol = z.Outline()
ol.NewOutline()
for px, py in poly_pts:
    ol.Append(bpt(px, py))
board.Add(z)

filler = pcbnew.ZONE_FILLER(board)
filler.Fill(board.Zones())

# === 11b. CLEANUP DUPLICATE / OVERLAPPING SEGMENTS & SINGLE-LAYER VIAS ===
rem_t, rem_v = cleanup_tracks_and_vias(board)
print(f"Cleanup: merged/removed {rem_t} duplicate/overlapping track segments, {rem_v} single-layer vias")
filler.Fill(board.Zones())

# === 12. PROMINENT NATURKLUBBEN LEAF VECTOR ARTWORK + BRANDING ===
def cubic(p0, p1, p2, p3, n=20):
    pts = []
    for i in range(n + 1):
        t = i / n
        mt = 1.0 - t
        x = mt**3*p0[0] + 3*mt**2*t*p1[0] + 3*mt*t**2*p2[0] + t**3*p3[0]
        y = mt**3*p0[1] + 3*mt**2*t*p1[1] + 3*mt*t**2*p2[1] + t**3*p3[1]
        pts.append((x, y))
    return pts

leaf_outline = (
    cubic((50, 10), (74, 19), (86, 38), (81, 59), 18)
    + cubic((81, 59), (76.5, 80), (58, 92), (50, 92), 14)[1:]
    + cubic((50, 92), (42, 92), (23.5, 80), (19, 59), 14)[1:]
    + cubic((19, 59), (14, 38), (26, 19), (50, 10), 18)[1:]
)
vein_mid = [(50, 18), (50, 80)]
vein_l = cubic((50, 39), (43.5, 43), (39, 47.5), (36.5, 54), 12)
vein_r = cubic((50, 56), (56.5, 59), (62, 63.5), (65.5, 69), 12)

def draw_leaf_outline(cx, cy, size_mm, layer, stroke_w=0.25, mirror_x=False):
    scale = size_mm / 100.0
    def tx(sx, sy):
        dx = (sx - 50.0) * scale * (-1.0 if mirror_x else 1.0)
        dy = (50.0 - sy) * scale
        return bpt(cx + dx, cy + dy)
    for curve in [leaf_outline, vein_mid, vein_l, vein_r]:
        for a, b in zip(curve[:-1], curve[1:]):
            s = pcbnew.PCB_SHAPE(board)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetLayer(layer)
            s.SetWidth(mm(stroke_w))
            s.SetStart(tx(*a))
            s.SetEnd(tx(*b))
            board.Add(s)

def add_silk_text(txt, ux, uy, size=1.0, layer=pcbnew.F_SilkS, mirror=False, thick=None):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(txt)
    t.SetLayer(layer)
    t.SetPosition(bpt(ux, uy))
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(thick if thick else max(0.18, size * 0.18)))
    if mirror:
        t.SetMirrored(True)
    board.Add(t)

# FRONT (F.SilkS): Naturklubben leaf badge + branding + v2 revision + labels
draw_leaf_outline(29.0, 24.5, 11.5, pcbnew.F_SilkS, stroke_w=0.35)
add_silk_text("NATURKLUBBEN", 29.0, 49.6, size=1.25, layer=pcbnew.F_SilkS, thick=0.24)
add_silk_text("EU868 MESHCORE v2", 59.5, 49.2, size=1.0, layer=pcbnew.F_SilkS, thick=0.20)
add_silk_text("BLE KEEPOUT", 29.0, 45.0, size=0.85, layer=pcbnew.F_SilkS)
add_silk_text("SOLAR 5-6V + -", 11.5, 49.2, size=0.85, layer=pcbnew.F_SilkS)
add_silk_text("BAT + -", 11.5, 2.0, size=0.85, layer=pcbnew.F_SilkS)
add_silk_text("OLED", 43.0, 49.8, size=0.85, layer=pcbnew.F_SilkS)
add_silk_text("GPS", 45.5, 16.5, size=0.85, layer=pcbnew.F_SilkS)
add_silk_text("USER", 66.0, 15.0, size=0.85, layer=pcbnew.F_SilkS)
add_silk_text("RST", 58.0, 19.5, size=0.85, layer=pcbnew.F_SilkS)
add_silk_text("BZ", 71.0, 30.2, size=0.85, layer=pcbnew.F_SilkS)

# BACK (B.SilkS): Prominent Naturklubben leaf + branding + v2 revision
draw_leaf_outline(56.0, 32.5, 25.0, pcbnew.B_SilkS, stroke_w=0.65, mirror_x=True)
draw_leaf_outline(56.0, 32.5, 21.5, pcbnew.B_SilkS, stroke_w=0.30, mirror_x=True)
add_silk_text("NATURKLUBBEN", 56.0, 17.5, size=2.1, layer=pcbnew.B_SilkS, mirror=True, thick=0.40)
add_silk_text("EU868 MESHCORE v2", 56.0, 9.2, size=1.15, layer=pcbnew.B_SilkS, mirror=True, thick=0.22)
add_silk_text("nRF52840 + SX1262", 56.0, 6.2, size=0.95, layer=pcbnew.B_SilkS, mirror=True, thick=0.18)

pcbnew.SaveBoard(str(PCB_PATH), board)

# Patch .kicad_pro AFTER SaveBoard so Default netclass & board rules stay >= 0.20 mm
pro = json.loads(PRO_PATH.read_text(encoding="utf-8")) if PRO_PATH.exists() else {}
pro.setdefault("meta", {"filename": "naturklubben_meshcore_v2.kicad_pro", "version": 1})
pro.setdefault("board", {}).setdefault("design_settings", {})["rules"] = {
    "min_clearance": 0.2,
    "min_track_width": 0.2,
    "min_copper_edge_clearance": 0.3,
    "min_hole_clearance": 0.19,  # GCT USB4105 peg-to-GND-pad gap is 0.194 mm inside J1; dru keeps 0.20/0.25 elsewhere
    "min_hole_to_hole": 0.25,
    "min_via_diameter": 0.6,
    "min_via_annular_width": 0.125,
    "min_through_hole_diameter": 0.3,
    "min_silk_clearance": 0.1,
}
pro.setdefault("net_settings", {})["classes"] = [
    {
        "name": "Default",
        "clearance": 0.2,
        "track_width": 0.2,
        "via_diameter": 0.6,
        "via_drill": 0.3,
        "diff_pair_width": 0.2,
        "diff_pair_gap": 0.25,
    }
]
PRO_PATH.write_text(json.dumps(pro, indent=2) + "\n", encoding="utf-8")
print(f"Saved {PCB_PATH} ({W} x {H} mm)")
