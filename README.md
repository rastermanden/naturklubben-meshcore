# Naturklubben MeshCore v1

Fælles hardware-platform til **Naturklubben** — ét samlet **skovgrønt Carrier-PCB (`76 × 52 mm`)** baseret på `nRF52840 + SX1262` (EU868 MHz, ultra-lavt strømforbrug) samt to vejrbestandige 3D-printkabinetter til **Bambu Lab P1S**:

- **5× Håndholdt Companion** (BLE til telefonen, `0,96"` OLED, slukbar GPS, piezo-buzzer, fysisk brugerknap, karabinhage-øje og TPU-pakning)
- **1× Småland Solar Repeater** (samme PCB uden OLED/GPS/buzzer-headers, `2× 18650` 6000 mAh batteribay, `110 × 69 mm` 5–6 V solcellepanel og rem-ører til træ/mast)

![Carrier-PCB Top](renders/pcb_top.png)
![Carrier-PCB Bottom](renders/pcb_bottom.png)

---

## 1. Officiel MeshCore-platform & Firmware

Designet følger den officielle **`promicro`**-variant i [`ripplebiz/MeshCore`](https://github.com/ripplebiz/MeshCore/tree/main/variants/promicro) 1-til-1, så der kan flashes direkte med officielle præbyggede MeshCore-images uden custom kode:

| Enhed | Officielt MeshCore target | Hardware-bestykning |
|---|---|---|
| **5× Companion** | `ProMicro_companion_radio_ble` | ProMicro nRF52840 + E22-900M22S + SSD1306 OLED + ATGM336H GPS + piezo-buzzer + 1800–2000 mAh LiPo |
| **1× Småland Solar Repeater** | `ProMicro_repeater` | ProMicro nRF52840 + E22-900M22S + `2× 18650` (6000 mAh) + `110×69 mm` 2,5 W 5 V solcelle (OLED/GPS/buzzer = DNP) |

### Verificeret GPIO-pinout (`variants/promicro/variant.h` & `platformio.ini`)

| Funktion | MeshCore define | Arduino pin | nRF52840 GPIO | Forbindelse på PCB |
|---|---|---|---|---|
| **LoRa NSS** | `P_LORA_NSS` | `13` | `P1.13` | `E22-900M22S` Pin 19 |
| **LoRa SCK** | `P_LORA_SCLK` | `12` | `P1.11` | `E22-900M22S` Pin 18 |
| **LoRa MOSI** | `P_LORA_MOSI` | `14` | `P1.15` | `E22-900M22S` Pin 17 |
| **LoRa MISO** | `P_LORA_MISO` | `15` | `P0.02` | `E22-900M22S` Pin 16 |
| **LoRa NRST** | `P_LORA_RESET` | `10` | `P0.09` | `E22-900M22S` Pin 15 |
| **LoRa DIO1** | `P_LORA_DIO_1` | `11` | `P0.10` | `E22-900M22S` Pin 13 |
| **LoRa BUSY** | `P_LORA_BUSY` | `16` | `P0.29` | `E22-900M22S` Pin 14 |
| **LoRa RXEN** | `SX126X_RXEN` | `2` | `P0.17` | `E22-900M22S` Pin 6 (`TXEN` <-> `DIO2`, 1,8 V TCXO på `DIO3`) |
| **OLED I2C** | `PIN_BOARD_SCL` / `SDA` | `7` / `8` | `P0.11` / `P1.04` | `J5` (`GND/3V3/SCL/SDA`) + `4,7 kΩ` pull-ups |
| **GPS UART + Power** | `PIN_GPS_RX` / `TX` / `EN` | `3` / `4` / `5` | `P0.20` / `P0.22` / `P0.24` | `J4` + high-side P-MOSFET switch (`Q3`+`Q4`, `0 µA` i sleep) |
| **Brugerknap** | `PIN_USER_BTN` | `6` | `P1.00` | `SW1` (`TS-1187A-B-A-B`, `10 kΩ` pull-up + `100 nF`) |
| **Batteri-ADC** | `PIN_VBAT_READ` | `17` | `P0.31` | `1 MΩ / 1 MΩ` spændingsdeler + `100 nF` (`1,84 µA` forbrug) |
| **Buzzer** | `BUZZER_PWM` | `9` | `P1.06` | `Q2` (`AO3400A`) + `100 Ω` + `1N5819WS` flyback |

---

## 2. Carrier-PCB & JLCPCB Economic PCBA

- **Dimensioner:** `76,0 × 52,0 mm`, 2-lags `1,6 mm` FR-4, 4× `M2.5` monteringshuller i **`68,0 × 44,0 mm`** raster.
- **Farver & finish:** **JLCPCB Green soldermask + White silkscreen** (klar out-of-the-box med stort vektor-bladlogo + "NATURKLUBBEN" på både for- og bagside; **ENIG gold** finish kan vælges som opgradering for gyldne pads, eller **JLCPCB UV multicolor silkscreen** på hvid/grøn maske hvis flerfarvet bladlogo ønskes).
- **100 % JLCPCB Economic PCBA:** Enkeltsidet Top SMT (`45` monterede SMT-komponenter: **19 Basic-typer** + kun **3 Extended-typer** (`TP4056 C725790`, `USBLC6-2SC6 C7519`, `TYPE-C-31-M-12 C165948`) — alle live verificeret på lager).
- **Verifikation:**
  - `kicad-cli sch erc`: **0 fejl, 0 advarsler**
  - `kicad-cli pcb drc`: **0 overtrædelser, 0 uforbundne pads**
  - Gerber-til-CPL-verifikation: **1:1 match på alle 45 SMT-komponenter, `0,0000 mm` max CPL-offset**
- **Produktionsfiler:** [`pcb/fab/gerbers.zip`](pcb/fab/gerbers.zip), [`pcb/fab/bom.csv`](pcb/fab/bom.csv), [`pcb/fab/cpl.csv`](pcb/fab/cpl.csv).

### Indkøb af løse moduler (EU / Danmark)
- **ProMicro nRF52840 (SuperMini / Nice!Nano v2):** EU/AliExpress (~35–55 kr./stk.) + `2× 12-pin 2,54 mm` hun-lister (TME Danmark)
- **Ebyte E22-900M22S (SX1262 EU868 +22 dBm med IPEX):** EU/AliExpress (~40–55 kr./stk.) + `IPEX -> SMA` pigtail + EU868 antenne (`3–5 dBi`)
- **0,96" SSD1306 I2C OLED (`GND/VCC/SCL/SDA`), ATGM336H / L76K GPS, 3,3 V piezo-buzzer, JST-PH 2,0 mm:** TME Danmark (`tme.eu/dk/en`, EU-lager i Polen, 0 kr. told) / EU-forhandlere
- **Batterier & solcelle:** `1800–2000 mAh` 3,7 V LiPo (Companion) · `2× 18650` 3000 mAh i parallel + `110 × 69 mm` 5–6 V 2,5 W epoxy/ETFE solcellepanel (Småland Repeater)

---

## 3. `ngspice`-simulering & Strømbudget (`sim/`)

Simuleret i `ngspice-44.2` ([`sim/power_and_drivers.cir`](sim/power_and_drivers.cir) & [`sim/battery_budget.py`](sim/battery_budget.py)):

| Kredsløb / Målepunkt | Simuleret værdi |
|---|---|
| Solar (`5,5 V`) / USB (`5,0 V`) OR-ing (`SS34`) @ `545,5 mA` ladestrøm | `VIN_CHG = 5,20 V` (`0,30 V` drop), USB backfeed `24,9 µA` |
| Batteri reverse-polarity P-MOSFET (`Q1 AO3401A`) @ `170 mA` peak TX | **`16,3 mV`** spændingsfald |
| GPS high-side P-MOSFET switch (`Q3`+`Q4`) — **ON** @ `25 mA` | `VCC_GPS = 3,297 V` (**`2,58 mV`** drop) |
| GPS high-side P-MOSFET switch (`Q3`+`Q4`) — **OFF** (sleep) | `VCC_GPS = 0,44 nV` (**`3,3 pA`** lækage — ægte `0 µA`) |
| Buzzer-driver (`Q2 AO3400A` + `1N5819WS`) | `V_DS = 2,0 mV`, **`30,0 mA`** i 3,3 V piezo |
| `VBAT_ADC` spændingsdeler (`1 MΩ / 1 MΩ`) | **`1,84 µA`** hvilestrøm |
| **Companion driftstid** (`100 %` LoRa RX + BLE + OLED + slukbar GPS) | **`7,1 dage`** (`1800 mAh`) / **`7,9 dage`** (`2000 mAh`) |
| **Småland Solar Repeater autonomi** (`2× 18650` 6000 mAh, `0` sol) | **`26,5 dage`** i totalt mørke; **selvforsynende året rundt** med 2,5 W 5 V solcelle (`+1152 mAh/dag` sommer, `+77 mAh/dag` vinter) |

---

## 4. Vejrbestandige 3D-printkabinetter (`cad/`, Bambu Lab P1S)

Alle 8 STL-filer er verificeret **100 % watertight** i `trimesh`, **`<= 250 mm`** til Bambu Lab P1S og har **`0,00 mm`** monteringshul-fejl mod PCB'ets `68,0 × 44,0 mm` M2.5-raster.

![Companion Kabinet](renders/companion_enclosure.png)
![Småland Solar Repeater Kabinet](renders/solar_repeater_enclosure.png)

| Kabinet | Mål (mm) | Funktioner | Anbefalet filament (P1S) |
|---|---|---|---|
| **Companion** (`cad/companion/`) | `88,0 × 76,0 × 28,0` (inkl. karabinhage-øje) | Integreret karabinhage-øje, præget Naturklubben bladlogo + tekst, TPU O-ring pakning, forsænket `0,96"` OLED-vindue, taktil knap-plunger, buzzer-gitter, USB-C TPU-prop, top SMA-gennemføring | Skovgrøn **PETG / ASA** (`0,20 mm` lag, 4 vægge, 25 % gyroid) + sort **TPU 95A** til pakning & USB-prop |
| **Småland Solar Repeater** (`cad/solar_repeater/`) | `177,0 × 106,0 × 58,0` (inkl. rem-ører) | Forsænket `110 × 69 mm` solcelle-lomme + kabelforskruning, `2× 18650` batteribay, kraftige rem-/spændebånds-ører til træ/mast, TPU-pakning, top SMA/N-type antennegennemføring, præget Naturklubben bladlogo | UV-bestandig skovgrøn **ASA** (`0,20 mm` lag, 4 vægge, 25 % gyroid) + sort **TPU 95A** til pakning |
