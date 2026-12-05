# Lapdock carrier PCB: remaining items before ordering

2026-12-03 · Doc version: https://claude.ai/artifact/AyaFjSFgNb11eqe2QghKFm

## Status

The board is routed and connected; three items remain before it can be ordered. Source files are in `Hardware/Battle_Console/KiCAD/carrier/` (`carrier.kicad_sch`, `carrier.kicad_pcb`).

| Check | Result |
| --- | --- |
| Unconnected pads | 0 |
| Footprint vs schematic | 0 mismatches |
| Tracks on inner layers | none (In1/In2 are solid GND planes) |
| Power widths | 12 V input, buck switch node, +5V trunk and all six port supplies at full class width; 3.3 V regulator output at 0.5 mm |
| GND stitching | 191 stitching vias added, 243 GND vias in total |
| DRC errors | 2 via spacing errors (item 1); the other 45 items are silkscreen cosmetics |
| USB pair length matching | 7 of 9 pairs over target (item 2) |
| Datasheet values | not yet verified (item 3) |

The remaining 0.15 mm sections carry almost no current: the feed to hub B's VBUS-detect divider and the +3V3 branches to the hubs and pull-ups.

## 1. Fix two via spacing errors (about 2 minutes)

Three autorouted vias under hub A (U4) are closer than the 0.5 mm hole-to-hole minimum. Moving one of them clears both errors.

| Via net | Too close to | Actual spacing |
| --- | --- | --- |
| /PRTPWR2_A | /OCS3_A | 0.48 mm |
| /PRTPWR2_A | /PRTPWR3_A | 0.46 mm |

- [ ] Move the /PRTPWR2_A via about 0.1 mm away from its two neighbours (near board x 94.8, y 44.1 mm, below U4) and re-run DRC.

Many fabs accept 0.45 mm, but moving the via is quicker than checking.

## 2. Tune USB length matching (about 10 minutes)

Seven of the nine USB pairs miss the ~1.25 mm matching target for USB 2.0 high speed. Freerouting routes each pair's two lines separately, so the lengths drift. In KiCad, use Route → Tune Skew on the shorter line of each pair, worst first:

- [ ] P2 (USB-A 2): 9.8 mm, DN longer
- [ ] HOST (USB-C uplink, carries all traffic): 5.8 mm, DN longer
- [ ] P3 (USB-A 3): 5.0 mm, DN longer
- [ ] ESP (ESP32-S3): 4.9 mm, DN longer
- [ ] P6 (USB-A 6): 4.1 mm, DN longer
- [ ] P4 (USB-A 4): 3.5 mm, DP longer
- [ ] P1 (USB-A 1): 2.5 mm, DN longer

HUBB (0.5 mm) and P5 (0.8 mm) are already within target. Afterwards, run the check command (Workflow rules) to confirm every pair reads under 1.25 mm.

## 3. Verify values against the datasheets (before ordering)

These values were drawn from memory because the datasheet downloads were blocked. Each is marked VERIFY on the schematic. Put the USB2514B and TPS565208 PDFs in the repo and Claude will check them line by line.

| Part | Item | Current value | What to confirm |
| --- | --- | --- | --- |
| USB2514B (U4, U5) | CFG_SEL0 / CFG_SEL1 (pins 24, 25) | 10k to GND each | 00 = default config, self-powered, per-port power |
| USB2514B | NON_REM0 / LOCAL_PWR (pin 28) | 10k to GND | low doesn't make the hub report bus-powered |
| USB2514B | NON_REM1 (pin 22) | 10k to GND | all ports removable |
| USB2514B | RESET_N | 10k pull-up + 100 nF | meets the reset timing |
| USB2514B | VBUS_DET divider | 47k / 100k (5 V to 3.4 V) | within the pin's voltage limits |
| USB2514B | Crystal bias resistor | 1M across XTALIN/XTALOUT | needed, or internal |
| USB2514B | Crystal load caps | 18 pF each (12 pF crystal) | load capacitance spec |
| USB2514B | PRTPWR / OCS_N straps | 10k down / 10k up | right with no port power switches |
| TPS565208 (U1) | Feedback reference | 0.760 V (56k / 10k gives 5.02 V) | reference voltage |
| TPS565208 | Inductor and output caps | 4.7 µH, 2 x 22 µF | recommended values for 5 V out |

The hub chip itself was chosen because the manual's FE1.1s and GL850G are single-TT, which contradicts its own multi-TT spec.

## Optional cleanup and chassis follow-ups

None of these block an order, but each improves the board or the fit.

- [ ] Silkscreen: 45 DRC items (23 overlaps, 17 too close to the board edge, 5 over copper). Cosmetic; tidy the labels you care about.
- [ ] Hub support parts: the crystals and decoupling capacitors sit 5–15 mm from U4/U5. Moving them under ~3 mm means re-routing those nets.
- [ ] USB-A test fit: the ports sit about 3 mm behind the rear wall's outer face. Hold a USB-A plug against a port with a 3 mm spacer to confirm it still seats before cutting the wall.
- [ ] Placeholders in `chassis/build_lower.py`: keyboard size (300 x 120 x 18 mm, 8 mm frame edge) and eDP driver board (125 x 60 x 14 mm). Measure the real parts and re-run the script.
- [ ] Not designed yet: rear hinge blocks, handle bracket, kickstand pivot (waiting on the hinge and handle choice).

## Workflow rules

Edit the board in KiCad from now on; the generator would wipe the routing.

- Don't re-run `tools/gen_carrier_pcb.py`: it rebuilds `carrier.kicad_pcb` from scratch and deletes all tracks.
- After any change in KiCad, close KiCad and check without modifying the board (from `KiCAD/carrier/`):

```
/usr/bin/python3 tools/post_route.py carrier.kicad_pcb --check
```

- Without `--check`, `post_route.py` also widens thin power tracks and adds GND stitching vias. Run it that way only on a freshly autorouted board.
- Backups of the routed board (scratchpad, cleared on reboot): `carrier_routed2_backup.kicad_pcb` (before stitching) and `carrier_routed_backup.kicad_pcb` (first route).
- Nothing is committed to git yet.
