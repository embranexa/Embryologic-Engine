# Unit Sensor Rev A (wearable): remaining items before ordering

Rev A is the wearable split from `Unit_Sensor/unit_board_plan.md` v2: a **hub** on the torso / upper limb (ESP32-S3 SuperMini on sockets, LiPo, charger, FMG, power-switch port) and a **limb pod** at the wrist / ankle (2x TLA2528 = 16 channels, LSM6DSV IMU + GY-521 fallback socket), joined by a GH-6 cable. Transducers plug into the pod through a frozen 2x12 **distal port** via passive adapters, which identify themselves with one resistor. Every board is generated from `shared/pcb/hwlib` blocks and contracts, then autorouted. The v1 bench boards (unit_host, unit_power, unit_frontend, loopback, dorsal_pod) are in `archive_v1/`: don't order them.

| Board | Folder | Layers | Size | Parts | Generator |
| --- | --- | --- | --- | --- | --- |
| Hub (rev A3, leg-axis) | `unit_hub/` | 2 | 48 × 34 mm | 59 | `tools/gen_unit_hub.py` + `gen_unit_hub_pcb.py` |
| Limb pod | `unit_pod/` | 2 | 40 × 30.5 mm | 53 | `tools/gen_unit_pod.py` + `gen_unit_pod_pcb.py` |
| Foot adapter R | `adapters/foot_adapter_r/` | 2 | 40 × 19 mm | 19 | `tools/gen_adapter.py` + `adapters/specs/` |
| Foot adapter L | `adapters/foot_adapter_l/` | 2 | 40 × 19 mm | 19 | same (mirror of R) |
| Surrogate adapter | `adapters/surrogate_adapter/` | 2 | 40 × 33 mm | 37 | same |

Contracts: `limb_port.json` (hub ↔ pod cable), `imu_socket.json` (pod ↔ GY-521 fallback, INT through the pod's INT select jumper), `distal_port.json` (pod ↔ adapter; its `"geometry"` block is frozen: socket pins, holes, adapter top edge).

**Hub power-state senses (2026-12-10 19:40):** GPIO5 `CHG_DET` = TP4054 CHRG through a B5819W (cathode on CHRG) with a 10k pull-up to 3V3: low = charging (the diode blocks CHRG's 47k pull-up to the 5 V charger input). GPIO6 `USB_SENSE` = VSYS/2 (100k/100k + 100 nF): ~2.5 V on USB, <= 2.1 V on battery. GPIO1 `SW_SENSE` = BATT_SW/2: cell/2 with the switch on, 0 with it off (the divider also holds BATT_SW down while the P-FET is off). Firmware states: battery / charging / charged / switch off on USB = charge-only (deep sleep). Off-state drain from the cell: VBAT divider ~21 uA + charger and FET leakage; the two new dividers draw nothing with the switch off and no USB. No new unique parts (24 BOM lines). Board re-generated and re-routed (still 48 x 34); hand fix: J5 pad 1 +3V3 leaves from the pad end (router exit grazed the mask by 0.042 mm). Left: C6 pad 2 GND at 0.039 mm (the pod's R16 at 0.039 passed JLC). **Re-upload gerbers + BOM + CPL: PCB + SMT DFM and the Economic check.** DFM 19:42: SMT clean; PCB one danger, mask opening exposing trace 0.05 mm at J4 pad 3 (the SDA track ran up beside its own pad, a near-miss `mask_grazes` does not catch because the track does not touch the pad) -> SDA now leaves from the pad end; DRC clean. Re-upload gerbers once to confirm. **Re-DFM 19:50: mask danger 0; J2 swapped to XUNPU C3029440 (JST C295747 shortfall); Assembly Order 24/44 all matched, Economic.**

**Hub rev A3 leg-axis relayout (2026-12-10 22:50):** same schematic and BOM; placement and routing new. The long edge runs along the leg: SuperMini turned 90° clockwise (USB-C on the top edge; J7 5V/GND/3V3 row on the right, J1 TX/RX row on the left; pin 1 at the USB end), 1 mm right of centre so J2 fits between the left hole and J1. J5 FMG on the left short edge, J4 limb + J6 marker on the right short edge, J2 LiPo + J3 switch lead on the bottom edge. Still 48 × 34 (SIZES now grows only in x, along the leg). The 19:40-19:50 hand fixes (J4 / J5 pads) went with the old routing; `gen_unit_hub_pcb.py` now necks 0.5 mm rail stubs that graze a small pad back to 0.3 mm (R3 pad 1 was the repeat case). Picked from several router runs: DRC 0 errors / 0 unconnected / parity 0, mask grazes none, ERC 0, checks.py 0/0, overlay 44/44, BOM 24 lines / 44 placements. **Re-upload gerbers + BOM + CPL: PCB + SMT DFM and the Assembly Order.** **DFM 23:14:** SMT clean (5 edge connectors at 0.22 mm by design). PCB: one danger, mask opening exposing trace 0.07 mm at J4 pad 3 SDA, the same pattern as 19:42 and just above `mask_grazes`' 0.05 mm tolerance -> **hand-fixed** (SDA leaves straight out of the pad's inner end, then 45°; a generator re-run loses it). Q1 pad 1 at 0.063 mm left (warning class). All visible silk text strokes raised to 0.15 mm (JLC line-width flags; the pod's "J1: HUB" was 0.1 mm = danger). User silk labels typed into Reference fields ("J2: LIPO", "U1: ADC") broke schematic parity: converted to plain references + footprint text `${REFERENCE}: label`. Use Add Text (or a footprint text field) for labels, never the Reference field. **Hub: one more PCB DFM after the silk tidy.**

## Before ordering (checklist, 2026-12-10)

Done: DRC / ERC / checks.py, SMT overlay, JLC DFM (PCB + SMT), JLC Economic on all 5 boards; 1:1 paper print waived.

1. [x] **Hub connector layout (done 2026-12-10, rev A3):** leg-axis layout. The long edge runs along the leg; SuperMini turned 90° (USB-C on the top long edge, antenna end inboard), J5 FMG on the left short edge, J4 limb + J6 marker on the right short edge (both cables run to the hand / foot), J2 LiPo + J3 switch lead on the bottom edge (internal). Still 48 × 34. Regenerated, re-routed and re-checked; `jlc/` re-exported.
2. [x] **KiCad review pass** (done 2026-12-10): you checked 2 / 3 / 6 / 7 / 11; item 1 (hub power path, D4 / D5 cathodes on CHRG / VSYS, Q1 source on +BATT) and item 5 (pod: CHn -> J2 -> 1k -> 1 nF -> ADC, CH0-7 on U1, CH8-15 on U2) verified from the netlist. Item 0 (SuperMini measurements) waits for the modules.
3. [x] **Hub silkscreen tidy** (done 2026-12-10 by you: KiCad silk warnings 0; labels as footprint text `${REFERENCE}: label`; all silk strokes 0.15 mm).
4. [x] **Hub + pod re-upload** (2026-12-10 23:27 / 23:29): PCB + SMT DFM clean apart from understood flags (hub mask danger 0 after the J4 pad 3 fix); Assembly Orders hub 24 lines / 44 placements ($12.57), pod 9 / 46 ($40.30), all matched, 0 warnings.
5. [ ] **JLC assembly preview, all 5 boards:** rotation, polarity, pin 1. Hub: D4 / D5 cathodes, LEDs, J2 PH-2 pin 1 = +BATT. Adapters: FPC J2 slot toward the board edge (black flip lid inboard), pin 1.
6. [ ] **Live stock at the order quantity:** TLA2528IRTER (C2866175), LSM6DSV (C41785564), XUNPU PH-2 (C3029440), FPC (C19269370); accept the extended-part count.
7. [ ] **Place the JLC order** (gerbers + `jlc/` BOM + CPL per board, Economic).
8. [ ] **Hand parts (LCSC / elsewhere):** hub 2x 1x9 8.5 mm sockets (C2897372), pod 2x12 8.5 mm socket (C2897413), adapter 2x12 male headers (+ surrogate 1x8 / 1x8 / 1x6), optional pod 1x8 socket (GY-521); ESP32-S3 SuperMini (one per hub + spare); 1:1 GH-6 cable; GH-2 / GH-3 leads (FMG, marker, switch); LiPo with a PH-2 lead; enclosure switch; IR LED.

## Status (2026-12-06; hub rev A2 + pod LSM6DSV 2026-12-10)

| Check | Hub | Pod | Foot R | Foot L | Surrogate |
| --- | --- | --- | --- | --- | --- |
| ERC | 0 | 2 warnings (LSM SA0/SDx on GND: accepted, as on the old IMU module) | 0 | 0 | 0 |
| DRC errors / unconnected / parity | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| DRC warnings | 18 silkscreen | 0 | 0 | 0 | 0 |
| `checks.py` (contracts, bus rules, adapter ID, netlist parity) | clean | clean | clean | clean | clean |
| Header mating (`mating()`) | n/a (cable) | sockets | 24/24 on pod J2 | 24/24 | 24/24 |
| SMT overlay vs JLC footprints | 44/44 | 46/46 | 18/18 | 18/18 | 31/31 |
| JLC extended parts | 5 (GH-2/3/6, 33R 2512, PH-2 LiPo: XUNPU C3029440 after a JST C295747 shortfall) | 3 (GH-6, TLA2528, LSM6DSV) | 1 | 1 | 0 |
| JLC Standard-only parts | 0 | 0 | 0 | 0 | 0 |
| JLC DFM (PCB + SMT), current files | clean (12-10 23:27, rev A3) | clean (12-10 23:29) | clean (12-09) | clean (12-09) | clean (12-09) |
| **JLC Economic verified** (Assembly Order tool: every line matched, qty > 0, no Warning) | 24 lines / 44 placements, est. $12.57 (12-10 19:50) | 9 lines / 46 placements, est. $40.30 | yes | yes | yes |
| Left before ordering | preview, stock | preview, stock | preview | preview | preview |

**JLC DFM 2026-12-10 17:03 (regenerated hub):** PCB = the same understood flags as 12-09 (12 THT-to-SMD at the hand THT test pads, 4x 0.6 mm USB-C shell slots, silkscreen JLC clips, 12 NPTH 'PTH without pad' = mounting holes); pad-to-line 0.15 mm warning x1; **mask-exposing-trace danger 0** (the old Q2 issue is gone). SMT = pin-edge 33-36 (model offsets, as before), 5 parts 0.16 mm from the edge (edge connectors, by design), ESP antenna past the outline (by design), plus one NEW warning: component collision 0 mm, SW1 (now JLC-placed) vs the MINI-1. Datasheet bodies are 0.9 mm apart (SW1 pads 1.2 mm), so it is JLC's 3D models: confirm in the assembly preview. JLC BOM tool: duplicate-LCSC lines (J5/J6 GH-2, SW1/SW2) were left Unconfirmed at qty 0; jlc.py now writes one line per LCSC (BOM re-exported, CPL unchanged): re-upload the BOM. U1 (ESP32-S3-MINI-1-N8, C2913206) also came back qty 0 with no warning: check its stock / pre-order state on the order page.

**JLC DFM 2026-12-10 18:52 / 18:54 (hub rev A2, pod with LSM6DSV):** pod = understood flags only (THT-to-SMD at the sockets, silkscreen, mask-exposing-trace warnings at 0.15 mm, one edge connector; TLA2528 pin-edge 0.01 mm x32 and "lead area" x2 = JLC model offsets, the overlay matches JLC's footprint 46/46). Hub = understood flags (THT-to-SMD at the sockets / wire pads, silkscreen, NPTH holes, edge connectors 0.22 mm) plus ONE danger: mask opening exposing trace 0.02 mm at Q1 pad 1 (PWR_G track left the pad diagonally then ran 0.023 mm along its top edge, the old Q2 pattern). **Hand-fixed** (exit from the pad's left end, then turn; C2 pad 1 +3V3 dogleg 0.042 mm straightened too), zones refilled, DRC 0 / 0 unconnected. A hub regen loses it: both PCB generators now print `mask_grazes` (pcbgen) after DRC, so a recurrence shows. Hub re-DFM 2026-12-10 19:01 on the fixed gerbers: mask-exposing-trace danger 0 (0.2 mm, good); everything else as above.

**2026-12-10, imu_module: LSM6DSO32 -> LSM6DSOTR (C2655100)** so that every board can go JLC Economic (the LSM6DSO32, C1864162, is Standard-only; the user confirmed the LSM6DSOTR is Economic OK). Same LGA-14 footprint, pinout and WHO_AM_I (0x6C); range drops from +-32 g to +-16 g and the FS_XL codes differ (firmware). Edited in place, with no regen: schematic fields (Value/MPN/LCSC/Purpose/title/section label), PCB Value + silk text, BOM re-exported (CPL unchanged), overlay 3/3. Gerbers differ only in the silk text: **re-export gerbers + re-upload BOM**. Economic blocker left: hub U1 ESP32-S3-MINI-1-N8.

**2026-12-10, unit_hub PCB regenerated (preferred-part swaps):** U3 MCP73831 -> TP4054 (C32574, preferred: same pins and 1000/R_prog; its CHRG pin keeps a ~20 uA pull-down when charging ends, so R21 = 47k 0402 CHRG pull-up from CHG_VIN keeps the charge LED dark). U2 + U5 USBLC6 -> SRV05-4 (C85364, preferred): U2 (USB) uses one channel per line (pins 4/6 open, ~3.5 pF like the USBLC6); U5 (I2C) keeps the USBLC6 pin-out (~7 pF, irrelevant on I2C). Hub extended parts 9 -> 7. R21 did not fit the routed board, so `gen_unit_hub_pcb.py` was re-run: placement, outline, holes and unit_hub_mount.json are unchanged (placer is deterministic), routing is new. DRC = the same 33 silkscreen warnings, 0 unconnected, parity clean; antenna strip clear; overlay 49/49. **The 2026-12-09 Q2 pad-1 hand edit is gone and no longer needed**: the new autoroute leaves pad 1 from its right end (the rule the hand edit enforced). Freerouting is not deterministic: a later re-run can differ (one gave 3 copper-to-edge errors), so check DRC after any regen. USB pair skew 7.2 mm: irrelevant at full speed. **Re-run JLC DFM (PCB + SMT) on the new gerbers, BOM and CPL.**

**2026-12-10, unit_hub:** RESET/BOOT buttons SW1/SW2 (TS-1187A, C318884, JLC *basic*: placed free on Economic) moved from hand-solder to JLC assembly. Only the schematic property and jlc/ BOM+CPL changed; the PCB is untouched (Q2 hand edit intact). `smt_check.PIN_MAP` maps EasyEDA's 1-4 pad numbers onto KiCad's 1,1/2,2. **Re-run JLC DFM (SMT) on the new BOM/CPL** before ordering. Status LEDs recoloured to the only basic 0603 colours (no basic blue exists in any size): D1 TX blue -> WHITE C2290, D2 status/error yellow -> RED C2286, D5 power green -> WHITE C2290. Forward voltages match the old parts, so R values are unchanged. Now JLC-placed; the only hand-solder part left on the hub is the LiPo PH-2. (PCB since regenerated, see above.) Foot L's 11k ID resistor stays C25950 (extended): no basic 11k exists, and TLA2528 ADDR needs 11k +/-5%.

JLC DFM (2026-12-09, all six boards): PCB passes on every board with only understood flags (THT-to-SMD on hand-soldered THT, silkscreen JLC clips, 0.13-0.15 mm spacing within JLC's 0.09 mm, the hub's 0.6 mm USB-C slots). SMT: pin-edge dangers are JLC model offsets (check in the assembly preview); a few connectors sit 0.16-0.47 mm from the edge by design. The hub's one mask danger (Q2 pad 1 track 0.03 mm from the pad edge) was fixed by hand on 2026-12-09 and re-checked clean. (Superseded 2026-12-10: the hub was regenerated and the new autoroute already exits pad 1 to the right; no hand edit left.) That reroute was a hand edit (the exit from Q2 pad 1 must leave from the pad's right end before turning).

The IMU module's ERC warning: SDx (LSM6DSO32 pin 2) is tied to GND as the datasheet asks, and KiCad flags any bidirectional pin sharing a net with the GND PWR_FLAG. Accepted in `pcb_status.xlsx`.

JLC files: `<board>/jlc/<board>_bom_jlc.csv` + `_cpl_jlc.csv` (upload these, not a plugin's `production/` output). Rotations JLC's own footprints corrected (check them in the assembly preview): **pod U1/U2 TLA2528 0 → 90**, **hub D3 0 → 180**. No package is left with an unverified rotation.

## KiCad review pass (needs you)

1:1 paper print: **waived 2026-12-10** for hub and pod (no parts on hand); check the SuperMini and connectors against the boards on arrival.


Close KiCad before re-running a generator: each PCB generator rebuilds its board and deletes the routing. Freerouting differs run to run; every run must come out clean, but traces move.

### Hub (`unit_hub/`, rev A3: ESP32-S3 SuperMini, leg-axis layout, 2026-12-10)
0. **MEASURE A SUPERMINI on arrival, before soldering the sockets** (kept as assumed on 2026-12-10: no module on hand): pin row to pin row (`MOD_ROW`, 15.24 mm assumed) and pin 1 from the USB end (`MOD_P1`, 1.6 mm assumed), in `tools/gen_unit_hub_pcb.py`. A wrong row spacing means the module won't plug in. Pinout (USB up: left TX RX 1-7, right 5V GND 3V3 13-8) confirmed by you against the listing.
1. **Power path:** +BATT (J2) -> Q1 AO3401A (gate on J3 pin 1: enclosure switch to GND = on, R 100k pull-up = off) -> D5 B5819W (OR diode) -> VSYS = SuperMini 5V/VBUS pin -> its ME6217 -> 3V3 pin = hub +3V3. USB: VSYS 5 V, D5 blocks, TP4054 (input VSYS through JP1) charges the cell. USB powers the ESP even with the switch off. Power senses: D4 B5819W (cathode on CHRG) + R6 10k -> GPIO5 CHG_DET; VSYS/2 -> GPIO6; BATT_SW/2 -> GPIO1. In the preview: D4 cathode toward U1 (CHRG), D5 cathode toward VSYS.
2. **Antenna:** pour-free rule area under the module's far (bottom) 4.5 mm, inboard (added after routing, so tracks to socket pins 8-9 may cross it). The module sits ~10 mm above the hub. Keep metal off the enclosure over it.
3. **Connectors (rev A3):** J5 FMG left edge; J4 limb (GH-6, ESD U2 inboard of it) + J6 IR marker right edge; J2 LiPo (`+` beside pad 1) + J3 switch lead bottom edge. All beside the module, not under it. Exposed through the enclosure: USB-C, J4, J5, J6 (switch actuator only; J2 / J3 internal).
4. **Silkscreen (rev A3: 14 DRC warnings: 8 silk_overlap, 5 silk_over_copper, 1 silk_edge_clearance; tracker column `Silkscreen`):** reference labels on pads / overlapping. Tidy by hand in KiCad; then re-export `jlc/` and re-run the PCB DFM (the CPL does not change). Do not re-run the generator afterwards: it undoes the silk edits and nothing else (rev A3 has no hand-fixed tracks: the generator necks grazing rail stubs itself). Check PH-2 `+`, GH pin 1, the USB / 5V / TX marks.
5. **Enclosure:** `unit_hub_mount.json` carries the outline, holes, connector boxes and the module envelope (top ≈ 13.4 mm above the board, USB-C at the top edge, centre x 25). Layout sketch: https://claude.ai/artifact/WzLvk42yyXtHLPAKJbuDD1 (proposal drawing; the json is authoritative).

### Limb pod (`unit_pod/`)
5. **Input RC order:** ADC A left, B right, each with its 1 nF caps at the pins and 1k resistors below, in channel order toward the socket. Check nothing tall sits under the adapter or the IMU module (8.5 mm sockets; the adapter header's plastic takes 2.5 mm of that).
6. **Keying:** the two M2 holes sit on the socket's pin-1 row, off-centre, so a 180°-rotated adapter misses them by 2.54 mm. Pin-1 silk on both boards.
7. **J1 reference is hidden** (no room between the GH-6 and the IMU socket outline).

### IMU module: retired 2026-12-10 (`archive_imu_module/`)
8. The LSM6DSV now sits on the pod (U3, 0x6A). JP1 INT SEL (top-left, outside the GY-521 outline): as shipped A-C is bridged by a trace (LSM INT1 -> IMU_INT). To use a GY-521 instead: cut A-C, bridge C-B, fit J3 (1x8 socket) and plug the GY-521 in.

### Adapters (`adapters/`)
9. ~~Foot adapter tail pinout~~ **Resolved 2026-12-06:** left tail commons on 7/15 (foot_adapter_l is the base spec, 11k), right is the mirror (foot_adapter_r: +3V3 on 6/14, pins 1/11 NC, 33k). Both regenerated, DRC clean.
10. **FPC contact side and pin 1** vs the XUNPU datasheet section A-A. The insole tail has contacts on **one face only**; the XUNPU connector is listed as contacting both faces (top and bottom entry). So the tail makes contact either way up, but upside down its pin order reverses (pin p -> 21 - p): check in the preview that J2 pin 1 matches the spec, and insert the tail contacts-up as specified. A reversed tail shows at bring-up as a zone permutation, not as dead channels.
11. **Surrogate values:** the fitted R_top / R_bot pairs and `surrogate_expected.json` (code per CH, ±24 window). CH7 and CH15 carry R_bot only (an unplugged sensor: reads 0).

## Still open (not layout)

- **Stock:** TLA2528IRTER (C2866175) at the order quantity (your earlier check: IRTET 30 / IRTER 0; JLC's page showed IRTER 4370 on 2026-12-06). LSM6DSV (C41785564): 932 at JLC (jlcparts, 2026-12); the GY-521 (MPU6050) is the fallback.
- **Stack height:** 8.5 mm distal socket (no low-profile 2x12 stocked). Pod + socket + header plastic + adapter ≈ 14.2 mm plus parts.
- **Enclosures:** hub and pod enclosures are drafted from `unit_hub_mount.json` and the frozen distal geometry (plan M8), not yet built.
- **GY-521 fallback I2C:** its onboard 4.7k pull-ups sit in parallel with the hub's 2.2k (≈ 1.5k, ≈ 2.2 mA): within fast mode.

## Bring-up order

1. Hub alone, SuperMini out: meter VBUS-to-5V continuity on the SuperMini (copies vary). Bench supply on the battery pads (3.7 V, 100 mA limit), switch closed: VSYS ≈ 3.4 V at the 5V socket pin. Plug the SuperMini in: 3V3 at the test pad. Then USB: VSYS 5 V, charge LED on.
2. GH-6 cable: beep pin n to pin n (prebuilt GH cables are often reversed).
3. Pod + **surrogate adapter**: the hub firmware reads ADC A at 0x17 and ADC B at 0x13; compare against `surrogate_expected.json`.
4. On-board LSM6DSV (WHO_AM_I 0x70 at 0x6A), or the GY-521 (0x68) after the JP1 swap.
5. Foot adapters with the insoles (ADC B at 0x12 right / 0x11 left).

## Regenerating

From `Unit_Sensor/KiCAD/`, KiCad's python:

```
python3 tools/gen_unit_hub.py && /usr/bin/python3 tools/gen_unit_hub_pcb.py
python3 tools/gen_unit_pod.py && /usr/bin/python3 tools/gen_unit_pod_pcb.py      # pod
/usr/bin/python3 tools/gen_adapter.py [name ...]                                # all adapters from adapters/specs/
/usr/bin/python3 ../../shared/pcb/hwlib/checks.py                               # every board in boards.json
/usr/bin/python3 ../../shared/pcb/hwlib/jlc.py <board>.kicad_sch <board>.kicad_pcb <board>/jlc
```

The pod generator refuses to run if the pod drifts from the frozen `distal_port.json` geometry.
