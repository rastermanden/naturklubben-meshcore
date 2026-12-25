#!/usr/bin/env python3
"""Post-route additions for Naturklubben MeshCore v2 (BoardRepo second-opinion findings, 25 Dec 2026):
  - 3 global fiducials on top (Fiducial_1mm_Mask2mm: 1 mm copper, 2 mm mask opening), asymmetric,
    >= 3 mm from the board edge, outside the BLE antenna keepout and the H1-H4 hardware keepouts.
  - U3 (TP4056 ESOP-8) exposed pad: replace the single centre thermal via with a 3 x 2 array of
    0.6/0.3 mm GND thermal vias inside the 3.0 x 2.29 mm EP. The datasheet gives no via count;
    a 3 x 3 array of 0.6 mm vias cannot fit the 2.29 mm short side with >= 0.25 mm hole spacing.
Idempotent: skips items that already exist. Does not touch the ordered v1 snapshot (pcb/, cad/).
"""
import pathlib, pcbnew

PCB = pathlib.Path(__file__).resolve().parent / "naturklubben_meshcore_v2.kicad_pcb"
FID_LIB = "/usr/share/kicad/footprints/Fiducial.pretty"
FIDUCIALS = {"FID1": (105.25, 110.75), "FID2": (171.50, 139.25), "FID3": (160.50, 105.60)}
U3_VIAS = [(x, y) for x in (110.15, 111.20, 112.25) for y in (136.25, 137.35)]

def mm(v): return pcbnew.FromMM(float(v))

board = pcbnew.LoadBoard(str(PCB))
for ref, (x, y) in FIDUCIALS.items():
    if board.FindFootprintByReference(ref):
        continue
    fp = pcbnew.FootprintLoad(FID_LIB, "Fiducial_1mm_Mask2mm")
    fp.SetReference(ref)
    fp.SetValue("Fiducial_1mm_Mask2mm")
    fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    fp.SetLayer(pcbnew.F_Cu)
    fp.SetExcludedFromBOM(True)
    fp.SetExcludedFromPosFiles(True)
    fp.SetBoardOnly(True)
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    board.Add(fp)

gnd = board.FindNet("GND")
for t in list(board.GetTracks()):
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition()
        if abs(pcbnew.ToMM(p.x) - 111.2) < 0.01 and abs(pcbnew.ToMM(p.y) - 136.8) < 0.01 and t.GetNetname() == "GND":
            board.Remove(t)
existing = {(round(pcbnew.ToMM(t.GetPosition().x), 2), round(pcbnew.ToMM(t.GetPosition().y), 2))
            for t in board.GetTracks() if t.GetClass() == "PCB_VIA"}
for x, y in U3_VIAS:
    if (round(x, 2), round(y, 2)) in existing:
        continue
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    v.SetWidth(mm(0.6))
    v.SetDrill(mm(0.3))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetNet(gnd)
    board.Add(v)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PCB), board)
for r in FIDUCIALS:
    fp = board.FindFootprintByReference(r)
    print(r, round(pcbnew.ToMM(fp.GetPosition().x), 2), round(pcbnew.ToMM(fp.GetPosition().y), 2), board.GetLayerName(fp.GetLayer()))
print("vias:", sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_VIA"))
