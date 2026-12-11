# Battle Console carrier rev 0.5: remaining items before ordering

**Rev 0.5 (2026-12-09): one board.** The hub module is merged onto the carrier, the USB-A sockets are mid-mount, and
the spare 12 V output is gone. **Fully routed 2026-12-09**: the USB pairs hand-routed and locked, the rest
autorouted with `--route-only`. DRC 0 errors / 0 unconnected / parity 0 (28 silkscreen warnings), `checks.py` clean,
SMT overlay 96/96, one connected GND net.

The rev 0.4 hand-routed, locked pairs (commit 133ffac) don't carry over: every pair now ends at an on-board hub
instead of the 2x13 socket, and the sockets changed footprint. The old hub module is in `../archive_hub_module/`.

## What changed from rev 0.4

- **Hubs on the carrier.** 2x USB2514B in the middle bay, each a QFN + crystal + decoupling cluster (`hub_cluster`,
  EVB-style), the straps packed below it. Supply `HUB_3V3` behind a tier-A NC jumper from +3V3 (test pads both
  sides) plus a 10 uF bulk. Datasheet values unchanged (`shared/docs/datasheet_audit.md`).
- **Port map** (each hub serves the ports nearest it; all ports are Multi-TT):
  - hub A (upstream HOST): port 1 INT2 (J13, touchscreen), 2 INT1 (P1, J5, keyboard), 3 P6, 4 HUBB. Ports 1 and 2 swapped
    2026-12-09 so the front pairs don't cross.
  - hub B (upstream HUBB): port 1 P5, 2 P4, 3 P3, 4 P2.
  - `ESP_DP/DN` renamed `INT2_DP/DN`.
- **Mid-mount USB-A**: HRO U-A-24DS-W-1 (LCSC C530628, stock 6142, 1.5 A). About 3.8 mm above the board, against
  ~7 mm for the XKB U231. Each sits in a 13.2 mm board notch that `gen_carrier_pcb.py` cuts into the outline, with
  a 0.4 mm no-track / no-via band round it. Footprint: `hwlib:USB_A_Receptacle_HRO_U-A-24DS-W-1_MidMount`, from the
  datasheet (`shared/datasheets/C530628.pdf`) and LCSC's own footprint.
- **Rear row moved left**: it starts at x = 6, was 27.5, because the 17.7 mm wide sockets would have overrun the
  eDP slot. P2-P6, host USB-C, DC IN now end at x = 123.3 (limit 134). The left hinge leaf ends near x = 4.
- **12 V**: J3 (spare output) removed. J1 DC IN (rear) and J2 eDP out (right edge) remain.
- **Chassis**: `carrier_mount.json` drops `hub_module` and adds `tallest_mm` / `tallest_ref` (currently J2 at
  11 mm, the barrel jacks) and `notches`. `build_lower.py` checks the tallest part and fails if the value is
  missing. The rear rail is remodelled once the board arrives.

## Needs you

1. **Barrel jacks (J1, J2): done 2026-12-09.** XKB DC-005-5A-2.0 (LCSC C381116): 5 A / 24 V, 2.0 mm pin (mates
   5.5 x 2.1 plugs), 11 mm tall. Footprint `hwlib:BarrelJack_XKB_DC-005-5A-2.0_Horizontal` from the datasheet
   (`shared/datasheets/C381116.pdf`, plated slots 1.0 x 3.5 mm). Marked hand-solder like the old PJ-102AH; JLC can
   wave-solder it instead (extra THT fee). **Check JLC stock before ordering** (not read: lookup was blocked).
2. **USB pairs: done 2026-12-09.** Skew hub pin to connector pin (vias counted at 1.6 mm): P2-P6, INT1, INT2
   <= 0.07 mm. HOST: A-row plug -0.78 mm, B-row +2.95 mm (USB-C row bridging puts 2 extra vias on D- for one plug
   orientation only, so both orientations can't be zeroed; an even split would be about +/-1.9 mm). HUBB was
   autorouted, not hand-routed: D+ on B.Cu, D- on F.Cu, uncoupled (~100 ohm diff, within 90 +/- 15 %), skew 0.9 mm;
   its pins need one crossing whatever the route. All 414 USB tracks / vias are locked.
   - U4 (host ESD) turned to 90 so both lines run straight through it; R14 stands vertical beside it
     (`gen_carrier_pcb.py` matches). Hub ports 1 / 2 swapped (INT2 on 1, INT1 on 2) so the front pairs don't cross.
   - VBUS (pin 5) of every ESD has a via toward its connector; GND vias next to each HOST / INT2 layer change and
     under the U6 / U7 GND pins; 3x3 thermal vias under both hub exposed pads (rebuilt after the track wipe).
3. **Buck layout** (skipped by choice 2026-12-09, not blocking): check the input cap / IC / inductor loop against TPS565208 section 10.2 (pre-routed by `buck()`).
4. **Silkscreen** tidy (skipped by choice 2026-12-09; 28 warnings) and a 3D-view check of the mid-mount sockets in their notches.
5. **JLC assembly preview**: the mid-mount sockets (overlay OK, but confirm the body sits in the notch), plus the
   rotations `jlc.py` corrects (D6, U2, Q1, RN1-RN4).

## JLC DFM (2026-12-09 21:50, rev 0.5 as committed in 19c348e)

PCB: only understood flags. 0.13 mm spacing warnings are the USB clearances; 10 THT-to-SMD (THT is hand-soldered);
silkscreen over pads / holes (JLC clips it); 4 x 0.6 mm plated slots are the USB-C shell tabs; USB-A sockets over the
outline by design. SMT (WARN): 18 lead-to-hole + 19 lead-area dangers are the 2 x 9 thermal vias in the USB2514B
exposed pads (solder wicking: leave tented or order via fill, decide at order); pin-edge dangers (24 / 24 / 50) are
JLC model vs footprint offsets on the USBLC6s, check them in the assembly preview.

## Still open (not layout)

- Confirm the mid-mount pick (C530628). It's marked approved in `parts.csv` so the generator accepts it.
- JLC mills notch inside corners with its smallest bit radius. The sunk part of the shell is 12.5 mm wide in a
  13.2 mm notch, so this should clear. DFM 2026-12-09 raised nothing on the notches.

## Regenerating

From `KiCAD/carrier/`:

```
python3 tools/gen_carrier.py                       # schematic (+ fp-lib-table for hwlib)
/usr/bin/python3 tools/gen_carrier_pcb.py          # place, route, post-route, DRC (~2 min): WIPES all routing
/usr/bin/python3 tools/gen_carrier_pcb.py --no-route    # place only, for hand-routing the pairs first
/usr/bin/python3 tools/gen_carrier_pcb.py --route-only  # keep placement + locked tracks, route the rest
/usr/bin/python3 ../../../shared/pcb/hwlib/checks.py carrier
/usr/bin/python3 ../../../shared/pcb/hwlib/jlc.py carrier.kicad_sch carrier.kicad_pcb jlc
```

Once you start hand-routing, never run the generator without `--route-only`.
