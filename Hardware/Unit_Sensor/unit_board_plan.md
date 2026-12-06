# Unit Sensor — Board Plan (v1 draft)

2026-12-04, revised 2026-12-05 (switched pull-down front end, no insole adapter, Rev A partition, ss_v2 dropped). Status: architecture agreed, no schematic yet. Build order and tasks: `Hardware/shared/docs/roadmap.md`.

## 1. Goal

The VR suit has **4 unit sensors**: left hand, right hand, left foot, right foot. Each unit is **1 PCB + 1 LiPo**. All four use the **same PCB design** and run the **same firmware binary**. Differences between units live in the transducers (and the glove breakout) and in each unit's stored firmware profile, never in the main board or its fitted parts.

Mocap targets per unit:

| Target | Transducer | Location | Interface to main board |
|---|---|---|---|
| Gyro (orientation) | 6-DoF IMU (≥ ±32 g, e.g. LSM6DSO32) | Back of hand / top of foot (dorsal pod) | I2C + interrupt, cabled |
| Inertial transients (strikes, stomps) | Same IMU | Dorsal pod | Same cable |
| World space (X, Y, Z) | Stereo IR cameras + marker (see §5) | Dorsal pod / wearable | None (passive) or LED drive line (active) |
| Muscle flex | Force myography: 1 FSR under a strap on bicep / quad | Upper arm / thigh | 1 analog channel, detachable JST |
| Distal array (step / finger flexion) | Feet: COTS smart insole (16 zones). Hands: 5 flexion + 5 fingertip-pressure | Sole / glove | 16-ch mux with firmware-switched pull-down; insole plugs in directly, glove via a breakout |

The main PCB is worn on the **wrist / ankle**.

**Why one channel for muscle flex:** bicep/tricep and quad/hamstring mostly fire together in the intended motions, so a second channel adds little.

## 2. System architecture

```
                    ┌──────────────── main PCB (wrist / ankle) ─────────────────┐
  LiPo ── JST-PH-2 ─┤ charger · power path · LDO · ESP32-S3-MINI-1               │
                    │                                                            │
  dorsal pod ─ GH-6 ┤ I2C + INT (+ reserved LED line)                            │
  (IMU [+ IR LED])  │                                                            │
                    │                                                            │
  FMG FSR ──── GH-2 ┤ on-board pull-down → ADC                                   │
                    │                                                            │
  insole ── 20p FPC ┤ 16 analog + 3V3_SNS + GND (+ ID, reserved)                 │
  (glove: breakout) │   → mux → switched pull-down (3 GPIOs) → buffer → ADC      │
                    └────────────────────────────────────────────────────────────┘
```

Four physical blocks:

1. **Main PCB.** Identical on all 4 units, with identical parts fitted.
2. **Dorsal pod.** Small board or COTS breakout with the IMU (plus the IR LED if active markers are chosen). Identical on all 4 units.
3. **FMG sensor.** FSR on a strap with a GH-2 pigtail. Identical on all 4 units.
4. **Distal transducer.** The insole's FPC tail plugs **straight into the distal connector**: there's no adapter board. Transducers without that connector (the glove) use a **breakout**: a small board that collects their wires onto the same connector pinout. It carries no resistors, because sensitivity is set by firmware (§3.2).

### 2.1 Rev A partition (validation build)

Rev A is a bench board, not worn, split so that a failed block costs only a small reprint (`design_principles.md` ★4):

| Board | Kind | Mount | Contents | In Rev B (wearable) |
|---|---|---|---|---|
| Unit host | Host | — | ESP32-S3-MINI-1, USB-C + ESD, power switch, PH-2 / GH-6 / GH-2 connectors, FMG pull-down, battery divider, IR driver (DNP), LEDs, test pads | Becomes the wearable board |
| Power module | Daughterboard | 2.54 mm header + socket | MCP73831 charger, power path, LDO. Pins: VBUS, +BATT, VSYS, +3V3, GND, EN | Merged into the host |
| Front-end module | Daughterboard | 2.54 mm header + socket | Distal connector, CD74HC4067, switched pull-down, unity buffer, `3V3_SNS` load switch. Pins: S0–S3, SNS_EN, PD_A–PD_C, DISTAL_ADC, ID_ADC, +3V3, GND | Merged into the host, same connector and pinout |
| Dorsal pod | Cable peripheral | GH-6 cable | IMU | Unchanged |
| Loopback adapter | Bench test fixture | Distal connector | Known resistors on every channel (§3.5) | Unchanged |

Daughterboards are separate because they are **unproven**; cable peripherals are separate because of **where they sit on the body**. Rev B keeps NC solder jumpers at the old daughterboard boundaries.

## 3. Distal array front end

### 3.1 Requirement

One front end has to accept, in any mix across the 16 channels:

- **2-wire resistive sensors**: FSRs (insole zones, fingertips), resistive bend sensors.
- **3-wire potentiometers**: draw-wire / string-pot finger flexion. **Bend vs draw-wire is undecided, and this design deliberately doesn't depend on that choice.**

ss_v2's front end (mux COM drives 3V3 into one zone, shared SENSE return, single 200 k pull-down) only handles 2-wire sensors, and only one type per board. It can't be reused as-is.

### 3.2 Chosen topology: shared switched pull-down after the mux

```
3V3_SNS ── sensor ── mux in 0  ┐
3V3_SNS ── sensor ── mux in 1  ├─ CD74HC4067 ─ COM ─┬──► unity buffer ──► ADC1
   ...                         ┘                    ├── R_A ── GPIO PD_A
pot: 3V3_SNS ─[ ]─ GND,                             ├── R_B ── GPIO PD_B
     wiper ── mux in n                              └── R_C ── GPIO PD_C
```

- **Mux** (CD74HC4067 or equivalent, 16:1): only the selected input connects to COM, so **one pull-down network serves all 16 channels.** COM feeds the ADC through a **unity-gain buffer** (rail-to-rail op-amp, MCP6001-class) so high source impedances don't corrupt the ESP ADC sample.
- **Switched pull-down:** three resistors from COM, each to its own ESP GPIO. A GPIO **driven low** switches its resistor in; a GPIO in **high-impedance input** mode switches it out. All three out = **off**. That gives **7 pull-down values plus off**, chosen by firmware **per channel, on every mux step**. No FETs are needed. PD_A–PD_C must not be strapping pins, and need no ADC.
- **Starting values:** R_A ≈ 10 k, R_B ≈ 47 k, R_C ≈ 220 k (roughly logarithmic, so the 7 parallel combinations span about 6 k to 220 k). Final values come from the insole, fingertip-FSR and bend-sensor ranges at schematic time. Use hand-swappable 0805 footprints.
- **2-wire sensor** (FSR, bend sensor): `3V3_SNS ── sensor ── mux input`. With the channel selected, the sensor and the active pull-down form the divider. Firmware picks the pull-down that suits that sensor's range (kilograms under a foot vs grams at a fingertip).
- **3-wire pot** (draw-wire flexion): ends to `3V3_SNS` / `GND`, wiper to a mux input. Firmware sets the pull-down to **off**, so the wiper isn't loaded.
- **Insole:** its shared common pins tie to `3V3_SNS`. Each zone goes straight to a mux input. This is a single common line, not a row/column matrix, so there's no ghosting between zones. Unselected zones float and are isolated by the mux.
- **`3V3_SNS`** is a load-switched rail (GPIO-enabled), turned on only during a scan.
- **Errors:** mux on-resistance (~70–200 Ω at 3.3 V) adds a systematic error of up to ~2 % at the 10 k setting, which calibration absorbs. Mux leakage (nA) is negligible at these impedances.
- **Settling:** after each channel or pull-down change, wait a few RC time constants (mux + buffer input capacitance against the source impedance: µs to tens of µs) before sampling. Tune the delay at bring-up.

Hand budget: 5 flexion + 5 fingertip = 10 channels, leaving 6 spare. Foot: 16 of 16.

Why not per-channel pull-downs (the earlier plan): 16 resistors per transducer type, an adapter board to hold them, and a soldering iron to retune. The shared switched pull-down removes all three, at the cost of choosing from 7 values rather than any value.

### 3.3 Distal connector (main board side)

**20-pin 1.0 mm FPC, bottom contact, LCSC-stocked**, matching the insole's tail so the insole plugs in directly. The insole fixes the pinout:

| FPC pins | Signal |
|---|---|
| 7, 15 (insole common) | `3V3_SNS` |
| 10 (insole NC) | GND |
| 20 (insole NC) | ID (reserved, §3.4) |
| Remaining 16 | Zone / channel inputs. The zone → mux-channel mapping is a firmware table (as `CH_TO_ZONE` was on ss_v2), so route for clean copper and remap in software |

Confirm the insole's contact side and pin 1 against the real cable with a 1:1 paper print. Transducers without this tail (the glove) use a breakout with the same pinout.

### 3.4 Unit identification

Each unit stores its **profile** in flash (NVS): transducer type and side (insole-L/R, glove-L/R), channel map, per-channel pull-down setting, IMU axis remap, network ID and calibration. It's written once over USB at setup.

At boot, firmware sanity-checks the profile against what it reads: pots sit mid-rail, idle FSRs read near zero, empty channels float. A mismatch is reported (USB serial, and the diagnostics endpoint later) rather than silently accepted.

The **ID pin** on the distal connector stays routed to an ADC1 pin with a **DNP pull-up**. If a breakout ever carries an ID resistor, fitting the pull-up enables automatic identification with no board change.

### 3.5 Loopback adapter (bench fixture)

A board with the distal connector carrying known resistors from `3V3_SNS` to each channel, spread so that every pull-down setting gets exercised, plus one fixed divider to GND that stands in for a pot (tests the **off** setting). The bring-up self-test steps through all 16 channels × relevant pull-down settings and compares each reading against its expected value.

## 4. MCU: ESP32-S3-MINI-1

### 4.1 Pin budget

| Function | Pins | ADC1? |
|---|---|---|
| Mux select S0–S3 | 4 | |
| Distal ADC (buffered mux COM) | 1 | yes |
| FMG ADC | 1 | yes |
| Battery voltage divider | 1 | yes |
| Distal ID (reserved, DNP pull-up) | 1 | yes |
| Pull-down select PD_A–PD_C | 3 | |
| IMU I2C SDA / SCL | 2 | |
| IMU interrupt | 1 | |
| `3V3_SNS` load-switch enable | 1 | |
| Status LEDs (TX, spare) | 2 | |
| Native USB D+ / D− | 2 | |
| *Reserved: IR LED gate (active marker option)* | *1* | |
| **Total** | **~20** | **4** |

All analog inputs must be on **ADC1**: ADC2 can't be used while Wi-Fi / ESP-NOW is running.

### 4.2 Module comparison

| Module | Usable GPIO | ADC1 ch | Verdict |
|---|---|---|---|
| **ESP32-S3-MINI-1** | ~35 | 10 | **Chosen.** Large margin, 15.4 × 20.5 mm (smaller than ss_v2's WROOM-02), dual core, native USB, ESP-NOW. |
| ESP32-C6-MINI-1 | ~22 | 7 | Viable fallback: lower power and Wi-Fi 6, but less headroom. |
| ESP32-C3-MINI-1 | ~15 | 5 | Too tight: ~1 pin short, and ADC1 includes a strapping pin. |
| ESP32-H2 | — | — | Excluded: no Wi-Fi, so no ESP-NOW. |

Avoid S3 strapping pins (GPIO0, 3, 45, 46) for anything with a load at boot. Assign pins at schematic time.

## 5. World-space marker: passive vs active

The target profile assumes an **active** 850 nm LED marker seen by a stereo global-shutter camera bar with bandpass filters. A **passive** alternative is retroreflective fabric (e.g. 3M Scotchlite-type) somewhere on the wearable.

| | Passive (retroreflective fabric) | Active (850 nm LED in dorsal pod) |
|---|---|---|
| Main board | No driver, pin or power draw | MOSFET + current-set resistor, 1 GPIO, pulsed current |
| Wearable | Sew-on patch, nothing to wire | LED on cable, must face cameras |
| Camera side | Needs an **850 nm IR ring illuminator around each lens**. Retroreflection returns toward the source, so the light must be coaxial with the lens. | Cameras only |
| Identity (which blob is which unit) | **All 4 blobs look identical.** Needs software: trajectory continuity plus matching blob motion against each unit's IMU acceleration stream, or distinct patch shapes. L/R swaps when limbs cross are the hard case. | Each unit can blink a unique code or strobe in its own time slot, so identity is trivial. |
| Centroid quality | Fabric wrinkles and partial occlusion make blobs larger and shift their centroids. Rigid patches or mocap spheres are better than loose fabric. | Small, sharp point source |
| Stage robustness | Can also pick up specular reflections from stage lights in the IR band | Bandpass + pulsed LED rejects most of it |

### 5.1 Emitter placement (active option)

The PCB sits inside an opaque enclosure, so an LED needs a path to the outside. Options:

- **Off-board, in the dorsal pod** (preferred). The back of the hand and top of the foot face the cameras more often than the wrist or ankle, and the pod cable already carries the reserved LED line.
- **On the main PCB, through a window or dome** in the enclosure. Natural (unpigmented) PETG/PLA and IR-transmitting acrylic let 850 nm through well enough.
- **On the strap.**

**Avoid several discrete emitters spread around a strap.** Each LED sits at a different point, up to the strap radius (~3 cm) off the limb axis. As the limb rotates, the visible LED changes and the measured position jumps by up to that radius. A glowing ring diffuser has the same flaw: the center of the visible arc shifts with rotation.

**Use one diffused sphere instead:** 1–2 LEDs inside a frosted ball, ~15–20 mm. It looks the same from any angle and its center stays fixed. This is the standard approach for single-point active markers. If multiple emitters are ever needed, they must form a rigid cluster whose geometry the host knows, so it can solve for the cluster's center.

### 5.2 IMU + optical fusion: no need for full rotational coverage

The optical marker does **not** have to track the limb on its own. The host fuses the two sources:

- **The IMU** supplies high-rate (250–500 Hz) orientation and acceleration. Integrating acceleration alone gives position, but it drifts within seconds.
- **The stereo IR cameras** supply absolute 3D position whenever the marker is visible, and correct the IMU's drift.

During a brief occlusion (palm turned away, foot behind the other leg), the IMU dead-reckons position. When the marker reappears, the estimate snaps back to the optical fix. A complementary or Kalman filter on the host does this.

So **one marker per unit, placed where the cameras see it most of the time, is enough.** Add coverage only if testing shows occlusions regularly lasting longer than about 1–2 s, roughly how long IMU dead-reckoning stays usable.

The same fusion also helps the passive option: matching each blob's motion against each unit's IMU acceleration stream is how blob identity gets resolved.

### 5.3 Strobing and sync (active option)

A continuously lit 850 nm LED draws ~50–100 mA, a large drain on a small LiPo. Instead:

- **Pulse the LED during camera exposure only.** At a ~1 ms exposure and 120 fps, the duty cycle is ~12 %, so average current drops roughly 8–10×. The higher peak current during each pulse also makes the marker brighter against stage light.
- **Give each unit its own time slot** (e.g. units fire on alternating frames, or in sub-windows of one exposure). The cameras then know which blob is which unit with no IMU matching needed.
- **Sync:** the host broadcasts a frame-timing beacon over ESP-NOW, and each unit locks its strobe phase to it. Alternatively, the camera's strobe-out line drives the host's beacon timing.

### 5.4 Decision for v1

1. Start **passive** (retroreflective patch, ring illuminators on the cameras) to test the stereo pipeline cheaply.
2. Keep **one reserved line in the dorsal-pod cable and one reserved GPIO** for an LED gate. Include the LED driver (MOSFET + current-set resistor) footprint on the main board, left unpopulated (DNP). This costs nothing now and avoids a board respin.
3. Move to **active, strobed, one diffused sphere in the dorsal pod** if passive blob identity (IMU correlation) or stage-light rejection proves unreliable.

## 6. Off-board connectors

All off-board cables use **JST-GH (1.25 mm, latching)**. JST-SH has too little retention on a moving limb.

| Connector | Type | Pins |
|---|---|---|
| Dorsal pod | GH-6 | 3V3, GND, SDA, SCL, IMU_INT, LED_K (reserved) |
| FMG | GH-2 | FSR_A (to `3V3_SNS`), FSR_B (to on-board pull-down + ADC) |
| Battery | JST-PH-2 | +BATT, GND (Adafruit/SparkFun polarity, as on ss_v2) |
| Distal | 20-pin 1.0 mm FPC (§3.3) | 16 analog, 3V3_SNS ×2, GND, ID (reserved) |

The FMG port uses GH (1.25 mm) and the battery uses PH (2.0 mm), so the two can't be cross-mated.

Notes:
- **Dorsal-pod I2C** at 400 kHz over 10–20 cm with 2.2 k pull-ups on the main board. The cable flexes across the wrist/ankle on every movement: use silicone-jacketed wire with strain relief at both ends.
- **COTS IMU option for early testing:** Adafruit LSM6DSO32 (STEMMA QT). STEMMA QT has no interrupt line, so poll the IMU FIFO until the custom pod exists.
- **FMG pull-down** lives on the main board, since the FMG sensor is the same on all units. Make it a hand-swappable 0805.

## 7. Power (carried over from ss_v2)

USB-C (native USB for flashing and 5 V charging), MCP73831 charger, ideal-diode / P-FET power path, AP2112K-3.3 LDO, slide power switch, battery voltage divider to ADC, USBLC6 ESD protection. Battery size per unit is TBD: hands may want a smaller cell than the 820 mAh LP653042. The board doesn't care as long as the cell has a PCM and a JST-PH lead.

## 8. Firmware outline

- One binary. On boot: load the profile from NVS (channel map, per-channel pull-down, IMU axis remap, network ID, calibration) and sanity-check it against live readings (§3.4).
- Scan loop: enable `3V3_SNS` → for each populated channel: set mux address and that channel's pull-down (PD_A–PD_C), wait the settling delay, read buffered ADC → disable rail. Read FMG on the same rail window.
- IMU: FIFO at 250–500 Hz, driven by interrupt.
- Transport: ESP-NOW to host, timestamped packets, target < 5 ms end to end.
- Host fusion: IMU (high rate) + stereo IR position (absolute) in a complementary / Kalman filter. The IMU bridges marker occlusions and the optics correct IMU drift (§5.2).
- Active-marker option: lock the LED strobe phase to a host ESP-NOW frame beacon, with a per-unit time slot taken from the profile (§5.3).

## 9. Relationship to ss_v2

ss_v2 (`Hardware/Step_Sensor/KiCAD/ss/ss_v2`, ESP32-C3) **will never be printed** (decided 2026-12-05). It remains a design reference: its power section and USB block carry over as hwlib blocks, its insole zone order sets the distal pinout (§3.3), and its generator is the template for `gen_unit.py`. Nothing on this board counts as validated by ss_v2. Rev A is the first real test of every block.

## 10. Open decisions

1. Finger flexion transducer: **bend sensor vs draw-wire.** The board supports both, so this can be decided later.
2. Marker: passive patch first; switch to active (strobed diffused sphere) depending on identity-tracking and stage-light results (§5.4). Decide marker placement on the wearable from occlusion testing.
3. Exact distal FPC part: 20-pin 1.0 mm bottom contact is fixed by the insole (§3.3). Pick the LCSC-stocked part.
4. Battery capacity for hand units.
5. ~~Dorsal pod: custom board vs COTS breakout~~ Decided 2026-12-05: **custom** pod in Rev A; Adafruit LSM6DSO32 breakout as fallback.
7. Pull-down values R_A–R_C (§3.2), from the transducer ranges.
6. IMU part: LSM6DSO32 is the reference choice (±32 g covers strikes/stomps); confirm against the host fusion stack.

## 11. Next steps

Tracked in `Hardware/shared/docs/roadmap.md` (Phase 3 for this board). One step outside it: the occlusion test. Wear a marker and record typical occlusion durations during real moves. That decides whether one marker per unit is enough (§5.2).
