# Unit Sensor Rev A: remaining items before ordering

> **Superseded 2026-12-06.** These v1 bench boards are replaced by the wearable Rev A (hub, pod, IMU module, adapters): `Unit_Sensor/unit_board_plan.md` v2, `shared/docs/rev_a_run_plan.md`. They are archived in the run (M0) and never ordered.

2026-12-05. Five boards, all 2-layer, generated from `hwlib` blocks by `tools/gen_unit.py` (schematics) and `tools/gen_unit_pcb.py` (place, route, post-route, DRC).

| # | Board | Folder | Size | Parts | Mounts |
| --- | --- | --- | --- | --- | --- |
| 3 | Host | `unit_host/` | 80 × 56 mm | 58 | 3 × M3 |
| 4 | Power module | `unit_power/` | 28 × 20 mm | 18 | 1x8 header (back) into host J3 |
| 5 | Front-end module | `unit_frontend/` | 40 × 27 mm | 18 | 2x7 header (back) into host J4 |
| 6 | Loopback adapter | `loopback/` | 34 × 30 mm | 19 | FFC to the front-end FPC |
| 7 | Dorsal pod | `dorsal_pod/` | 20 × 16 mm | 6 | GH-6 cable to host J5 |

## Status

| Check | Host | Power | Front end | Loopback | Pod |
| --- | --- | --- | --- | --- | --- |
| ERC | 0 | 0 | 0 | 0 | 2 warnings (SA0 on GND next to a PWR_FLAG; benign) |
| DRC errors / unconnected | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| `checks.py` | clean | clean | clean | clean | clean |
| Header mating | sockets on F.Cu | verified pad by pad | verified pad by pad | — | — |

DRC warnings are silkscreen only, plus 1 hole-to-hole on the host.

## Decisions taken here (logged in the roadmap)

- **Pin map** (ESP32-S3-MINI-1, `gen_unit.py` `HOST_PINS`):
  - ADC1: DISTAL GPIO1, FMG GPIO2, VBAT GPIO4, ID GPIO5.
  - IMU: INT GPIO7, SDA GPIO8, SCL GPIO9.
  - IR gate GPIO10.
  - Mux select S0–S3 on GPIO11–14; PD_A–C on GPIO15–17; SNS_EN on GPIO18.
  - LEDs on GPIO21 / GPIO38; UART0 on test pads.
  - Strapping pins carry nothing but the BOOT button.
- **IMU_INT has a 10k pull-down on the host.** LSM6DSO32 INT1 high at power-up selects I3C-only, and the S3's reset pulls on ordinary GPIOs aren't in the module datasheet.
- **Pull-downs R_A–R_C = 10k / 47k / 220k** (D7 defaults), 0805, hand-swappable.
- **Host size 80 × 56 mm**, bench layout: modules sit over the host on 8.5 mm sockets (outlines on User.Drawings).
- **USB on the host is full speed** (ESP32-S3), so the 2-layer pair isn't impedance-controlled and its skew doesn't matter.
- **2-layer routing:** GND is routed as tracks, then poured and stitched, so no connection depends on a pour fragment.

## Firmware hand-off files

- `unit_frontend/channel_map.json`: `ch_to_zone` (mux channel → geometric zone), FPC pin → zone. ss_v2's zone order is kept.
- `loopback/loopback_expected.json`: expected buffered-ADC voltage for every mux channel × pull-down setting (A, B, C, AB, AC, BC, ABC, off). Ideal values at VCC 3.3 V, excluding mux Ron (~100 Ω, ≤ 2 % at the 10k setting) and ADC error. Zones 14 and 15 are open (0 V with any pull-down, floating when off); zone 13 is a 10k/10k divider standing in for a pot (1.65 V when off).

## KiCad review pass (needs you)

Don't re-run `gen_unit_pcb.py` after you start editing in KiCad: it rebuilds every board and deletes the routing.

1. **FPC orientation** (front end J2, loopback J1). Check the pin-1 end and cable entry side against datasheet section A-A (`C19269370.pdf`), then add a contact-side mark on the silkscreen. A flipped insole tail reverses the pin order; the loopback self-test would show it as a channel permutation.
2. **FFC for the loopback:** a straight 20-pin 1.0 mm FFC must connect pin n to pin n. Meter-check pin 7 ↔ pin 7 before powering.
3. **GH-6 cable:** needs 1:1 (pin 1 ↔ pin 1). Many prebuilt GH cables are reversed.
4. **Antenna** (host U1): module flush with the left edge, keep-out over the left 4.5 mm. Confirm no pour under the antenna on either layer.
5. **Mux / pull-down placement** on the front end: R_A–R_C and the buffer input sit near MUX_COM; keep that node short, since it carries high-impedance sensor signals.
6. **Silkscreen:** tidy reference labels; mark the power-switch ON side and battery polarity (+ at PH pin 1).

7. ~~Vias < 0.15 mm from their own SMD pad~~ fixed 2026-12-05: `route()` now gives every SMD pad a via keep-out (pad + 0.15 mm), so none are left on any board. After a hand edit, `/usr/bin/python3 shared/pcb/hwlib/via_fix.py <board>.kicad_pcb` clears new ones without re-routing the rest.

## Fixed after the first JLC DFM runs (2026-12-05)

- **FPC footprint pin numbering was mirrored** (hwlib, rev 0): pin 1 is on the right with the hold-downs at the rear (datasheet top view; LCSC's footprint agrees). Front end J2 and loopback J1 regenerated. Review item 1 still applies to the *insole tail's* orientation.
- No vias in SMD pads; every via ≥ 0.15 mm from SMD pads (router keep-outs); FPC pin-1 mark moved beside pad 1, clear of the fan-out; header pins ≥ 2.6 mm from SMD parts (power module now 28 × 22 mm); LiPo J2 moved clear of the power module; silkscreen text ≥ 0.8 mm / 0.15 mm stroke.
- **CPL is fitted to JLC's own footprints** (`hwlib/smt_check.py`, cached in `shared/pcb/easyeda_cache/`): rotation and centre per part, checked pin by pin. Caught: USB-C and MINI-1 centring, SOT-23-5/-6 and TSOT-23-6 rotations, red LED polarity, resistor arrays, carrier USB-A and FET. Parts not yet cached show as NOT CHECKED: `smt_check.py <pcb> --fetch` fills the cache (EasyEDA rate-limits bursts).

## Still open

- `SW_PCM12` is still `replace` (MSK12C02 needs a footprint).
- **LSM6DSO32 JLC stock was 12** (Oct 2026). Check before ordering; fallback is the Adafruit breakout on the GH-6.
- JLC rotations flagged as unchecked by `jlc.py`: MINI-1, GH-2, GH-6, HRO USB-C, XUNPU FPC, LGA-14.

## Regenerating

From `Unit_Sensor/KiCAD/`:

```
python3 tools/gen_unit.py                          # 5 schematics + channel_map.json + loopback_expected.json
/usr/bin/python3 tools/gen_unit_pcb.py             # place, route, post-route, DRC (~1 min)
/usr/bin/python3 ../../shared/pcb/hwlib/checks.py unit_host unit_power unit_frontend loopback dorsal_pod
```
