# Unit Sensor — Board Plan (v1 draft)

2026-12-04. Status: architecture agreed, no schematic yet.

## 1. Goal

The VR suit has **4 unit sensors**: left hand, right hand, left foot, right foot. Each unit is **1 PCB + 1 LiPo**. All four use the **same PCB design** and run the **same firmware binary**. Differences between units live in the transducers and their adapter cables, never in the main board.

Mocap targets per unit:

| Target | Transducer | Location | Interface to main board |
|---|---|---|---|
| Gyro (orientation) | 6-DoF IMU (≥ ±32 g, e.g. LSM6DSO32) | Back of hand / top of foot (dorsal pod) | I2C + interrupt, cabled |
| Inertial transients (strikes, stomps) | Same IMU | Dorsal pod | Same cable |
| World space (X, Y, Z) | Stereo IR cameras + marker (see §5) | Dorsal pod / wearable | None (passive) or LED drive line (active) |
| Muscle flex | Force myography: 1 FSR under a strap on bicep / quad | Upper arm / thigh | 1 analog channel, detachable JST |
| Distal array (step / finger flexion) | Feet: COTS smart insole (16 zones). Hands: 5 flexion + 5 fingertip-pressure | Sole / glove | 16-ch mux via per-transducer adapter |

The main PCB is worn on the **wrist / ankle**.

**Why one channel for muscle flex:** bicep/tricep and quad/hamstring mostly fire together in the intended motions, so a second channel adds little.

## 2. System architecture

```
                    ┌──────────────── main PCB (wrist / ankle) ────────────────┐
  LiPo ── JST-PH-2 ─┤ charger · power path · LDO · ESP32-S3-MINI-1 · ID ADC     │
                    │                                                           │
  dorsal pod ─ GH-6 ┤ I2C + INT (+ reserved LED line)                           │
  (IMU [+ IR LED])  │                                                           │
                    │                                                           │
  FMG FSR ──── GH-2 ┤ on-board pull-down → ADC                                  │
                    │                                                           │
  distal adapter ───┤ 16 analog lines + 3V3_SNS + GND + ID → mux → buffer → ADC │
  (insole / glove)  └───────────────────────────────────────────────────────────┘
```

Four physical blocks:

1. **Main PCB.** Identical on all 4 units.
2. **Dorsal pod.** Small board or COTS breakout with the IMU (plus the IR LED if active markers are chosen). Identical on all 4 units.
3. **FMG sensor.** FSR on a strap with a GH-2 pigtail. Identical on all 4 units.
4. **Distal adapter.** One design per transducer type (insole, glove). It carries the per-channel pull-downs and the ID resistor, and converts the transducer's own connector into the common distal connector.

## 3. Distal array front end

### 3.1 Requirement

One front end has to accept, in any mix across the 16 channels:

- **2-wire resistive sensors**: FSRs (insole zones, fingertips), resistive bend sensors.
- **3-wire potentiometers**: draw-wire / string-pot finger flexion. **Bend vs draw-wire is undecided, and this design deliberately doesn't depend on that choice.**

ss_v2's front end (mux COM drives 3V3 into one zone, shared SENSE return, single 200 k pull-down) only handles 2-wire sensors, and only one type per board. It can't be reused as-is.

### 3.2 Chosen topology: every channel delivers a voltage; mux reads

- **Mux** (CD74HC4067 or equivalent, 16:1): its COM pin feeds the ADC through a **unity-gain buffer** (rail-to-rail op-amp, e.g. MCP6001). The buffer keeps 100–200 k source impedances from corrupting the ESP ADC sample.
- **2-wire sensor:** `3V3_SNS ── sensor ──┬── mux input` with a pull-down `R ── GND` at the junction. **R sits on the distal adapter**, so each transducer type gets its own value (fingertip grams vs foot kilograms vs bend-sensor range) and the main board stays identical.
- **3-wire pot:** ends to `3V3_SNS` / `GND`, wiper straight to a mux input, no pull-down.
- **Insole:** its shared return pin ties to `3V3_SNS`; each zone pin gets its own pull-down on the adapter. This replaces the ss_v2 scheme.
- **`3V3_SNS`** is a load-switched rail (GPIO-enabled), turned on only during a scan. Pots and dividers would otherwise draw current continuously.

Hand budget: 5 flexion + 5 fingertip = 10 channels, leaving 6 spare. Foot: 16 of 16.

### 3.3 Distal connector (main board side)

Pins: 16 analog, `3V3_SNS`, `GND` (×2), `ID`. Exact connector TBD. A 20-pin 1 mm FPC like ss_v2 keeps the insole cable direct; a latching wire-to-board connector is more robust for the glove. The adapter absorbs the difference either way.

### 3.4 Unit identification

Each distal adapter carries an **ID resistor** (to GND, with a fixed pull-up on the main board) that is read on an ADC pin. It encodes transducer type and side, e.g. insole-L, insole-R, glove-L, glove-R. On boot the firmware reads it and selects the channel map (e.g. `CH_TO_ZONE`), IMU axis remap, network ID and calibration set. No unit-specific firmware or flashing needed.

## 4. MCU: ESP32-S3-MINI-1

### 4.1 Pin budget

| Function | Pins | ADC1? |
|---|---|---|
| Mux select S0–S3 | 4 | |
| Distal ADC (buffered mux COM) | 1 | yes |
| FMG ADC | 1 | yes |
| Battery voltage divider | 1 | yes |
| Distal ID resistor | 1 | yes |
| IMU I2C SDA / SCL | 2 | |
| IMU interrupt | 1 | |
| `3V3_SNS` load-switch enable | 1 | |
| Status LEDs (TX, spare) | 2 | |
| Native USB D+ / D− | 2 | |
| *Reserved: IR LED gate (active marker option)* | *1* | |
| **Total** | **~17** | **4** |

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
| Distal | TBD (§3.3) | 16 analog, 3V3_SNS, GND×2, ID |

The FMG port uses GH (1.25 mm) and the battery uses PH (2.0 mm), so the two can't be cross-mated.

Notes:
- **Dorsal-pod I2C** at 400 kHz over 10–20 cm with 2.2 k pull-ups on the main board. The cable flexes across the wrist/ankle on every movement: use silicone-jacketed wire with strain relief at both ends.
- **COTS IMU option for early testing:** Adafruit LSM6DSO32 (STEMMA QT). STEMMA QT has no interrupt line, so poll the IMU FIFO until the custom pod exists.
- **FMG pull-down** lives on the main board, since the FMG sensor is the same on all units. Make it a hand-swappable 0805.

## 7. Power (carried over from ss_v2)

USB-C (native USB for flashing and 5 V charging), MCP73831 charger, ideal-diode / P-FET power path, AP2112K-3.3 LDO, slide power switch, battery voltage divider to ADC, USBLC6 ESD protection. Battery size per unit is TBD: hands may want a smaller cell than the 820 mAh LP653042. The board doesn't care as long as the cell has a PCM and a JST-PH lead.

## 8. Firmware outline

- One binary. On boot: read ID resistor → select profile (channel map, IMU axis remap, network ID, calibration).
- Scan loop: enable `3V3_SNS` → step mux 0–15 (only populated channels) → read buffered ADC → disable rail. Read FMG on the same rail window.
- IMU: FIFO at 250–500 Hz, driven by interrupt.
- Transport: ESP-NOW to host, timestamped packets, target < 5 ms end to end.
- Host fusion: IMU (high rate) + stereo IR position (absolute) in a complementary / Kalman filter. The IMU bridges marker occlusions and the optics correct IMU drift (§5.2).
- Active-marker option: lock the LED strobe phase to a host ESP-NOW frame beacon, with a per-unit time slot taken from the ID profile (§5.3).

## 9. Relationship to ss_v2

ss_v2 (`Hardware/Step_Sensor/KiCAD/ss/ss_v2`, ESP32-C3, sent to PCBWay 2026-12-02) was designed for a narrower scope: distal array only. It stays in use as the **front-end prototype**: check FSR scan rate, crosstalk, insole zone mapping and pull-down sizing on it. Its power section and USB block carry over directly. Its MCU, sensor front end and connector set do not.

## 10. Open decisions

1. Finger flexion transducer: **bend sensor vs draw-wire.** The board supports both, so this can be decided later.
2. Marker: passive patch first; switch to active (strobed diffused sphere) depending on identity-tracking and stage-light results (§5.4). Decide marker placement on the wearable from occlusion testing.
3. Distal connector part (§3.3).
4. Battery capacity for hand units.
5. Dorsal pod: custom board vs COTS breakout for v1.
6. IMU part: LSM6DSO32 is the reference choice (±32 g covers strikes/stomps); confirm against the host fusion stack.

## 11. Next steps

1. Bring up ss_v2 and validate the insole front end (scan rate, pull-down value).
2. Bench-test the §3.2 front end on a breadboard: buffered mux, an FSR, a bend sensor and a pot on adjacent channels.
3. Order an LSM6DSO32 breakout plus a GH cable and test I2C over ~20 cm through repeated flexing.
4. Write the unit-board schematic (ESP32-S3-MINI-1), reusing the ss_v2 power section and the `gen_ss_v2.py` generator approach.
5. Design the insole adapter (first distal adapter) and its ID resistor table.
6. Occlusion test: wear a marker and record typical occlusion durations during real moves. That decides whether one marker per unit is enough (§5.2).
