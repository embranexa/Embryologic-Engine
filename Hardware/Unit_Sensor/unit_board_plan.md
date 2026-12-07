# Unit Sensor: Board Plan (v2, wearable Rev A)

2026-12-06. **Supersedes v1** (2026-12-04/05: bench Rev A with power and front-end daughterboards, kept in git history). Status: architecture agreed with the user, nothing generated yet. Build order and tasks: `Hardware/shared/docs/roadmap.md`. Autonomous run plan: `Hardware/shared/docs/rev_a_run_plan.md`.

What changed from v1, in one breath: Rev A is now **worn and used as a real device**, so the unit becomes a **monolithic hub** (no daughterboards) plus a **limb pod** that does the distal sensing next to the transducer. The pod takes a **passive adapter** per transducer through a frozen port. The mux and switched pull-down are gone.

## 1. Goal

The VR suit has **4 units**: left hand, right hand, left foot, right foot. Each unit is a **hub + LiPo** on the wrist or leg, a **pod** at the back of the hand or the outside ankle bone, and an **adapter** on the pod for its transducer. Hubs are identical ×4, pods are identical ×4, the same firmware binary runs everywhere. Differences live in the adapter (which identifies itself) and in the hub's stored profile.

Rev A has to work across every feature domain (`Hardware/shared/feature_status.xlsx`): it's worn, enclosed, switched from outside, charged by USB-C, and streams to the portable receiver dongle.

| Target | Transducer | Where | Path |
|---|---|---|---|
| Orientation + strikes / stomps | IMU, plug-in (LSM6DSO32 module, or MPU6050 GY-521 fallback) | Pod | I2C on the limb port |
| Step pressure (feet) | COTS 16-zone smart insole (WALFRONT), FPC-20 tail | Sole → foot adapter on the pod | 16 voltages → pod ADCs → I2C |
| Finger curl + pinch (hands, later) | String-pulled pots + conductive pinch pads (+ optional thumb FSR) | Glove → glove adapter on the pod | Same port as the insole |
| Muscle effort (FMG) | 1 FSR under a strap: **forearm** (hands) / **calf** (feet) | Strap above the hub | GH-2 into the hub, hub ADC1 |
| World position | Passive retroreflective patch first (§9) | Wearable | None |

**FMG moved** from bicep / quad to forearm / calf (2026-12-06) so its cable never crosses the elbow or knee. Forearm flexors carry grip effort; the calf carries push-off and stomp effort.

## 2. System architecture

```
                         FMG FSR strap (forearm / calf)
                                  │ GH-2 (top edge)
   LiPo ── PH-2 ──┐   ┌───────────┴───────────────┐   enclosure-wall switch ── GH-3
                  └───┤ HUB (wrist / leg), x4     ├── USB-C (charge, flash, profile)
                      │ ESP32-S3-MINI-1, charger, │
                      │ LDO, FMG, I2C pull-ups    │
                      └───────────┬───────────────┘
                                  │ GH-6 limb port (bottom edge), cable 8-25 cm
                                  │ +3V3 · GND · SDA · SCL · IMU_INT · AUX_INT
                      ┌───────────┴───────────────┐
                      │ POD (back of hand /       │   IMU socket (GY-521 1x8):
                      │ lateral malleolus), x4    ├── LSM6DSO32 module or MPU6050 GY-521
                      │ 2x TLA2528 12-bit ADC     │
                      │ 16x (1k + 1 nF)           │
                      └───────────┬───────────────┘
                                  │ 2x12 2.54 mm distal port (frozen), adapter stacks on the pod
                      ┌───────────┴───────────────┐
                      │ ADAPTER (passive)         │   foot L / foot R: FPC-20 + 16x 200k
                      │ dividers + ID resistor    │   surrogate: known resistors / proto pins
                      └───────────┬───────────────┘   glove: later
                                  │
                         transducer (insole tail / glove wires)
```

Two frozen boundaries, both written as contracts in `Hardware/shared/pcb/interfaces/`:

| Boundary | Contract | Physical | Frozen because |
|---|---|---|---|
| Hub ↔ pod | `limb_port.json` | JST-GH-6 cable, 1:1, user-crimped | Hubs never respin for a new transducer |
| Pod ↔ adapter | `distal_port.json` | 2x12 2.54 mm header (adapter back) into socket (pod front), keyed by asymmetric M2 holes | Pods never respin for a new transducer; a glove iteration costs a passive adapter |
| Pod ↔ IMU | `imu_socket.json` | 1x8 2.54 mm socket, GY-521 pinout | The user's proven MPU6050 is always a drop-in fallback |

**Why the sensing moved to the pod:** the transducers end at the back of the hand and the outside ankle bone. Converting there means only the 6-wire GH cable crosses the wrist or ankle, and the insole's flat tail never flexes (sole → ankle bone is a fixed angle on the foot side of the joint). Voltage, not resistance, crosses the frozen port, so each adapter carries the resistors its own transducer needs.

## 3. Hub (identical ×4)

Monolithic, 2-layer, target ≈ 50 × 35 mm. Everything v1 split into daughterboards is inline, with tier-A NC solder jumpers + test pads at the old boundaries (`design_principles.md` ★4, tier A) and tier-B wire pads for a COTS charger board.

| Block | hwlib block | Notes |
|---|---|---|
| ESP32-S3-MINI-1 + EN RC, BOOT, RESET | `esp32_s3_mini1_core` | Antenna at the hub edge facing away from the body; keep-out both layers |
| USB-C + CC + USBLC6 | `usb_c` | Charge, flash, profile write. On an enclosure-reachable edge |
| MCP73831 charger + charge LED | `lipo_charger_mcp73831` | 370 mA. Tier-B wire pads (VBUS / +BATT / GND) for a COTS charger |
| Power path | `power_path` | AN1149: USB never back-feeds the cell |
| AP2112K-3.3 LDO | `ldo_ap2112k` | EN from the switch port |
| Switch port | new `power_switch_port` | GH-3: VSYS / LDO_EN / GND, 100k LDO_EN pull-down, so an unplugged switch = off and both SPDT and SPST panel switches work. No on-board switch. Charging works with the switch off |
| Battery | — | JST-PH-2 (+BATT pin 1, Adafruit polarity). Same cell rating on all units for now (820 mAh LP653042); the user may fit a smaller hand cell later. The cell mounts in the **hub enclosure** |
| Battery divider | `battery_divider` | VBAT_SENSE on ADC1 |
| FMG | `fmg_channel` | GH-2 on the **top edge**; FSR from +3V3 (always on, no sensor rail switch) to FMG_ADC with an 0805 pull-down, ADC1 |
| Limb port | new `limb_port_host` | GH-6 on the **bottom edge**; 2.2k I2C pull-ups, USBLC6-2 on SDA/SCL, 10k pull-up on AUX_INT, tier-A jumper on POD_3V3 |
| Status LEDs | `status_led` | TX / error, behind a light pipe |
| Mounting | — | M2 at the corners |

**Dropped from v1:** the on-board slide switch (now the GH-3 port), the IR LED driver (DNP footprint; passive marker first, §9), the `3V3_SNS` load switch (sensors stay on; a pressed insole at 200k draws < 0.3 mA), the distal FPC, mux, op-amp and switched pull-down (all replaced by the pod), the two module sockets.

The power switch only drives LDO_EN, so it cuts the ESP, the pod, the adapter and the sensors together.

## 4. Limb pod (identical ×4)

2-layer, target ≈ 36 × 28 mm (the 2x12 socket is 30.5 mm long).

| Block | Notes |
|---|---|
| Limb port | GH-6 on the **top edge** (toward the hub) |
| ADC A | TLA2528 (WQFN-16 3×3, **TLA2528IRTET**, 30 in stock 2026-12-06; IRTER is the same die on a big reel, 0 stock). ADDR fixed on the pod: R1 = 0 Ω to DECAP → **0x17**. AIN0-7 = CH0-7 |
| ADC B | TLA2528, ADDR routed to the distal port (ADDR_B): the adapter's resistor to GND picks **0x10-0x13** = the adapter ID. AIN0-7 = CH8-15 |
| ADC support | Per chip: 1 µF AVDD, 1 µF DECAP, 1 µF DVDD (TLA2528 datasheet §9.1; ≥ 220 nF when AVDD and DVDD share a source) |
| Input network | Per channel: 1k series + 1 nF to GND, at the ADC pin. The TLA2528 samples onto 12 pF (tACQ ≥ 300 ns); the 1 nF holds the charge for high-impedance sources (200k-470k insole dividers), the 1k limits ESD current from body-touching lines. Charge-sharing error ≤ 12 pF / 1 nF ≈ 1.2 % of the step between consecutive channels; firmware can add a dummy conversion per channel if that shows up. Size at design time: 1-10 nF |
| IMU socket | 1x8 2.54 mm, GY-521 pinout (`imu_socket.json`); AD0 tied to GND; 10k pull-down on IMU_INT. Module lies parallel above the pod, clamped by the enclosure lid |
| Distal port | 2x12 2.54 mm **low-profile** socket on the front side (`distal_port.json`); 2 asymmetric M2 holes |

Fallback if the TLA2528 runs out: the ADS7138 is its sibling in the same family and appears to share the pinout and register map. **Unverified**: check its datasheet before relying on it.

### 4.1 IMU module

A ≈ 21 × 16 mm board in the GY-521 1x8 pinout with the **LSM6DSO32** (±32 g), decoupling and SA0 on header pin 7 (→ 0x6A). It reuses the v1 dorsal-pod circuit (`imu_dorsal_pod`). LSM6DSO32 stock was 12 at JLC (2026-10): order what's there, and the user's GY-521 (MPU6050, ±16 g, may clip hard stomps) covers the rest. Firmware chooses the driver from WHO_AM_I.

## 5. Distal port and adapters

### 5.1 The frozen port

`distal_port.json`: pins 1/20 +3V3, 2/19 GND, 3-18 CH0-CH15, 21-22 SDA/SCL, 23 AUX_INT, 24 ADDR_B.

An adapter may:
- present **up to 16 voltages, 0 to +3V3**, using +3V3 for its sensors (≤ 50 mA in total);
- set its **ID** with one resistor ADDR_B → GND (open / 11k / 33k / 100k = 0x10 / 0x11 / 0x12 / 0x13);
- if active, put **I2C devices** on SDA/SCL (avoid 0x10-0x17, 0x68, 0x6A) and pull AUX_INT low;
- in future, carry a 24Cxx **EEPROM** at 0x50-0x57 describing itself, which firmware prefers over the ID table.

### 5.2 Adapters in this order

| Adapter | ID | Contents |
|---|---|---|
| `foot_adapter_l` | 0x11 (11k) | XUNPU FPC-1.0HF-20PWAR-H20 (double-sided contacts) on the **bottom edge**; left insole pins 7/15 → +3V3 (sensor commons), pins 10/20 NC (unused on the insole); 16 zone lines → CH0-15, each with a **200k** 0805 pull-down (hand-swappable to 470k) |
| `foot_adapter_r` | 0x12 (33k) | The same board **mirror-wired**: FPC pin *k* takes the net of the left adapter's FPC pin *21−k* (commons 6/14, pins 1/11 NC). The insoles mirror completely, so right zone *n* lands on the same CH as left zone *n*, and both feet share one channel map |

Tail pinout confirmed by the user 2026-12-06 (transparent insoles, traces visible): left commons on 7/15 and unused 10/20; right is the reverse (commons 6/14, unused 1/11). Pin 1 = leftmost contact viewed from outside the ankle, tail entering the adapter's bottom edge. (Until then the 7/15 pinout had been booked as the right insole's.)
| `surrogate_adapter` | 0x13 (100k) | Per channel, two 0805 footprints, R_top (+3V3 → CH) and R_bot (CH → GND), plus a header pin per channel and +3V3 / GND / SDA / SCL / AUX_INT pins. **Self-test:** fit known R_top / R_bot values (spread across the range, one 10k/10k divider standing in for a pot, two channels open) with an expected-readings JSON. **Glove prototyping:** fit only R_bot and wire sensors to the pins |

One generator (`gen_adapter.py`) takes a per-adapter spec (connector, pin → CH map, per-channel conditioning, ID, mirror flag) and emits the board around a frozen template: header, holes, outline datum. `checks.py` validates every adapter against `distal_port.json`.

### 5.3 Foot geometry

Insole (worn in the shoe) → tail exits the **outer edge near the heel**, ≈ 10 cm, naturally ends at the **lateral malleolus** → pod strapped there, FPC entering the adapter's bottom edge → GH-6 up the leg to the hub. The angle between insole and pod is fixed, so the flat tail doesn't flex; only the round GH cable crosses the ankle joint. Same pod orientation on both feet (components out, GH-6 up); mirroring is the adapter's job.

### 5.4 Target glove (not in this order)

5 string-pulled rotary pots (3-wire, ≤ 10k, spring-return spools on the back of the hand), 4 conductive fingertip pinch pads against a thumb pad tied to +3V3 (contacts), optional thumb FSR (analog pinch). That's 10 of 16 channels. Its adapter will be reprinted as the glove evolves; the pod and hub never change. Until then the surrogate adapter is the glove test bench. Glove adapter ID: EEPROM, since the address IDs are spent.

## 6. Identification and profiles

1. At boot the hub scans I2C: IMU type (0x6A / 0x68), ADC A (0x17), ADC B address → **adapter ID**, optional adapter EEPROM.
2. The NVS **profile table** maps adapter ID → channel types (FSR / POT / CONTACT), channel → zone map, calibration, IMU axis remap. Side comes from the adapter ID for feet and from the profile for hands. Editable over USB and later from the phone; no reflash.
3. Sanity check: idle FSRs near 0, pots mid-rail, open channels at 0. Mismatches go in the status packet (feature SH-13).

## 7. Scan and bus budget

Each TLA2528 runs auto-sequence over its 8 inputs; the hub reads them as one burst per chip. 16 channels at 200 Hz ≈ 3200 samples/s × ~20 bits ≈ 64 kbit/s, plus IMU FIFO ≈ 30 kbit/s: about 25 % of 400 kHz. Cable ≤ 30 cm with 2.2k pull-ups. Fast-mode-plus (1 MHz) is the headroom if needed.

## 8. Enclosures (designed in build123d while boards ship)

- **Hub enclosure:** board + LiPo, USB-C and switch openings, the wall-mounted switch, light pipe, strap slots, GH cable anchors (GH latches; anchors take the tug).
- **Pod enclosure:** pod + adapter + IMU stack, strap slots for a velcro strap, GH-6 opening on top, a **swappable printed end cap** for the transducer opening (FPC slot or glove opening), clamping the IMU module.

## 9. World-space marker (from v1, still valid)

**v2 note:** the v1 text below puts an active LED in the dorsal pod with a reserved cable line and a DNP driver on the main board. v2 drops both: passive first. If active markers are ever needed, an LED would hang off the pod as an active adapter feature (I2C GPIO or AUX line), with strobe sync over ESP-NOW as described.


The target profile assumes an **active** 850 nm LED marker seen by a stereo global-shutter camera bar with bandpass filters. A **passive** alternative is retroreflective fabric (e.g. 3M Scotchlite-type) somewhere on the wearable.

| | Passive (retroreflective fabric) | Active (850 nm LED in dorsal pod) |
|---|---|---|
| Main board | No driver, pin or power draw | MOSFET + current-set resistor, 1 GPIO, pulsed current |
| Wearable | Sew-on patch, nothing to wire | LED on cable, must face cameras |
| Camera side | Needs an **850 nm IR ring illuminator around each lens**. Retroreflection returns toward the source, so the light must be coaxial with the lens. | Cameras only |
| Identity (which blob is which unit) | **All 4 blobs look identical.** Needs software: trajectory continuity plus matching blob motion against each unit's IMU acceleration stream, or distinct patch shapes. L/R swaps when limbs cross are the hard case. | Each unit can blink a unique code or strobe in its own time slot, so identity is trivial. |
| Centroid quality | Fabric wrinkles and partial occlusion make blobs larger and shift their centroids. Rigid patches or mocap spheres are better than loose fabric. | Small, sharp point source |
| Stage robustness | Can also pick up specular reflections from stage lights in the IR band | Bandpass + pulsed LED rejects most of it |

### 9.1 Emitter placement (active option)

The PCB sits inside an opaque enclosure, so an LED needs a path to the outside. Options:

- **Off-board, in the dorsal pod** (preferred). The back of the hand and top of the foot face the cameras more often than the wrist or ankle, and the pod cable already carries the reserved LED line.
- **On the main PCB, through a window or dome** in the enclosure. Natural (unpigmented) PETG/PLA and IR-transmitting acrylic let 850 nm through well enough.
- **On the strap.**

**Avoid several discrete emitters spread around a strap.** Each LED sits at a different point, up to the strap radius (~3 cm) off the limb axis. As the limb rotates, the visible LED changes and the measured position jumps by up to that radius. A glowing ring diffuser has the same flaw: the center of the visible arc shifts with rotation.

**Use one diffused sphere instead:** 1–2 LEDs inside a frosted ball, ~15–20 mm. It looks the same from any angle and its center stays fixed. This is the standard approach for single-point active markers. If multiple emitters are ever needed, they must form a rigid cluster whose geometry the host knows, so it can solve for the cluster's center.

### 9.2 IMU + optical fusion: no need for full rotational coverage

The optical marker does **not** have to track the limb on its own. The host fuses the two sources:

- **The IMU** supplies high-rate (250–500 Hz) orientation and acceleration. Integrating acceleration alone gives position, but it drifts within seconds.
- **The stereo IR cameras** supply absolute 3D position whenever the marker is visible, and correct the IMU's drift.

During a brief occlusion (palm turned away, foot behind the other leg), the IMU dead-reckons position. When the marker reappears, the estimate snaps back to the optical fix. A complementary or Kalman filter on the host does this.

So **one marker per unit, placed where the cameras see it most of the time, is enough.** Add coverage only if testing shows occlusions regularly lasting longer than about 1–2 s, roughly how long IMU dead-reckoning stays usable.

The same fusion also helps the passive option: matching each blob's motion against each unit's IMU acceleration stream is how blob identity gets resolved.

### 9.3 Strobing and sync (active option)

A continuously lit 850 nm LED draws ~50–100 mA, a large drain on a small LiPo. Instead:

- **Pulse the LED during camera exposure only.** At a ~1 ms exposure and 120 fps, the duty cycle is ~12 %, so average current drops roughly 8–10×. The higher peak current during each pulse also makes the marker brighter against stage light.
- **Give each unit its own time slot** (e.g. units fire on alternating frames, or in sub-windows of one exposure). The cameras then know which blob is which unit with no IMU matching needed.
- **Sync:** the host broadcasts a frame-timing beacon over ESP-NOW, and each unit locks its strobe phase to it. Alternatively, the camera's strobe-out line drives the host's beacon timing.

### 9.4 Decision for v1

1. Start **passive** (retroreflective patch, ring illuminators on the cameras) to test the stereo pipeline cheaply.
2. Keep **one reserved line in the dorsal-pod cable and one reserved GPIO** for an LED gate. Include the LED driver (MOSFET + current-set resistor) footprint on the main board, left unpopulated (DNP). This costs nothing now and avoids a board respin.
3. Move to **active, strobed, one diffused sphere in the dorsal pod** if passive blob identity (IMU correlation) or stage-light rejection proves unreliable.


## 10. Firmware outline

- One binary. Boot: load profile table from NVS, scan the bus (§6), pick IMU driver, configure both ADCs (all analog, auto-sequence, optional averaging).
- Loop: burst-read ADC A + ADC B at 200 Hz, IMU FIFO on IMU_INT at 250-500 Hz, FMG on hub ADC1. Apply map + calibration; FSR = pressure with tare, POT = position with min/max, CONTACT = threshold + debounce → trigger event.
- Transport: ESP-NOW to the **LILYGO T-Dongle-S3** receiver (USB-A; console port at shows, Android phone over OTG for checks), timestamped packets, target < 5 ms radio latency. Units follow the receiver's beacon (feature SH-10).
- Status packet: online sub-units (IMU, adapter ID, FMG), battery, fw/hw version, faults.

## 11. Open decisions

1. ~~Finger flexion transducer~~ Target glove decided 2026-12-06 (§5.4); build later.
2. Marker: passive first (§9).
3. Hand battery: same rating as feet for now; smaller later if it fits.
4. Exact TLA2528 input cap (1-10 nF) and the low-profile 2.54 socket part: at design time.
5. IMU module vs GY-521 mounting height: confirmed in the pod enclosure CAD.

## 12. History

- v1 (2026-12-04/05): bench Rev A = host + power daughterboard + front-end daughterboard (CD74HC4067, firmware-switched pull-down, MCP6001 buffer) + loopback + dorsal pod. Routed and DRC-clean; never ordered. Superseded because Rev A must be wearable, and because carrying 16 analog lines across the wrist/ankle (glove harness, flexing insole tail) was the weak point.
- ss_v2 (Step Sensor) never printed; still a design reference for the power and USB blocks.
