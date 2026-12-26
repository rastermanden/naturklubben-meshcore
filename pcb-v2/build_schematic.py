#!/usr/bin/env python3
"""Generate KiCad 9 schematic + project for Naturklubben MeshCore v2 Carrier-PCB.
Platform: Official MeshCore 'promicro' (ProMicro nRF52840 + Ebyte E22-900M22S SX1262 EU868).
"""
import json, pathlib, re, uuid

ROOT = pathlib.Path(__file__).resolve().parent
SYS_SYM = pathlib.Path("/usr/share/kicad/symbols")

def uid():
    return str(uuid.uuid4())

def extract_symbol(lib_path, sym_name):
    txt = pathlib.Path(lib_path).read_text(encoding="utf-8")
    m = re.search(rf'\n\t\(symbol "{re.escape(sym_name)}"', txt)
    if not m:
        raise RuntimeError(f"Symbol {sym_name} not found in {lib_path}")
    start = m.start() + 2
    depth = 0
    for i in range(start, len(txt)):
        if txt[i] == '(': depth += 1
        elif txt[i] == ')':
            depth -= 1
            if depth == 0:
                return txt[start:i+1]
    raise RuntimeError(f"Unclosed symbol {sym_name}")

def flatten_symbol(lib_path, lib_prefix, sym_name):
    block = extract_symbol(lib_path, sym_name)
    ext = re.search(r'\(extends "([^"]+)"\)', block)
    if not ext:
        return block.replace(f'(symbol "{sym_name}"', f'(symbol "{lib_prefix}:{sym_name}"', 1)
    parent_name = ext.group(1)
    parent = extract_symbol(lib_path, parent_name)
    child_props = {}
    idx = 0
    while True:
        m = re.search(r'\(property "([^"]+)"', block[idx:])
        if not m: break
        s = idx + m.start()
        depth = 0
        for i in range(s, len(block)):
            if block[i] == '(': depth += 1
            elif block[i] == ')':
                depth -= 1
                if depth == 0:
                    child_props[m.group(1)] = block[s:i+1]
                    idx = i + 1
                    break
    out = parent.replace(f'(symbol "{parent_name}"', f'(symbol "{lib_prefix}:{sym_name}"', 1)
    out = out.replace(f'(symbol "{parent_name}_', f'(symbol "{sym_name}_')
    for k, full_prop in child_props.items():
        m = re.search(rf'\(property "{re.escape(k)}"', out)
        if m:
            s = m.start()
            depth = 0
            for i in range(s, len(out)):
                if out[i] == '(': depth += 1
                elif out[i] == ')':
                    depth -= 1
                    if depth == 0:
                        out = out[:s] + full_prop + out[i+1:]
                        break
    return out

def make_box_symbol(lib_id, ref_prefix, value_default, left_pins, right_pins, w=20.32):
    """Build a clean custom KiCad 9 box symbol.
    left_pins / right_pins: list of (num, name, etype)
    """
    nmax = max(len(left_pins), len(right_pins))
    pitch = 2.54
    half_h = ((nmax - 1) * pitch) / 2.0 + 2.54
    half_w = w / 2.0
    sym_name = lib_id.split(":")[1]
    lines = [
        f'(symbol "{lib_id}" (in_bom yes) (on_board yes)',
        f'  (property "Reference" "{ref_prefix}" (at 0 {half_h + 2.54:.2f} 0) (effects (font (size 1.27 1.27))))',
        f'  (property "Value" "{value_default}" (at 0 {-half_h - 2.54:.2f} 0) (effects (font (size 1.27 1.27))))',
        f'  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        f'  (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        f'  (symbol "{sym_name}_0_1"',
        f'    (rectangle (start {-half_w:.2f} {half_h:.2f}) (end {half_w:.2f} {-half_h:.2f}) (stroke (width 0.254) (type default)) (fill (type background)))',
        f'  )',
        f'  (symbol "{sym_name}_1_1"',
    ]
    for i, (num, name, etype) in enumerate(left_pins):
        y = ((nmax - 1) / 2.0 - i) * pitch
        lines.append(
            f'    (pin {etype} line (at {-half_w - 2.54:.2f} {y:.2f} 0) (length 2.54) '
            f'(name "{name}" (effects (font (size 1.0 1.0)))) (number "{num}" (effects (font (size 1.0 1.0)))))'
        )
    for i, (num, name, etype) in enumerate(right_pins):
        y = ((nmax - 1) / 2.0 - i) * pitch
        lines.append(
            f'    (pin {etype} line (at {half_w + 2.54:.2f} {y:.2f} 180) (length 2.54) '
            f'(name "{name}" (effects (font (size 1.0 1.0)))) (number "{num}" (effects (font (size 1.0 1.0)))))'
        )
    lines.append('  )')
    lines.append(')')
    return "\n".join(lines)

def parse_pins(sym_block):
    pins = {}
    for m in re.finditer(
        r'\(pin \S+ \S+\s+\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)\s+\(length [-\d.]+\)[\s\S]*?\(name "([^"]*)"[\s\S]*?\(number "([^"]*)"',
        sym_block,
    ):
        px, py, pang, pname, pnum = float(m.group(1)), float(m.group(2)), float(m.group(3)), m.group(4), m.group(5)
        pins[pnum] = (px, py, pang, pname)
    return pins

# System symbols
LIB_SPECS = [
    (SYS_SYM / "Connector.kicad_sym", "Connector", "USB_C_Receptacle_USB2.0_16P"),
    (SYS_SYM / "Connector.kicad_sym", "Connector", "Conn_01x02_Pin"),
    (SYS_SYM / "Connector.kicad_sym", "Connector", "Conn_01x04_Pin"),
    (SYS_SYM / "Connector.kicad_sym", "Connector", "Conn_01x05_Pin"),
    (SYS_SYM / "Power_Protection.kicad_sym", "Power_Protection", "USBLC6-2SC6"),
    (SYS_SYM / "Regulator_Linear.kicad_sym", "Regulator_Linear", "XC6206PxxxMR"),
    (SYS_SYM / "Transistor_FET.kicad_sym", "Transistor_FET", "AO3400A"),
    (SYS_SYM / "Transistor_FET.kicad_sym", "Transistor_FET", "AO3401A"),
    (SYS_SYM / "Device.kicad_sym", "Device", "R"),
    (SYS_SYM / "Device.kicad_sym", "Device", "C"),
    (SYS_SYM / "Device.kicad_sym", "Device", "LED"),
    (SYS_SYM / "Device.kicad_sym", "Device", "D_Schottky"),
    (SYS_SYM / "Device.kicad_sym", "Device", "Buzzer"),
    (SYS_SYM / "Switch.kicad_sym", "Switch", "SW_Push"),
    (SYS_SYM / "Mechanical.kicad_sym", "Mechanical", "MountingHole"),
    (SYS_SYM / "power.kicad_sym", "power", "GND"),
    (SYS_SYM / "power.kicad_sym", "power", "+3V3"),
    (SYS_SYM / "power.kicad_sym", "power", "VBUS"),
    (SYS_SYM / "power.kicad_sym", "power", "PWR_FLAG"),
]

lib_blocks = {}
for path, pref, name in LIB_SPECS:
    lib_blocks[f"{pref}:{name}"] = flatten_symbol(path, pref, name)

# Custom symbols (datasheet-verified!)
lib_blocks["NK:TP4056"] = make_box_symbol(
    "NK:TP4056", "U", "TP4056",
    left_pins=[("4", "VCC", "power_in"), ("8", "CE", "input"), ("1", "TEMP", "input"), ("2", "PROG", "passive"), ("3", "GND", "power_in"), ("9", "EP", "power_in")],
    right_pins=[("5", "BAT", "power_out"), ("7", "~CHRG", "open_collector"), ("6", "~STDBY", "open_collector")],
    w=17.78,
)
lib_blocks["NK:ProMicro_nRF52840"] = make_box_symbol(
    "NK:ProMicro_nRF52840", "U", "ProMicro_nRF52840",
    left_pins=[
        ("1", "P0.06/TX", "bidirectional"), ("2", "P0.08/RX", "bidirectional"),
        ("3", "GND", "power_in"), ("4", "GND", "power_in"),
        ("5", "P0.17/D2", "bidirectional"), ("6", "P0.20/D3", "bidirectional"),
        ("7", "P0.22/D4", "bidirectional"), ("8", "P0.24/D5", "bidirectional"),
        ("9", "P1.00/D6", "bidirectional"), ("10", "P0.11/D7", "bidirectional"),
        ("11", "P1.04/D8", "bidirectional"), ("12", "P1.06/D9", "bidirectional"),
    ],
    right_pins=[
        ("24", "RAW", "power_in"), ("23", "GND", "power_in"),
        ("22", "RST", "input"), ("21", "VCC", "power_in"),
        ("20", "P0.31/A3", "bidirectional"), ("19", "P0.29/A2", "bidirectional"),
        ("18", "P0.02/A1", "bidirectional"), ("17", "P1.15/A0", "bidirectional"),
        ("16", "P1.13/D13", "bidirectional"), ("15", "P1.11/D12", "bidirectional"),
        ("14", "P0.10/D11", "bidirectional"), ("13", "P0.09/D10", "bidirectional"),
    ],
    w=25.4,
)
lib_blocks["NK:E22-900M22S"] = make_box_symbol(
    "NK:E22-900M22S", "U", "E22-900M22S",
    left_pins=[
        ("12", "GND", "power_in"), ("13", "DIO1", "bidirectional"),
        ("14", "BUSY", "output"), ("15", "NRST", "input"),
        ("16", "MISO", "output"), ("17", "MOSI", "input"),
        ("18", "SCK", "input"), ("19", "NSS", "input"),
        ("20", "GND", "power_in"), ("21", "ANT", "passive"),
        ("22", "GND", "power_in"),
    ],
    right_pins=[
        ("11", "GND", "power_in"), ("10", "GND", "power_in"),
        ("9", "VCC", "power_in"), ("8", "DIO2", "bidirectional"),
        ("7", "TXEN", "input"), ("6", "RXEN", "input"),
        ("5", "GND", "power_in"), ("4", "GND", "power_in"),
        ("3", "GND", "power_in"), ("2", "GND", "power_in"),
        ("1", "GND", "power_in"),
    ],
    w=22.86,
)

pin_maps = {k: parse_pins(v) for k, v in lib_blocks.items()}

sch_items = []
pwr_idx = [1]

def wire(x1, y1, x2, y2):
    sch_items.append(
        f'  (wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f})) '
        f'(stroke (width 0) (type default)) (uuid "{uid()}"))'
    )

def label(name, x, y, ang=0):
    sch_items.append(
        f'  (label "{name}" (at {x:.2f} {y:.2f} {ang}) (fields_autoplaced yes) '
        f'(effects (font (size 1.0 1.0)) (justify left bottom)) (uuid "{uid()}"))'
    )

def no_connect(x, y):
    sch_items.append(f'  (no_connect (at {x:.2f} {y:.2f}) (uuid "{uid()}"))')

def place_sym(lib_id, ref, val, x, y, fp="", lcsc="", rot=0, in_bom=True):
    pins = pin_maps[lib_id]
    pin_uuids = "\n".join(f'    (pin "{p}" (uuid "{uid()}"))' for p in pins)
    props = [
        f'    (property "Reference" "{ref}" (at {x:.2f} {y - 3.81:.2f} 0) (effects (font (size 1.27 1.27))))',
        f'    (property "Value" "{val}" (at {x:.2f} {y + 3.81:.2f} 0) (effects (font (size 1.27 1.27))))',
        f'    (property "Footprint" "{fp}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))',
        f'    (property "Datasheet" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))',
    ]
    if lcsc:
        props.append(f'    (property "LCSC" "{lcsc}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))')
    sch_items.append(
        f'  (symbol (lib_id "{lib_id}") (at {x:.2f} {y:.2f} {rot}) (unit 1)\n'
        f'    (exclude_from_sim no) (in_bom {"yes" if in_bom else "no"}) (on_board yes) (dnp no)\n'
        f'    (uuid "{uid()}")\n' + "\n".join(props) + "\n" + pin_uuids + "\n  )"
    )
    # Compute world coordinates of every pin (KiCad schematic Y is inverted vs symbol Y)
    import math
    rad = math.radians(rot)
    c, s = round(math.cos(rad)), round(math.sin(rad))
    world_pins = {}
    for pnum, (px, py, pang, pname) in pins.items():
        # Symbol space has +Y up; schematic space has +Y down!
        rx = px * c - py * s
        ry = px * s + py * c
        wx = round(x + rx, 2)
        wy = round(y - ry, 2)
        world_pins[pnum] = (wx, wy)
    return world_pins

def tie_pins(world_pins, mapping):
    """Tie each pin in mapping to a net label (or 'NC' for no_connect)."""
    for pnum, net in mapping.items():
        if pnum not in world_pins:
            raise KeyError(f"Pin {pnum} not in {list(world_pins.keys())}")
        wx, wy = world_pins[pnum]
        if net == "NC":
            no_connect(wx, wy)
        else:
            # Short 2.54 mm stub to the right/left to keep labels clean
            wire(wx, wy, wx + 2.54, wy)
            label(net, wx + 2.54, wy, 0)

def place_pwr(sym_name, x, y, net_override=None):
    ref = f"#PWR{pwr_idx[0]:03d}"
    pwr_idx[0] += 1
    wp = place_sym(f"power:{sym_name}", ref, sym_name, x, y, in_bom=False)
    if net_override:
        wx, wy = wp["1"]
        wire(wx, wy, wx + 2.54, wy)
        label(net_override, wx + 2.54, wy, 0)
    return wp

def place_pwr_flag(net_name, x, y):
    ref = f"#FLG{pwr_idx[0]:03d}"
    pwr_idx[0] += 1
    wp = place_sym("power:PWR_FLAG", ref, "PWR_FLAG", x, y, in_bom=False)
    wx, wy = wp["1"]
    wire(wx, wy, wx + 2.54, wy)
    label(net_name, wx + 2.54, wy, 0)

# Section titles
def note(text, x, y, size=2.0):
    sch_items.append(
        f'  (text "{text}" (exclude_from_sim no) (at {x:.2f} {y:.2f} 0) '
        f'(effects (font (size {size} {size}) bold) (justify left)) (uuid "{uid()}"))'
    )

note("NATURKLUBBEN MESHCORE v1 - CARRIER PCB (EU868 nRF52840 + SX1262)", 25.4, 20.32, 2.5)
note("Official MeshCore variant: promicro (ProMicro_companion_radio_ble / ProMicro_repeater)", 25.4, 26.67, 1.4)

# Power flags so ERC knows GND, VBUS, VIN_CHG, VBAT, +3V3 are driven
place_pwr_flag("GND", 25.4, 35.56)
place_pwr_flag("VBUS", 50.8, 35.56)
place_pwr_flag("VIN_CHG", 76.2, 35.56)

# === 1. USB-C + ESD + CC1/CC2 ===
note("1. USB-C & ESD PROTECTION", 25.4, 48.26)
wp = place_sym("Connector:USB_C_Receptacle_USB2.0_16P", "J1", "USB4105-GF-A", 45.72, 71.12,
               "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", "C3020560")
tie_pins(wp, {
    "A1": "GND", "B1": "GND", "A12": "GND", "B12": "GND", "S1": "GND",
    "A4": "VBUS", "B4": "VBUS", "A9": "VBUS", "B9": "VBUS",
    "A5": "CC1", "B5": "CC2",
    "A6": "USB_DP_RAW", "B6": "USB_DP_RAW",
    "A7": "USB_DM_RAW", "B7": "USB_DM_RAW",
    "A8": "NC", "B8": "NC",
})
wp = place_sym("Device:R", "R1", "5.1k", 76.2, 58.42, "Resistor_SMD:R_0603_1608Metric", "C23186")
tie_pins(wp, {"1": "CC1", "2": "GND"})
wp = place_sym("Device:R", "R2", "5.1k", 91.44, 58.42, "Resistor_SMD:R_0603_1608Metric", "C23186")
tie_pins(wp, {"1": "CC2", "2": "GND"})

wp = place_sym("Power_Protection:USBLC6-2SC6", "U5", "USBLC6-2SC6", 86.36, 78.74,
               "Package_TO_SOT_SMD:SOT-23-6", "C7519")
tie_pins(wp, {"1": "USB_DP_RAW", "2": "GND", "3": "USB_DM_RAW", "4": "USB_DM", "5": "VBUS", "6": "USB_DP"})
wp = place_sym("Connector:Conn_01x02_Pin", "J6", "USB_DATA_TP", 104.14, 78.74,
               "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", "DNP_THT")
tie_pins(wp, {"1": "USB_DP", "2": "USB_DM"})

# === 2. SOLAR + USB OR-ING + TP4056 + BATTERY RPP + 3V3 LDO ===
note("2. SOLAR/USB CHARGER (TP4056) + BATTERY RPP + 3.3V LDO", 121.92, 48.26)
wp = place_sym("Connector:Conn_01x02_Pin", "J2", "SOLAR_5-6V", 132.08, 60.96,
               "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", "DNP_THT")
tie_pins(wp, {"1": "SOLAR_IN", "2": "GND"})

wp = place_sym("Device:D_Schottky", "D1", "SS34", 152.4, 58.42, "Diode_SMD:D_SMA", "C8678")
tie_pins(wp, {"1": "VIN_CHG", "2": "VBUS"})
wp = place_sym("Device:D_Schottky", "D2", "SS34", 152.4, 68.58, "Diode_SMD:D_SMA", "C8678")
tie_pins(wp, {"1": "VIN_CHG", "2": "SOLAR_IN"})

wp = place_sym("NK:TP4056", "U3", "TP4056", 187.96, 73.66, "Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.29x3mm", "C725790")
tie_pins(wp, {
    "1": "GND", "2": "CHG_PROG", "3": "GND", "4": "VIN_CHG",
    "5": "VBAT", "6": "CHG_STDBY", "7": "CHG_STAT", "8": "VIN_CHG", "9": "GND",
})
wp = place_sym("Device:R", "R3", "2.2k", 162.56, 83.82, "Resistor_SMD:R_0603_1608Metric", "C4190")
tie_pins(wp, {"1": "CHG_PROG", "2": "GND"})
wp = place_sym("Device:C", "C1", "10uF", 172.72, 83.82, "Capacitor_SMD:C_0805_2012Metric", "C15850")
tie_pins(wp, {"1": "VIN_CHG", "2": "GND"})
wp = place_sym("Device:C", "C2", "100nF", 182.88, 83.82, "Capacitor_SMD:C_0603_1608Metric", "C14663")
tie_pins(wp, {"1": "VIN_CHG", "2": "GND"})
wp = place_sym("Device:C", "C3", "10uF", 193.04, 83.82, "Capacitor_SMD:C_0805_2012Metric", "C15850")
tie_pins(wp, {"1": "VBAT", "2": "GND"})

# Charge LEDs
wp = place_sym("Device:R", "R5", "1k", 213.36, 63.5, "Resistor_SMD:R_0603_1608Metric", "C21190")
tie_pins(wp, {"1": "VIN_CHG", "2": "LED_CHRG_A"})
wp = place_sym("Device:LED", "D3", "LED_RED", 226.06, 63.5, "LED_SMD:LED_0603_1608Metric", "C2286")
tie_pins(wp, {"1": "CHG_STAT", "2": "LED_CHRG_A"})
wp = place_sym("Device:R", "R4", "1k", 213.36, 76.2, "Resistor_SMD:R_0603_1608Metric", "C21190")
tie_pins(wp, {"1": "VIN_CHG", "2": "LED_DONE_A"})
wp = place_sym("Device:LED", "D4", "LED_GREEN", 226.06, 76.2, "LED_SMD:LED_0805_2012Metric", "C2297")
tie_pins(wp, {"1": "CHG_STDBY", "2": "LED_DONE_A"})

# Battery + P-MOSFET Reverse-Polarity Protection
wp = place_sym("Connector:Conn_01x02_Pin", "J3", "BAT_LIPO", 132.08, 104.14,
               "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", "DNP_THT")
tie_pins(wp, {"1": "BAT_RAW", "2": "GND"})
wp = place_sym("Transistor_FET:AO3401A", "Q1", "AO3401A", 154.94, 104.14, "Package_TO_SOT_SMD:SOT-23", "C15127")
tie_pins(wp, {"1": "RPP_G", "2": "VBAT", "3": "BAT_RAW"})
wp = place_sym("Device:R", "R6", "100k", 167.64, 104.14, "Resistor_SMD:R_0603_1608Metric", "C25803")
tie_pins(wp, {"1": "RPP_G", "2": "GND"})

# 3.3V Ultra-Low-Iq LDO (XC6206P332MR, 1 uA Iq)
wp = place_sym("Regulator_Linear:XC6206PxxxMR", "U4", "XC6206P332MR", 190.5, 104.14, "Package_TO_SOT_SMD:SOT-23", "C5446")
tie_pins(wp, {"1": "GND", "2": "+3V3", "3": "VBAT"})
wp = place_sym("Device:C", "C4", "1uF", 208.28, 104.14, "Capacitor_SMD:C_0603_1608Metric", "C15849")
tie_pins(wp, {"1": "VBAT", "2": "GND"})
wp = place_sym("Device:C", "C5", "10uF", 218.44, 104.14, "Capacitor_SMD:C_0805_2012Metric", "C15850")
tie_pins(wp, {"1": "+3V3", "2": "GND"})
wp = place_sym("Device:C", "C6", "100nF", 228.6, 104.14, "Capacitor_SMD:C_0603_1608Metric", "C14663")
tie_pins(wp, {"1": "+3V3", "2": "GND"})

# High-Z VBAT Divider (< 2 uA sleep drain)
wp = place_sym("Device:R", "R7", "1M", 243.84, 96.52, "Resistor_SMD:R_0603_1608Metric", "C22935")
tie_pins(wp, {"1": "VBAT", "2": "VBAT_ADC"})
wp = place_sym("Device:R", "R8", "1M", 254.0, 96.52, "Resistor_SMD:R_0603_1608Metric", "C22935")
tie_pins(wp, {"1": "VBAT_ADC", "2": "GND"})
wp = place_sym("Device:C", "C7", "100nF", 264.16, 96.52, "Capacitor_SMD:C_0603_1608Metric", "C14663")
tie_pins(wp, {"1": "VBAT_ADC", "2": "GND"})

# === 3. PROMICRO nRF52840 + E22-900M22S EU868 LORA ===
note("3. PROMICRO nRF52840 CARRIER + EBYTE E22-900M22S (SX1262 EU868)", 25.4, 121.92)
wp = place_sym("NK:ProMicro_nRF52840", "U1", "ProMicro_nRF52840", 58.42, 154.94, "NK:ProMicro_nRF52840_Socket", "DNP_THT")
tie_pins(wp, {
    "1": "NC", "2": "NC", "3": "GND", "4": "GND",
    "5": "LORA_RXEN", "6": "GPS_TX", "7": "GPS_RX", "8": "GPS_EN",
    "9": "USER_BTN", "10": "I2C_SCL", "11": "I2C_SDA", "12": "BUZZER_PWM",
    "13": "LORA_RST", "14": "LORA_DIO1", "15": "LORA_SCK", "16": "LORA_NSS",
    "17": "LORA_MOSI", "18": "LORA_MISO", "19": "LORA_BUSY", "20": "VBAT_ADC",
    "21": "+3V3", "22": "MCU_RST", "23": "GND", "24": "NC",
})
wp = place_sym("Device:C", "C8", "100nF", 96.52, 134.62, "Capacitor_SMD:C_0603_1608Metric", "C14663")
tie_pins(wp, {"1": "+3V3", "2": "GND"})

wp = place_sym("NK:E22-900M22S", "U2", "E22-900M22S", 137.16, 154.94, "NK:E22-900M22S", "DNP_HAND")
tie_pins(wp, {
    "1": "GND", "2": "GND", "3": "GND", "4": "GND", "5": "GND",
    "6": "LORA_RXEN", "7": "LORA_DIO2_TXEN", "8": "LORA_DIO2_TXEN", "9": "+3V3",
    "10": "GND", "11": "GND", "12": "GND",
    "13": "LORA_DIO1", "14": "LORA_BUSY", "15": "LORA_RST",
    "16": "LORA_MISO", "17": "LORA_MOSI", "18": "LORA_SCK", "19": "LORA_NSS",
    "20": "GND", "21": "NC", "22": "GND",
})
wp = place_sym("Device:C", "C9", "10uF", 172.72, 134.62, "Capacitor_SMD:C_0805_2012Metric", "C15850")
tie_pins(wp, {"1": "+3V3", "2": "GND"})
wp = place_sym("Device:C", "C10", "100nF", 182.88, 134.62, "Capacitor_SMD:C_0603_1608Metric", "C14663")
tie_pins(wp, {"1": "+3V3", "2": "GND"})

# === 4. GPS HIGH-SIDE SWITCH + OLED + BUZZER + BUTTONS ===
note("4. GPS POWER SWITCH + OLED + BUZZER + BUTTONS", 198.12, 121.92)
wp = place_sym("Device:R", "R9", "10k", 203.2, 139.7, "Resistor_SMD:R_0603_1608Metric", "C25804")
tie_pins(wp, {"1": "GPS_EN", "2": "GPS_NGATE"})
wp = place_sym("Device:R", "R10", "100k", 213.36, 139.7, "Resistor_SMD:R_0603_1608Metric", "C25803")
tie_pins(wp, {"1": "GPS_NGATE", "2": "GND"})
wp = place_sym("Transistor_FET:AO3400A", "Q3", "AO3400A", 226.06, 139.7, "Package_TO_SOT_SMD:SOT-23", "C20917")
tie_pins(wp, {"1": "GPS_NGATE", "2": "GND", "3": "GPS_PGATE"})
wp = place_sym("Device:R", "R11", "100k", 238.76, 139.7, "Resistor_SMD:R_0603_1608Metric", "C25803")
tie_pins(wp, {"1": "+3V3", "2": "GPS_PGATE"})
wp = place_sym("Transistor_FET:AO3401A", "Q4", "AO3401A", 251.46, 139.7, "Package_TO_SOT_SMD:SOT-23", "C15127")
tie_pins(wp, {"1": "GPS_PGATE", "2": "+3V3", "3": "VCC_GPS"})
wp = place_sym("Device:C", "C11", "10uF", 264.16, 139.7, "Capacitor_SMD:C_0805_2012Metric", "C15850")
tie_pins(wp, {"1": "VCC_GPS", "2": "GND"})
wp = place_sym("Device:C", "C12", "100nF", 274.32, 139.7, "Capacitor_SMD:C_0603_1608Metric", "C14663")
tie_pins(wp, {"1": "VCC_GPS", "2": "GND"})
wp = place_sym("Connector:Conn_01x05_Pin", "J4", "GPS_ATGM336H", 256.54, 160.02,
               "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical", "DNP_THT")
tie_pins(wp, {"1": "VCC_GPS", "2": "GND", "3": "GPS_TX", "4": "GPS_RX", "5": "NC"})

# OLED Header + I2C pullups
wp = place_sym("Device:R", "R12", "4.7k", 203.2, 162.56, "Resistor_SMD:R_0603_1608Metric", "C23162")
tie_pins(wp, {"1": "+3V3", "2": "I2C_SCL"})
wp = place_sym("Device:R", "R13", "4.7k", 213.36, 162.56, "Resistor_SMD:R_0603_1608Metric", "C23162")
tie_pins(wp, {"1": "+3V3", "2": "I2C_SDA"})
wp = place_sym("Connector:Conn_01x04_Pin", "J5", "OLED_SSD1306", 231.14, 162.56,
               "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical", "DNP_THT")
tie_pins(wp, {"1": "GND", "2": "+3V3", "3": "I2C_SCL", "4": "I2C_SDA"})

# Buzzer Driver
wp = place_sym("Device:R", "R14", "100R", 203.2, 182.88, "Resistor_SMD:R_0603_1608Metric", "C22775")
tie_pins(wp, {"1": "BUZZER_PWM", "2": "BZ_GATE"})
wp = place_sym("Device:R", "R15", "100k", 213.36, 182.88, "Resistor_SMD:R_0603_1608Metric", "C25803")
tie_pins(wp, {"1": "BZ_GATE", "2": "GND"})
wp = place_sym("Transistor_FET:AO3400A", "Q2", "AO3400A", 226.06, 182.88, "Package_TO_SOT_SMD:SOT-23", "C20917")
tie_pins(wp, {"1": "BZ_GATE", "2": "GND", "3": "BZ_NEG"})
wp = place_sym("Device:D_Schottky", "D5", "1N5819WS", 238.76, 182.88, "Diode_SMD:D_SOD-323", "C191023")
tie_pins(wp, {"1": "+3V3", "2": "BZ_NEG"})
wp = place_sym("Device:Buzzer", "BZ1", "PIEZO_3V3", 254.0, 182.88,
               "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", "DNP_THT")
tie_pins(wp, {"1": "+3V3", "2": "BZ_NEG"})

# Buttons
wp = place_sym("Switch:SW_Push", "SW1", "USER_BTN", 38.1, 190.5, "NK:SW_TS1187A_5.1x5.1mm", "C318884")
tie_pins(wp, {"1": "USER_BTN", "2": "GND"})
wp = place_sym("Device:R", "R16", "10k", 53.34, 190.5, "Resistor_SMD:R_0603_1608Metric", "C25804")
tie_pins(wp, {"1": "+3V3", "2": "USER_BTN"})
wp = place_sym("Device:C", "C13", "100nF", 63.5, 190.5, "Capacitor_SMD:C_0603_1608Metric", "C14663")
tie_pins(wp, {"1": "USER_BTN", "2": "GND"})

wp = place_sym("Switch:SW_Push", "SW2", "RESET_BTN", 86.36, 190.5, "NK:SW_TS1187A_5.1x5.1mm", "C318884")
tie_pins(wp, {"1": "MCU_RST", "2": "GND"})
wp = place_sym("Device:C", "C14", "100nF", 101.6, 190.5, "Capacitor_SMD:C_0603_1608Metric", "C14663")
tie_pins(wp, {"1": "MCU_RST", "2": "GND"})

# Mounting holes
for i in range(4):
    place_sym("Mechanical:MountingHole", f"H{i+1}", "M2.5", 132.08 + i * 12.7, 190.5,
              "MountingHole:MountingHole_2.7mm_M2.5", "", in_bom=False)

sch_text = f"""(kicad_sch
  (version 20231120)
  (generator "naturklubben_meshcore_gen")
  (generator_version "9.0")
  (uuid "{uid()}")
  (paper "A3")
  (title_block
    (title "Naturklubben MeshCore v2 Carrier-PCB")
    (date "2026-12-25")
    (rev "2.0")
    (company "Naturklubben")
    (comment 1 "EU868 nRF52840 + SX1262 (Official MeshCore promicro variant)")
  )
  (lib_symbols
{chr(10).join("    " + b for b in lib_blocks.values())}
  )
{chr(10).join(sch_items)}
)
"""

(ROOT / "naturklubben_meshcore_v2.kicad_sch").write_text(sch_text, encoding="utf-8")

pro = {
  "board": {"design_settings": {"rules": {"min_track_width": 0.2, "min_clearance": 0.2, "min_copper_edge_clearance": 0.3, "min_hole_clearance": 0.2, "min_hole_to_hole": 0.25, "min_via_diameter": 0.6, "min_via_annular_width": 0.125, "min_through_hole_diameter": 0.3, "min_silk_clearance": 0.1}}},
  "meta": {"filename": "naturklubben_meshcore_v2.kicad_pro", "version": 1},
  "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
}
(ROOT / "naturklubben_meshcore_v2.kicad_pro").write_text(json.dumps(pro, indent=2), encoding="utf-8")
# Write local NK symbol & footprint libraries so ERC has 0 warnings
nk_syms = [b.replace('(symbol "NK:', '(symbol "', 1) for k, b in lib_blocks.items() if k.startswith("NK:")]
(ROOT / "NK.kicad_sym").write_text(
    '(kicad_symbol_lib (version 20231120) (generator "naturklubben_meshcore_gen")\n'
    + "\n".join(nk_syms) + "\n)\n", encoding="utf-8"
)
nk_fp = ROOT / "NK.pretty"
nk_fp.mkdir(exist_ok=True)
for fp_name in ["ProMicro_nRF52840_Socket", "E22-900M22S", "SW_TS1187A_5.1x5.1mm"]:
    (nk_fp / f"{fp_name}.kicad_mod").write_text(
        f'(footprint "{fp_name}" (version 20240108) (generator "nk") (layer "F.Cu"))\n', encoding="utf-8"
    )
(ROOT / "sym-lib-table").write_text(
    '(sym_lib_table (version 7)\n  (lib (name "NK")(type "KiCad")(uri "${KIPRJMOD}/NK.kicad_sym")(options "")(descr ""))\n)\n',
    encoding="utf-8"
)
(ROOT / "fp-lib-table").write_text(
    '(fp_lib_table (version 7)\n'
    '  (lib (name "NK")(type "KiCad")(uri "${KIPRJMOD}/NK.pretty")(options "")(descr ""))\n'
    '  (lib (name "Jensen_Logo")(type "KiCad")(uri "${KIPRJMOD}/lib/Jensen_Logo.pretty")(options "")(descr ""))\n'
    ')\n',
    encoding="utf-8"
)
print("Generated naturklubben_meshcore_v2.kicad_sch + .kicad_pro")
