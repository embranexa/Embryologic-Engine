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
| Datasheet values | checked 2026-12-05: 6 value changes (item 3) |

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

## 3. Datasheet check: done 2026-12-05, 6 changes to make

Checked against `Hardware/shared/datasheets/USB251xB-xBi-Data-Sheet-DS00001692.pdf` (rev E, 2023) and `TPS565208.pdf` (SLVSE72B). Page or section in brackets.

| Part | Item | Current value | Verdict | Datasheet basis |
| --- | --- | --- | --- | --- |
| USB2514B (U4, U5) | CFG_SEL0 / CFG_SEL1 (pins 24, 25) | 10k to GND | **OK** | 00 = default config: straps enabled, self-powered, individual power switching and over-current sensing (Table 5-1) |
| USB2514B | NON_REM0 / LOCAL_PWR (pin 28) | 10k to GND | **OK, value change** | Low on LOCAL_PWR doesn't matter: it's read only when dynamic power switching is on, and the default is off (reg 07h = 20h, bit 7 = 0; reg 06h = 9Bh, bit 7 = self-powered) (§5.1). But pin 28 is LED-shared, and Table 3-3 gives 47–100k for LED and non-removable straps |
| USB2514B | NON_REM1 (pin 22) | 10k to GND | **OK, value change** | 00 = all ports removable (Table 3-2). Same 47–100k range |
| USB2514B | RESET_N | 10k + 100 nF | **OK** | Needs ≥ 1 µs low after supplies are valid; 3V3 rise ≤ 400 µs unless RESET_N is held low, then up to 100 ms (§5.5.1, §6.2 Note 6-2). Buck soft start is 1 ms, so 3V3 ramps ~1 ms. With τ = 1 ms, RESET_N is ~1.2 V when 3V3 arrives, well below VIH 2.0 V, and releases ~0.9 ms later |
| USB2514B | VBUS_DET, hub A (HOST_VBUS) | 47k / 100k → 3.4 V | **Change to 100k / 100k** | Microchip suggests a 2:1 divider of two 100k for a detachable upstream (Table 3-2). 2.5 V (2.2 V at VBUS 4.4 V) still clears VIH 2.0 V. It halves the current injected into the unpowered hub when the host is plugged in and 12 V is off: above 3.0 V supply the pin max is 5.5 V, below it only VDD33 + 0.5 V (§6.2) |
| USB2514B | VBUS_DET, hub B (+5V) | 47k / 100k → 3.4 V | **Change: tie to +3V3, drop both resistors** | For a permanently attached upstream (hub B hangs off hub A), connect it to the 3.3 V domain (Table 3-2) |
| USB2514B | Crystal bias resistor | 1M across XTALIN/XTALOUT | **Remove (DNP)** | Internal 1M between XTALIN and XTALOUT (§7.1) |
| USB2514B | Crystal load caps | 18 pF each | **OK** | C = 2 × CL − CS (Fig. 7-2). With CL 12 pF and CS ≈ 6 pF pin + ~2 pF board, ideal is ~16 pF; 18 pF pulls a few ppm, far inside the 350 ppm budget. Microchip: "typically around 18 pF" (Note 7-2). Crystal CL = 12 pF itself is **unverified** (no Yangxing X322524MSB4SI datasheet in the repo) |
| USB2514B | CRFILT / PLLFILT (pins 14, 34) | **1 µF** each | **Change to 100 nF** | "Up to a 0.1 µF low-ESR capacitor" (Table 3-2). This wasn't on the original list |
| USB2514B | PRTPWR / OCS_N straps | 10k down / 10k up | **OK** | PRTPWR doubles as BC_EN (IPD): low = no battery charging, and the internal pull-down would do on its own (Table 3-3). OCS_N is IPU: high = no over-current. Correct with no port power switches; the PTCs protect the ports |
| USB2514B | RBIAS | 12k 1% | **OK** | 12.0k ±1% to ground (Table 3-2) |
| TPS565208 (U1) | Feedback reference | 0.760 V, 56k / 10k → 5.02 V | **OK** | VFB 753 / 760 / 767 mV (§6.5), Vout = 0.760 × (1 + R1/R2) (Eq. 1). TI's table uses 54.9k for 5.0 V; 56k is fine (4.97–5.07 V) |
| TPS565208 | Inductor | 4.7 µH SRP7028A-4R7M | **OK** | For 5 V out: L 3.3 min / 3.3 typ / 4.7 max (Table 2), so 4.7 µH is at the top of the range. Isat 10 A, Irms 5.5 A vs a 5.6 A peak at 5 A load (Eq. 3–4, fsw 550 kHz). 3.3 µH (SRP7028A-3R3M, Isat 12 A) is TI's typical, if you want centre-of-range |
| TPS565208 | Output caps | 2 × 22 µF 10V + **2 × 47 µF 10V bulk (C8, C9)** | **Change: C8, C9 DNP** | Table 2 allows 20–68 µF for loop stability (D-CAP2 double pole). With the 47 µF bulk the +5V net carries 138 µF nominal, about 70 µF after DC-bias derating, at or over the limit, plus 6 × 22 µF port caps behind the PTCs. Keep the footprints; fit them at bring-up only if a load-step test is clean |
| TPS565208 | Input, bootstrap, EN | 2 × 10 µF 25V + 100 nF; 100 nF BST; 100k / 22k EN | **OK** | > 10 µF ceramic input, 0.1 µF VBST–SW (§8.2.2.4–5). EN: VENH ≤ 1.6 V (typ ~1.37 V) with 120–400 kΩ internal to GND (§6.5), so start-up is ~8.2 V typ, ≤ 9.5 V worst case; 2.0 V at 12 V in |

### Changes to make

- [ ] Hub A: VBUS_DET top resistor 47k → **100k**.
- [ ] Hub B: VBUS_DET to **+3V3** directly; delete its 47k / 100k divider.
- [ ] Both hubs: 1M crystal bias resistor → **DNP**.
- [ ] Both hubs: CRFILT and PLLFILT 1 µF → **100 nF**.
- [ ] Both hubs: strap network (CFG_SEL0/1, NON_REM0/1) 10k → **47k** array.
- [ ] Buck: C8, C9 (47 µF bulk) → **DNP**.

The hub block moves to its own daughterboard (roadmap board 2). Make the hub changes there instead of in this schematic.

### Found outside the list

- **The input TVS can let VIN exceed the buck's rating.** SMBJ15A breaks down at 16.7–18.5 V and clamps up to ~24 V at full pulse current. TPS565208 VIN absolute max is 19 V (§6.1). Consider SMBJ12A (13.3 V min breakdown), given the supply is a regulated 12 V.
- Crystal: get the Yangxing X322524MSB4SI datasheet to confirm CL = 12 pF.
- **The input TVS is reversed on this board** (found 2026-12-05 in the Phase 1 audit). D2 is a unidirectional SMBJ15A drawn with the bidirectional `D_TVS` symbol, with pad 1 (the cathode on `D_SMB`) on GND. At 12 V it would conduct forward and blow F1. The regenerated carrier uses SMBJ12A with the cathode on +12V (`p12_input_protection`).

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
