# Manual items

These are the things only you can do: decisions, checks in KiCad's GUI, JLC's website, and bench work. Everything
automatable is done by the generators and tools. The live list is the **Items** sheet of
[`shared/pcb_status.xlsx`](../pcb_status.xlsx). Mark a row `Done` there when you finish it.

Run commands from `Hardware/`. Close a board in KiCad before running any tool on it, and reopen it afterwards.

## Rev A (2026-12-06): your steps for the new boards

**Step-by-step detail for everything below: [`rev_a_order_steps.md`](rev_a_order_steps.md).**

The wearable Rev A replaced the v1 unit boards (archived in `Unit_Sensor/KiCAD/archive_v1/`, don't order them). New or regenerated boards: **carrier rev 0.3** (no ESP), **unit_hub**, **unit_pod**, **imu_module**, **foot_adapter_r**, **foot_adapter_l**, **surrogate_adapter**. The hub module is unchanged.

1. **Meter the left insole tail** (blocking for `foot_adapter_l`). The left adapter is mirror-wired: it expects the sensor commons on FPC pins **6 and 14** and GND on **11** (the right insole: 7/15 and 10). If the left tail has its commons on 7/15 too, don't order the left adapter. Tell Claude, and the spec changes.
2. **KiCad review pass:** `Unit_Sensor/KiCAD/REMAINING.md` (hub silkscreen, antenna, pod keying) and `Battle_Console/KiCAD/carrier/REMAINING.md` (USB skew, buck loop).
3. **Re-export and DFM** (section C) for every board above. The JLC BOM/CPL files are already in each board's `jlc/` folder (regenerated 2026-12-06).
4. **Assembly preview** (D2): check the rotations JLC's footprints corrected: **unit_pod U1/U2 (TLA2528) 0 → 90**, **unit_hub D3 0 → 180**, **hub_module RN1-4 90 → 270**.
5. **Stock** (D3): TLA2528IRTER C2866175 (2 per pod), LSM6DSO32 (1 per IMU module; the GY-521 you have is the fallback), and the extended-part counts: hub 8, pod 2, IMU 1, foot R 1, foot L 2, surrogate 0.
6. **Buy (not on the JLC BOM):**
   - GH-6 cables, 1:1, ≤ 30 cm (hub ↔ pod);
   - a GH-3 lead plus an SPST switch for each hub;
   - GH-2 leads for the FMG FSRs;
   - PH-2 LiPo packs;
   - M2 screws (pod + adapter stack: about 14 mm plus the enclosure).
   The 2x12 sockets/headers and the 1x8 / 1x6 headers are hand-solder parts on the BOMs.
7. **Firmware note:** run the TLA2528s with **OSR ≥ 8**. Without averaging, each reading carries 1.2 % of the step from the previous channel (`datasheet_audit.md`, adc_input_rc).

**Order:**
1. Decisions (section A).
2. Layout touch-ups in KiCad (B).
3. Re-export and DFM (C).
4. JLC order checks (D).
5. Paper print (E).
6. After the boards arrive (F).

---

## A. Decisions

### A1. Hub module EP thermal vias (recommended: accept)
JLC's DFM flags the via array in the USB hub's exposed pad (U1/U2 QFN).

**Why accept:**
- The vias carry heat into the GND planes, which the datasheet recommends.
- They are 0.3 mm drill vias, not via-in-pad on signal pins.
- At 0.3 mm, solder wicking is minor at JLC's stencil thickness.

**To accept:** do nothing. Write "EP vias accepted" in the hub_module **Notes** cell of the tracker.

**To avoid any wicking risk instead:** order with "Via covering: epoxy filled & capped" on the hub board only. It costs
more, and it is the only way to change this without redesigning the pad.

### A2. Drill size for the chassis holes
The chassis specifies 3.2–3.5 mm clearance holes for M3. Your bit is 1/8" (3.18 mm), so an M3 screw will bind or
thread itself into 2.36 mm aluminium.

**Options:**
- Buy a 3.4 mm metric bit, or a #29 (3.45 mm) bit.
- Drill 1/8", then open each hole up with a 9/64" (3.57 mm) bit. Slightly loose, but fine.

---

## B. Layout touch-ups in KiCad (after Claude's batch)

### B1. USB differential-pair skew (carrier + hub_module), blocking
USB 2.0 high speed wants each D+/D− pair matched to about 1.25 mm (roughly 7 ps). The **VV Detail** sheet lists the pairs over that, under "USB pairs".

**Priority:**
- **First:** the `HOST` pair (ESP32 / upstream into the hub) and the `HUBB` pairs, because they carry everything.
- **Then:** the downstream ports, worst first (P5, P1, P6 on the carrier).
- **Unit boards:** their USB is full speed, so skew there doesn't matter.

**Steps, per pair:**
1. Open the board in KiCad's PCB editor.
2. Choose **Route → Tune Skew of a Differential Pair** (shortcut: `9`, or the toolbar's meander-skew icon).
3. In the tool's properties (**E** while the tool is active):
   - target skew = 0 mm;
   - tolerance = 0.5 mm;
   - min amplitude = 0.2 mm;
   - max amplitude = 1.0 mm;
   - spacing = 0.6 mm.
4. Click the **shorter** trace of the pair, on a straight run away from vias and pads, and drag along it. Meanders
   grow until the status pop-up shows the skew inside tolerance. Click to commit, then press Esc.
5. Put meanders near the end that is mismatched, usually close to the connector or the hub pin where one trace takes
   the longer way round.
6. If there's no room on that segment, pick another straight segment on the same layer.

**After all pairs:**
1. Press **B** to refill zones.
2. Run **Inspect → Design Rules Checker** and confirm 0 errors and 0 unconnected.
3. Save, close, and from `Hardware/` run:
   ```
   /usr/bin/python3 shared/pcb/hwlib/via_fix.py Battle_Console/KiCAD/carrier/carrier.kicad_pcb
   /usr/bin/python3 shared/pcb/hwlib/via_fix.py Battle_Console/KiCAD/hub_module/hub_module.kicad_pcb
   ```
   (Normally these do nothing; they catch any via you nudged onto a pad.)
4. Then do section C for those boards.

### B2. HOST pair length (carrier), optional
The HOST pair is about 80 mm. That's fine for USB 2.0 (the limit is far longer), so only shorten it if you're moving
parts anyway. Use the same tool as B1, but tune the pair length instead: **Route → Tune Length of a Differential Pair** (`8`).

### B3. Silkscreen polish (carrier, unit_hub; the unit_host notes below are v1, archived)
Claude's automatic pass moves reference designators off pads and holes, and hides any that can't fit. Your part:
- **unit_host:**
  - SW3 (BOOT) sits too close to SW2 for its reference, so the pass hid it. Add a `BOOT` text next to it, and `RST`
    next to SW2, since the buttons are otherwise identical;
  - add `ON` and an arrow beside the power switch, on the side that turns the board on;
  - add `+` next to PH pin 1 (the square pad) and `BAT` near the connector.
- **carrier:**
  - add `+12V` and `+` next to the barrel jack;
  - add port numbers next to each USB-A, matching the hub port numbering in the schematic.

**How:**
1. **Place → Text** (`Ctrl+Shift+T`) on F.Silkscreen. Use at least 1.0 mm height and 0.15 mm stroke (JLC's minimum).
2. Keep text 0.2 mm off any pad. The DRC "silk over copper" check flags it otherwise. JLC clips silkscreen that
   lands on pads, so it's cosmetic, not fatal.
3. To move a reference instead: select it, press **M**, and place it. To rotate it, press **R**.

### B4. Hole-to-hole DRC warnings (hub_module: 4 USB via pairs at 0.44-0.49 mm), optional
Each of these is a router via about 0.4–0.5 mm from another hole. JLC's limit is 0.5 mm wall to wall for PTH, so they pass DFM.

**To clear one:**
1. Open the DRC, double-click the warning, and drag the via (press **G** to drag with its tracks) about 0.3 mm away
   from the other hole.
2. Refill zones and re-run the DRC.

---

## C. Re-export and DFM (after any change to a board)

This applies to every board Claude's runs touched: **carrier, unit_hub, unit_pod, imu_module and the three adapters** (2026-12-06). It also applies to any board you edit in B.

1. Regenerate the JLC files:
   ```
   /usr/bin/python3 shared/pcb/hwlib/jlc.py Battle_Console/KiCAD/carrier/carrier.kicad_sch Battle_Console/KiCAD/carrier/carrier.kicad_pcb Battle_Console/KiCAD/carrier/jlc
   /usr/bin/python3 shared/pcb/hwlib/smt_check.py Battle_Console/KiCAD/carrier/carrier.kicad_pcb Battle_Console/KiCAD/carrier/jlc
   ```
   Use the matching paths for each board. Outputs: `jlc/<board>_bom_jlc.csv` and `_cpl_jlc.csv`.
2. Export gerbers and the drill file with the Fabrication Toolkit plugin, as you did before (it writes `production/`).
3. In JLC's DFM tool, upload:
   - the gerber zip;
   - the BOM and CPL from `jlc/`, not the plugin's `production/` BOM and CPL.
4. Record the result (PASS, WARN or FAIL) in the **JLC DFM (PCB)** and **JLC DFM (SMT)** columns of the Boards sheet.
5. Run `python3 shared/pcb/hwlib/status_sheet.py` straight away. This records the file fingerprint, so a later change flips the column to RERUN on its own.
6. **Known, accepted DFM flags**, which need no action:
   - MINI-1 "pin edge";
   - QFN pin-edge flags;
   - 0.6 mm plated slots;
   - silkscreen over pads;
   - THT "tht to smd" on hand-soldered headers;
   - connectors at the board edge;
   - the Q1 PowerDI3333 "lead area";
   - hub EP thermal vias (A1).

---

## D. JLC order checks

### D1. 90 Ω USB impedance (carrier + hub_module), blocking
1. Open JLC's impedance calculator (jlcpcb.com → Tools → Impedance Calculator).
2. Settings:
   - 4 layers, 1.6 mm;
   - stackup **JLC04161H-7628**;
   - outer copper 1 oz, inner 0.5 oz.
3. Choose **Differential, coplanar off**, outer layer (L1) referenced to L2.
4. Enter trace width **0.19 mm** and gap **0.13 mm**. The result should read about 90 Ω (anything from 85 to 95 is fine).
5. If it reads outside that range, use the width and gap the calculator suggests for 90 Ω and tell Claude. The pair
   rules in `pcbgen.py` would change and both boards would be re-routed.
6. When you order, set **Impedance Control: Yes** and pick the same stackup.

### D2. Assembly preview (every board), blocking
After uploading the BOM and CPL, JLC shows the parts on the board before you pay. For each part, check that the pin-1 dot or polarity mark sits on the footprint's pin-1 marker.

**Check especially:**
| Board | Part | What to check |
| --- | --- | --- |
| unit_power | D1 (red LED) | Cathode (green mark) toward the cathode pad: it was rotated 180° to fit |
| unit_frontend | J2 (FPC) | Pin 1 on the **right**, where the silkscreen shows "1" (the footprint was renumbered 2026-12-05) |
| dorsal_pod | U1 (LSM6DSO32) | Pin-1 dot on the corner with the silkscreen dot |
| carrier | Q1 (PowerDI3333) | Drain tab over the large pad |
| carrier, unit_host | LEDs | Cathode marks |
| carrier, unit_host | USB-C | Body over the outline; shell legs in the slots |
| hub_module | U1/U2 QFN, Y1/Y2 | Pin-1 corner; crystal pin 1 |
| all with ESP32 | MINI-1 | Antenna end toward the board edge |

If a part is rotated wrongly, fix it in JLC's preview with the rotate buttons. Then tell Claude the board, part and the
correction in degrees, so `jlc.py`'s rotation table gets fixed for next time.

### D3. Stock and extended parts (every board), blocking
1. In the BOM step, JLC shows stock per part. Set the quantity to your real order: 5 boards, or 2 assembled.
2. Any part showing "shortfall" needs a substitute. Tell Claude the part number.
3. **LSM6DSO32 (dorsal_pod U1):** there were 12 in stock in Oct 2026. If fewer than you need:
   - Option 1: assemble the pod without U1, then use an Adafruit LSM6DSO32 breakout (#4692) wired to the GH-6 cable
     (3V3, GND, SDA, SCL, INT).
   - Option 2: pre-order the part through JLC's parts library ("Order parts"). It takes about a week.
4. Extended parts cost about $3 each per board design (a feeder fee). `checks.py` prints the count per board, and the
   VV Detail sheet shows it. Accept it, or ask Claude for basic-part substitutes.

---

## E. 1:1 paper print (every board), before ordering
This catches footprint errors that no software check sees.

1. In the PCB editor, choose **File → Print**:
   - layers F.Cu, F.Silkscreen, F.Fab and Edge.Cuts;
   - scale **1:1**;
   - untick "Fit to page";
   - drill marks: real size.
2. Print at 100 %, with no "fit to page" in the printer dialog either. Measure the board outline with a ruler to
   confirm the scale.
3. Lay the real parts on the paper:
   - GH and PH connectors;
   - USB-C;
   - 2.54 mm headers;
   - the ESP32-S3-MINI-1 module;
   - the barrel jack;
   - the power switch.

   Pins should land on the pads, and the bodies inside the courtyards.
4. You can skip the FPC (the 1.0 mm pitch is too fine to judge on paper; it's checked against the datasheet instead).

---

## F. Bring-up (when the boards arrive)

Do these in order before the first power-on of each unit.

1. **LiPo polarity:** PH pin 1 (the square pad, marked `+`) is +BATT. Meter your battery lead. Red should land on pin
   1. If it's reversed, swap the crimps in the housing; don't plug it in reversed.
2. **GH-6 cable (host to dorsal pod):** must be 1:1, pin 1 to pin 1. Many prebuilt GH cables are reversed. Beep every pin end to end before connecting.
3. **FFC (front end to loopback, or to the insole):** must be straight-through. Meter pin 7 to pin 7. If pin 7 lands on
   pin 14, the cable is reversed type B, and you need a type A (same-side contacts).
4. **Insole tail orientation:** the J2 contacts are double-sided, so the tail fits either way up. Run the firmware
   self-test with the loopback board first, then the insole. A reversed tail shows as a zone permutation (zones mirrored), not as a failure. Flip the tail.
5. **First power-on:**
   - Use a bench supply with a 100 mA limit (carrier: 12 V; unit: 3.7 V on the battery pads).
   - Check the rails at the test pads: 3V3 = 3.25–3.35 V, and 5 V on the carrier.
   - Then raise the limit.

---

## Done by Claude (no action needed)
- Carrier buck loop, hub decoupling and crystals, the front-end MUX_COM node, BOOT and test pads moved out from
  under the hub module.
- The automatic silkscreen reference pass.
- Hub crystal CL verified against the datasheet.
- The chassis regenerated at a 2.36 mm sheet with 25 mm walls.

See the tracker's Items sheet for the record.
