# Naturklubben MeshCore v1 (ORDERED, JLCPCB W2026122006260315) – pre-order checks, report only

Board: `pcb/naturklubben_meshcore.kicad_pcb` (main = ordered commit 102ba0d; fab sha256 matches docs/orders/W2026122006260315.md).
Inspired by Michael W., "14 things to ask your AI agent before you order the PCB": https://x.com/Michaelskywal/status/2136121216729510228
Run: `python3 scripts/preorder_checks.py pcb/naturklubben_meshcore.kicad_pcb --bom pcb/fab/bom.csv`. Design-rule log: docs/design-rules-log.md.
The board is already ordered: findings are for the next revision only. No ordered file (pcb/, fab/, cad/) was changed.

| # | Check | Result |
|---|---|---|
| 1 | Same-net copper gap < 0.09 mm | **PASS**: 0 gaps; smallest 0.171 mm (+3V3 B.Cu) |
| 2 | Body < 2.5 mm from Edge.Cuts | **PASS**: no non-excluded body < 2.5 mm (J1 USB-C 0.1 excluded as edge connector; Q4 courtyard 2.27) |
| 3 | Mounting hardware keepout | **PASS**: H1–H4 M2.5, only GND under head/washer/standoff; nearest non-GND USER_BTN via at 3.78 mm from H2 |
| 4 | Leftover copper | **WARN**: 0 dangling ends; 48 duplicate segments in 39 groups (+3V3, VIN_CHG, VBAT, USER_BTN...); 16 overlapping segments (longest VBUS F.Cu 2.88 mm); 2 GND vias connected on only one layer at (107.84, 121.28) and (107.84, 130.72) |
| 5 | Design-rule change log | **WARN**: Default net class clearance 0.15 / track 0.18 mm; min track 0.13; tracks 0.14–0.18 mm. Below the 0.20 mm baseline |
| 6 | Thermal / tombstone | **WARN**: 22 of 25 0402/0603 passives flagged, mostly GND pads with an open via-in-pad to the B.Cu plane; worst R7 (ratio 22) |
| 7 | Polarity / orientation | **WARN**: no silk polarity mark on J1 USB-C, J4 GPS, J5 OLED, J6 USB test pads, U1 ProMicro nRF52840 and U2 E22-900M22S (socket/hand-fit modules). J2 solar and J3 LiPo have "+ -" silk. Diodes, transistors, U3–U5 have marks. CPL rotation/position matches all placed parts |

## Chip consolidation / DNP ideas
- TP4056 charger + XC6206 LDO could become one charger with power path, but not worth changing for v1. DNP: none obvious.
