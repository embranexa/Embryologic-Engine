# Battle Console carrier rev 0.3: remaining items before ordering

**Rev 0.3 (2026-12-06): no ESP on the console.** The receiver is a portable ESP32-S3 dongle (LILYGO T-Dongle-S3) that plugs into any USB-A port, or into the phone. The backplane lost the ESP32-S3-MINI-1, its EN switch (SW1, the first rear cut-out), BOOT/RESET, the expansion header J11, the ESP LEDs and the `ESP_3V3` jumper. The hub module is **unchanged**: hub B's fourth port (header pins 3/4, `ESP_DP`/`ESP_DN`) is simply left unconnected on the backplane (`boards.json` "unconnected"). Every remaining part kept its reference; the removed refs are retired. The USB-A, host and DC-IN cut-outs stay at the same x positions, so the chassis only loses the switch slot (done: the PETG-wall chassis rebuild of 2026-12-06 reads the rev 0.3 `carrier_mount.json`).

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
| Unconnected | 44 (USB pairs ripped up, to hand-route) | 16 (same) |
| Schematic parity | 0 | 0 |
| DRC warnings | 26 silkscreen | 0 (the hole-to-hole pairs were USB vias) |
| `checks.py` | clean (contract pinout with pins 3/4 open, jumpers) | clean |
| Header mating | socket J12 on F.Cu, pin 1 at (41, 27) | header J1 on B.Cu; all 26 pads verified over the socket's |
| USB pairs | 7 ripped up 2026-12-06 (were uncoupled) | 8 ripped up (ESP pair kept) |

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

1. **USB pairs:** all High Speed pairs were ripped up (2026-12-06) because the autorouter left them uncoupled. Hand-route them with the diff pair router at 0.20 / 0.10 mm: `shared/docs/rev_a_order_steps.md` step 2.0.
2. ~~HOST pair length~~: re-routed under item 1.
3. **Hub module support parts** sit 3–10 mm from the QFNs. Move the 100 nF decoupling to the VDD pins and the crystals to within ~5 mm of XTALIN/XTALOUT, then re-route those nets (Microchip EVB-USB2514B layout).
4. **Buck layout:** check the input cap / IC / inductor loop against the TPS565208 datasheet layout example (§10.2). The packer placed them in a row, not a tight loop.
5. ~~ESP antenna~~: no ESP since rev 0.3. The board's left 29 mm (x 0-29, y 15-62) is now empty: room for a later addition, or leave it.
6. ~~Hole-to-hole warnings~~: they were USB vias, gone with the rip-up.
7. **Silkscreen:** a few reference labels landed outside the board. Tidy them.
8. **Parts under the hub module** must stay below 8 mm (socket height 8.5 mm). Its outline is on User.Drawings.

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
