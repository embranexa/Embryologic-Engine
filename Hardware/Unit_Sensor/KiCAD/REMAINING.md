# Unit Sensor Rev A (wearable): remaining items before ordering

Rev A is the wearable split from `Unit_Sensor/unit_board_plan.md` v2: a **hub** on the torso / upper limb (ESP32-S3, LiPo, charger, FMG, power-switch port) and a **limb pod** at the wrist / ankle (2x TLA2528 = 16 channels, IMU socket), joined by a GH-6 cable. Transducers plug into the pod through a frozen 2x12 **distal port** via passive adapters, which identify themselves with one resistor. Every board is generated from `shared/pcb/hwlib` blocks and contracts, then autorouted. The v1 bench boards (unit_host, unit_power, unit_frontend, loopback, dorsal_pod) are in `archive_v1/`: don't order them.

| Board | Folder | Layers | Size | Parts | Generator |
| --- | --- | --- | --- | --- | --- |
| Hub | `unit_hub/` | 2 | 52 × 37 mm | 67 | `tools/gen_unit_hub.py` + `gen_unit_hub_pcb.py` |
| Limb pod | `unit_pod/` | 2 | 40 × 30.5 mm | 49 | `tools/gen_unit_pod.py` + `gen_unit_pod_pcb.py` |
| IMU module | `imu_module/` | 2 | 21 × 16 mm (GY-521 outline) | 4 | `tools/gen_unit_pod.py` + `gen_unit_pod_pcb.py` |
| Foot adapter R | `adapters/foot_adapter_r/` | 2 | 40 × 19 mm | 19 | `tools/gen_adapter.py` + `adapters/specs/` |
| Foot adapter L | `adapters/foot_adapter_l/` | 2 | 40 × 19 mm | 19 | same (mirror of R) |
| Surrogate adapter | `adapters/surrogate_adapter/` | 2 | 40 × 33 mm | 37 | same |

Contracts: `limb_port.json` (hub ↔ pod cable), `imu_socket.json` (pod ↔ IMU module, GY-521 pinout), `distal_port.json` (pod ↔ adapter; its `"geometry"` block is frozen: socket pins, holes, adapter top edge).

## Status (2026-12-06; hub updated 2026-12-07 for the IR marker driver)

| Check | Hub | Pod | IMU | Foot R | Foot L | Surrogate |
| --- | --- | --- | --- | --- | --- | --- |
| ERC | 0 | 0 | 1 warning (accepted, see below) | 0 | 0 | 0 |
| DRC errors / unconnected / parity | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| DRC warnings | 33 silkscreen | 0 | 0 | 0 | 0 | 0 |
| `checks.py` (contracts, bus rules, adapter ID, netlist parity) | clean | clean | clean | clean | clean | clean |
| Header mating (`mating()`) | n/a (cable) | sockets | 8/8 on pod J3 | 24/24 on pod J2 | 24/24 | 24/24 |
| SMT overlay vs JLC footprints | 49/49 | 43/43 | 3/3 | 18/18 | 18/18 | 31/31 |
| JLC extended parts | 7 | 2 | 1 | 1 | 1 | 0 |

**JLC DFM 2026-12-10 17:03 (regenerated hub):** PCB = the same understood flags as 12-09 (12 THT-to-SMD at the hand THT test pads, 4x 0.6 mm USB-C shell slots, silkscreen JLC clips, 12 NPTH 'PTH without pad' = mounting holes); pad-to-line 0.15 mm warning x1; **mask-exposing-trace danger 0** (the old Q2 issue is gone). SMT = pin-edge 33-36 (model offsets, as before), 5 parts 0.16 mm from the edge (edge connectors, by design), ESP antenna past the outline (by design), plus one NEW warning: component collision 0 mm, SW1 (now JLC-placed) vs the MINI-1. Datasheet bodies are 0.9 mm apart (SW1 pads 1.2 mm), so it is JLC's 3D models: confirm in the assembly preview. JLC BOM tool: duplicate-LCSC lines (J5/J6 GH-2, SW1/SW2) were left Unconfirmed at qty 0; jlc.py now writes one line per LCSC (BOM re-exported, CPL unchanged): re-upload the BOM. U1 (ESP32-S3-MINI-1-N8, C2913206) also came back qty 0 with no warning: check its stock / pre-order state on the order page.

**2026-12-10, imu_module: LSM6DSO32 -> LSM6DSOTR (C2655100)** so that every board can go JLC Economic (the LSM6DSO32, C1864162, is Standard-only; the user confirmed the LSM6DSOTR is Economic OK). Same LGA-14 footprint, pinout and WHO_AM_I (0x6C); range drops from +-32 g to +-16 g and the FS_XL codes differ (firmware). Edited in place, with no regen: schematic fields (Value/MPN/LCSC/Purpose/title/section label), PCB Value + silk text, BOM re-exported (CPL unchanged), overlay 3/3. Gerbers differ only in the silk text: **re-export gerbers + re-upload BOM**. Economic blocker left: hub U1 ESP32-S3-MINI-1-N8.

**2026-12-10, unit_hub PCB regenerated (preferred-part swaps):** U3 MCP73831 -> TP4054 (C32574, preferred: same pins and 1000/R_prog; its CHRG pin keeps a ~20 uA pull-down when charging ends, so R21 = 47k 0402 CHRG pull-up from CHG_VIN keeps the charge LED dark). U2 + U5 USBLC6 -> SRV05-4 (C85364, preferred): U2 (USB) uses one channel per line (pins 4/6 open, ~3.5 pF like the USBLC6); U5 (I2C) keeps the USBLC6 pin-out (~7 pF, irrelevant on I2C). Hub extended parts 9 -> 7. R21 did not fit the routed board, so `gen_unit_hub_pcb.py` was re-run: placement, outline, holes and unit_hub_mount.json are unchanged (placer is deterministic), routing is new. DRC = the same 33 silkscreen warnings, 0 unconnected, parity clean; antenna strip clear; overlay 49/49. **The 2026-12-09 Q2 pad-1 hand edit is gone and no longer needed**: the new autoroute leaves pad 1 from its right end (the rule the hand edit enforced). Freerouting is not deterministic: a later re-run can differ (one gave 3 copper-to-edge errors), so check DRC after any regen. USB pair skew 7.2 mm: irrelevant at full speed. **Re-run JLC DFM (PCB + SMT) on the new gerbers, BOM and CPL.**

**2026-12-10, unit_hub:** RESET/BOOT buttons SW1/SW2 (TS-1187A, C318884, JLC *basic*: placed free on Economic) moved from hand-solder to JLC assembly. Only the schematic property and jlc/ BOM+CPL changed; the PCB is untouched (Q2 hand edit intact). `smt_check.PIN_MAP` maps EasyEDA's 1-4 pad numbers onto KiCad's 1,1/2,2. **Re-run JLC DFM (SMT) on the new BOM/CPL** before ordering. Status LEDs recoloured to the only basic 0603 colours (no basic blue exists in any size): D1 TX blue -> WHITE C2290, D2 status/error yellow -> RED C2286, D5 power green -> WHITE C2290. Forward voltages match the old parts, so R values are unchanged. Now JLC-placed; the only hand-solder part left on the hub is the LiPo PH-2. (PCB since regenerated, see above.) Foot L's 11k ID resistor stays C25950 (extended): no basic 11k exists, and TLA2528 ADDR needs 11k +/-5%.

JLC DFM (2026-12-09, all six boards): PCB passes on every board with only understood flags (THT-to-SMD on hand-soldered THT, silkscreen JLC clips, 0.13-0.15 mm spacing within JLC's 0.09 mm, the hub's 0.6 mm USB-C slots). SMT: pin-edge dangers are JLC model offsets (check in the assembly preview); a few connectors sit 0.16-0.47 mm from the edge by design. The hub's one mask danger (Q2 pad 1 track 0.03 mm from the pad edge) was fixed by hand on 2026-12-09 and re-checked clean. (Superseded 2026-12-10: the hub was regenerated and the new autoroute already exits pad 1 to the right; no hand edit left.) That reroute was a hand edit (the exit from Q2 pad 1 must leave from the pad's right end before turning).

The IMU module's ERC warning: SDx (LSM6DSO32 pin 2) is tied to GND as the datasheet asks, and KiCad flags any bidirectional pin sharing a net with the GND PWR_FLAG. Accepted in `pcb_status.xlsx`.

JLC files: `<board>/jlc/<board>_bom_jlc.csv` + `_cpl_jlc.csv` (upload these, not a plugin's `production/` output). Rotations JLC's own footprints corrected (check them in the assembly preview): **pod U1/U2 TLA2528 0 → 90**, **hub D3 0 → 180**. No package is left with an unverified rotation.

## KiCad review pass (needs you)

Close KiCad before re-running a generator: each PCB generator rebuilds its board and deletes the routing. Freerouting differs run to run; every run must come out clean, but traces move.

### Hub (`unit_hub/`)
0. **IR marker driver (added 2026-12-07, `sensor_architecture_spec.md` P-A1):** J6 GH-2 on the bottom edge beside J4 (pin 1 = LED anode, pin 2 = cathode). R18 33R 2512 from VSYS on the anode side, Q2 AO3400A on GPIO11 via R19 100R, R20 100k gate pull-down. VSYS is live with the power switch off; the pull-down keeps the LED dark. R18's value is a placeholder until test T1 (hand-swap). Check R18 isn't under the LiPo in the enclosure (≈ 0.2-0.4 W). R18 is a new LCSC part (C53728, JLC class assumed extended): check stock at the quote.
1. **Antenna:** no copper under the MINI-1 antenna on either layer (the right 4.9 mm strip, full board height). The generator keeps it clear; check after any hand edit.
2. **Silkscreen (30 warnings):** reference labels on pads / overlapping. Tidy, and check the marks you'll rely on: PH-2 `+` at pin 1, GH pin 1 on J3 / J4 / J5, USB-C.
3. **Charger / LDO:** the MCP73831 and AP2112K loops are short in the packer's layout; glance at the PROG resistor and the LDO in/out caps.
4. **USB D+/D- skew 15.5 mm:** irrelevant at full speed (12 Mb/s); no tuning needed.

### Limb pod (`unit_pod/`)
5. **Input RC order:** ADC A left, B right, each with its 1 nF caps at the pins and 1k resistors below, in channel order toward the socket. Check nothing tall sits under the adapter or the IMU module (8.5 mm sockets; the adapter header's plastic takes 2.5 mm of that).
6. **Keying:** the two M2 holes sit on the socket's pin-1 row, off-centre, so a 180°-rotated adapter misses them by 2.54 mm. Pin-1 silk on both boards.
7. **J1 reference is hidden** (no room between the GH-6 and the IMU socket outline).

### IMU module (`imu_module/`)
8. Header pin 1 at (1.61, 1.7) mm from the corner, 0.5 mm corner radius (the header spans 20.6 of 21 mm). Pin names one per pin on the front.

### Adapters (`adapters/`)
9. ~~Foot adapter tail pinout~~ **Resolved 2026-12-06:** left tail commons on 7/15 (foot_adapter_l is the base spec, 11k), right is the mirror (foot_adapter_r: +3V3 on 6/14, pins 1/11 NC, 33k). Both regenerated, DRC clean.
10. **FPC contact side and pin 1** vs the XUNPU datasheet section A-A (double-sided contacts: the tail works either way up; a flipped tail shows as a zone permutation).
11. **Surrogate values:** the fitted R_top / R_bot pairs and `surrogate_expected.json` (code per CH, ±24 window). CH7 and CH15 carry R_bot only (an unplugged sensor: reads 0).

## Still open (not layout)

- **Stock:** TLA2528IRTER (C2866175) at the order quantity (your earlier check: IRTET 30 / IRTER 0; JLC's page showed IRTER 4370 on 2026-12-06). LSM6DSO32: 12 at JLC in Oct 2026; the GY-521 (MPU6050) is the drop-in fallback.
- **Stack height:** 8.5 mm distal socket (no low-profile 2x12 stocked). Pod + socket + header plastic + adapter ≈ 14.2 mm plus parts.
- **Enclosures:** hub and pod enclosures are drafted from `unit_hub_mount.json` and the frozen distal geometry (plan M8), not yet built.
- **GY-521 fallback I2C:** its onboard 4.7k pull-ups sit in parallel with the hub's 2.2k (≈ 1.5k, ≈ 2.2 mA): within fast mode.

## Bring-up order

1. Hub alone: bench supply on the battery pads (3.7 V, 100 mA limit), check 3V3 at the test pad, then USB.
2. GH-6 cable: beep pin n to pin n (prebuilt GH cables are often reversed).
3. Pod + **surrogate adapter**: the hub firmware reads ADC A at 0x17 and ADC B at 0x13; compare against `surrogate_expected.json`.
4. IMU module (WHO_AM_I 0x6C at 0x6A) or the GY-521 (0x68).
5. Foot adapters with the insoles (ADC B at 0x12 right / 0x11 left).

## Regenerating

From `Unit_Sensor/KiCAD/`, KiCad's python:

```
python3 tools/gen_unit_hub.py && /usr/bin/python3 tools/gen_unit_hub_pcb.py
python3 tools/gen_unit_pod.py && /usr/bin/python3 tools/gen_unit_pod_pcb.py      # pod + IMU module
/usr/bin/python3 tools/gen_adapter.py [name ...]                                # all adapters from adapters/specs/
/usr/bin/python3 ../../shared/pcb/hwlib/checks.py                               # every board in boards.json
/usr/bin/python3 ../../shared/pcb/hwlib/jlc.py <board>.kicad_sch <board>.kicad_pcb <board>/jlc
```

The pod generator refuses to run if the pod drifts from the frozen `distal_port.json` geometry.
