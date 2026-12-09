# Run progress: wearable Unit Sensor Rev A + carrier without ESP

Plan: `rev_a_run_plan.md`. Branch: `unit-rev-a-wearable` (one commit per milestone, no push). Started 2026-12-06.

## Summary

Run M0-M7 done on `unit-rev-a-wearable` (2026-12-06), one commit per milestone, nothing pushed. M8 (enclosure drafts) not started: it's the plan's stretch item.

**Boards** (all regenerated from `hwlib` + contracts, autorouted):

| Board | Size, layers | ERC | DRC err / unconn / parity | DRC warnings | checks.py | SMT overlay | JLC extended |
|---|---|---|---|---|---|---|---|
| carrier rev 0.4 (no ESP; USB routed 2026-12-08) | 150 × 62, 4 | 0 | 0 / 0 / 0 | 28 silk | 0 / 0 | 55/55 | 8 |
| hub_module (unchanged) | 60 × 38, 4 | 0 | 0 / 0 / 0 | 4 hole-to-hole | 0 / 0 | 41/41 | 2 |
| unit_hub | 52 × 37, 2 | 0 | 0 / 0 / 0 | 30 silk | 0 / 0 | 38/38 | 8 |
| unit_pod | 40 × 30.5, 2 | 0 | 0 / 0 / 0 | 0 | 0 / 0 | 43/43 | 2 |
| imu_module | 21 × 16, 2 | 1 warning (accepted) | 0 / 0 / 0 | 0 | 0 / 0 | 3/3 | 1 |
| foot_adapter_r | 40 × 19, 2 | 0 | 0 / 0 / 0 | 0 | 0 / 0 | 18/18 | 1 |
| foot_adapter_l | 40 × 19, 2 | 0 | 0 / 0 / 0 | 0 | 0 / 0 | 18/18 | 2 |
| surrogate_adapter | 40 × 33, 2 | 0 | 0 / 0 / 0 | 0 | 0 / 0 | 31/31 | 0 |

`test_blocks.py` 5/5 MATCH. `pcb_status.xlsx`: every automated column PASS on all 8 boards.

**Open user items** (details in `manual_items.md` → "Rev A", and in each board's `REMAINING.md`):
1. ~~Meter the left insole tail~~ Done 2026-12-06: the 7/15 pinout is the LEFT insole's; specs swapped (see M6 note).
2. KiCad review pass: hub silkscreen and antenna, hub_module USB pairs (ripped up 2026-12-06, hand-route; **carrier pairs done 2026-12-08**, see carrier `REMAINING.md`), the carrier buck loop, hub_module decoupling/crystals, and the carrier's low-profile hub socket part (`SKT_H` 5.0 mm).
3. Gerbers + JLC DFM for every new board. The BOM/CPL files are already in each `jlc/` folder.
4. Assembly preview, especially the fitted rotations: pod U1/U2 0 → 90, hub D3 0 → 180, hub_module RN1-4 90 → 270.
5. Stock: TLA2528IRTER (C2866175), LSM6DSO32. Accept the extended counts.
6. Buy the GH-6 / GH-3 / GH-2 leads, the switches, the LiPos and the M2 screws.
7. Firmware: run the TLA2528s at OSR ≥ 8 (1.2 % sample kick otherwise).

**Deviations from the plan:**
- TLA2528 order code IRTER instead of IRTET (stock).
- 8.5 mm distal socket (no low-profile part stocked).
- Hub at 52 × 37 mm (inside the plan's ≤ 55 × 40 limit).
- Pod at 40 × 30.5 mm instead of ≈ 36 × 28 mm (inside the ≤ 40 × 32 done-criterion).
- ADC A at 0x17 via a DECAP trace instead of a 0 Ω part.
- Surrogate "open" channels are R_bot-only (read 0) instead of floating.
- The adapter template lives in `gen_adapter.py`, not in a `distal_adapter_template` block.
- The run was paused mid-M5 for the chassis PETG walls (c75c574, fe4f2bf).

**Tooling fixes found on the way:**
- The schematic writer had shorted a hub net through a crossing PWR_FLAG wire. It's now refused, and `checks.py` compares netlists.
- Via drills under 0.5 mm apart: DSN `via_via` rule plus a post-route nudge.
- TLA2528 datasheet citation corrected (Table 2), and the input-RC kick documented.

## Log

### Pre-run
- Docs committed (8c52045).
- **Step_Sensor deleted** at the user's request (c0f6d33). Salvage: `shared/pcb/reference/ss_v2/` (schematic + netlist: `test_blocks.py` still proves the power/USB blocks against it), `shared/firmware/reference/` (insole logger, ESP-NOW sender/receiver experiments, project skeleton), `shared/firmware/host/serial2osc/`, `shared/firmware/components/FSR/`, `Unit_Sensor/Enclosure/reference_ankle_pod_v3/` (build123d ankle-pod enclosure, renders). Dropped: enclosure v1/v2 Blender/gcode, PCBWay exports, KiCad backups, build output. `.gitignore` Step_Sensor lines removed.

### M0. Baseline and archive (done)
- Baseline: `checks.py` 0/0 on all 7 boards; `test_blocks.py` 4/4 MATCH (ss_v2 now from `shared/pcb/reference/`).
- v1 unit boards + generators + REMAINING.md moved with `git mv` to `Unit_Sensor/KiCAD/archive_v1/`. Your untracked files inside them (production/, DFM reports, HQDMF/, fabrication-toolkit-options.json) moved along, still untracked.
- `unit_power.json`, `unit_frontend.json` moved to `interfaces/archive/`. `boards.json` now: carrier, hub_module.
- `checks.py` 0/0 on carrier, hub_module.

### M1. Parts pass (done)
- New `parts.csv` rows: `U_TLA2528` (TLA2528**IRTER**, C2866175, JLC listing showed 4370 on 2026-12-06), `J_SKT_2x12_2.54` (HCTL PM254-2-12-Z-8.5, C2897413), `J_HDR_2x12_2.54` (XFCN PZ254V-12-24P, C492429), `J_GH-3_SMD` (JST SM03B-GHS-TB, C514175), `R_200k_0805` (C17539, basic), `C_1nF_0603` (C1588, basic), `R_11k_0603` (C25950, class unverified → treated as extended), `R_33k_0603` (C4216, basic). Reused: R_1k_0603, R_100k_0603 (ID 0x13), 1x8 socket/header, GH-2/GH-6, PH-2.
- **Deviation: TLA2528 order code.** You reported IRTET 30 / IRTER 0; the JLC part page for IRTER (C2866175) showed 4370 in stock. Same die, different reel. parts.csv uses C2866175: **re-check stock at the quote.**
- **Default applied: 8.5 mm distal socket.** No stocked 2x12 low-profile (≈ 5 mm) socket found. Pod-adapter stack ≈ 1.6 + 8.5 + 1.6 mm plus parts. Later option: two 2x6 5.0 mm sockets (Hong Cheng C42163126) end to end.
- **Headers are through-hole, `assembly = hand`** (like the existing module headers): stronger for a stack that gets stomped on. JLC THT assembly is an option at the quote.
- New KiCad symbol library `shared/pcb/symbols/hwlib.kicad_sym` (TLA2528, from TI SBAS961A §6; EP = pad 17 → GND); `sexp.load_lib('hwlib')` reads it. Footprint: KiCad `QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm` (LCSC package WQFN-16 EP1.7).
- EasyEDA footprints for the new LCSC numbers cached (used by `smt_check.py`).

### M2. Library: blocks, contract support, checks (done)
- `blocks.py`: `tla2528_adc` (address strap per Table 3, or `addr_net` to hand ADDR to the distal port), `adc_input_rc` (1k + 1 nF), `imu_socket_gy521`, `imu_module_lsm6dso32`, `power_switch_port`, `limb_port_host` (GH-6 + POD_3V3 tier-A jumper + 2.2k pull-ups + USBLC6-2 on SDA/SCL + 10k AUX_INT pull-up). blocks.csv: these six now `unproven`, in hwlib.
- **Choice: ADC A address 0x17 is ADDR tied straight to DECAP** (Table 3's 0 Ω, as a trace): one part fewer per pod.
- `interfaces.py`: `nc=(...)` leaves named contract pins open (refused for GND/rail pins); `"link": "cable"` contracts put both ends on F.Cu; GH connectors get `MP` = GND automatically.
- **Contract edit (imu_socket.json, before any board used it):** pin 7 IMU_AD0 gets `host_net: "GND"`, so the pod ties AD0 low through the contract instead of by hand. Pins 5/6 (XDA/XCL) are `nc` on both sides.
- `checks.py` rule 7 (Unit bus): TLA2528 ADDR only to GND/own-DECAP resistors or distal pin 24; every TLA2528 AIN has its series R from a CHn net + cap to GND, and no CHn lands on an ADC pin directly; exactly one IMU_INT pull-down, on the board hosting `imu_socket`; I2C pull-ups only where `"i2c_pullups": true`. `"unconnected"` per interface in boards.json; cable contracts want F.Cu on both ends.
- `test_blocks.py`: new `rev_a()` case: render + pin coverage of every new block, contract pinouts on pod/hub/IMU-module test boards, the bus rules clean on good boards and firing on 6 broken copies (ADDR to +3V3, ADDR resistor to +3V3, CH straight to AIN, missing cap, two IMU_INT pull-downs, pull-up on the pod). Fixed `new_blocks()`, which still referenced the contracts archived in M0.
- Results: `test_blocks.py` 5/5 MATCH; `checks.py` 0 errors / 0 warnings on carrier and hub_module.
- Note for the GY-521 fallback: its onboard 4.7k I2C pull-ups sit in parallel with the hub's 2.2k (≈ 1.5k total, ≈ 2.2 mA sink): within I2C fast-mode's 3 mA.

### M3. Console carrier without ESP (done)
- **Pre-check:** the uncommitted `carrier.kicad_pcb` was generator output from the paused layout batch (written the same second as `carrier_mount.json`; its 39 segments were the buck pre-route), not hand work. Backed up to the session scratchpad, then regenerated. Your `solder_mask_to_copper_clearance: 0.005` in `carrier.kicad_pro` is kept (the generator only replaces net classes). `hub_module.kicad_pro` untouched.
- `gen_carrier.py` rev 0.3: ESP32-S3-MINI-1, SW1 (EN gate), SW2/SW3, J11 expansion, 3 ESP LEDs, `ESP_3V3` jumper + TPs and the `mcu` section removed. Hub socket J12 pins 3/4 (ESP_DP/DN) open (`nc`, and `"unconnected"` in boards.json). New `Emitter.retire()` keeps every remaining ref unchanged (the buck pre-route and REMAINING.md name parts by ref).
- `gen_carrier_pcb.py`: no MINI-1 placement or antenna overhang; the USB-A row starts at the old J5 x (11.39), so **every remaining cut-out sits at the same x as rev 0.2** and `carrier_mount.json` only loses SW1. Buck pre-route and hub keep-clear rule unchanged.
- Two routing fixes on the way: host ESD U4 rotated 180° (its GND pin faced the CC resistors and got no fan-out via → loose pour fragment); USB-A GND pins added to the pre-route GND fan-out (USB1 pin 4 was on a via-less F.Cu fragment).
- Result: ERC 0; DRC 0 errors, 0 unconnected, parity 0, 26 silkscreen warnings; `checks.py` 0/0; header mating OK (26 pads). Parts 95 → 76. Extended parts 9 → 8 (MINI-1 gone).
- **USB skew is worse than rev 0.2** (each re-route differs): HOST 23.6 mm, P2 11.4 mm, others 4.5-9.2 mm. Tuning stays a KiCad item for you (REMAINING.md item 1).
- Hub module not regenerated (unchanged by design: hub B port 4 just has nothing attached).
- **User item:** rebuild `chassis/build_lower.py` to drop the switch cut-out (it reads `carrier_mount.json`). Not run here: your `measurements.md` has uncommitted edits and the chassis is outside this run.
- `carrier/jlc/` exports still show rev 0.2: refreshed in M7. Schematic PDF re-exported.

### M4. Unit hub (done)
- `Unit_Sensor/KiCAD/tools/gen_unit_hub.py` + `gen_unit_hub_pcb.py` → `unit_hub/`. 62 parts, 2-layer, **52 × 37 mm** (50 × 35 overflowed at the test pads; the plan's default allows ≤ 55 × 40). M2 holes at the corners; the right-hand pair sits inboard of the MINI-1's antenna keep-out, which covers the right 4.9 mm strip for the full board height.
- Edges: FMG GH-2 (J5) + power-switch GH-3 (J3) top; limb GH-6 (J4) bottom; USB-C (J1) + PH-2 (J2) left; antenna right. Both USBLC6 arrays placed at their connectors.
- Pins: FMG GPIO2, VBAT GPIO4 (ADC1, as v1); I2C GPIO8/9; IMU_INT GPIO7; AUX_INT GPIO10; LEDs GPIO21/38; UART0 on TPs. Nothing on straps but BOOT.
- Tier A: NC jumpers + TPs at the charger input (VBUS→CHG_VIN), LDO input (VSYS→LDO_VIN) and POD_3V3. Tier B: VBUS / +BATT / GND wire pads. The switch port feeds LDO_EN from LDO_VIN (so EN never exceeds the LDO's own input when that jumper is cut).
- Result: ERC 0; DRC 0 errors / 0 unconnected / parity 0 (30 silkscreen warnings); `checks.py` 0/0 incl. netlist parity. `unit_hub_mount.json` written for the enclosure draft.
- **Bug found and fixed in the shared schematic writer.** The first hub schematic was on A3; its tall power column reached the PWR_FLAG row, so the LDO_VIN flag's wire crossed U1's VBAT_SENSE label. KiCad merged the nets (ERC: only a *warning*, "multiple_net_names") and the first routed PCB carried **GPIO4 shorted to LDO_VIN**. `checks.py` missed it because it read the generator's intended netlist. Fixes:
  - `schematic.write` now refuses any label / pin end / power symbol that lands on another net's point or wire (hard error), and notes sections that overlap the flag strip.
  - `checks.py` rule 8: **netlist parity**, KiCad's own netlist from the .kicad_sch vs the generator's, pin for pin (kicad-cli; skipped without it). carrier 233 / hub_module 210 / unit_hub 181 pins match.
  - Hub schematic moved to A2; PWR_FLAGs dropped on +3V3 / +BATT (already driven by the LDO / charger outputs). Re-routed from the corrected schematic.
  - The carrier and hub-module schematics pass the new checks unchanged (verified by writing them to a temp folder).
- `pcbgen.post_route`: new `edge_vias` step (pulls a via within 0.3 mm of the outline inward, dragging its tracks; Freerouting only keeps 0.2 mm); `widen` keeps 0.36 mm from the edge box (the box includes the Edge.Cuts line width: a widened rail landed 0.286 mm from the edge).
- `test_blocks.py` renders each test section in its own box (they overlapped on purpose before; the new check refuses that). 5/5 MATCH.
- USB D+/D- skew 15.5 mm: irrelevant at the ESP32-S3's full speed (12 Mb/s).

### M5. Limb pod + IMU module (done)
- `Unit_Sensor/KiCAD/tools/gen_unit_pod.py` + `gen_unit_pod_pcb.py` → `unit_pod/`, `imu_module/`. Run paused mid-M5 at your request (chassis PETG walls, committed separately as c75c574 / fe4f2bf) and resumed.
- **Pod: 40 × 30.5 mm, 2-layer, 49 parts** (51 footprints with the two holes). GH-6 limb port (J1) on the top edge; IMU socket J3 (1x8, GY-521 order) below it; ADC A (U1, 0x17: ADDR tied to its DECAP) left, ADC B (U2, ADDR = distal pin 24) right, each rotated so AIN0-7 face the socket in channel order, with 1 nF caps at the pins and 1k resistors below, both in channel order; 2x12 distal socket J2 on the bottom.
- **Frozen in `distal_port.json` → `"geometry"`** (the adapters in M6 inherit it): socket pin 1 (6.03, 25.2), pin 2 (6.03, 27.74), M2 holes Ø2.2 at (1.69, 25.2) and (38.28, 25.2), adapter top edge y = 23.3, pod width 40. Keying: both holes sit on the pin-1 row but off-centre relative to the socket, so an adapter turned 180° misses them by 2.54 mm. The generator now refuses to run if the pod drifts from these numbers (it caught one drift during the silkscreen fixes).
- **IMU module: 21 × 16 mm (GY-521 outline)**, LSM6DSO32 + 2 × 100 nF, 1x8 header on the back. SA0 = pin 7, tied low on the pod → 0x6A; INT1 → pin 8; SDx/SCx to GND, CS to VDDIO (I2C), INT2/OCS_Aux/SDO_Aux open (datasheet Table 2). Header pin 1 at (1.61, 1.7) from the module corner; 0.5 mm corner radius (the 8-pin header spans 20.6 of 21 mm).
- Results: pod ERC 0, DRC 0 errors / 0 warnings / 0 unconnected / parity 0. IMU module DRC 0 / 0 / 0 / 0; **ERC 1 warning (pin_to_pin)**: SDx shares the GND net with its PWR_FLAG (KiCad's default matrix flags bidirectional vs power output). Wiring per datasheet; left as is. `checks.py` 0/0 on all 5 boards (contracts: limb_port module, distal_port host, imu_socket host/module with pins 5/6 open, unit-bus rules, netlist parity 153 / 21 pins). `test_blocks.py` 5/5 MATCH.
- **Shared tooling (`pcbgen.py`): via drill spacing.** Freerouting spaces vias by copper clearance only, which left pairs of drills 0.46-0.50 mm apart (KiCad `hole_to_hole`; JLC's different-net minimum is 0.5 mm). Two fixes: the DSN now carries a `via_via` clearance (0.2 mm copper = 0.5 mm between 0.3 mm drills; A/B on the pod: 2 close pairs → 0), and `post_route`'s via nudge also pushes apart any pair still under 0.5 mm (8 directions, up to 3 retry passes). `post_route` logs the as-routed count.
- **Already-routed boards not regenerated.** DRC now shows `hub_module` with 4 USB via pairs at 0.44-0.49 mm drill spacing (P4_DN/HOST_DN 0.44, P1_DP/P2_DN 0.44, P5_DN/P4_DN 0.47, P3_DN/P2_DP 0.49). Your JLC DFM report for hub_module doesn't appear to flag hole spacing. Regenerating would re-route the whole board (and change USB skew), so it's left for you to decide. carrier and unit_hub have no hole_to_hole warnings.
- Pod and IMU silkscreen fixes: board label on one back-side line (a second line sat on the socket pads); J1 reference hidden (no room between J1 and the IMU socket outline); IMU pin names one per pin; IMU socket row 0.4 mm lower (8.5) so the module's header silk stays on the board while the module outline (and with it adapter_top) stays put.

### M6. Adapters (done)
- `Unit_Sensor/KiCAD/tools/gen_adapter.py` + `adapters/specs/{foot_adapter_r,foot_adapter_l,surrogate_adapter}.json` → `adapters/<name>/`. One template: the pod's frozen frame from `distal_port.json` (outline x 0..40 from adapter_top down), 2x12 header J1 on the back, the two M2 holes, pin-1 silk, ID resistor R1 (ADDR_B → GND). Each board's header is checked pad-for-pad against the pod socket (`mating()`: 24/24 on all three).
- **foot_adapter_r** (40 × 19 mm, 19 parts, ID 33k → 0x12): FPC-20 J2 flush on the bottom edge; pins 7/15 +3V3, 10 GND, 20 NC; 16 × 200k 0805 pull-downs in channel order. The v1 `channel_map.json` turned out monotonic: **CH0-15 = FPC pins 19, 18, 17, 16, 14, 13, 12, 11, 9, 8, 6, 5, 4, 3, 2, 1**, i.e. CH c = geometric zone `ch_to_zone[c]` exactly as v1 (the generator checks this against the archived map), so firmware zone maps carry over.
- **foot_adapter_l** (same board, ID 11k → 0x11): `"mirror": true`, FPC pin k = the right adapter's pin 21−k net: CH0-15 on pins 2, 3, 4, 5, 7, 8, 9, 10, 12, 13, 15, 16, 17, 18, 19, 20; **+3V3 on pins 6/14, GND on 11, pin 1 NC.** The generator checks that left zone n lands on right zone n's CH (16/16). This follows unit_board_plan §5.2 literally (the left insole's tail pinout is the right one's reversed); **confirm against the real left insole before ordering** (meter which tail pins are the commons).
- **2026-12-06 swap:** the user confirmed the 7/15 pinout belongs to the LEFT insole (right is its reverse). `foot_adapter_l` is now the base spec (pins 7/15 +3V3, 10/20 NC, ID 11k) and `foot_adapter_r` its mirror (6/14 +3V3, 1/11 NC, ID 33k). Pin 10 was GND in the first spec; the user confirmed 10 and 20 are unconnected on the insole, so both are NC now. Both regenerated: DRC clean, mating 24/24, checks.py OK. The two bullets above describe the original (swapped) assignment.
- **surrogate_adapter** (40 × 33 mm, 37 parts, ID 100k → 0x13): per CH an R_top / R_bot 0805 pair; breakouts J2 (CH0-7), J3 (CH8-15), J4 (+3V3, GND, SDA, SCL, AUX_INT, GND), all 1x 2.54 mm hand-solder. Values from the 0805s already in parts.csv (10k/47k/100k/200k/220k, no new parts): 14 distinct dividers, **min 60 codes apart** at 12 bits (1 % parts move a reading ≤ 20), CH5 = 10k/10k pot stand-in (2048), CH7 and CH15 = R_bot only (R_top DNP: an unplugged sensor, reads 0; the plan's "two open channels", made deterministic instead of floating). `surrogate_expected.json` has the code per CH and a ±24 code window. Neighbouring channels alternate low/high so a solder bridge shows.
- `checks.py`: new adapter-ID rule on every board with the distal_port module side: ADDR_B may only reach header pin 24 and one fitted resistor to GND, whose value must match `"adapter_id"` in boards.json (11k/33k/100k). Tried on mutated copies: wrong ID, a pull-up on ADDR_B and a second ID resistor all fire. (Not yet a permanent case in `test_blocks.py`.)
- Results: ERC 0 on all three; DRC 0 errors / 0 warnings / 0 unconnected / parity 0 on all three; `checks.py` 0/0 on all 8 boards.
- JLC: the 11k ID resistor (C25950) is the only extended part besides the FPC (left adapter: 2 extended, right: 1, surrogate: 0).

### M7. Verification, status, docs (done)
- `checks.py` 0 errors / 0 warnings on all 8 boards; `test_blocks.py` 5/5 MATCH.
- JLC BOM/CPL regenerated for every assembled board (`<board>/jlc/`). `smt_check.py`: every placement lands on its pads in JLC's own footprints (the cache was filled for 12 LCSC numbers with `--fetch`; public part numbers only). Rotations JLC's footprints corrected: pod U1/U2 0 → 90, hub D3 0 → 180, hub_module RN1-4 90 → 270. No package is left unchecked.
- `status_sheet.py`: boards = carrier, hub_module, unit_hub, unit_pod, imu_module, 3 adapters (v1 dropped). New gate rows for TLA2528 ADDR, IMU_INT, LDO_EN and the left-insole check. The Items sheet keeps your rows, drops those of boards that left `boards.json`, and seeds the new boards. The imu_module ERC warning is accepted. Your manual columns (hub_module's DFM entries included) are kept.
- `Unit_Sensor/KiCAD/REMAINING.md` written (status table, KiCad review list per board, bring-up order). The carrier `REMAINING.md` notes that the chassis rebuild is done.
- `datasheet_audit.md`: Rev A section (TLA2528 against SBAS961A, input RC, IMU socket/module, power-switch port vs the AP2112 EN levels, limb port). Two corrections: the address table is **Table 2** (blocks.py cited Table 3), and the input-RC docstring's "< 1 % kick" is really **1.2 % of the previous channel's step** → firmware OSR ≥ 8. `surrogate_expected.json` now carries `kick_codes` per channel.
- `verification_gate.md`: Rev A run table. `manual_items.md`: a "Rev A" section with your steps; stale v1 references and the `jlc.py` command line fixed.
- `feature_status.xlsx`:
  - to `3 Implemented`: US-01/02/04/05/06/20/31/33 and BC-14 (chassis CAD);
  - to `2 Designed` (hardware routed, firmware pending): US-03/10/11/16;
  - Realized-by updated (SH-02, SH-04 and the rows above).
- `roadmap.md`: Phase 2 ESP removal and Phase 3 items ticked; the chassis line updated.
