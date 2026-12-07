# Layout batch: progress (paused 2026-12-05)

> **2026-12-06:** the unit-board items here are superseded by the wearable Rev A (`rev_a_run_plan.md`). The carrier buck pre-route and hub keep-clear code carry into run milestone M3.

This is the 7-item batch from the pcb_status Items sheet, plus the manual items doc. Read this first when resuming.

## Done and committed
- **Manual items doc:** [manual_items.md](manual_items.md), everything only you can do, with steps.
- **Chassis (item 7):**
  - `build_lower.py` set to T = 2.36 mm and H_IN = 25 mm, with the import fixed to `legacy/level1`.
  - Outputs regenerated (`chassis/out/`), and every check passes.
  - Run with `~/miniconda3/envs/cad/bin/python build_lower.py`.
  - The corner blocks are still 20 mm cubes, so their tops sit 5 mm below the 25 mm rim. Decide whether they should
    become 20 × 20 × 25 (the `BLOCK` constant is one value; it would need a separate height).
- **Front-end MUX_COM (item 3):**
  - `gen_unit_pcb.py place_frontend()` puts R1–R3, U2 and TP2 beside U1 pin 1, pre-wired with locked tracks. C1
    sits at U1 VCC and C2 at U2 VDD.
  - Regenerated and routed: MUX_COM is now 14.9 mm (was 49.2), with no vias.
  - DRC: 0 errors, 0 unconnected; 1 silk_edge warning.
- **Crystal (item 5):**
  - The X322524MSB4SI is **CL 20 pF**, not the assumed 12 pF. Source: the LCSC C15643 listing; the PDF is behind
    LCSC's download gate.
  - Load caps changed from 18 pF to **33 pF** (C1663, basic) in `blocks.py` and `parts.csv` (C_18pF_0603 marked
    `replaced`).
  - Docs updated: datasheet_audit, verification_gate, roadmap, carrier REMAINING, blocks.csv.
- **Silkscreen pass (item 6):**
  - New tool `shared/pcb/hwlib/silk_fix.py <pcb>`.
  - Applied to unit_host: J1, SW2 and U2 moved; SW3 hidden (no room; the manual doc says to add BOOT/RST text).
  - The remaining silk_edge warnings come from edge connectors' own outlines, by design.

## Code done, board not final (not committed: see "Resume")
- **Carrier buck (item 1):**
  - `gen_carrier_pcb.py buck()` places explicitly and pre-routes the power loop with locked tracks and vias
    (`Board.wire`, `Board.via` in pcbgen).
  - Measured at placement:
    - SW to L1: 2.9 mm (was 20);
    - VIN to 100 nF: 1.8 mm;
    - BST to its cap: 2.3 mm (was 16).
- **BOOT and test pads out from under the hub module (item 4):**
  - The mcu pack now ends at x 28.8.
  - The hub TPs and JP4 moved to x ≥ 89.3, y ≥ 45.
  - An assert stops SW/TP/JP/J parts being placed under the module.
- **Hub decoupling and crystals (item 2):**
  - `hub_cluster()` places, around each USB2514B:
    - the crystal at rot 270, XI/XO under 5 mm;
    - CRF, PLLF and RBIAS;
    - the four 100 nF on corner pins 36, 29, 10 and 15+23 (the schematic has 4 caps for 6 VDD pins; pin 5 shares).
  - The first route left 3 nets walled in. Fixed by moving the pin-23 cap to the bottom-left corner. That left only
    GND pour fragments with no room for a via.
- **GND fan-out:**
  - New `Board.gnd_fanout(refs)` places a locked via and stub beside each passive/ESD GND pad before routing. It is
    used on both the hub and the backplane.
  - Backplane: no spot was found for U4.2 and C1.2; check them after routing.
  - `via_fix.py` gained `fanout_pads()` for after-routing cases, plus a fix so that stitch vias respect the via's own
    net-class clearance. That fix came from one clearance error it caused, which was removed.
- **Per-board regeneration:** `gen_carrier_pcb.py [backplane] [hub] [--no-route]`. Regenerating just one board keeps
  the other's routing.

## Resume here
1. `cd Battle_Console/KiCAD/carrier`.
2. Hub: **done**, committed with its 33 pF schematic.
   - Routed: DRC 0 errors, 0 unconnected; 4 hole_to_hole warnings from router vias.
   - VDD pins to the nearest 100 nF: 2.0–4.4 mm (were 6.5–12).
   - XI/XO to the crystal: 3.9 / 4.9 mm (were 7–8).
   - Every USB pair still needs skew tuning except P4 and P6 (your B1).
   - UUIDs change on every `gen_carrier.py` run, so never regenerate a schematic without regenerating its PCB.
3. Backplane: the working-copy `carrier.kicad_pcb` is **placed but unrouted**. Run
   `/usr/bin/python3 tools/gen_carrier_pcb.py backplane` (about 10 min), after the hub finishes: Freerouting uses a lot of memory.
4. On both boards:
   - if GND fragments remain, use `via_fix.stitch_fragments`, then `fanout_pads`;
   - check the DRC (0 errors, 0 unconnected);
   - run the metrics script: hub VDD-to-cap and crystal distances, buck distances;
   - run `silk_fix.py carrier.kicad_pcb`.
5. Run `jlc.py` for carrier, hub_module, unit_frontend and unit_host; all of their JLC exports are now stale.
   Then run checks.py and confirm 0 close vias.
6. Rebuild the tracker:
   - `python3 shared/pcb/hwlib/status_sheet.py`, then recalc;
   - the DFM fingerprints flip the changed boards to RERUN;
   - mark items 1–7 Done in the Items sheet;
   - update `SEED_ITEMS` (the crystal row).
7. Update the REMAINING.md files, the manual doc's "Done by Claude" list, and commit. Don't commit the user's files:
   measurements.md, the plugin outputs, or the `.kicad_pro` files.
8. Report to the user. Your part then: re-run DFM on carrier, hub_module, unit_frontend and unit_host, and tune
   USB skew (manual_items.md B1).
