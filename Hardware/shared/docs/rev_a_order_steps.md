# Rev A order: your steps, in detail

Everything left between the generated boards and a paid JLC order that only you can do. Work top to bottom; each step says when it's done. Record results in [`shared/pcb_status.xlsx`](../pcb_status.xlsx) (Boards sheet manual columns, Items sheet `Done`), then run `python3 shared/pcb/hwlib/status_sheet.py` from `Hardware/`.

Boards in this order:

| Board | Folder | Layers | PCBs | Assembled | Extended parts |
|---|---|---|---|---|---|
| carrier rev 0.3 | `Battle_Console/KiCAD/carrier/` | 4 | 5 | 2 | 8 |
| hub_module | `Battle_Console/KiCAD/hub_module/` | 4 | 5 | 2 | 2 |
| unit_hub | `Unit_Sensor/KiCAD/unit_hub/` | 2 | 5 | 5 | 8 |
| unit_pod | `Unit_Sensor/KiCAD/unit_pod/` | 2 | 5 | 5 | 2 |
| imu_module | `Unit_Sensor/KiCAD/imu_module/` | 2 | 5 | 5 | 1 |
| foot_adapter_r | `Unit_Sensor/KiCAD/adapters/foot_adapter_r/` | 2 | 5 | 2 | 1 |
| foot_adapter_l | `Unit_Sensor/KiCAD/adapters/foot_adapter_l/` | 2 | 5 | 2 | 2 |
| surrogate_adapter | `Unit_Sensor/KiCAD/adapters/surrogate_adapter/` | 2 | 5 | 2 | 0 |

Quantities are the roadmap's (Phase 5). The carrier and hub_module both changed after the 2026-12-05 DFM run (carrier rev 0.3; hub_module regenerated at 23:58 with the decoupling fix), so **every board needs a fresh DFM**.

---

## 1. Insole tail pinout ✅ done 2026-12-06

Read visually (the insoles are transparent). Pin 1 is the leftmost contact viewed from outside the ankle, with the tail entering the adapter's bottom edge.

| Foot | Sensor commons (+3V3) | Unused | Adapter |
|---|---|---|---|
| Left | 7, 15 | 10, 20 (NC on the adapter) | `foot_adapter_l`, base wiring, ID 11k |
| Right | 6, 14 | 1, 11 (NC on the adapter) | `foot_adapter_r`, mirror of the left, ID 33k |

The 7/15 pinout had first been booked as the right insole's. The specs were swapped and both adapters regenerated (DRC clean, header mating 24/24, checks.py OK, JLC BOM/CPL refreshed). Both feet share one channel map.

**Optional, at bring-up:** press single zones and check that zone n reads on the CH that `archive_v1/unit_frontend/channel_map.json` gives for it.

---

## 2. KiCad review pass

General rules:
- **Close the board in KiCad before running any tool on it**, and **never re-run a PCB generator after you start editing**: generators rebuild the board and throw your routing away.
- After any edit: Inspect → Design Rules Checker (refill zones first: `B`), then from `Hardware/`:
  ```
  /usr/bin/python3 shared/pcb/hwlib/checks.py
  /usr/bin/python3 shared/pcb/hwlib/jlc.py <dir>/<board>.kicad_sch <dir>/<board>.kicad_pcb <dir>/jlc
  /usr/bin/python3 shared/pcb/hwlib/smt_check.py <dir>/<board>.kicad_pcb <dir>/jlc
  ```
  Re-running `jlc.py` matters whenever you move a part: the CPL holds part positions.

### 2.0 USB pairs (carrier + hub_module), blocking

All 15 High Speed pairs are **ripped up**: carrier HOST + P1-P6 (7), hub_module HOST + HUBB + P1-P6 (8). The autorouter had routed every pair as two independent nets (0-14 % coupled, so ≈ 150 Ω instead of 90, and up to 14 mm of real skew), and meanders on top of that wouldn't fix it. Each board opens with only these pairs' ratsnest lines missing (carrier 44 unconnected items, hub_module 16) and no new DRC errors.

**Not these:** hub_module `ESP_DP/DN` (hub B port 4, open on the backplane since rev 0.3: kept as routed) and the unit hub's USB-C (the ESP32-S3 is Full Speed, 12 Mb/s, where impedance and skew don't matter).

**Net class (already set):** USB = 0.20 mm traces, 0.10 mm gap = 90 Ω differential on F.Cu over the solid GND plane In1 (step 3.4). `<board>.kicad_dru` allows the 0.10 gap inside a pair; 0.13 mm applies to every other net.

**Order:** HOST on both boards first (everything goes through it; it also teaches you the router), then HUBB, then carrier P1-P6, then hub_module P1-P6.

**Per pair:**
1. **F.Cu** (`PgUp`), **Route → Differential Pair** (`6`). Toolbar: track and gap set to "use netclass values". Click either pad of the pair. KiCad pairs `X_DP` with `X_DN` from the names; if it says the net isn't part of a pair, tell Claude.
2. Route the pair coupled the whole way: 45° bends, **no vias**, ≥ 0.5 mm from other signals. The router separates the lines only at the pins. Narrowing to fit QFN pads (hub_module) is fine.
3. If something truly blocks F.Cu: one via per line, side by side, with a GND via right next to them. Avoid B.Cu runs: In2 under them has a +5V island, and a pair over a plane split loses its impedance.
4. Each board's half of a pair is a segment of its own (skew adds across the header): route and tune each board on its own.

**Carrier HOST (the USB-C), connector end**, about 5 mm of copper, with the single-track router (`X`) at 0.20 mm:
- J4 pads alternate at 0.5 mm pitch, all at y = 107.6: **B6 D+ (x 214.1), A7 D− (214.6), A6 D+ (215.1), B7 D− (215.6)**.
- **D+:** join A6 to B6 just **above** the pad row (toward the mouth); leave from B6 going down.
- **D−:** join A7 to B7 **below** the pad row (clear of D+, which leaves from B6); leave going down, right of D+.
- Down to the ESD chip U4 (USBLC6-2SC6), **west** column: **D− to pin 4 (216.1 / 110.3), D+ to pin 6 (216.1 / 112.2)**. VBUS pin 5 sits between them.
- Each A-B join under about 2 mm (the USB-C flip stubs: unavoidable and harmless at that size).

**Carrier HOST, long run:** from J12 pins 21 (D+, top) / 22 (D−) with the diff pair router, east, under U4, up its east side to **pin 1 (D+, 218.4 / 112.2) and pin 3 (D−, 218.4 / 110.3)**. Inside the USBLC6, 1 = 6 and 3 = 4, so the ESD sits in line (connector into the west pins, header out of the east), and with D+ on top at J12 the lines never cross.

**Carrier P1-P6 (USB-A):** the ESD chips U5-U10 were rotated 90° and moved 0.8 mm toward the header (2026-12-06), so each line runs straight through its own two ESD pins:
- **D+:** USB-A pin 3 straight down into ESD **pin 6** (top row, left), on to **pin 1** (bottom row, left), then on toward the header.
- **D−:** USB-A pin 2 straight down into **pin 4** (top row, right), on to **pin 3** (bottom row, right).
- Already done, leave alone: VBUS (pin 5, top middle) has its via between the lines, and GND (pin 2, bottom middle) has its via below the chip. The pair splits around those for about 4 mm; that's the USBLC6 datasheet layout.
- Below the ESD, join the pair to the existing run (the cut ends, flagged as "dangling track" in DRC). If a cut end points the wrong way, delete back to a straight piece and rejoin from there.
- **Header end:** J12 has D+ on the top-row pin and D− on the row below it, which the diff pair router can't land on. Bring the pair in coupled, then finish the last 1-2 mm with the single-track router (`X`): D+ to the top pin, D− to the bottom pin, passing beside the top pin between the columns.

**After each board:**
1. `B` (refill zones), then Inspect → Design Rules Checker: 0 errors, 0 unconnected.
2. Save, **close KiCad**, then from `Battle_Console/KiCAD/carrier/`:
   `/usr/bin/python3 -c "import sys; sys.path.insert(0,'../../../shared/pcb/hwlib'); from pcbgen import post_route; print(post_route('carrier.kicad_pcb', check_only=True))"`
   (same with `../hub_module/hub_module.kicad_pcb`). Target: every pair under 1.25 mm. This number counts total copper per net, stubs included, so 1-2 mm left over from the USB-C flip joins is fine on HOST.
3. Over target: **Route → Tune Skew of a Differential Pair** (`9`), click the pair, right-click → Length Tuning Settings: target skew 0, tolerance ±0.5 mm. Drag along the pair where the mismatch comes from (usually a corner where one line runs on the outside); KiCad meanders the shorter line. Keep meanders ≥ 0.13 mm from other nets.
4. From `Hardware/`: `/usr/bin/python3 shared/pcb/hwlib/via_fix.py <board>.kicad_pcb` (normally does nothing; it catches a via nudged onto a pad).

### 2.1 carrier (blocking items 1-3)

1. **USB pairs:** step 2.0.
2. **Buck loop** (TPS565208, datasheet §10.2). Today: SW pin to L1 about 20 mm, bootstrap cap 16 mm, input cap 4.8 mm; the target is 1-3 mm for all three.
   - Move L1 so its pad sits right at U2's SW pin; the bootstrap cap (C8) straddling the BST and SW pins; the input caps (C5/C6) with their pads at VIN and GND, on the same layer as U2; the output caps right after L1.
   - Delete the old tracks of those nets (select a track, `U` to select the whole connection, Delete), route them short and wide (SW net ≥ 0.8 mm, as a small copper polygon if you like), with GND vias next to each cap's GND pad.
   - Keep the SW node small: it's the noisiest net on the board. Keep FB away from it.
3. **90 Ω impedance** (also hub_module): see step 3.4 before ordering; it doesn't change the layout unless the calculator disagrees.
4. *Optional:* HOST pair is long (71/95 mm); only shorten it if you're re-placing parts anyway.
5. *Optional:* silkscreen tidy (26 warnings): move reference labels off pads (select, `M`), add `+12V` / `+` at the barrel jack and port numbers beside each USB-A.

### 2.2 hub_module

1. **Decide the exposed-pad thermal vias** (manual_items.md A1). Recommended: accept, and write "EP vias accepted" in the hub_module Notes cell. The alternative is "epoxy filled & capped" vias on this board only (extra cost).
2. **USB pairs:** step 2.0. (The 4 hole-to-hole warnings were USB vias and went with the rip-up.)
3. **Already resolved, mark these Items `Done`:** "Decoupling: nearest 100 nF is 6.5-12 mm" (fixed in d589f2f: 2.0-4.4 mm, crystals < 5 mm; glance at it to confirm) and "Crystal CL 12 pF unverified" (it is 20 pF; load caps are 33 pF).

### 2.3 unit_hub

1. **Antenna.** Turn on F.Cu, B.Cu and the rule-area layer. The MINI-1's footprint carries an "Antenna" keep-out rule area over the right 4.9 mm strip of the board, full height. Check that no track, via or pour enters it on either layer. DRC enforces the rule area, so a clean DRC already means it's empty; just confirm the rule area is still there after any edit.
2. **Silkscreen (30 warnings).** None is fatal (JLC clips silk off pads), but these matter because you'll rely on them:
   - The `+` at PH-2 pin 1 is over copper: move it beside the pad, outside the pad.
   - `PWR`, `FMG`, `POD` labels overlap their connectors' reference fields: hide the references of J3/J4/J5 (select → `E` → untick Show) and keep the labels.
   - `RESET` / `BOOT` beside SW1/SW2 (the buttons are identical).
   - References over U1/U2/U5/J1 outlines: move or hide.
   - Keep text ≥ 1.0 mm tall, 0.15 mm stroke.
3. Glance at the charger: R7 (2.7k PROG) close to U3 (MCP73831), and the LDO (U4) input/output caps at its pins. No change expected.

### 2.4 unit_pod, imu_module, adapters

No changes expected (0 DRC warnings). Look for:
- pod: the two M2 holes on the socket's pin-1 row, pin-1 marks on J2 (distal) and J3 (IMU socket); nothing tall under the adapter or IMU module footprints (User.Drawings outlines).
- imu_module: pin names under each header pin; header on the back.
- adapters: `1` beside header pin 1; the label on the back side; the FPC flush with the bottom edge.

**Done when:** each board's "KiCad review pass" column is `PASS` and the files above are re-exported if you moved anything.

---

## 3. Gerbers, JLC DFM and the order settings

### 3.1 Export (per board)

1. Open the board in KiCad's PCB editor and run the **Fabrication Toolkit** plugin as before. It writes `production/<board>.zip` (gerbers + drill).
2. **Upload the BOM and CPL from the board's `jlc/` folder** (`<board>_bom_jlc.csv`, `<board>_cpl_jlc.csv`), not the plugin's `production/` BOM/CPL. Ours exclude hand-solder and DNP parts and carry rotations already fitted to JLC's footprints.

### 3.2 DFM (jlcdfm.com, as you did on 2026-12-05)

Upload the zip plus BOM + CPL for each board. **Expected flags, no action:**
- connectors at the board edge (GH, USB-C, FPC flush on the adapters, PH-2);
- "pin edge" on the MINI-1, the TLA2528 / USB2514B QFNs and the LSM6DSO32 LGA;
- 0.6 mm plated slots (USB-C shell legs);
- silkscreen over pads / clipped (unit_hub, carrier);
- THT-to-SMD distance on hand-soldered headers and sockets (pod, adapters, imu_module);
- hub_module EP thermal vias, if you accepted them in 2.2.1;
- the carrier's Q1 PowerDI3333 "lead area".

**Stop and send Claude the report if you see:** via in pad, trace or pad spacing "danger" on a signal net, unconnected nets, drill-to-copper or annular ring dangers, or any SMT part flagged as off its pads.

Record `PASS` / `WARN` / `FAIL` in **JLC DFM (PCB)** and **JLC DFM (SMT)**, then run `status_sheet.py` straight away: it fingerprints the files, so a later edit flips the column to `RERUN` by itself.

### 3.3 Order settings (jlcpcb.com quote page)

| Setting | 2-layer boards (unit_hub, unit_pod, imu_module, adapters) | 4-layer boards (carrier, hub_module) |
|---|---|---|
| Layers / thickness | 2 / 1.6 mm | 4 / 1.6 mm |
| Stackup | default | **JLC04161H-7628**, **Impedance Control: Yes** |
| Min via | 0.3 mm drill / 0.6 mm pad (default OK) | same |
| Surface finish | LeadFree HASL; **ENIG recommended for imu_module** (LGA-14 has no leads, so pad flatness matters) and worth it on unit_pod (0.5 mm QFNs) | LeadFree HASL |
| Via covering | Tented | Tented (or epoxy filled & capped on hub_module, per 2.2.1) |
| Mark on PCB | "Remove Mark" or "Specify location", your choice | same |
| PCBA | Assemble **top side**, quantity per the table above, "Confirm Parts Placement": Yes | same |

The pod / adapter stack heights assume 1.6 mm boards: don't change the thickness.

### 3.4 Impedance check ✅ done 2026-12-06

JLC's calculator works from the impedance: give it 90 Ω and a spacing, and it returns the width. On JLC04161H-7628 (4 layers, 1.6 mm, outer 1 oz / inner 0.5 oz, differential, non-coplanar, L1 over L2): gap 0.10 → width 0.204, 0.13 → 0.269, 0.15 → 0.305. The USB net class on the carrier and hub_module is now **0.20 / 0.10 mm**. `<board>.kicad_dru` allows the 0.10 gap inside a pair, and 0.13 mm still applies to every other net.

The autorouter doesn't couple pairs (0-14 % of each pair runs coupled on both boards), so the impedance only holds where a pair is hand-routed with the differential pair router (step 2.1).

**Done when:** every board's DFM columns read `PASS` (or `WARN` with only expected flags).

---

## 4. Assembly preview

After the BOM/CPL upload, JLC shows each part on the board. For every part, the pin-1 dot / polarity mark must sit on the footprint's pin-1 marker. JLC's footprints already corrected the rotations below, so check these first:

| Board | Part | Check |
|---|---|---|
| unit_pod | U1, U2 (TLA2528, QFN-16) | Rotated 0 → 90 to fit. Pin-1 dot on the corner with pin 1 (silkscreen dot) |
| unit_hub | D3 (red LED) | Rotated 0 → 180. Cathode mark toward the cathode pad |
| unit_hub | D4 (B5819W, SOD-123) | Cathode band on the cathode pad |
| unit_hub | U2, U5 (USBLC6, SOT-23-6), U3 (MCP73831), U4 (AP2112K) (SOT-23-5) | Pin-1 dot. These packages got a 270° offset from earlier DFM runs: the 90/270 choice decides pin 1 |
| unit_hub | U1 (ESP32-S3-MINI-1) | Antenna end at the right board edge |
| unit_hub | J1 USB-C, J3/J4/J5 GH | Body over the outline, mouth toward the edge, shell legs in the slots |
| unit_pod | J1 GH-6 | Mouth toward the top edge |
| imu_module | U1 (LSM6DSO32, LGA-14) | Pin-1 dot on the silkscreen-dot corner |
| foot adapters | J2 FPC | Mouth toward the bottom edge; pin 1 on the left (front view) |
| hub_module | RN1-RN4 | Rotated 90 → 270; check pin 1. U1/U2 QFN pin 1, Y1/Y2 crystal pin 1 |
| carrier | Q1 (PowerDI3333) | Drain tab over the large pad (rotated 0 → 270) |
| carrier | D6 (LED) | Rotated 0 → 180: cathode mark |
| carrier | U2 | Rotated 270 → 180: pin-1 dot |
| carrier | J5-J10 (USB-A) | Centred 2.72 mm off the KiCad origin to fit: body over the outline |

If something is wrong, rotate it in JLC's preview, then tell Claude the board, part and correction so `jlc.py`'s table is fixed for next time.

**Done when:** "JLC assembly preview" is `PASS` on every board.

---

## 5. Stock and extended parts

1. In the BOM step, set the assembly quantity first (table at the top): JLC then shows shortfalls against the real need.
2. Critical parts:

| Part | LCSC | Need (assembled qty) | Last seen |
|---|---|---|---|
| TLA2528IRTER | C2866175 | 10 (2 per pod × 5) | 4370 (2026-12-06) |
| LSM6DSO32 | C1864162 | 5 | 12 (Oct 2026) |
| ESP32-S3-MINI-1 | C2913206 | 5 | check |
| XUNPU FPC-20 | C19269370 | 4 (foot adapters) | 568 (2026-09-30) |

3. **Shortfall on the LSM6DSO32:** assemble the imu_modules you can, and use your GY-521 (MPU6050) on the others: it's a pin-for-pin drop-in on the pod socket (firmware picks the driver by WHO_AM_I). Or pre-order through JLC's parts library (about a week).
4. **Shortfall on anything else:** send Claude the part number for a substitute.
5. **Extended parts** cost a feeder fee (about $3 per extended part per board design): carrier 8, hub_module 2, unit_hub 8, pod 2, imu 1, foot R 1, foot L 2 (the FPC and the 11k ID resistor), surrogate 0. Accept them in the "Stock at order qty" column, or ask Claude for basic-part swaps (the 11k is the easy one: any 11k basic part works).

**Done when:** "Stock at order qty" is `PASS` on every board.

---

## 6. Buy (not on the JLC assembly BOM)

Add the hand-solder parts to the same LCSC cart so they ship together. Quantities cover the assembled boards plus a spare.

**Hand-solder parts (LCSC):**

| Part | LCSC | Per board | Total |
|---|---|---|---|
| 2x12 2.54 mm socket, 8.5 mm (pod J2) | C2897413 | 1 per pod | 6 |
| 2x12 2.54 mm header (adapter J1) | C492429 | 1 per adapter | 7 |
| 1x8 2.54 mm socket (pod J3, IMU) | C27438 | 1 per pod | 6 |
| 1x8 2.54 mm header (imu_module J1; surrogate J2/J3) | C492407 | 1 per IMU, 2 per surrogate | 10 |
| 1x6 2.54 mm header (surrogate J4) | C492405 | 1 per surrogate | 3 |
| JST PH-2 SMD (hub J2, LiPo) | C295747 | 1 per hub | 6 |
| Tactile switch TS-1187A (hub SW1 RESET, SW2 BOOT) | C318884 | 2 per hub | 12 |
| LED 0603 blue / yellow / green (hub D1 / D2 / D5) | C2288 / C2287 / C12624 | 1 each per hub | 6 each |

(The hub LEDs are hand-solder only because coloured LEDs are extended parts; if hand-soldering 0603 sounds unpleasant, ask Claude to move them to assembly, at three more feeder fees.)

**Cables and hardware (any vendor), per unit (4 units + spare):**
- **JST-GH 6-pin cable, ≤ 30 cm, wired 1:1** (pin 1 to pin 1, "same direction"): hub J4 ↔ pod J1. Many prebuilt GH cables are reversed: beep every pin end to end before first use.
- **JST-GH 3-pin lead** + a small **SPST switch** (slide or toggle, panel mount) for the hub's power port: switch between pins 1 and 2; pin 3 unused (GND).
- **JST-GH 2-pin lead** + an **FSR** for the FMG channel (pin 1 = excitation, pin 2 = signal; FSR polarity doesn't matter).
- **1S LiPo with protection circuit (PCM) and a JST-PH 2.0 lead**, about 820 mAh. **Check the lead polarity against the hub (PH pin 1 = +BATT, the square pad):** PH polarity isn't standardised between vendors; if it's reversed, swap the crimps in the housing.
- **M2 hardware:** pod and adapter sit 11.0 mm apart (8.5 mm socket + 2.5 mm header plastic). Buy M2 × 11 mm female-female standoffs (2 per pod) and an M2 screw assortment (4-20 mm); the final screw length depends on the enclosure, which isn't designed yet.

**Done when:** the cart is complete (LCSC parts can share the JLC shipment; batteries usually ship separately).

---

## 7. Final pass before paying

1. Every board's row in `pcb_status.xlsx` reads **Production ready**, or the remaining non-blocking items are ones you accept.
2. One cart, one shipment. Panel the carrier with the hub module only if JLC's multi-design rule makes that cheaper.
3. Estimate shipping and duties before paying.
4. Tell Claude when it's ordered: it'll commit and tag the repo at the ordered revision (roadmap Phase 5), and then firmware and enclosures can start.
