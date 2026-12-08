# Unit Sensor: sensor architectures

Status: **proposed**, 2026-12-07. Formalises the research notes in `sensors_architecture.md` and the decisions reached on 2026-12-07. Board context: `unit_board_plan.md` v2 (hub, pod, adapter, frozen ports). Nothing here has been prototyped yet.

**Anything that affects a PCB is high priority.** It's collected first, in **★ PCB-critical items**, with IDs (P-A actions, P-D decisions, P-R risks). In the body it's tagged **[PCB P-xx]**. Everything else can be settled in firmware, on the PC or mechanically, after boards are ordered.

Each domain section gives the architecture, then **Risks and challenges**, ranked by how badly they could hurt later. Every risk has a cheap early test (collected in §8). Figures marked *est.* are estimates to be measured, not datasheet values. Parts to buy: `sensor_shopping_cart.xlsx` (same folder).

## 0. Summary

| Domain | Transducer | Where it lives | Signal path | PCB impact | Worst risk |
|---|---|---|---|---|---|
| World position | Always-on 850 nm IR LED marker (1 per unit); one camera (2D) first, stereo later | LED on a lead from the hub, worn on the back of the hand / leg | Hub GPIO → MOSFET + resistor (VSYS) → LED; PC tracks blobs | **Hub: add marker driver + GH-2 port** (P-A1, before order) | No depth with one camera (§1.5); ghost points once stereo (§1.4 R1) |
| Marker identity | IMU-to-blob motion matching + autonomous blanking | Firmware (unit) + PC | Uplink only | None | Mirrored or still motion (handled by blanking) |
| Finger flexion | Bend-loss plastic optical fibre, 5 per glove, 4 levels (0–3) | Glove → glove adapter on the pod | Modulated LED + phototransistor → distal port CH | Contract note (P-A2); glove adapter later (P-A3) | Fibre sliding and end coupling drift (§2.4 R1–R2) |
| Muscle flexion | One FSR402 under a dome, in a compression sleeve | Forearm / calf → hub GH-2 (J5) | Divider → ESP32 ADC1 | None | Signal follows posture and preload, not just effort (§3.4 R1) |
| Orientation, inertial transients | LSM6DSO32 module (MPU6050 fallback) | Pod, GY-521 socket | I2C over GH-6 | None (P-R2 resolved) | No yaw reference, 400 kHz bus ceiling (§4.3 R1–R2) |

### Rate requirement (user, 2026-12-07)

**30 updates/s per sensor system is enough to send to the PC.** Above that, prioritise bandwidth, power and robustness over rate. Two exceptions:
- **Internal rates** stay at whatever the processing needs. The IMU is read at ≈ 104–208 Hz so the hub can integrate orientation accurately, then sent at 30/s. The fibre glove modulation runs per scan as usual.
- **Events go out immediately:** stomps, impacts and contact triggers get their own packet instead of waiting up to 33 ms for the next 30 Hz frame.

| Stream | Internal rate | Sent to PC |
|---|---|---|
| IMU (orientation + acceleration) | 104–208 Hz (hub-side fusion) | 30/s + impact events |
| Distal channels (insole / glove), 16 ch | 30–60 Hz scan | 30/s |
| FMG | 30–100 Hz (averaged) | 30/s |
| Marker / camera | 30–60 fps (60 preferred, §1.2) | PC-side |

## ★ PCB-critical items (read first)

Ordered by deadline. **Hub** and **pod** are not ordered yet, and they are the boards these items touch.

### Before the hub is ordered

| ID | Type | Item | Recommendation | Detail |
|---|---|---|---|---|
| **P-D1** | Decision | Adopt active IR markers? If yes, the hub needs a marker driver; the limb port has no spare pin to put it anywhere else. | **Decided 2026-12-07: yes.** Firmware must switch the LED: autonomous blanking (§1.2), off when not tracking, PWM dimming if T1 allows. A hard-wired LED could do none of these | §1.1, §1.3 |
| **P-A1** | Action | Add the **marker driver** to the hub: low-side N-MOSFET (AO3400 class) on a free GPIO, 100k gate pull-down so the LED stays off through boot and reset, series resistor, **GH-2 MARKER port**, powered from **VSYS**. Fitted as standard, not DNP. | **Done 2026-12-07** (hub stays 52 × 37, DRC/ERC/checks clean): J6 bottom edge, R18 33R 2512 on the **anode** side, Q2 on **GPIO11**, R19 100R, R20 100k. Block `marker_led_port` | §1.3 |
| **P-R1** | Risk | **Resistor heat.** Any linear driver burns (VSYS − V_f) × I. At 100 mA that's ≈ 0.26 W at a full cell and ≈ 0.37 W on USB power (VSYS ≈ 4.7 V). A 1206 resistor (0.25 W) is too small. | Use a **2512** footprint (1 W), or two 1206 in parallel. Keep it swappable so T1 can set the current. Keep it away from the LiPo | §1.3 |
| **P-D2** | Decision | LED string: one LED per port, or two in series under the diffuser (twice the light for the same current, but they dim as the cell sags below ≈ 3.5 V because 2 × V_f ≈ 3.0 V). The hub circuit is identical; only the resistor value differs. | One LED for now; the series pair stays possible with a resistor swap | §1.3 |
| **P-R2** | Risk | **I2C ceiling is 400 kHz, not 1 MHz.** Both IMU options top out at 400 kHz and share the limb-port bus with the ADCs. 833 Hz IMU + all ADCs fits; 1666 Hz doesn't. | **Resolved 2026-12-07: no board change.** The rate requirement (30/s out, IMU ≈ 104–208 Hz internal) puts the bus at ≈ 30 % load. Impacts come from the IMU's on-chip shock detection | §4.3 R1, rate requirement |

### Before the glove adapter is designed (later batch)

| ID | Type | Item | Recommendation | Detail |
|---|---|---|---|---|
| **P-A2** | Action | `distal_port.json`: allow an adapter to ask for a CH line to run as a TLA2528 digital output (LED_EN). Firmware enables it only for adapters that declare it. | Contract note, no pod change | §2.3 |
| **P-D3** | Decision | Glove adapter ID: the four reachable IDs (0x10–0x13) are all used. Reuse them by limb type (0x11 on a hand hub = glove), or put a 24C02 EEPROM on the adapter. | **Reuse by limb type** (no extra part); add the meaning to `distal_port.json` `adapter_ids` | §2.4 R7 |
| **P-A3** | Action | Glove adapter board: phototransistors + loads, LED + MOSFET, bulk cap, and LED/phototransistor positions that match the fibre end block. Design the end block and the adapter together. | After T4/T5 | §2.2 |
| **P-R3** | Risk | 40 mA LED pulses through GH-6 dip the +3V3 rail, which is also the ADCs' reference. | 10–22 µF on the adapter. Fine for 4 levels | §2.4 R8 |

### Optional / assembly only (no layout change)

| ID | Type | Item | Recommendation | Detail |
|---|---|---|---|---|
| **P-A4** | Action | FSR tail breakout: 2.54 mm female socket + GH-2 on a tiny board. Panelize with the next batch | Optional | §3.1 |
| **P-D4** | Decision | Foot-unit IMU: socketed or soldered. The module's header pins fit the pod's socket holes, so this is an assembly choice, not a layout change | Solder on feet if the clamp doesn't stop fretting | §4.3 R3 |
| **P-A5** | Action | Plan doc: `unit_board_plan.md` §7 (FM+ → 400 kHz), §9 (passive → active marker), §5.4 (glove → fibre, ID by limb type) | Doc edit | — |

## 1. World position: active IR markers

### 1.1 Architecture

- **Emitter:** one wide-angle (≥ 120°) 850 nm LED per unit, **always on** while tracking, under a small diffuser (§1.4 R3). It sits on a GH-2 lead from the hub, so it can go wherever line of sight is best (back of the hand on the pod enclosure, outer shin) without a board change.
- **Driver (hub) [PCB P-A1]:** GPIO → low-side N-MOSFET + series resistor, powered from **VSYS**, not +3V3, so the LED doesn't load the LDO that feeds the ADCs. Brightness follows the cell (≈ ±20 % over a discharge), which a blob threshold tolerates. A constant-current sink would hold the brightness steady, but it burns the same power and needs more parts. The GPIO only switches the light on and off; it doesn't need timing precision.
- **Cameras:** at least two global-shutter monochrome sensors (e.g. OV9281 class) with the IR-cut filter removed and an 850 nm bandpass filter, short exposure (≈ 1 ms), 30–60 fps (60 preferred: identity matching double-differentiates blob positions, which is noisy at 30 fps and needs ≈ 1 s windows), **frame-synchronised to each other** (§1.4 R2).
- **No camera ↔ unit synchronisation.** That is the main simplification over ID-encoded TDM.

### 1.2 Identification

1. **Hands vs feet:** by height above the calibrated floor plane.
2. **Left vs right (primary):** the PC differentiates each blob track twice to get acceleration, and compares it over a 0.3–0.5 s window with each unit's world-frame IMU acceleration (gravity removed). The best match wins. Once assigned, frame-to-frame tracking keeps the identity; matching only runs at startup, after occlusion, and after tracks cross.
3. **Left vs right (fallback):** each hand unit blanks its LED for ≈ 3 frames (≈ 50 ms at 60 fps, ≈ 100 ms at 30 fps) on its **own timer**, with different periods per unit (e.g. 2.0 s and 2.3 s) so the blanks drift apart. The packet sent during the blank carries a "marker off" flag with the unit timestamp. The blob that vanishes at that time is that unit. **Uplink only**: no new radio direction. Each hand marker is dark ≈ 2–5 % of the time; lengthen the period if that shows. Feet never blank.

### 1.3 PCB impact [PCB P-D1, P-A1, P-R1, P-D2]

**Hub only, built 2026-12-07** (block `marker_led_port`): J6 GH-2 MARKER port on the bottom edge (pin 1 anode, pin 2 cathode), R18 33R 2512 from VSYS to the anode, Q2 AO3400A sinking the cathode, gate from **GPIO11** through R19 100R, R20 100k gate pull-down. GPIO11 is not a strap and isn't needed for ADC1. `checks.py` warns on GPIO39–42 because they default to JTAG, so those were avoided.

**Why the resistor is on the anode side:** VSYS is live whenever the cell is plugged in, even with the power switch off. With the resistor between VSYS and pin 1, a crushed lead (pin 1 to GND, or pin 1 to pin 2) is limited to ≈ 130 mA (≈ 0.55 W, inside the 2512's 1 W) instead of shorting the cell.

Resistor sizing: R = (VSYS − V_f) / I, about 26 Ω for 100 mA from a full cell (V_f ≈ 1.6 V). It dissipates up to ≈ 0.37 W on USB power, hence the 2512. The value is set after T1. One LED per port by default; a series pair (≈ 3.0 V) doubles the light at the same current but dims below ≈ 3.5 V of cell voltage.

`unit_board_plan.md` §9 still says "passive first" and needs updating if this is adopted.

### 1.4 Risks and challenges

**R1. Stereo correspondence with identical blobs (high).** With a horizontal camera baseline, two blobs at the *same height* lie on the same epipolar line, so the solver can't tell which blob in camera A goes with which in camera B. It produces two "ghost" 3D points at wrong depths. Hands at the same height is the most common pose there is (arms out, clapping, holding anything). Mitigations, best first:
- A **third camera** off the baseline (above, or at a different angle). This is the standard fix, and it's what this system really wants.
- Reject ghost hypotheses that don't match any IMU's motion (the matching in §1.2 can rank them), plus temporal continuity. This works most of the time but is weakest exactly when the hands move symmetrically.
- Mount the bar with a diagonal baseline, which moves the ambiguity to a less common pose without removing it.

**R2. Stereo cameras must be frame-synced to each other (high).** Unsynced cameras at 120 fps can be up to 8.3 ms apart. A hand moving 5 m/s travels 4 cm in that time, and the triangulated depth error is many times that. You need a stereo module with hardware sync, or cameras with a trigger input driven by one source. Rolling-shutter webcams are not suitable: their row-by-row readout skews fast blobs and their timing is unknowable.

**R3. One marker per unit and occlusion (high).** A single LED on the back of the hand disappears when the palm faces the camera. Several LEDs spread around a strap fix visibility but create a worse problem: the blob centroid jumps by centimetres as LEDs come in and out of view. Use **one diffused emitter** that glows from most directions: 2–3 LEDs under a small translucent sphere or dome, all on the same port and treated as one point. Expect the IMU to carry the position through occlusions of up to ≈ 0.2–0.5 s; longer gaps will drift visibly.

**R4. Stage IR is not quiet (medium-high).** Tungsten fixtures (blinders, PAR cans, halogen) and sunlight are broadband and pass straight through an 850 nm bandpass. Haze scatters both the stage light and the markers (blooming). Defences: short exposure (the LED is a point source and tungsten is diffuse), blob size and shape filters, background subtraction of static hot spots, and the IMU match, which **rejects any blob that doesn't move like a unit**. Test against a real tungsten fixture before committing.

**R5. Floor reflections of the foot markers (medium).** Glossy black stage floors mirror the foot LEDs. The mirror blob moves exactly like the real one, so IMU matching won't reject it. Reject any blob that triangulates **below the floor plane**, and aim the foot marker so it faces outward rather than down.

**R6. Depth precision at stage distance (medium).** Depth error ≈ z²·δd / (f·B). With f ≈ 850 px, baseline B = 0.3 m and 0.2 px subpixel accuracy: ≈ 1.3 cm at 4 m, ≈ 5 cm at 8 m (*est.*). Side-to-side precision is much better than depth. If 5 cm at the back of the stage is too coarse, widen the baseline (precision scales with B) or add cameras.

**R7. Power (medium).** A wide-angle LED bright enough for a 1 ms exposure at 8 m may need 50–100 mA continuous (*est.*), and the diffuser costs more. The hub's ESP32 with the radio active is around 80–120 mA (*est.*). On the 820 mAh cell that could be 4–6 h without the LED and about 3–4 h with it (*est.*). Measure the LED current you actually need (§8 T1) before choosing a smaller hand cell.

**R8. 850 nm glows visibly (low-medium, aesthetic).** 850 nm LEDs show a dim red dot that a dark venue's audience can see. 940 nm is nearly invisible but the camera sees roughly half the signal (*est.*, sensor dependent), so it needs more current. Decide after the brightness test.

**R9. Camera latency is unknown (medium).** USB cameras deliver frames 10–100 ms after exposure, and the delay varies. IMU fusion and the identity matching both need the camera and IMU timelines aligned to a few ms. Estimate the offset continuously by cross-correlating blob and IMU acceleration (the matching already computes this), or use cameras that timestamp at exposure.

**R10. Lost blank flags (low).** ESP-NOW loses packets in a crowded 2.4 GHz venue. Put "marker last blanked at t" in every packet for the next ≈ 200 ms, not just the one packet sent during the blank.

### 1.5 First pass: one camera, 2D

Start with a single camera and add more later. The LEDs, the hub driver and the unit firmware are the same in both cases, so moving to stereo is PC-side work only.

**What it gives:** each marker's position in the image. At 8 m with f ≈ 850 px, 1 px ≈ 1 cm and centroids resolve to ≈ 0.2 px (≈ 2 mm, *est.*): far better than stereo depth at the same distance (§1.4 R6). Screen-space positions are often what the visuals want anyway.

**Placement chooses the two axes:**
- In front of the stage, slightly raised: left/right + height.
- Overhead: stage floor position (left/right + depth), height lost.

**Depth workarounds:**
- **Feet:** while a foot is grounded, intersect its camera ray with the calibrated floor plane for a full 3D position.
- **Hands:** assume the body's depth (from the feet) ± arm reach (≈ 0.7 m); the IMU tracks short movements toward or away from the camera.
- Not blob size or brightness: blooming and exposure make both unreliable.

**What carries over unchanged:**
- Identity: blob image acceleration is compared with IMU acceleration projected into the image plane. This needs a one-time camera pose calibration (§1.2 otherwise unchanged). Height split, autonomous blanking and the 2D cross-correlation latency estimate all still work.
- Floor reflections (R5): reject the lower blob of a vertically aligned pair near the floor line.

**Risks that disappear:** R1 (correspondence ambiguity) and R2 (camera-to-camera sync) need two cameras. R6 doesn't apply.

**Risks that get worse:**
- Occlusion (R3): one viewpoint, so the body hides the back of the hand more often and the IMU bridges more gaps.
- Depth movement looks like a small perspective shift, so a hand pushed toward the camera drifts slightly in screen position. It is small when the camera is far away and centred.

**Hardware:** a webcam with its IR-cut filter removed plus an 850 nm bandpass filter is enough for the first pass. With one camera, rolling-shutter skew is only a small distortion. Latency is still unknown (R9).

**Moving to stereo** when depth, occlusion or crossing tracks matter: §1.1 cameras, then plan for 3 (R1).

## 2. Finger flexion: bend-loss optical fibre

### 2.1 Architecture

- **Sensor, per finger:** a 0.5–1 mm PMMA plastic optical fibre runs out along the finger and loops back at the fingertip (both ends at the back of the hand). Where it crosses the MCP and PIP joints the cladding is notched or abraded, and bending there leaks light out. Coupled light falls as the finger curls.
- **Ends:** **650 nm red LED** at one end, phototransistor at the other, both in an opaque printed block on the glove adapter. 650 nm is PMMA's lowest-loss wavelength, it can't contaminate the IR cameras, and leaks are visible during the build.
- **Resolution target:** 4 levels per finger (0 = open … 3 = fist), set by per-session open-hand / fist calibration. Coarse quantization is what makes fibre viable: drift, hysteresis and temperature effects of a few percent disappear inside the bins.
- **Ambient rejection: shielding plus modulation.** Choosing IR does not help (§2.4 R3).
  - Black heat-shrink or an opaque sleeve over every notched section and the end blocks.
  - Read each finger with its LED off, then on, and subtract. Ambient light in both readings cancels.

### 2.2 Adapter circuit (glove adapter, behind the frozen distal port)

| Part | Count | Notes |
|---|---|---|
| Phototransistor + load resistor to GND | 5 | Output on 5 CH lines. Choose the load so worst-case ambient in the sleeve stays well below 3.3 V (§2.4 R4) |
| Red LED + series resistor | 5 | All five switched together by one MOSFET |
| N-MOSFET (low side) | 1 | Gate driven from one CH line set as a **TLA2528 digital output** (push-pull via GPO_DRIVE_CFG, ≤ 5 mA per the electrical characteristics). The pod's 1k + 1 nF on that line slows the edge to ≈ 1 µs, which is harmless |
| Bulk capacitor 10–22 µF | 1 | Supplies the LED pulses locally |
| ID | — | See §2.4 R7 |

**Per scan:** LEDs off → read 5 CH → LEDs on → settle → read 5 CH → LEDs off → subtract. Settling is set by the phototransistor and by load R × the pod's 1 nF: 10k → τ ≈ 10 µs, 47k → 47 µs. For 4 levels, 3τ is plenty, so the LEDs are on for ≈ 0.1–0.3 ms per scan. At 5 × 8 mA = 40 mA peak and a 200 Hz scan, the average is under 3 mA.

### 2.3 PCB impact [PCB P-A2]

None on the hub or pod. Add a note to `distal_port.json`: an adapter may ask for a CH line to be run as a TLA2528 digital output, chosen by the adapter ID/profile. Firmware must **never** set a channel to output unless the identified adapter asks for it: a foot adapter's divider driven by a push-pull output would fight it.

### 2.4 Risks and challenges

**R1. The fibre has to slide (high, mechanical).** The back of a finger lengthens by ≈ 1.5–2 cm when it curls; that length change is exactly what a string pot measures. A fibre anchored at both ends at the back of the hand gets pulled taut, then kinks or pulls out of its end block. Options: run it through low-friction guides with a slack loop at the hand end, or route it along the **side** of the finger near the bending axis, where the length barely changes. Settle this on a dummy glove before anything else (§8 T4). It is the same problem as the string pot, just lighter.

**R2. End-coupling drift (high).** A fraction of a millimetre of movement where the fibre meets the LED or phototransistor changes the reading more than the bend does. The fibre ends need a glued or set-screw holder, cut flat and polished, with strain relief before the block so pulls on the fibre don't reach the end.

**R3. IR gives no ambient immunity (resolved, keep in mind).** Stage tungsten emits more IR than visible light. Ambient gets in mainly at the notches, at any wavelength. Shielding plus modulation is the defence, so the wavelength is chosen for fibre loss (red).

**R4. Phototransistor saturation (medium).** Modulation only cancels ambient while the phototransistor is still linear. Under a blinder, light leaking through glove fabric could saturate it, and LED-on and LED-off then read the same. Test under a strong lamp (§8 T5). If needed, reduce the load resistor, which costs sensitivity that 4 levels can spare.

**R5. Fatigue of notched fibre (medium).** Notches concentrate stress. Thousands of curls per show will eventually crack a fibre. Make fibres replaceable (snap-in end blocks, no glue at the glove), keep spares, and treat a sudden permanent drop as a broken fibre in firmware.

**R6. Joint coupling (low-medium).** One fibre over MCP and PIP reads the total curl. A finger bent at the MCP only (a straight "point") and one curled at PIP only can give the same reading. Fine for 0–3 curl. Not fine if you ever need specific poses.

**R7. Adapter ID (medium, a correction) [PCB P-D3].** ADDR_B can only get a resistor to GND, which gives 0x10–0x13 (TLA2528 Table 2). 0x14–0x16 need a resistor to DECAP, which the port doesn't carry. All four reachable IDs are used. Options:
- **Reuse IDs by limb type (recommended):** the hub's NVS profile already says hand or foot, so 0x11 on a hand hub can mean "glove". No EEPROM needed. The boot-time check (idle readings) catches a foot adapter on a hand unit.
- A 24C02 EEPROM on the glove adapter (plan §5.1, future option).

**R8. Shared reference dip (low) [PCB P-R3].** The TLA2528 uses AVDD (+3V3) as its reference. A 40 mA LED pulse through the GH-6 cable and the hub jumper dips the rail slightly while the lit samples are taken. Pots and FSR dividers cancel this because they run from the same rail. Phototransistors don't, but the error is small, and 4 levels hide it. The bulk capacitor on the adapter is the fix.

**R9. Crosstalk between fibres (low).** All five LEDs are lit together, so stray light inside the end block can reach a neighbouring phototransistor. Give each fibre its own opaque bore.

## 3. Muscle flexion: force myography (FMG)

### 3.1 Architecture

- **Transducer:** Interlink FSR402 (13 mm active area) under a rigid printed dome or disc that sits over the muscle belly. Forearm flexors for hands, calf (gastrocnemius) for feet.
- **Retention:** a compression sleeve with a pocket for the dome, not a strap or tape. A sleeve gives the same preload every time you put it on.
- **Electronics (existing hub, unchanged):** GH-2 J5 (+3V3, FMG_ADC), 10k 0805 pull-down (hand-swappable), 100 nF, ESP32-S3 ADC1 (GPIO2). ADC1 works with the radio active.
- **Termination:** FSR402 tabs at 2.54 mm pitch push into a 2.54 mm female socket on a small board (glued for strain relief) with a GH-2 connector. No soldering to the FSR. It can be panelized with the adapters. Amphenol Clincher is the alternative: the part is cheap at 4–8 pieces; check the crimp tool price.
- **Output:** a relative 0–1 effort value after per-session relax / max-clench calibration, with slow baseline tracking. Realistically 3–5 usable levels.

### 3.2 PCB impact [PCB P-A4]

None required. Optional new tiny board: the FSR tail breakout.

### 3.3 Calibration

1. At session start: relax (sets the zero), then a maximum clench or tiptoe stand (sets full scale).
2. While running: track the baseline slowly, only while the IMU says the limb is still and other sensors suggest no effort.

### 3.4 Risks and challenges

**R1. The signal follows posture, not just effort (high).** The forearm changes shape when the wrist rotates (pronation and supination) and flexes, so one FSR reads "effort" when the performer only turns the hand. The calf's shape changes with ankle angle and body weight. With one channel there is nothing to separate these. Mitigations: place the dome where pronation changes the reading least (find it by experiment, §8 T6), and let firmware cancel the part of the signal that the IMU's forearm orientation explains. Accept that the result is "effort-ish", not clean muscle activation.

**R2. Preload drift and creep (medium-high).** FSRs creep under a constant load: the resistance keeps falling for minutes. The sleeve's preload is exactly that constant load. Expect the baseline to wander during the first 5–10 minutes of wear. Baseline tracking handles slow drift. Calibrate after a warm-up period, not right after putting the sleeve on.

**R3. Part-to-part and nonlinear response (medium).** FSRs vary from part to part by tens of percent, have a threshold force below which they read nothing, and respond roughly as 1/R. Each unit needs its own calibration (already planned). The preload must sit above the threshold, or small efforts read zero.

**R4. Motion artefacts (medium).** The dome and sleeve have mass. Foot strikes and fast arm swings jolt the FSR. Use the IMU acceleration to gate or blank FMG during impacts, or low-pass it. Effort doesn't change faster than ≈ 10 Hz anyway.

**R5. ESP32 ADC quality (low).** The ADC is nonlinear near both ends of its range and noisy by a few LSB. Use the eFuse calibration (`adc_cali`) and averaging, and choose the pull-down so the operating range sits mid-scale. The swappable 0805 is there for that.

**R6. Single channel (accepted).** One channel gives one effort scalar, not gestures (already decided).

## 4. IMU: orientation and inertial transients

### 4.1 Architecture (existing)

LSM6DSO32 on the custom plug-in module (GY-521 1x8 pinout, address 0x6A) on the pod. The MPU6050 GY-521 (0x68) is the fallback. Firmware selects the driver by WHO_AM_I. I2C shared with both TLA2528s over the GH-6 cable (≤ 30 cm, 2.2k pull-ups on the hub), FIFO drained on IMU_INT.

| | LSM6DSO32 | MPU6050 fallback |
|---|---|---|
| Accel range | ±4 / 8 / 16 / **32 g** | ±2 … **16 g**: foot stomps may clip |
| Gyro range | up to **±2000 dps** | up to ±2000 dps |
| Gyro zero-rate offset (typ., untrimmed) | ±0.5 dps | larger |
| Gyro noise density | 3.8 mdps/√Hz | worse |
| FIFO | 9 kB with timestamps (25 µs) | 1 kB |
| I2C max | **400 kHz** (datasheet, fast mode) | 400 kHz |

### 4.2 Things to know

- **6-axis only: no yaw reference.** Pitch and roll come from gravity. Yaw (heading) is only integrated gyro, and it drifts. A magnetometer wouldn't help on a stage (steel trusses, speaker magnets, cable runs). The yaw correction comes from the camera: while a unit moves, the horizontal direction of its blob's acceleration versus the IMU's fixes the yaw offset. A still limb drifts until it moves again.
- **Gyro bias must be calibrated in place.** Untrimmed, ±0.5 dps is 30°/min of yaw drift. Estimate the bias whenever the IMU is still (at startup, and opportunistically while running). That gets it down to roughly 0.01–0.05 dps (*est.*, 0.6–3°/min). Bias also shifts with temperature as the unit warms against the body, and after mounting (datasheet §4.6.2: package stress), so calibrate the assembled unit, not the loose module.
- **IMU position drifts within seconds.** It only bridges camera gaps (§1.4 R3). It is not a position source.
- **Per-unit axis remap** lives in the NVS profile (same pod orientation on both feet, so their axes mirror).

### 4.3 Risks and challenges

**R1. The I2C bus ceiling is 400 kHz, not 1 MHz (resolved by the rate requirement; was high) [PCB P-R2].** `unit_board_plan.md` §7 lists Fast-mode-plus (1 MHz) as headroom. Both IMU options are specified only to 400 kHz, and they sit on the same bus as the ADCs, so that headroom doesn't exist. Rough raw load (*est.*, ≈ 9 bits per byte with ACK):

| Traffic | Rate | ≈ kbit/s |
|---|---|---|
| 2× TLA2528 burst, 16 ch | 200 Hz | 70 |
| IMU accel + gyro + tag (13 B) | 416 Hz | 50 |
| … same | 833 Hz | 100 |
| … same | 1666 Hz | 200 |
| Glove modulation (2 GPO writes + 5 extra reads) | 200 Hz | ≈ 25 |

The ESP32 driver's gaps between transactions mean ≈ 60–70 % of 400 kHz is usable in practice. **833 Hz IMU plus all ADC traffic fits; 1666 Hz doesn't.** With the rate requirement (IMU at 104–208 Hz, ADCs at 30–60 Hz) the bus is ≈ 30 % loaded, so this is no longer a constraint. Capture impacts with the LSM6DSO32's built-in tap/shock detection and a high accelerometer full scale rather than a higher ODR. A peak that lasts only a few ms may be under-read, which is fine for triggering but not for measuring stomp strength precisely. T7 is now a confirmation, not a gate.

**R2. Gyro clipping at 2000 dps (medium).** Fast wrist snaps, drumming and spins can briefly exceed 2000 dps, and neither part goes higher. A clipped gyro leaves a permanent orientation error until it's corrected. Detect saturated samples, then re-level pitch and roll from gravity and let the camera re-fix yaw.

**R3. Socketed module under impacts (medium) [PCB P-D4].** A 2.54 mm socket on a foot unit that's stomped for hours can fret or open briefly, and an IMU dropout mid-show is visible. The pod enclosure must clamp the module (plan §8). On foot units consider soldering the module in place.

**R4. Mounting on soft tissue (medium).** A pod on glove fabric on the back of the hand wobbles relative to the bones, adding orientation noise and small resonances on impact. The lateral malleolus is bony and better. Keep the hand pod tight to the glove and low-profile.

**R5. Time alignment (medium).** Fusion and identity matching need the IMU, unit clock, dongle and camera on one timeline to within a few ms. Use the LSM6DSO32 FIFO timestamps and correct unit clock drift (10–40 ppm) with the receive time of the existing SH-10 beacon, which the units already listen to (no new radio feature). Camera latency: §1.4 R9.

**R6. Aliasing of impacts (low-medium).** Stomps contain energy far above any practical ODR. Set the accelerometer's internal low-pass filter for the chosen ODR, or impacts fold into fake low-frequency motion.

**R7. Stock (low).** JLC had 12 LSM6DSO32 in 2026-10. Four units plus spares is close. The MPU6050 fallback clips foot stomps (±16 g), so prefer the LSM6DSO32 for the feet.

## 5. Cross-cutting

- **Power, per unit (*est.*, to be measured):** ESP32 + radio 80–120 mA, marker LED 0–100 mA (§1.4 R7), sensors < 5 mA (glove adapter average < 3 mA, insole < 0.3 mA). The marker is the only large new load.
- **2.4 GHz in a full venue:** audience phones and venue Wi-Fi make ESP-NOW packet loss likely. That affects every domain, not just sensing, and needs testing on site. Repeat critical flags (§1.4 R10) and timestamp everything so the PC can interpolate.
- **Per-session calibration in one sequence:** stand still (gyro bias) → open hand, then fist (fibre bins) → relax, then clench / tiptoe (FMG) → walk in view of the cameras (marker identity, camera latency, yaw).

## 6. PCB impact summary

Moved to **★ PCB-critical items** at the top.

## 7. Open decisions (non-PCB)

PCB decisions (P-D1 to P-D4) are in **★ PCB-critical items**.

1. Marker wavelength: 850 nm (brighter, faint glow) vs 940 nm (invisible, needs more current). Decide after T1. Only the resistor value changes, so this doesn't touch the PCB.
2. Camera count: 1 (2D, §1.5) for the first pass, decided 2026-12-07. For stereo later: 2 vs 3, recommended 3 (§1.4 R1).

## 8. Early tests: do these first, they're cheap

| # | Test | Answers | Needs |
|---|---|---|---|
| T1 | One 850 nm LED (and one 940 nm) at 8 m, 1 ms exposure, bandpass camera: what current gives a clean blob? With the diffuser? **Sets the P-A1 resistor; do before the hub is ordered if you can** | §1.4 R7, R8, battery size, P-R1 | LED, resistor, bench supply, any IR camera |
| T2 | Two LEDs at the same height in front of the stereo pair: does the solver ghost? (Stereo stage only) | §1.4 R1, camera count | Stereo camera |
| T8 | Single camera: blob track of all 4 markers while walking, crossing arms and clapping; does IMU matching keep identities? | §1.5, §1.2 | One IR webcam, Rev A units |
| T3 | Point the camera at a tungsten lamp and a glossy black floor | §1.4 R4, R5 | Lamp, floor sample |
| T4 | Fibre on a dummy glove: route, curl 50×, does it pull, kink or shift? | §2.4 R1, R2 | POF, glove, printed block |
| T5 | Fibre + phototransistor on the surrogate adapter, with LED switched from a TLA2528 GPO, under a strong lamp | §2.4 R3, R4, firmware GPO path | Surrogate adapter (Rev A) |
| T6 | FSR + dome + sleeve on the forearm, logged while rotating the wrist without gripping | §3.4 R1, R2 | FSR402, sleeve, any ADC |
| T7 | Logic analyser on SDA/SCL at the target IMU rate (104–208 Hz) + 16 ch @ 60 Hz (confirmation only) | §4.3 R1, P-R2 | Rev A pod + hub test pads |
