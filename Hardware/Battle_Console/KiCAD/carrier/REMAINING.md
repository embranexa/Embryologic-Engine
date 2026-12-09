# Battle Console carrier rev 0.4: remaining items before ordering

**2026-12-08, routed:** all 8 USB pairs hand-routed, tuned and locked; ESD chips reworked for straight-through pairs; the rest autorouted with `--route-only`. DRC 0 errors / 0 unconnected, 28 silkscreen warnings. Details under Status.

**Rev 0.4 (2026-12-08): two internal USB-A ports, low-profile hub socket, routing wiped.**
- **INT1 = P1 (J5)**, moved from the rear row to the front edge. The rear row is now P2-P6 + host + DC IN at their rev 0.3 x positions; `carrier_mount.json` lost the J5 rear cut-out and gained `front_ports`.
- **INT2 = J13** on hub B's 4th port. Its nets keep the legacy names `ESP_DP` / `ESP_DN`, so the hub module and its contract are unchanged.
- Front sockets: mouths toward the keyboard, 2.5 mm past the board edge. Each has its PTC, 22 uF and USBLC6 in a row behind it; +5V island `P5V_FRONT` on In2.
- Board regenerated with no routing (`gen_carrier_pcb.py backplane --no-route`), then routed by hand + `--route-only` (see Status). The hub module board was not regenerated.
- **Routing workflow:** hand-route every USB pair (HOST, P1-P6, ESP) with the diff pair router at 0.20 / 0.10 mm, **lock them**, save, close KiCad, then
  `/usr/bin/python3 tools/gen_carrier_pcb.py backplane --route-only` autoroutes the rest around the locked tracks, post-routes and runs DRC. Never run it without `--route-only` after you start: that re-places and wipes everything.
- **Hub socket height `SKT_H` = 5.0 mm** (was 8.5): the layout is the same for any 2.54 mm 2x13 socket; `stack_height_mm` and the under-module height note follow `SKT_H`. **Open: pick the part.** `parts.csv` still lists the 8.5 mm HCTL PM254-2-13-Z-8.5. A low-profile socket may need a short-pin male header on the module (standard 6 mm pins bottom out). Chassis `STANDOFF` 5 -> 3 mm (`build_lower.py`): trim the THT leads under the board flush.

Two boards, both generated from `hwlib` blocks and autorouted:

| Board | Folder | Layers | Size | Parts |
| --- | --- | --- | --- | --- |
| Backplane | `KiCAD/carrier/` | 4 (JLC04161H-7628) | 150 × 62 mm, outline and holes as rev 0.1 | 76 |
| Hub module | `KiCAD/hub_module/` | 4 (JLC04161H-7628) | 60 × 38 mm, 2x13 header on its back | 46 |

Rev 0.1 (single board, WROOM-1, hubs on board) is in `archive_rev0/`. Don't order it: its input TVS is reversed.

## Status

| Check | Backplane | Hub module |
| --- | --- | --- |
| ERC | 0 | 0 |
| DRC errors | 0 | 0 |
| Unconnected | 0 (routed 2026-12-08) | 16 (USB pairs ripped up, to hand-route) |
| Schematic parity | 0 | 0 |
| DRC warnings | 28 silkscreen | 0 (the hole-to-hole pairs were USB vias) |
| `checks.py` | clean (contract pinout with pins 3/4 open, jumpers) | clean |
| Header mating | socket J12 on F.Cu, pin 1 at (41, 27) | header J1 on B.Cu; all 26 pads verified over the socket's |
| USB pairs | all 8 routed, coupled 0.20 / 0.10, locked (table below) | 8 ripped up (ESP pair kept) |
| JLC BOM / CPL | refreshed 2026-12-08, SMT overlay 55/55 | unchanged |

**Carrier USB pairs (2026-12-08).** D+ / D− track length, no vias on any USB-A pair:

| Pair | D+ / D− (mm) | Skew (mm) |
| --- | --- | --- |
| P1 (J5, front) | 104.06 / 104.02 | 0.04 |
| P2 | 28.92 / 28.87 | 0.06 |
| P3 | 17.86 / 17.93 | 0.07 |
| P4 | 21.42 / 21.36 | 0.07 |
| P5 | 34.90 / 34.90 | 0.00 |
| P6 | 49.97 / 49.97 | 0.00 |
| ESP (J13, front) | 92.76 / 92.76 | 0.00 |
| HOST (J4, USB-C) | per plug orientation, via barrels counted: −2.52 / +2.52 | centred |

- HOST: the USB-C flip joins make total-copper skew read 2.2 mm (`post_route` flags it "tune"); what matters is each orientation's path, centred at ±2.52. That's above the 1.25 mm HS guideline: the difference between the two flip joins sets that floor, and centring halves it. Only shortening the joins at J4 would lower it.
- **ESD rework (USBLC6, U4-U11):** each line runs straight through its pins (D+ 6 → 1, D− 4 → 3). Pin 5 (VBUS) and pin 2 (GND) sit between the lines and drop to vias inside the chip outline: **0.25 mm drill / 0.51 mm pad** (passes the board rules; check JLC doesn't price it as a small-drill extra). Each USB-A pin 7 (GND drain) has its own 0.3 mm via. The generator now places U5/U11 at 270° and U4, U6-U10 at 90°, but it doesn't draw these tracks or vias: regenerating the board loses them.
- All USB tracks are locked. Re-run only `--route-only`, which keeps locked copper.

## What changed from rev 0.1

- **MCU:** none since rev 0.3 (rev 0.2 had an ESP32-S3-MINI-1).
- **Hubs** moved to the hub module, with every datasheet fix from the rev 0.1 audit (no 1M bias, 100 nF CRFILT/PLLFILT, 47k straps, VBUS_DET 100k/100k on hub A and +3V3 on hub B). Hub A serves HOST → P4–P6 + hub B; hub B serves P1–P3 + ESP. The header order follows the backplane (ESP end at pin 1, HOST at the far end).
- **Input:** SMBJ12A, cathode on +12V. Rev 0.1 had the TVS reversed.
- **Buck:** 47 µF bulk DNP; tier-A jumpers on +12V in and +5V out; COTS bypass wire pads (VIN / GND / GND / +5V).
- **Tier-A jumpers:** buck in, buck out, hub 3V3 (`HUB_3V3`), each with test pads on both sides.
- **USB-A:** XKB U231 (JLC-stocked); the GCT USB1046 isn't at JLC. Same 15.6 mm width, so the rear row still ends at x = 133.7 mm (limit 134).
- **Net classes:** USB 0.20 / 0.10 mm = 90 Ω on JLC04161H-7628 (JLC calculator, 2026-12-06); the intra-pair gap is allowed by `carrier.kicad_dru` / `hub_module.kicad_dru`. The autorouted pairs are **not coupled**, so they only reach 90 Ω once hand-routed with the diff pair router.

## KiCad review pass (needs you)

Close KiCad before re-running any generator. Don't re-run `tools/gen_carrier_pcb.py` after you start editing: it rebuilds both boards and deletes the routing.

1. ~~USB pairs~~: carrier done 2026-12-08 (Status). Hub module pairs still to route: `shared/docs/rev_a_order_steps.md` step 2.0.
2. ~~HOST pair length~~: re-routed under item 1.
3. **Hub module support parts** sit 3–10 mm from the QFNs. Move the 100 nF decoupling to the VDD pins and the crystals to within ~5 mm of XTALIN/XTALOUT, then re-route those nets (Microchip EVB-USB2514B layout).
4. **Buck layout:** check the input cap / IC / inductor loop against the TPS565208 datasheet layout example (§10.2). The packer placed them in a row, not a tight loop.
5. ~~ESP antenna~~: no ESP since rev 0.3. The board's left 29 mm (x 0-29, y 15-62) is now empty: room for a later addition, or leave it.
6. ~~Hole-to-hole warnings~~: they were USB vias, gone with the rip-up.
7. **Silkscreen:** a few reference labels landed outside the board. Tidy them.
8. **Parts under the hub module** must stay below the socket height (`SKT_H` 5.0 mm, part not yet picked; was 8.5 mm). Its outline is on User.Drawings.

## Still open (not layout)

- ~~Crystal CL unverified~~: it is 20 pF (LCSC C15643), so the load caps went from 18 pF to 33 pF (2026-12-05).
- ~~`SW_PCM12` replace status~~: the carrier no longer uses it (rev 0.3).
- JLC rotations: `hwlib/jlc.py` flags PowerDI3333-8, SRP7028A, XKB U231, HRO USB-C and the 3225 crystal as unchecked. Check them in JLC's assembly preview.
- Chassis fit (`chassis/build_lower.py`) needs `build123d`. The Battle Console `.venv` is broken (roadmap, off the critical path). `carrier_mount.json` now also records the hub module footprint and stack height.

## Regenerating

From `KiCAD/carrier/`:

```
python3 tools/gen_carrier.py                       # both schematics
/usr/bin/python3 tools/gen_carrier_pcb.py backplane   # place, route, post-route, DRC the backplane only (~1 min)
/usr/bin/python3 tools/gen_carrier_pcb.py          # both boards (~3 min): re-routes the hub module too
/usr/bin/python3 ../../../shared/pcb/hwlib/checks.py carrier hub_module
/usr/bin/python3 ../../../shared/pcb/hwlib/jlc.py carrier.kicad_sch carrier.kicad_pcb jlc
```
