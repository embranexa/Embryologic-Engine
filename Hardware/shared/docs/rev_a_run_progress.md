# Run progress: wearable Unit Sensor Rev A + carrier without ESP

Plan: `rev_a_run_plan.md`. Branch: `unit-rev-a-wearable` (one commit per milestone, no push). Started 2026-12-06.

## Summary
_(written at the end of the run)_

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
