# Naturklubben MeshCore v2 — Pre-order PCB Checks & Fixes

Board: `pcb-v2/naturklubben_meshcore_v2.kicad_pcb` (new revision; ordered v1 snapshot `W2026122006260315` in `pcb/` and `cad/` is untouched and byte-identical).
Inspired by Michael W., "14 things to ask your AI agent before you order the PCB": https://x.com/Michaelskywal/status/2136121216729510228
Run: `python3 scripts/preorder_checks.py pcb-v2/naturklubben_meshcore_v2.kicad_pcb --bom pcb-v2/fab/bom.csv --log docs/design-rules-log-v2.md`.
Design-rule log: `docs/design-rules-log-v2.md`.

| # | Check | v1 (ordered) | v2 (fixed) |
|---|---|---|---|
| 1 | Same-net copper gap < 0.09 mm | PASS (min 0.171 mm) | **PASS**: 0 gaps; smallest **0.191 mm** (`VIN_CHG` B.Cu) |
| 2 | Body < 2.5 mm from Edge.Cuts | PASS (Q4 courtyard 2.27 mm) | **PASS**: 0 non-excluded bodies or courtyards < 2.5 mm (`J1` excluded as edge connector; `Q4`, `C4`, `C11`, `C12`, `C13`, `R16`, `C10` moved inward; edge MLCCs oriented parallel to edge) |
| 3 | Mounting hardware keepout | PASS (GND under H1–H4) | **PASS**: **ZERO copper** (neither non-GND nor GND) under M2.5 pan head, ISO 7089 washer (Ø6.5 mm), or hex standoff on all 4 holes `H1–H4` (`r = 3.45 mm` formal `RULE_AREA` keepout on `F.Cu` + `B.Cu`) |
| 4 | Leftover copper | WARN (48 dup, 16 overlap, 2 1-layer vias) | **PASS**: **0** dangling ends, **0** duplicate segments, **0** overlapping segments, **0** single-layer vias |
| 5 | Design-rule change log | WARN (0.15/0.18 mm; tracks 0.14–0.18 mm) | **PASS**: all rules and all tracks **≥ 0.20 mm** (`0.20 mm` clearance, `0.20 mm` signal, `0.30 mm` power, `0.60/0.30 mm` vias) |
| 6 | Thermal / tombstone | WARN (22/25 passives, open via-in-pad) | **WARN (improved)**: **0 via-in-pad** on all 25 0402/0603 passives (all GND vias offset via short 0.22 mm stubs; only `U3` thermal EP has thermal vias (3 × 2 array, see below)); 5/25 have F.Cu trace-length area ratios > 3× (normal 2-layer routing, 0.20 mm necked traces) |
| 7 | Polarity / orientation | WARN (6 missing silk marks) | **PASS**: **20/20** polarized parts have non-overlapping pin-1/cathode silk marks (`J1`, `J2`, `J3`, `J4`, `J5`, `J6`, `BZ1`, `U1`, `U2`, `U3–U5`, `D1–D5`, `Q1–Q4`); **0** CPL mismatches |

## Additional standing rules & gates satisfied in v2
- **1-sided Top SMT:** 100% of 45 SMT parts on Top (`F.Cu`) → JLCPCB Economic PCBA.
- **Formal RF keepout:** `BLE_ANTENNA_KEEPOUT` `RULE_AREA` zone on both `F.Cu` and `B.Cu`.
- **Board identity silkscreen:** `NATURKLUBBEN` + leaf logo (zero BTG text), `EU868 MESHCORE v2` on Top & Bottom, and Martin's **Jensen raster-J logo** (`Jensen_Logo_6mm`, board-only, excluded from BOM/CPL) on Top silkscreen.
- **KiCad 9 ERC & DRC:** **0 ERC errors/warnings**, **0 DRC violations**, **0 unconnected pads**.
- **Interface-contract gate (§3.7):** `hardware/interfaces.yaml` + `scripts/verify_interfaces.py` (9 connectors/modules, 63 pinned signals verified against schematic netlist).
- **PCB ↔ enclosure fit gate (§3.6):** `mechanical/fit/verify_fit.py` (100% drop-in compatible with both Companion and Solar Repeater v1 enclosures: `76.0 × 52.0 mm`, `H1–H4` at `±34.0 / ±22.0 mm`, `J1` USB-C & `SW1` plunger aligned `0.00 mm`).

## BoardRepo second-opinion findings fixed in v2 (25 Dec 2026)
- **3 global fiducials on top** (`FID1` 105.25/110.75, `FID2` 171.50/139.25, `FID3` 160.50/105.60 mm board coords): `Fiducial_1mm_Mask2mm` (1 mm copper, 2 mm mask opening), asymmetric, centres 4.5–5.6 mm from the board edge, outside the BLE antenna keepout and the H1–H4 hardware keepouts, nearest body ≥ 1.8 mm. Board-only, excluded from BOM/CPL. Script: `pcb-v2/add_fiducials_thermal_vias.py`.
- **U3 TP4056 exposed pad:** the single centre thermal via is replaced by a **3 × 2 array** of 0.6/0.3 mm GND vias inside the 3.0 × 2.29 mm EP, connecting to the B.Cu GND pour. The TP4056 datasheet only says to solder the EP to ground copper and gives no via count; a 3 × 3 array of 0.6 mm vias cannot fit the 2.29 mm short side, so 6 vias is the practical maximum.
- All parts remain on top (F.Cu). Jensen raster-J logo and `EU868 MESHCORE v2` are on the top silkscreen.

## Multi-model review fixes (25 Dec 2026)
- **BLE antenna keepout was at the USB-C end of U1.** On the ProMicro nRF52840 / nice!nano the chip antenna is at the end opposite USB-C (pin 12/13 end). In v1 and the first v2 the keepout sat at the USB-C end (top edge), and the real antenna end (bottom) had U4, C4, C5, Q1, R6 and B.Cu tracks under it. Fix: **U1 rotated 180°** in its socket position, so the antenna end now faces the existing copper-free keepout at the top edge. Outline, holes, J1 and SW1 are unchanged, so the v1 enclosures still fit. Consequence: the ProMicro USB-C connector now points toward the bottom edge (J3 battery side). `scripts/verify_layout_rules.py` now checks the antenna end against the keepout.
- Post-rotation routing: VBAT_ADC to U1.20 routed manually on F.Cu; LORA_RXEN via moved to 1.38 mm from U1.5 (hole-to-hole and same-net gap OK).
- Gates: new pure-python `scripts/verify_layout_rules.py` runs in KiCad-less CI; the fit gate now measures the board from the `.kicad_pcb` text when pcbnew is missing instead of assuming a pass.
- Not changed (inherited from ordered v1, needs a design decision): XC6206 200 mA LDO margin at LoRa TX peaks, TP4056 TEMP tied to GND (no NTC), no power-path, USB-C receptacle listed as HRO TYPE-C-31-M-12 (approved swap: GCT USB4105-GF-A), U3 thermal vias are open (tent bottom or fill if JLCPCB advises).

## Re-review after U1 rotation (25 Dec 2026)

- `U1` is rotated 180° in the committed board (`rot=180.0`; pin 1 at (136.62, 141.47), pins 12/13 at y 113.53). Two reviewers read `rot=0.0` from a stale footprint excerpt in the review bundle; the board file was checked directly.
- `scripts/verify_layout_rules.py`: the BLE keepout check now tests segment/rectangle intersection (a track crossing the keepout with both ends outside is caught) and arcs; the ordered-v1 diff check fails in CI when `origin/main` is missing instead of warning; the logo check requires logo graphics on F.SilkS.
- Schematic parity (`kicad-cli pcb drc --schematic-parity`): 0 DRC violations, 0 unconnected. The 241 parity warnings are generator naming only (footprint library prefix missing, net names without the `/` sheet prefix), not real mismatches.
- Not changed, carried forward: copper (SPI tracks, GND pour) under U1's antenna body between y 111 and about 115, just past the keepout (y 100..111). U1 is a socketed module above the carrier; extending the keepout needs a reroute in a later spin. U1's own USB-C now faces the bottom edge; the enclosure cutout is for carrier J1, so 2D fit is unchanged, but assembly must insert U1 with USB toward the bottom edge. U2 pin 21 is intentionally unconnected because the E22-900M22S uses its onboard IPEX connector.

## Review fixes before merge (25 Dec 2026)

- `scripts/verify_layout_rules.py`: the via-in-BLE-keepout check was indented inside the `arc` loop, and the board has no track arcs, so it never ran. It now runs whenever the keepout exists, includes the via radius, and also flags footprint pads whose centre is inside the keepout. Negative tests: a via placed at (129, 105) and a B.Cu track crossing the keepout both fail the gate.
- `scripts/verify_interfaces.py`: without `kicad-cli` (KiCad-less CI) the interface gate printed SKIP and passed. It now checks connector pads and nets from the `.kicad_pcb` text, using the Value field for the custom footprints with an empty library id (U1, U2). Negative test: changing J1.A5 from CC1 to CC2 fails.
- U1 orientation: `ANT` (top end, toward BLE KEEPOUT) and `USB` (bottom end) added on the top silkscreen inside the U1 outline, because U1 is rotated 180° versus v1 and a reversed module is high damage. DRC 0 after the addition; only the F.Silkscreen Gerber changed.
- Still carried forward (later spin or design decision): copper under U1's antenna body between y 111 and about 115 (U1 sits on a socket above the carrier); long LoRa detours on B.Cu after the U1 rotation; empty stub footprints in `pcb-v2/NK.pretty` for U1/U2/SW1/SW2 (do not run "Update PCB from Schematic"); schematic banner still says "MESHCORE v1"; inherited v1 items (XC6206 margin, TP4056 TEMP to GND, no power path, HRO USB-C with approved GCT swap).
