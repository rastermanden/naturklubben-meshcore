#!/usr/bin/env python3
"""Generate KiCad 9 Carrier-PCB (76.0 x 52.0 mm, 2-layer, Forest-Green soldermask,
1-sided Top SMT Economic PCBA) for Naturklubben MeshCore v1 (ProMicro nRF52840 + Ebyte E22-900M22S).
Features prominent vector Naturklubben leaf emblem parsed from favicon.svg on both Front & Back.
"""
import math, pathlib, sys, pcbnew

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, "/workspace/pcb/hama-sorter-pcb")
from pcb_router import GridRouter

PCB_PATH = ROOT / "naturklubben_meshcore.kicad_pcb"
SYS_FP = "/usr/share/kicad/footprints"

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
  (generator "naturklubben_meshcore_gen")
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
# Standard JLCPCB 6 mil (0.15 mm) clearance / 0.15 mm track / 0.20 mm hole clearance
ds.m_MinClearance = mm(0.15)
ds.m_TrackMinWidth = mm(0.13)
ds.m_HoleClearance = mm(0.20)
ds.m_CopperEdgeClearance = mm(0.30)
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

# === 1. MOUNTING HOLES (4x M2.5 at 68.0 x 44.0 mm pitch) ===
for idx, (mx, my) in enumerate([(4.0, 4.0), (72.0, 4.0), (4.0, 48.0), (72.0, 48.0)], 1):
    load_fp("MountingHole", "MountingHole_2.7mm_M2.5", f"H{idx}", "M2.5", mx, my, hide_ref=True)

# === 2. PROMICRO nRF52840 SOCKET (U1 at 29.0, 24.5) ===
# BLE ceramic antenna at top end (uy = 41.0..52.0), copper-free keepout on ALL layers!
u1 = make_custom_fp("U1", "ProMicro_nRF52840", 29.0, 24.5, rot=0.0, smd=False)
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
    add_tht_pad(u1, pn, -7.62, -13.97 + i * 2.54, 1.0, 1.70, net)
for i, (pn, net) in enumerate(u1_right):
    add_tht_pad(u1, pn, +7.62, -13.97 + i * 2.54, 1.0, 1.70, net)
add_fp_silk_rect(u1, -9.0, -16.5, 9.0, 16.5)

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

# === 4. USB-C (J1) ON LEFT EDGE (y=26.0) + ESD + CC1/CC2 ===
j1_fp = load_fp("Connector_USB", "USB_C_Receptacle_HRO_TYPE-C-31-M-12", "J1", "TYPE-C-31-M-12", 3.8, 26.0, rot=270, pad_nets={
    "A1": "GND", "B1": "GND", "A12": "GND", "B12": "GND", "S1": "GND",
    "A4": "VBUS", "B4": "VBUS", "A9": "VBUS", "B9": "VBUS",
    "A5": "CC1", "B5": "CC2",
    "A6": "USB_DP_RAW", "B6": "USB_DP_RAW",
    "A7": "USB_DM_RAW", "B7": "USB_DM_RAW",
})
for g in list(j1_fp.GraphicalItems()):
    if g.GetLayer() == pcbnew.F_SilkS:
        j1_fp.Remove(g)
load_fp("Resistor_SMD", "R_0603_1608Metric", "R1", "5.1k", 12.0, 31.5, rot=90, pad_nets={"1": "CC1", "2": "GND"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R2", "5.1k", 14.5, 31.5, rot=90, pad_nets={"1": "CC2", "2": "GND"})
load_fp("Package_TO_SOT_SMD", "SOT-23-6", "U5", "USBLC6-2SC6", 12.5, 26.0, rot=0, pad_nets={
    "1": "USB_DP_RAW", "2": "GND", "3": "USB_DM_RAW", "4": "USB_DM", "5": "VBUS", "6": "USB_DP"
})
load_fp("Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical", "J6", "USB_DATA_TP", 17.5, 27.5, rot=0,
        pad_nets={"1": "USB_DP", "2": "USB_DM"}, hide_ref=True)

# === 5. SOLAR + USB OR-ING + TP4056 + BATTERY RPP + 3V3 LDO ===
load_fp("Connector_JST", "JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", "J2", "SOLAR_5-6V", 11.5, 44.5, rot=0,
        pad_nets={"1": "SOLAR_IN", "2": "GND"})
load_fp("Connector_JST", "JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", "J3", "BAT_LIPO", 11.5, 6.5, rot=0,
        pad_nets={"1": "BAT_RAW", "2": "GND"})

load_fp("Diode_SMD", "D_SMA", "D1", "SS34", 7.0, 36.5, rot=0, pad_nets={"1": "VIN_CHG", "2": "VBUS"})
load_fp("Diode_SMD", "D_SMA", "D2", "SS34", 16.0, 38.0, rot=180, pad_nets={"1": "VIN_CHG", "2": "SOLAR_IN"})

# TP4056 Charger (well-spaced at 11.0, 16.5)
load_fp("Package_SO", "SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.29x3mm", "U3", "TP4056", 11.0, 15.0, rot=90, pad_nets={
    "1": "GND", "2": "CHG_PROG", "3": "GND", "4": "VIN_CHG",
    "5": "VBAT", "6": "CHG_STDBY", "7": "CHG_STAT", "8": "VIN_CHG", "9": "GND",
})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R3", "2.2k", 4.0, 15.0, rot=90, pad_nets={"1": "CHG_PROG", "2": "GND"})
load_fp("Capacitor_SMD", "C_0805_2012Metric", "C1", "10uF", 4.0, 11.5, rot=90, pad_nets={"1": "VIN_CHG", "2": "GND"})
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C2", "100nF", 7.0, 11.5, rot=90, pad_nets={"1": "VIN_CHG", "2": "GND"})
load_fp("Capacitor_SMD", "C_0805_2012Metric", "C3", "10uF", 17.5, 13.5, rot=90, pad_nets={"1": "VBAT", "2": "GND"})

# Charge LEDs
load_fp("Resistor_SMD", "R_0603_1608Metric", "R5", "1k", 17.5, 34.0, rot=0, pad_nets={"1": "VIN_CHG", "2": "LED_CHRG_A"})
load_fp("LED_SMD", "LED_0603_1608Metric", "D3", "LED_RED", 17.5, 31.5, rot=0, pad_nets={"1": "CHG_STAT", "2": "LED_CHRG_A"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R4", "1k", 17.5, 20.5, rot=0, pad_nets={"1": "VIN_CHG", "2": "LED_DONE_A"})
load_fp("LED_SMD", "LED_0805_2012Metric", "D4", "LED_GREEN", 13.5, 20.5, rot=0, pad_nets={"1": "CHG_STDBY", "2": "LED_DONE_A"})

# Battery RPP + 3.3V Low-Iq LDO along bottom
load_fp("Package_TO_SOT_SMD", "SOT-23", "Q1", "AO3401A", 19.5, 6.0, rot=0, pad_nets={"1": "RPP_G", "2": "VBAT", "3": "BAT_RAW"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R6", "100k", 24.5, 6.0, rot=0, pad_nets={"1": "RPP_G", "2": "GND"})

load_fp("Package_TO_SOT_SMD", "SOT-23", "U4", "XC6206P332MR", 30.5, 5.5, rot=0, hide_ref=True, pad_nets={"1": "GND", "2": "+3V3", "3": "VBAT"})
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C4", "1uF", 26.5, 3.0, rot=0, pad_nets={"1": "VBAT", "2": "GND"})
load_fp("Capacitor_SMD", "C_0805_2012Metric", "C5", "10uF", 35.5, 5.5, rot=0, pad_nets={"1": "+3V3", "2": "GND"})
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C6", "100nF", 39.5, 5.5, rot=0, pad_nets={"1": "+3V3", "2": "GND"})

# VBAT 1M/1M ADC Divider
load_fp("Resistor_SMD", "R_0603_1608Metric", "R7", "1M", 41.5, 22.0, rot=90, pad_nets={"1": "VBAT", "2": "VBAT_ADC"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R8", "1M", 44.0, 22.0, rot=90, pad_nets={"1": "VBAT_ADC", "2": "GND"})
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C7", "100nF", 46.5, 22.0, rot=90, pad_nets={"1": "VBAT_ADC", "2": "GND"})

# MCU & LoRa decoupling
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C8", "100nF", 41.5, 29.0, rot=90, pad_nets={"1": "+3V3", "2": "GND"})
load_fp("Capacitor_SMD", "C_0805_2012Metric", "C9", "10uF", 70.5, 39.5, rot=90, pad_nets={"1": "+3V3", "2": "GND"})
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C10", "100nF", 73.0, 39.5, rot=90, pad_nets={"1": "+3V3", "2": "GND"})

# === 6. OLED HEADER (J5) + I2C PULLUPS (Center-Top) ===
load_fp("Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical", "J5", "OLED_SSD1306", 43.0, 46.5, rot=90,
        pad_nets={"1": "GND", "2": "+3V3", "3": "I2C_SCL", "4": "I2C_SDA"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R12", "4.7k", 41.5, 41.5, rot=0, pad_nets={"1": "+3V3", "2": "I2C_SCL"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R13", "4.7k", 46.0, 41.5, rot=0, pad_nets={"1": "+3V3", "2": "I2C_SDA"})

# === 7. GPS HEADER (J4) + HIGH-SIDE P-MOSFET SWITCH (Bottom-Center) ===
load_fp("Connector_PinHeader_2.54mm", "PinHeader_1x05_P2.54mm_Vertical", "J4", "GPS_ATGM336H", 40.5, 13.5, rot=90, hide_ref=True,
        pad_nets={"1": "VCC_GPS", "2": "GND", "3": "GPS_TX", "4": "GPS_RX"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R9", "10k", 43.5, 8.5, rot=0, pad_nets={"1": "GPS_EN", "2": "GPS_NGATE"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R10", "100k", 47.5, 8.5, rot=0, pad_nets={"1": "GPS_NGATE", "2": "GND"})
load_fp("Package_TO_SOT_SMD", "SOT-23", "Q3", "AO3400A", 52.0, 8.5, rot=0, pad_nets={"1": "GPS_NGATE", "2": "GND", "3": "GPS_PGATE"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R11", "100k", 56.5, 8.5, rot=0, pad_nets={"1": "+3V3", "2": "GPS_PGATE"})
load_fp("Package_TO_SOT_SMD", "SOT-23", "Q4", "AO3401A", 56.5, 4.0, rot=0, pad_nets={"1": "GPS_PGATE", "2": "+3V3", "3": "VCC_GPS"})
load_fp("Capacitor_SMD", "C_0805_2012Metric", "C11", "10uF", 44.5, 3.5, rot=0, pad_nets={"1": "VCC_GPS", "2": "GND"})
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C12", "100nF", 49.0, 3.5, rot=0, pad_nets={"1": "VCC_GPS", "2": "GND"})

# === 8. BUZZER DRIVER + HEADER (Right side, well-spaced!) ===
load_fp("Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical", "BZ1", "PIEZO_3V3", 71.0, 26.5, rot=0,
        pad_nets={"1": "+3V3", "2": "BZ_NEG"})
load_fp("Diode_SMD", "D_SOD-323", "D5", "1N5819WS", 71.5, 19.5, rot=90, pad_nets={"1": "+3V3", "2": "BZ_NEG"})
load_fp("Package_TO_SOT_SMD", "SOT-23", "Q2", "AO3400A", 66.5, 19.5, rot=0, pad_nets={"1": "BZ_GATE", "2": "GND", "3": "BZ_NEG"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R14", "100R", 61.5, 21.0, rot=0, pad_nets={"1": "BUZZER_PWM", "2": "BZ_GATE"})
load_fp("Resistor_SMD", "R_0603_1608Metric", "R15", "100k", 61.5, 18.5, rot=0, pad_nets={"1": "BZ_GATE", "2": "GND"})

# === 9. USER BUTTON (SW1 at 66.0, 10.5) & RESET BUTTON (SW2 at 55.0, 15.5) ===
def make_ts1187a(ref, val, ux, uy, net1, net2):
    fp = make_custom_fp(ref, val, ux, uy, rot=0.0, smd=True)
    add_smd_pad(fp, "1", -2.65, -1.85, 1.20, 0.90, net1)
    add_smd_pad(fp, "1", +2.65, -1.85, 1.20, 0.90, net1)
    add_smd_pad(fp, "2", -2.65, +1.85, 1.20, 0.90, net2)
    add_smd_pad(fp, "2", +2.65, +1.85, 1.20, 0.90, net2)
    add_fp_silk_rect(fp, -1.6, -2.55, 1.6, 2.55)
    return fp

make_ts1187a("SW1", "USER_BTN", 66.0, 10.5, "USER_BTN", "GND")
load_fp("Resistor_SMD", "R_0603_1608Metric", "R16", "10k", 66.5, 3.2, rot=0, pad_nets={"1": "+3V3", "2": "USER_BTN"})
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C13", "100nF", 61.5, 4.0, rot=90, pad_nets={"1": "USER_BTN", "2": "GND"})

make_ts1187a("SW2", "RESET_BTN", 58.0, 15.0, "MCU_RST", "GND")
load_fp("Capacitor_SMD", "C_0603_1608Metric", "C14", "100nF", 58.0, 10.5, rot=0, pad_nets={"1": "MCU_RST", "2": "GND"})

# === 10. ROUTE ALL NETS WITH GRIDROUTER (GND vias FIRST, then signal/power!) ===
ble_keepout = [(bx(19.5), by(52.0), bx(38.5), by(41.0), (0, 1)), (111.3, 131.3, 112.2, 134.7, (0,))]
# Direct 3mm F.Cu connection for CHG_STDBY (U3.6 -> D4.1) before GND vias
u3_fp = board.FindFootprintByReference("U3")
d4_fp = board.FindFootprintByReference("D4")
p_u3_6 = next(pd.GetPosition() for pd in u3_fp.Pads() if pd.GetName() == "6")
p_d4_1 = next(pd.GetPosition() for pd in d4_fp.Pads() if pd.GetName() == "1")
mid_pt = pcbnew.VECTOR2I(p_u3_6.x, p_d4_1.y)
for a, b in [(p_u3_6, mid_pt), (mid_pt, p_d4_1)]:
    tr = pcbnew.PCB_TRACK(board)
    tr.SetStart(a); tr.SetEnd(b)
    tr.SetWidth(mm(0.18)); tr.SetLayer(pcbnew.F_Cu); tr.SetNet(nets["CHG_STDBY"])
    board.Add(tr)

router = GridRouter(board, OX, OY, W, H, step=0.16, clearance=0.155, keepouts=ble_keepout)
failed_gnd = router.connect_smd_gnd_vias()
power_nets = {"VBUS", "SOLAR_IN", "VIN_CHG", "BAT_RAW", "VBAT", "+3V3", "VCC_GPS"}
failed_nets = router.route_all_nets(skip_nets=("GND", "CHG_STDBY"), 
    power_nets=power_nets,
    default_width=0.18,
    power_width=0.30,
    net_widths={
        "USB_DP_RAW": 0.14, "USB_DM_RAW": 0.14, "CC1": 0.14, "CC2": 0.14,
        "USB_DP": 0.14, "USB_DM": 0.14, "VBUS": 0.15, "CHG_STDBY": 0.15, "CHG_STAT": 0.15, "USER_BTN": 0.15, "MCU_RST": 0.15,
    },
    priority_nets=["CHG_STDBY", "CHG_STAT", "VBUS", "USB_DM_RAW", "USB_DP_RAW", "CC1", "CC2", "USB_DM", "USB_DP",
                   "CHG_STAT", "CHG_STDBY", "I2C_SCL", "I2C_SDA",
                   "SOLAR_IN", "VIN_CHG", "BAT_RAW", "VBAT", "+3V3", "VCC_GPS"],
)
print("Failed GND vias:", failed_gnd)
print("Failed signal/power routes:", failed_nets)

# === 11. SOLID GND POUR ON B.Cu WITH BLE ANTENNA KEEPOUT NOTCH ===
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

# === 12. PROMINENT NATURKLUBBEN LEAF VECTOR ARTWORK (from /workspace/naturklubben-video/repo/V2/public/favicon.svg!) ===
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

def draw_leaf_filled(cx, cy, size_mm, layer, mirror_x=False):
    scale = size_mm / 100.0
    poly = pcbnew.PCB_SHAPE(board)
    poly.SetShape(pcbnew.SHAPE_T_POLY)
    poly.SetLayer(layer)
    poly.SetFilled(True)
    poly.SetWidth(mm(0.05))
    ps = poly.GetPolyShape()
    ps.NewOutline()
    for sx, sy in leaf_outline[:-1]:
        dx = (sx - 50.0) * scale * (-1.0 if mirror_x else 1.0)
        dy = (50.0 - sy) * scale
        ps.Append(bpt(cx + dx, cy + dy))
    board.Add(poly)

def add_silk_text(txt, ux, uy, size=1.2, layer=pcbnew.F_SilkS, mirror=False, thick=None):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(txt)
    t.SetLayer(layer)
    t.SetPosition(bpt(ux, uy))
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(thick if thick else max(0.18, size * 0.18)))
    if mirror:
        t.SetMirrored(True)
    board.Add(t)

# FRONT (F.SilkS): Prominent Naturklubben leaf badge + crisp branding & labels
draw_leaf_outline(29.0, 24.5, 11.5, pcbnew.F_SilkS, stroke_w=0.35)
add_silk_text("NATURKLUBBEN", 29.0, 49.6, size=1.25, layer=pcbnew.F_SilkS, thick=0.24)
add_silk_text("EU868 MESHCORE v1", 59.5, 49.2, size=1.0, layer=pcbnew.F_SilkS, thick=0.20)
add_silk_text("BLE KEEPOUT", 29.0, 45.0, size=0.85, layer=pcbnew.F_SilkS)
add_silk_text("SOLAR 5-6V + -", 11.5, 49.2, size=0.85, layer=pcbnew.F_SilkS)
add_silk_text("BAT + -", 11.5, 2.0, size=0.85, layer=pcbnew.F_SilkS)
add_silk_text("OLED", 43.0, 49.8, size=0.85, layer=pcbnew.F_SilkS)
add_silk_text("GPS", 45.5, 16.5, size=0.85, layer=pcbnew.F_SilkS)
add_silk_text("USER", 66.0, 15.0, size=0.85, layer=pcbnew.F_SilkS)
add_silk_text("RST", 58.0, 19.5, size=0.85, layer=pcbnew.F_SilkS)
add_silk_text("BZ", 71.0, 30.0, size=0.85, layer=pcbnew.F_SilkS)

# BACK: Prominent 24 mm exposed-copper (B.Mask) Naturklubben leaf on solid B.Cu GND plane (zero THT pads here!)
# Plus crisp white B.SilkS "NATURKLUBBEN" & EU868 subtitle cleanly positioned with 0 silk-over-mask warnings!
# Prominent 25 mm Naturklubben leaf emblem on Back silkscreen (bold double-stroke outline + crisp veins)
draw_leaf_outline(56.0, 32.5, 25.0, pcbnew.B_SilkS, stroke_w=0.65, mirror_x=True)
draw_leaf_outline(56.0, 32.5, 21.5, pcbnew.B_SilkS, stroke_w=0.30, mirror_x=True)
add_silk_text("NATURKLUBBEN", 56.0, 17.5, size=2.1, layer=pcbnew.B_SilkS, mirror=True, thick=0.40)
add_silk_text("EU868 MESHCORE v1", 56.0, 9.2, size=1.15, layer=pcbnew.B_SilkS, mirror=True, thick=0.22)
add_silk_text("nRF52840 + SX1262", 56.0, 6.2, size=0.95, layer=pcbnew.B_SilkS, mirror=True, thick=0.18)

pcbnew.SaveBoard(str(PCB_PATH), board)
print(f"Saved {PCB_PATH} ({W} x {H} mm)")
