# Hardware Roadmap: Battle Console carrier + Unit Sensor Rev A (wearable)

2026-12-05, revised 2026-12-06 (wearable Rev A, console without ESP). **Goal:** both designs complete, verified and ordered from JLCPCB in a single shipment. Principles referenced as ★n are in `design_principles.md`. This file supersedes `next_steps.md` and §10 of `design_principles.md`. Tick items off here.

```
Phase 0  decisions + inputs ──► Phase 1  shared library ──┬─► Phase 2  carrier ──────┬─► Phase 4  verification gate ──► Phase 5  order
                                                          └─► Phase 3  Unit Sensor A ─┘                                     │
                                                                                Phase 6  firmware (while shipping) ◄────────┘
                                                                                Phase 7  bring-up ──► Unit Sensor Rev B
```

**2026-12-06 revision.** Unit Sensor Rev A is now worn and used as a real device: a monolithic hub, a limb pod with 2 I2C ADCs, and passive adapters behind a frozen port (`Unit_Sensor/unit_board_plan.md` v2). The console carrier loses its ESP32: the receiver is a LILYGO T-Dongle-S3 that also plugs into the Android phone. The autonomous build run is specified in `rev_a_run_plan.md`. Phase 3 below is rewritten; the v1 Phase 3 boards (unit_host, unit_power, unit_frontend, loopback, dorsal_pod) are superseded and never ordered.

## Decisions in force

| Decision | Date | Consequence |
|---|---|---|
| Fab is **JLCPCB** (was PCBWay) | 2026-12-05 | LCSC numbers mandatory on every part. Basic vs extended parts drive assembly cost. |
| **ss_v2 is never printed** | 2026-12-05 | Every block is `unproven`. These boards are the first real validation. |
| **No breadboard/COTS bench check** before ordering | 2026-12-05 | Verification is paper-only (Phase 4). Severing jumpers and daughterboards carry the residual risk. |
| ~~ESP32-S3-MINI-1 on both boards~~ → **unit hub only**; the carrier has **no ESP** (2026-12-06) | 2026-12-05 | One module, one pin table. Receiver = LILYGO T-Dongle-S3 (console USB-A port or Android phone). |
| **Carrier power stays inline**, with a COTS buck **bypass footprint** | 2026-12-05 | No separate power sub-board. |
| Modularity uses the three tiers below, chosen per block by status | 2026-12-05 | Replaces "sever with mouse bites". |
| ~~Unit Sensor Rev A = bench host + daughterboards~~ → **Rev A is wearable** (2026-12-06) | 2026-12-04 | Monolithic hub + limb pod + adapters, enclosures included. |
| ~~Unit distal front end uses a shared firmware-switched pull-down after the mux~~ superseded 2026-12-06 by the pod ADCs | 2026-12-05 | Historical. Profile-in-NVS identity carries over (now keyed by adapter ID). |
| **Rev A wearable, monolithic hub** (option B): power and charger inline with tier-A jumpers + tier-B COTS charger pads | 2026-12-06 | No daughterboards on the unit. ★4 exception: this rev trades reprint granularity for wearability; jumpers keep isolation. |
| **Limb pod** does distal sensing: 2× TLA2528 (8-ch 12-bit I2C ADC), no mux, fixed pull-downs on the adapter | 2026-12-06 | Only a GH-6 cable crosses the wrist/ankle. Contracts `limb_port.json`, `distal_port.json`. |
| **Passive adapters** per transducer through a frozen 2x12 2.54 mm port; ID = ADC B address resistor | 2026-12-06 | Foot L / R (mirror-wired), surrogate. Glove adapter later, without pod/hub changes. |
| **Plug-in IMU** in the GY-521 1x8 pinout: LSM6DSO32 module, MPU6050 GY-521 fallback | 2026-12-06 | IMU stock risk removed; user's proven part always fits. `imu_socket.json`. |
| **JST-GH** for every crimped body cable (user buys the crimper); battery stays PH-2 | 2026-12-06 | GH-6 limb port, GH-2 FMG, GH-3 power switch port. |
| **FMG on forearm / calf** (was bicep / quad); hub FMG port top edge, limb port bottom edge | 2026-12-06 | No cable across elbow or knee. |
| Power switch on the **enclosure wall**, wired to a GH-3 port (VSYS / LDO_EN / GND, 100k pull-down) | 2026-12-06 | Off when unplugged; SPDT or SPST both work. |
| Insole pull-downs **200k** (470k alternative), 0805 hand-swappable | 2026-12-06 | User-tested values. |

## Modularity tiers

| Tier | Mechanism | Applied to |
|---|---|---|
| **A. Isolate** | NC solder jumper (`SolderJumper_2_Bridged`) in series with every rail and shared signal crossing a block boundary, with a test pad on each side | Every block on every board, Rev B included |
| **B. Bypass** | Landing pads for a COTS module beside the custom circuit, behind tier-A jumpers | Risky blocks with a COTS equivalent: carrier 12→5 V buck |
| **C. Daughterboard** | The block is its own small PCB on a host footprint; a failure costs only a reprint of that board | Risky blocks with no COTS stand-in: USB hub, unit power, distal front end |

Rules:
- **Interconnect default is 2.54 mm headers.** Rev A is a bench board and the carrier has room. Use castellation only if the carrier's height budget (D6) forces it.
- **Panelize only boards that share a stackup.** Carrier and hub module are both 4-layer and can share a panel. Unit boards are 2-layer: separate designs in the same cart. "One order" means one cart and one shipment, not one panel.
- **The block's status picks its tier:** `unproven` → C or B, `validated` → inline with A. That's how "modular while unproven, monolithic once validated" gets enforced.

## Boards in this order
Revised 2026-12-06. Every board is 2-layer except the carrier and hub module.

| # | Board | Kind | Qty to assemble | Contents | Interfaces |
|---|---|---|---|---|---|
| 1 | Carrier (rev 0.5: one board) | Host | 2 | 2× USB2514B on board (2026-12-09), mid-mount USB-A ×7 (PTC + ESD), 2 barrel jacks, host USB-C, 12 V protection, TPS565208 buck + COTS bypass pads, 3V3 LDO. **No ESP32** | `hub_module.json` (ESP port left unconnected) |
| 2 | ~~Hub module~~ | — | 0 | Merged onto the carrier 2026-12-09 (archived: `Battle_Console/KiCAD/archive_hub_module/`) | — |
| 3 | Unit hub | Wearable host | 5 | ESP32-S3-MINI-1, USB-C + ESD, MCP73831 + power path + AP2112K (tier-A jumpers, tier-B charger pads), GH-3 switch port, PH-2, FMG GH-2 (top), limb GH-6 (bottom), I2C pull-ups + ESD, LEDs, M2 corners | `limb_port.json` host |
| 4 | Limb pod | Wearable peripheral | 5 | 2× TLA2528, 16× 1k + 1 nF, IMU socket, GH-6 (top), 2x12 low-profile socket, asymmetric M2 holes | `limb_port.json` module, `distal_port.json` host, `imu_socket.json` host |
| 5 | IMU module | Plug-in | 5 (stock permitting) | LSM6DSO32 + decoupling in the GY-521 1x8 pinout | `imu_socket.json` module |
| 6 | Foot adapter R | Adapter | 2 | FPC-20 bottom edge, 16× 200k, ID 33k (0x12) | `distal_port.json` module |
| 7 | Foot adapter L | Adapter | 2 | Mirror-wired copy of #6, ID 11k (0x11) | `distal_port.json` module |
| 8 | Surrogate adapter | Adapter / test fixture | 2 | 16 header pins, 32 resistor footprints (known values fitted on one), ID 100k (0x13) | `distal_port.json` module |

- JLC minimum is 5 PCBs per design; "qty to assemble" is the PCBA quantity to price (4 units + 1 spare for the wearables).
- Hand-solder or JLC-assemble per part as `parts.csv` `assembly` says; adapters and pods are JLC-assembled.
- Bought separately: LILYGO T-Dongle-S3 ×2, GY-521 spares, GH crimper + housings + contacts, panel switches ×4, LiPo cells ×4 (820 mAh class, PCM, PH-2 lead), FMG FSRs + straps, velcro straps.

## Phase 0: decisions and inputs (blocks Phase 1)

- [x] **D1 Distal FPC part** (2026-12-05, revised): **XUNPU FPC-1.0HF-20PWAR-H20**, LCSC C19269370: 1.0 mm, 20P, **double-sided contacts** (top and bottom entry), flip-top, SMD right-angle, 0.3 mm FPC, 2.0 mm high, extended. Chosen over the bottom-contact FPC-1.0FX-20PWCR-H20 (C19269362, same specs otherwise) because the insole tail's contact side and thickness can't be confirmed: the double-sided part works either way. What is known: the insole (WALFRONT 16-zone) works in a uxcell 20-pin 1.0 mm FFC-to-DIP adapter, so pitch and pin count are right; thickness assumed standard 0.3 mm. Replaces the TE 2-84952-0. Datasheet in (`C19269370.pdf`): FPC 0.30 ± 0.03 mm, ≥ 3.5 mm exposed contacts; PCB layout 20 × 0.50 × 1.50 mm pads at 1.00 mm pitch (span 19.00 mm), two 1.50 × 2.50 mm mounting pads 2.95 mm beyond the end pads. Approved 2026-12-05; the 1:1 paper print was waived (user's call). Live stock is checked in the Phase 1 parts.csv pass.
- [x] **D2 Dorsal pod** (2026-12-05): **custom** (board 7) in this order: LSM6DSO32, decoupling, GH-6, IR LED footprint (DNP). Keep a couple of Adafruit LSM6DSO32 breakouts as the fallback (poll the FIFO, or hand-wire INT1).
- [x] **D3 Op-amp and load switch** (2026-12-05): op-amp **Microchip MCP6001T-I/OT** (LCSC C116490, extended; RRIO, 1.8–6 V). Clone fallback: Corebai CBM6001AST5 (C476397). Load switch: **reuse AO3401A** (already approved): source +3V3, drain `3V3_SNS`, gate on the GPIO with a 100k gate–source pull-up so the rail is off through boot. **SNS_EN is active-low.** RDS(on) < 85 mΩ at VGS = −2.5 V, so 3.3 V gate drive is fine.
- [x] **D7 Pull-down values R_A–R_C** (2026-12-05, Claude's default, revisable at bring-up): **10 k / 47 k / 220 k**, the starting point, as hand-swappable 0805s. No range data for the insole, fingertip FSR or bend sensor yet; the loopback adapter exercises all 7 settings + off, so a wrong guess shows up on the bench.
- [x] **D4 One LDO for both boards?** (2026-12-05): **No, keep two.** The only basic 1 A 3.3 V LDO at JLC is the AMS1117 (C6186), whose ~1.1 V dropout rules out LiPo. Low-dropout 1 A parts (e.g. TLV75733P, C485517, extended) would dissipate ~1 W at 5 V → 3.3 V / 0.6 A on the carrier, too much for SOT-23-5. Carrier: **AMS1117-3.3** (SOT-223). Unit: **AP2112K-3.3**.
- [x] **D5 COTS buck module** (2026-12-05): **module-agnostic wire pads**, not a module-specific footprint. Cheap 5 V modules are clones whose pad positions vary by seller and have no reliable drawing, so the bypass is four large through-hole pads (2.0 mm pad, 1.0 mm drill, labelled VIN / GND / GND / +5V) plus two M2 holes or a keep-out zone for tape-mounting, behind the tier-A jumpers on +12V in and +5V out. Any module solders in with short flying leads. Suggested modules: **Mini560 5 V** (7–20 V in, ~29 × 18 mm, "5 A" label but plan on ~3 A continuous) or **XL4015** (5 A with heatsink, ~54 × 23 mm, set to 5.0 V before connecting). The bypass is a bring-up fallback: if the carrier draws over ~3 A from it, shed USB-A ports rather than buy a bigger module.
- [x] **D6 Carrier height budget** (2026-12-05): generous for the first pass, so the hub module uses **2.54 mm headers + sockets**, not castellation. Keyboard measured 285 × 120 × 20 mm (`Battle_Console/chassis/measurements.md`).
- [ ] **Datasheets into the repo** (`Hardware/shared/datasheets/`, tracked in `datasheets.ods`). In: USB2514B, TPS565208, ESP32-S3-MINI-1 + HW design guidelines, MCP73831, AP2112, AMS1117, CD74HC4067, MCP6001, AO3401A, LSM6DSO32, USBLC6-2, SRP7028A, JST GH, HRO TYPE-C-31-M-12 (`C165948.pdf`). XUNPU FPC-1.0FX-20PWCR-H20 (`C19269362.pdf`, former D1 pick). XUNPU FPC-1.0HF-20PWAR-H20 (`C19269370.pdf`, D1). Yangxing X322524MSB4SI crystal: CL = 20 pF from the LCSC listing (the PDF is behind a download gate), so the load caps are now 33 pF.
- [x] **JLC capabilities and fees** (2026-12-05, from JLC help pages and third-party calculators; confirm against the live quote):
  - **4-layer stackup JLC04161H-7628** (1.6 mm, outer prepreg 7628 0.2104 mm, εr 4.4–4.6). Impedance control is free on JLC's standard stackups.
  - **90 Ω USB pairs:** ~**0.19 mm** trace / **0.127 mm** gap on the outer layer (third-party calculator, 1 GHz). The carrier now uses 0.20 / 0.20 mm, which lands nearer 95–100 Ω: inside USB 2.0's 90 Ω ± 15 %, but **set 0.19 / 0.13 mm when the carrier and hub module are regenerated** (Phase 2), after checking in JLC's own impedance calculator.
  - **Extended parts:** a per-unique-part feeder fee on Economic PCBA (help pages quote ~$1.50–3 each; changed 2025-12-19). Basic and "preferred extended" parts are free. Count is reported by `checks.py` once LCSC numbers are filled in.
  - **Multiple designs in one PCBA panel:** $8.18 × (designs − 1). Separate designs in one cart avoid it, which is the plan anyway (Modularity tiers, rules).
  - **Castellation:** not needed (D6 chose headers); fee not looked up.
  - **Minimum quantities:** 5 boards per design (2 assembled minimum on Economic PCBA) is the usual rule; confirm on the quote.
- [x] **Stale docs** (2026-12-05): `design_principles.md` §4.1 (one cart, panelize same-stackup only), §4.4 (partitions as decided), §5 (JLC), §10 (now points here); `blocks.csv` ss_v2 note.

## Phase 1: shared library (`Hardware/shared/pcb/`)

- [x] **parts.csv (★1)** (2026-12-05, jlcparts database, JLC data from Sep–Nov 2026): every row has an LCSC number, `jlc_class` and `stock_jlc` except `J_USB-A_GCT1046` (not at JLC). Switched to JLC basic parts: 100 nF 0603 (YAGEO C14663, was extended Samsung), B5819W (C8598), 1206 caps (C13585, C12891), red LED (C2286). Filled blank MPNs (LEDs, 1206/1210 caps, header). PTC → LUTE 1206L075/24NR (Littelfuse part not at JLC). Resolved `replace`: LEDs, B5819W.
  - Still open: **USB-A** → candidate `J_USB-A_AF90` (C456018, footprint differs, build it); **PCM12 → MSK12C02** (C431540, footprint TBD); `RN_47k_4x0603` is extended (C12027): four discrete basic 47k (C25819) avoid the fee.
  - **Thin stock** (re-check before ordering): SRP7028A-4R7M 175, USB2514B 508, XUNPU FPC 568.
  - Extended (fee-bearing) count, approved + candidate rows: unit 4 (MINI-1, MCP6001, AP2112K, FPC), carrier 19 (fewer once LEDs/connectors are hand-soldered).
- [x] **ESP32-S3-MINI-1 (★2)** (2026-12-05): pin table in `checks.py` `MODULES` (datasheet v1.7), all 65 pins match the KiCad symbol. `U_ESP32-S3-MINI-1` approved; footprint is KiCad's `ESP32-S2-MINI-1` (no S3 file exists; land pattern verified identical). `esp32_s3_mini1_core` block + `test_blocks.py` case. Still open: its LCSC number (parts.csv pass).
- [x] **JLC outputs** (2026-12-05): `schematic.py` writes `LCSC` and `JLC_Assembly` symbol fields; `hwlib/jlc.py` writes the BOM (Comment, Designator, Footprint, LCSC) and CPL with a rotation-offset table. DNP and `assembly = hand` parts (new parts.csv column) are excluded. The offsets are community values: every footprint without a rule is printed as UNCHECKED, and all rotations get checked in JLC's preview (Phase 4).
- [x] **Interface contracts** (2026-12-05): `interfaces/hub_module.json` (2x13), `unit_power.json` (1x8), `unit_frontend.json` (2x7; adds `3V3_SNS` so the host's FMG FSR shares the switched rail). `hwlib/interfaces.py` emits both sides. Mating rule: module header on the module's back (B.Cu), same KiCad numbering, so pin n lands on pin n.
- [x] **Boundary emitter** (2026-12-05): `Emitter.boundary()`, plus `SJ()`, `PAD()` and auto refs (`e.ref`). **Choice:** at module headers only rails get jumpers (test pads both sides); signals are isolated by unplugging the module, which the header already gives. USB HS pairs never cross a jumper (impedance).
- [x] **checks.py additions** (2026-12-05):
  - Every boundary-crossing net passes through a jumper or a header.
  - Host and module pinouts match their contract, including header mirroring (top view vs bottom view).
  - Every rail at a boundary has a test pad.
  - Every part has an LCSC number; report the extended-part count.
- [x] **New blocks** (2026-12-05): `distal_mux_read`, `buck_5v_tps565208` (+ bypass pads), `p12_input_protection`, `ldo_ams1117`, `usb_hub_usb2514b`, `usb_a_port_protected`, `fmg_channel`, `ir_led_driver`, `imu_dorsal_pod`, `i2c_pullups`. `test_blocks.py` `new_blocks()` renders all of them and checks every symbol pin against its footprint's pads. **Found:** the old carrier's input TVS was reversed (unidirectional part on a bidirectional symbol, cathode pad on GND); fixed in `p12_input_protection`.
- [x] **Datasheet audit** (2026-12-05): `docs/datasheet_audit.md`. Still open: crystal CL, FPC orientation check in KiCad, JLC rotations. New constraint: LSM6DSO32 INT1 must not be pulled high at power-up (selects I3C-only), so IMU_INT goes to a host GPIO with no reset pull-up.

## Phase 2: Battle Console carrier

The MCU swap and hub split change most of the board, so **regenerate and re-route** rather than edit the routed board. Archive the current `carrier.kicad_pcb` as a placement and routing reference first.

- [x] Port `gen_carrier.py` to `hwlib` blocks (2026-12-05). MINI-1 pins: GPIO5/6 LEDs, GPIO8/9 + UART0 expansion, GPIO19/20 USB; `checks.py` clean.
- [x] Split into backplane and hub module (2026-12-05). **Choice:** hub header order reworked to follow the backplane (pin 1 = ESP end, P1–P6 left to right, HOST at the USB-C end); hub A serves HOST → P4–P6 + hub B, hub B serves P1–P3 + ESP.
- [x] Power: TPS565208 inline, COTS bypass pads, tier-A jumpers in/out (2026-12-05).
- [x] Tier-A jumpers and test pads at the power, hub and ESP boundaries (2026-12-05).
- [x] Layout, first pass (2026-12-05): `hwlib/pcbgen.py` places both boards; backplane outline, holes and rear row unchanged (`carrier_mount.json` regenerated, plus the hub module footprint). Hub module 60 × 38 mm, header on B.Cu, mating verified pad by pad. **Still yours in KiCad:** tighten hub decoupling/crystal and the buck loop to the reference layouts (`carrier/REMAINING.md`).
- [ ] Route, post-route, DRC: **done** (Freerouting headless, 0 errors, 0 unconnected on both boards, 2026-12-05). **Length matching is yours**: 16 of 17 pair segments are over 1.25 mm skew (`carrier/REMAINING.md` item 1).
- [ ] Mechanical: chassis rebuilt in the `cad` conda env (2026-12-06): polycarbonate base + printed PETG walls, rear plug openings from the rev 0.3 `carrier_mount.json`, interference check clean. Still open: USB-A test fit and the hub stack height (D6) on real parts. Hub stack ≈ 12 mm over the backplane (8.5 mm socket + 1.6 mm board + parts).
- [x] **Remove the ESP32 (2026-12-06, done: carrier rev 0.3, e2810b1):** drop `esp32_s3_mini1_core`, SW1-SW3, J11 expansion, LED_A/LED_B and the ESP_3V3 jumper from `gen_carrier.py`; leave the hub module's ESP_DP/DN header pins unconnected on the backplane (hub module unchanged: an empty downstream port). Regenerate, re-place, re-route; carrier `REMAINING.md` items for the ESP (antenna, BOOT placement) go away.

## Phase 3: Unit Sensor Rev A
Rewritten 2026-12-06 (v1 Phase 3 boards superseded). Spec: `Unit_Sensor/unit_board_plan.md` v2. Run plan: `rev_a_run_plan.md`.

- [x] Contracts: `limb_port.json`, `distal_port.json`, `imu_socket.json` (2026-12-06).
- [x] Parts (2026-12-06, M1; TLA2528IRTER C2866175, 8.5 mm socket: no low-profile 2x12 stocked): TLA2528IRTET, 2x12 2.54 mm low-profile socket + header, 1x8 socket, GH-3, 0805 200k, 1 nF, 11k/33k/100k ID resistors, panel switch reference; LCSC numbers + stock in `parts.csv`.
- [x] Blocks (2026-12-06, M2; the adapter template lives in `gen_adapter.py`): `tla2528_adc`, `adc_input_rc`, `imu_socket_gy521`, `imu_module_lsm6dso32`, `power_switch_port`, `limb_port_host`, `distal_adapter_template` + `test_blocks.py` cases.
- [x] `gen_unit_hub.py` + PCB (2026-12-06, M4: 52 × 37 mm, clean): monolithic hub, ≈ 50 × 35 mm, edge placement per plan §3.
- [x] Pod + IMU module (2026-12-06, M5: `gen_unit_pod.py` + `gen_unit_pod_pcb.py`; pod 40 × 30.5 mm, IMU 21 × 16 mm, both clean; distal geometry frozen).
- [x] (2026-12-06, M6, all clean; left-insole pinout to confirm) `gen_adapter.py` + specs: foot R, foot L (mirror flag), surrogate (+ `surrogate_expected.json`).
- [x] (2026-12-06) `boards.json`: add the new boards, remove the v1 unit boards (archive their folders under `Unit_Sensor/KiCAD/archive_v1/`); `checks.py` clean on all; `pcb_status.xlsx` regenerated.
- [x] Unit `REMAINING.md` rewritten for the new boards (2026-12-06).

## Phase 4: verification gate (every board, before ordering)

- [x] `checks.py` exits 0 on every board in `boards.json` (2026-12-05; results in `verification_gate.md`).
- [x] ERC and DRC at zero (silkscreen cosmetics excepted). Also 0 unconnected, 0 schematic-parity, no single-pin nets. Re-run after the KiCad review pass.
- [ ] No VERIFY tags left; every IC checked pin by pin against its datasheet. Pin-by-pin is done (`datasheet_audit.md`); one VERIFY left: hub crystal CL.
- [ ] Review pass against a checklist (`verification_gate.md`; netlist-checkable items ✓, the rest need KiCad / paper):
  - Power-on state of every enable and strapping pin
  - Battery and barrel polarity
  - Connector pin 1 and mating orientation
  - Header mirroring between host and module
  - Every net has ≥ 2 pins
- [ ] 1:1 paper print: GH, PH, USB-C, headers, ESP module (FPC waived 2026-12-05).
- [ ] JLC DFM check, then the assembly preview: rotation, polarity mark and pin 1 of every placed part.
- [ ] BOM audit: no "Generic", every LCSC part in stock at the order quantity, extended count accepted. `bom.py --audit` clean except SW_PCM12 `replace`; live stock and extended count are checked at the quote.

## Phase 5: order

- [ ] Quote at JLC: 5 PCBs per design; PCBA quantities per the "Boards in this order" table (5 for hub / pod / IMU module, 2 for adapters, carrier, hub module), partial turnkey.
- [ ] Estimate shipping and duties before paying (the ~$57 outside the ss_v2 quote was never explained).
- [ ] One cart, one shipment. Panel the carrier with the hub module only if JLC's multi-design rule makes that cheaper.
- [ ] Hand-solder parts in the same LCSC shipment: connectors, switches, headers, GH/PH cables, the COTS buck module. Batteries separately.
- [ ] Commit and tag the repo at the ordered revision.

## Phase 6: firmware, while boards ship

- [ ] Reinstall the ESP-IDF Python env and build once with the shared components.
- [ ] `health` component plus bring-up self-test: rails, every pod channel against the surrogate adapter, IMU WHO_AM_I, battery ADC, radio (★ §9).
- [ ] Unit Rev A bring-up firmware: NVS profile (write over USB, load + sanity-check at boot), ADC A/B auto-sequence burst reads, adapter-ID → profile lookup, IMU FIFO, ESP-NOW.
- [ ] Carrier bring-up: every USB-A port enumerates a device through the hub (T-Dongle, webcam, keyboard).
- [ ] Written bring-up procedure per board: all tier-A jumpers cut, current-limited bench supply, close one boundary at a time.

## Phase 7: bring-up, then Rev B

- [ ] Bring up block by block per the procedure. Update `blocks.csv` statuses from the results.
- [ ] Failed block: tier B (bypass) or tier C (reprint just that daughterboard).
- [ ] Unit Sensor Rev B: shrink the Rev A hub/pod once blocks are `validated`; drop jumpers that proved unnecessary.
- [ ] Glove adapter once the glove exists (target topology in `unit_board_plan.md` §5.4): prototype on the surrogate adapter first.

## Off the critical path

- [ ] Recreate `Battle_Console/.venv` (its `activate` points at the old path).
- [x] Step_Sensor deleted 2026-12-06 (deprecated); salvage in `shared/firmware/reference/`, `shared/firmware/host/serial2osc/`, `shared/pcb/reference/ss_v2/`, `Unit_Sensor/Enclosure/reference_ankle_pod_v3/`.
- [ ] Hand-unit battery capacity (doesn't affect the PCB as long as the cell has a PCM and JST-PH lead).
- [ ] Marker strategy: passive first; the DNP IR driver keeps the active option open.
