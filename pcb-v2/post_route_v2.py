#!/usr/bin/env python3
"""Post-route fixes for Naturklubben MeshCore v2 after U1 (ProMicro nRF52840) was rotated 180 deg.

With U1 rotated, the BLE chip antenna (pin 12/13 end, opposite the module USB-C) faces the
BLE_ANTENNA_KEEPOUT at the top board edge. The rotation left two routing issues that this
script fixes deterministically (idempotent):
  1. VBAT_ADC: the autorouter cannot reach U1.20 (now on the left column). Add the F.Cu path
     U1.20 (121.38,131.31) -> (134.40,131.30) -> (135.60,130.10) -> (140.40,130.10) -> R7.2 side (141.44,129.12).
  2. LORA_RXEN: the via beside U1.5 (136.62,131.31) landed at (137.44,131.36), 0.17 mm hole-to-hole
     from the PTH pad. Move it to (138.00,131.36) and route its B.Cu connection above the VBAT via
     at (138.72,130.88), keeping >= 0.19 mm same-net gap to the pad.
Run after build_pcb.py and before add_fiducials_thermal_vias.py.
"""
import pathlib, pcbnew

PCB = pathlib.Path(__file__).resolve().parent / "naturklubben_meshcore_v2.kicad_pcb"

def mm(v): return pcbnew.FromMM(float(v))
def P(x, y): return pcbnew.VECTOR2I(mm(x), mm(y))
def near(p, x, y, tol=0.01): return abs(pcbnew.ToMM(p.x) - x) < tol and abs(pcbnew.ToMM(p.y) - y) < tol

b = pcbnew.LoadBoard(str(PCB))

def tracks():
    return list(b.GetTracks())

def has_seg(net, layer, x1, y1, x2, y2):
    for t in tracks():
        if t.GetClass() == "PCB_VIA" or t.GetNetname() != net or t.GetLayer() != layer:
            continue
        s, e = t.GetStart(), t.GetEnd()
        if (near(s, x1, y1) and near(e, x2, y2)) or (near(s, x2, y2) and near(e, x1, y1)):
            return True
    return False

def add_seg(net, layer, x1, y1, x2, y2, w=0.2):
    if has_seg(net, layer, x1, y1, x2, y2):
        return
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(P(x1, y1)); t.SetEnd(P(x2, y2))
    t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(b.FindNet(net))
    b.Add(t)

# 1. VBAT_ADC
adc = [(121.40, 131.30, 134.40, 131.30), (134.40, 131.30, 135.60, 130.10),
       (135.60, 130.10, 140.40, 130.10), (140.40, 130.10, 141.40, 129.10)]
for x1, y1, x2, y2 in adc:
    add_seg("VBAT_ADC", pcbnew.F_Cu, x1, y1, x2, y2)

# 2. LORA_RXEN via move + B.Cu reroute
for t in tracks():
    if t.GetNetname() != "LORA_RXEN":
        continue
    if t.GetClass() == "PCB_VIA":
        if near(t.GetPosition(), 137.44, 131.36):
            t.SetPosition(P(138.00, 131.36))
    else:
        for get, set_ in ((t.GetStart, t.SetStart), (t.GetEnd, t.SetEnd)):
            if near(get(), 137.44, 131.36):
                set_(P(138.00, 131.36))

old_b = [{(138.08, 130.08), (138.08, 130.72)}, {(137.44, 130.72), (138.00, 131.36)},
         {(137.44, 130.72), (137.44, 131.36)}, {(138.08, 130.72), (137.44, 130.72)},
         {(138.72, 130.08), (138.08, 130.08)}]
for t in tracks():
    if t.GetClass() == "PCB_VIA" or t.GetNetname() != "LORA_RXEN" or t.GetLayer() != pcbnew.B_Cu:
        continue
    s, e = t.GetStart(), t.GetEnd()
    pts = {(round(pcbnew.ToMM(s.x), 2), round(pcbnew.ToMM(s.y), 2)), (round(pcbnew.ToMM(e.x), 2), round(pcbnew.ToMM(e.y), 2))}
    if pts in old_b:
        b.Remove(t)
    elif pts == {(138.72, 121.12), (138.72, 130.08)}:
        # shorten so it ends exactly where the new path joins
        if near(s, 138.72, 130.08):
            t.SetStart(P(138.72, 129.50))
        else:
            t.SetEnd(P(138.72, 129.50))

for x1, y1, x2, y2 in [(138.00, 131.36, 138.00, 129.50), (138.00, 129.50, 138.72, 129.50)]:
    add_seg("LORA_RXEN", pcbnew.B_Cu, x1, y1, x2, y2)

pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(str(PCB), b)
print("post-route fixes applied")
