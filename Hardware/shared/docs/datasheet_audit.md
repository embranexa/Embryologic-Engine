# Datasheet audit: hwlib blocks

2026-12-05. One section per block in `Hardware/shared/pcb/hwlib/blocks.py`. Datasheets are in `Hardware/shared/datasheets/`. A line is **OK** when the value is taken from or checked against the cited section, **CHANGED** when this audit changed it, and **OPEN** when it still needs a source.

Layout-sensitive blocks name the reference layout to copy (design_principles.md §6).

## p12_input_protection (carrier)

| Item | Value | Verdict | Basis |
|---|---|---|---|
| Fuse | 5 A fast NANO2 | OK | Load budget: eDP ~1.5 A + buck ~2 A input at full USB load |
| Reverse protection | DMP3013SFV P-FET, drain = input, source = +12V | OK | TI SLVA139: body diode conducts input → load, then VGS turns the channel on. Pads: 1–3 S, 4 G, 5 D (PowerDI3333-8) |
| Gate | 10k to GND, BZT52C10 cathode on +12V / anode on gate | OK | Clamps VGS to −10 V (DMP3013 VGS max ±25 V) |
| TVS | **SMBJ12A**, cathode (pad 1) on +12V | **CHANGED** | Was SMBJ15A: clamps up to ~24 V against the TPS565208's 19 V VIN abs max (§6.1). The old carrier also drew the unidirectional SMBJ15A with the bidirectional `D_TVS` symbol and **pad 1 (cathode) on GND, which is reversed**: at 12 V it would conduct forward and blow the fuse. The block now uses the polarised `D_Zener` symbol |
| Bulk | 10 µF 25 V 1206 | OK | |

## buck_5v_tps565208 (carrier)

Checked against TPS565208 SLVSE72B (carrier `REMAINING.md` item 3 holds the full table).

| Item | Value | Verdict | Basis |
|---|---|---|---|
| FB divider | 56k / 10k 1 % → 5.02 V | OK | VFB 0.760 V (§6.5), Eq. 1 |
| Inductor | 4.7 µH SRP7028A-4R7M | OK | Table 2: 3.3–4.7 µH at 5 V out; Isat 10 A |
| Cin | 2 × 10 µF 25 V + 100 nF | OK | §8.2.2.4 |
| BST | 100 nF | OK | §8.2.2.5 |
| EN | 100k / 22k → start ~8.2 V | OK | VENH ≤ 1.6 V, internal 120–400k (§6.5) |
| Cout | 2 × 22 µF fitted, **2 × 47 µF DNP** | **CHANGED** | Table 2: 20–68 µF for D-CAP2 stability |
| Tier A | NC jumpers on +12V → BUCK_VIN and BUCK_VOUT → +5V, test pads both sides | new | roadmap Modularity tiers |
| Tier B | Wire pads VIN / GND / GND / +5V on the outer nets | new | roadmap D5 |
| Layout | — | — | **Copy datasheet §10.2 (Layout Example)**: Cin, IC and GND in one tight loop on the top layer, short SW node, FB divider away from SW, GND vias at the IC pins |

## ldo_ams1117 (carrier)

| Item | Value | Verdict | Basis |
|---|---|---|---|
| Cin | 10 µF 0805 | OK | Datasheet application circuit |
| Cout | 22 µF ceramic 0805 | OK, noted | Datasheet asks for 22 µF tantalum for stability, and says smaller/ceramic is fine with ADJ not bypassed (fixed-output part) |
| Dissipation | (5 − 3.3) V × 0.5 A ≈ 0.85 W | OK | SOT-223 tab on a copper pour |

## usb_hub_usb2514b (hub module)

Checked against USB251xB/xBi DS00001692E.

| Item | Value | Verdict | Basis |
|---|---|---|---|
| Crystal bias | none | **CHANGED** (was 1M) | Internal 1M (§7.1) |
| Crystal load caps | 33 pF | **CHANGED** 2026-12-05 (was 18 pF for an assumed 12 pF CL) | C = 2·CL − Cs = 2·20 − ~6 pF (Fig. 7-2), Note 7-2 |
| Crystal CL | 20 pF | OK (2026-12-05) | LCSC C15643 listing: 24 MHz, 20 pF, ±10 ppm, ±20 ppm; the whole YXC "MSB4SI" family is 20 pF (MOB4SI = 12 pF, MMB4SI = 10 pF). PDF behind LCSC's download gate |
| CRFILT, PLLFILT | 100 nF | **CHANGED** (was 1 µF) | "up to 0.1 µF low-ESR" (Table 3-2) |
| RBIAS | 12.0k 1 % | OK | Table 3-2 |
| CFG_SEL0/1, NON_REM0/1 | 4 × 47k to GND, discrete | **CHANGED** (was 10k array) | 47–100k on LED-shared strap pins (Table 3-3). Discrete basic parts instead of the extended 47k array |
| PRTPWR | 10k array to GND | OK | BC_EN low = no charging; internal pull-down also there (Table 3-3) |
| OCS_N | 10k array to +3V3 | OK | Inactive; PTCs protect the ports |
| VBUS_DET, hub A | 100k / 100k from HOST_VBUS | **CHANGED** (was 47k / 100k) | Table 3-2 suggested divider; 2.5 V > VIH 2.0 V; halves back-injection when 12 V is off (§6.2) |
| VBUS_DET, hub B | tied to +3V3 | **CHANGED** | Permanently attached upstream (Table 3-2) |
| RESET_N | 10k / 100 nF, one RC for both hubs | OK | ≥ 1 µs low after supplies valid (§5.5.1); 3V3 ramps ~1 ms |
| TEST | GND | OK | Table 3-2 |
| Decoupling | 4 × 100 nF + 4.7 µF per hub | OK | One per VDD33/VDDA33 pair |
| Layout | — | — | **Copy the Microchip EVB-USB2514B layout**: crystal and load caps within 5 mm of XTALIN/XTALOUT, decoupling at each VDD pin, 90 Ω pairs (JLC04161H-7628, ~0.19 / 0.13 mm), length-matched within 1.25 mm, GND pins between pair groups on the header |

## usb_a_port_protected (carrier)

| Item | Value | Verdict | Basis |
|---|---|---|---|
| Connector | XKB U231-091N-4BLRA00-S (USB 3.0), SS pins open | OK | USB 2.0 only uses VBUS / D− / D+ / GND (pins 1–4). DRAIN and shield to GND |
| PTC | LUTE 1206L075/24NR, 0.75 A hold | OK | 0.5 A per port USB 2.0 budget |
| VBUS bulk | 22 µF 0805 | OK | USB 2.0 §7.2.4.1 asks ≥ 120 µF per port for hot-plug droop; 22 µF behind a PTC is the usual compromise for a self-powered hub. **Note** for bring-up: watch +5V droop on hot-plug |
| ESD | USBLC6-2SC6 at the connector | OK | ST datasheet application: VBUS on pin 5, GND pin 2 |

## distal_mux_read (unit front-end module)

| Item | Value | Verdict | Basis |
|---|---|---|---|
| Mux | CD74HC4067, VCC = +3V3, ~E = GND | OK | VCC 2–6 V; ~E low enables (TI datasheet function table) |
| Inputs ≤ VCC | 3V3_SNS is switched from +3V3 | OK | Inputs never exceed VCC |
| Pull-downs | 10k / 47k / 220k 0805 to PD_A–C | D7 default | unit_board_plan.md §3.2; values revisable at bring-up |
| Buffer | MCP6001 follower, V+ = +3V3 | OK | RRIO, unity-gain stable (MCP6001 datasheet). Pins (SOT-23-5 "OT"): 1 out, 2 V−, 3 +IN, 4 −IN, 5 V+ |
| Load switch | AO3401A, S = +3V3, D = 3V3_SNS, 100k G–S pull-up | OK | RDS(on) < 85 mΩ at VGS = −2.5 V (AO3401A datasheet). Off through boot |
| 3V3_SNS caps | 1 µF + 100 nF | OK | Small, to limit switch-on inrush from +3V3 |
| FPC pinout | 7, 15 = 3V3_SNS; 10 = GND; 20 = ID_ADC; MP = GND | OK | unit_board_plan.md §3.3 (insole) |
| FPC footprint | hwlib XUNPU_FPC-1.0HF-20PWAR-H20 | OK, one check | Pads from C19269370 PCB layout. **Check pin-1 end and entry side against datasheet section A-A in KiCad** (fab-layer note on the footprint) |
| ID pull-up | 10k DNP | OK | §3.4 |

## fmg_channel (unit host)

GH-2 pin 1 = FSR_A = 3V3_SNS (from the front-end module, through its header), pin 2 = FMG_ADC; 10k 0805 pull-down; 100 nF. **OK.** The FSR is only excited while 3V3_SNS is on, so firmware reads FMG in the scan window (unit_board_plan.md §8).

## ir_led_driver (unit host, all DNP)

AO3400A low side, 100R gate, 100k gate pull-down, 10R 1206 current set (~180 mA pulsed from 3V3 − 1.5 V Vf). AO3400A VGS(th) ≤ 1.45 V, RDS(on) ~ 50 mΩ at 2.5 V: OK for 3.3 V drive. Pulsed only: a continuous 180 mA would cost ~0.3 W in the 10R.

## imu_dorsal_pod (dorsal pod)

Checked against LSM6DSO32 DocID032891 Rev 1, Table 2 (pin description) and §5.

| Item | Value | Verdict | Basis |
|---|---|---|---|
| CS | +3V3 | OK | 1 = I²C enabled |
| SDO/SA0 | GND → address 0x6A | OK | §5.2: SA0 low → 1101010b |
| SDx, SCx | GND | OK | "Connect to VDDIO or GND" (mode 1) |
| NC 10, 11 | unconnected | OK | "Leave unconnected" |
| INT1 | → IMU_INT | OK, **constraint** | INT1 high at power-up selects I3C-only (§5.3). The host GPIO on IMU_INT must not be pulled up at reset: assign a pin with no default pull-up |
| INT2 | open | OK | Optional |
| Decoupling | 100 nF at VDD, 100 nF at VDDIO | OK | Table 2 note 1, §6 |
| I²C pull-ups | 2.2k on the host | OK | 400 kHz over 10–20 cm (unit_board_plan.md §6) |
| Symbol | KiCad `Sensor_Motion:LSM6DSL` | OK | Pin-for-pin identical to Table 2 |

## Unit power blocks (lipo_charger_mcp73831, power_path, ldo_ap2112k, battery_divider)

Lifted from ss_v2 unchanged (test_blocks.py proves the copy). Values per the MCP73831 typical application (4.7 µF in/out, PROG 2.7k → 370 mA), Microchip AN1149 load sharing, AP2112 typical application (10 µF ≥ the 1 µF minimum). New: `ldo_ap2112k(ext_en=True)` takes EN from the host's switch through the power-module header.

## esp32_s3_mini1_core

ESP32-S3-MINI-1 datasheet v1.7 Table 3-1 + ESP32-S3 Hardware Design Guidelines: 10 µF + 100 nF at 3V3, EN 10k / 1 µF RC, IO0 10k pull-up. **OK.** Antenna: module at the board edge, no copper under the antenna on any layer (guidelines §2.6 / module datasheet Fig. "PCB layout").

## Rev A blocks (2026-12-06)

### tla2528_adc (limb pod, U1 / U2)

Checked against TI SBAS961A (TLA2528, April 2020), `shared/datasheets/tla2528.pdf`.

| Item | Value | Verdict | Basis |
|---|---|---|---|
| AVDD | +3V3, 1 µF at pin 7 | OK | 2.35–5.5 V (§6.3); AVDD is the reference: 1 µF low-ESR ceramic (§7.3.2). Codes are ratiometric to the sensor supply |
| DVDD | +3V3, 1 µF at pin 10 | OK | 1.65–5.5 V; 1 µF (pin table) |
| DECAP | 1 µF at pin 8 | OK | CDECAP 0.1–4.7 µF, 1.8 V output at 1 µF (§6.5) |
| ADDR, ADC A | tied to DECAP (R1 = 0 Ω as a trace) → 0x17 | OK | Table 2: R1 0 Ω, R2 DNP → 001 0111b |
| ADDR, ADC B | distal pin 24; the adapter fits R2 to GND: 11k / 33k / 100k → 0x11 / 0x12 / 0x13, open → 0x10 | OK | Table 2; tolerance ≤ 5 % (ID parts are 1 %); ADDR abs max 2.1 V (§6.1): `checks.py` refuses anything but GND/DECAP resistors on ADDR |
| Address sampled | at power-up only | OK, **constraint** | §7.3.5: an adapter swapped while powered keeps the old address until a power cycle, a reset or a general call 04h (§7.3.10.3). Firmware: re-scan after a general call when an adapter change is suspected |
| NC pin 12, EP 17 | open, GND | OK | Pin table |
| **Citation fix** | "Table 3" → **Table 2** | CHANGED | Table 3 is the channel configuration; the address table is Table 2 (blocks.py docstrings; no generated text affected) |

### adc_input_rc (limb pod, 16 ×)

1k series + 1 nF at the ADC pin. CSH = 12 pF, RSW ≈ 150 Ω, tACQ ≥ 300 ns (§6.5, §7.3.1).

- The 1 nF reservoir charges CSH almost at once, so a conversion reads the shared charge: **the error is CSH / (C + CSH) = 1.2 % of the step from the previous channel**, because CSH still holds that channel in the auto-sequence. The block's docstring claimed "< 1 %": **CHANGED** to the real figure.
- Mitigation, firmware: **OSR ≥ 8**. The averaging filter (§7.3.6) converts the same channel repeatedly, so only the first sample carries the kick (< 0.15 %, about 6 codes worst case).
- Between scans the reservoir recovers through the source. 200k insole pull-down: τ = 0.2 ms against a 5 ms scan.
- `surrogate_expected.json` lists the kick per channel (up to 44 codes without averaging, from its alternating pattern) and specifies the ±24 code window for OSR ≥ 8.

### imu_socket_gy521 / imu_module_lsm6dso32

The circuit is the v1 `imu_dorsal_pod` audit above, with new pin assignments. GY-521 order: VCC, GND, SCL, SDA, XDA, XCL, AD0, INT. The pod ties AD0 (pin 7) to GND through the contract (→ 0x6A; 0x68 on a GY-521). XDA/XCL are open on both sides. 10k IMU_INT pull-down on the pod: exactly one in the system (`checks.py` rule 7). It keeps INT1 low at power-up, so the LSM6DSO32 doesn't latch I3C-only (§5.3). **OK.**

### power_switch_port (hub)

GH-3: pin 1 LDO_VIN, pin 2 LDO_EN, pin 3 GND, with a 100k pull-down on LDO_EN. AP2112 EN: VIH ≥ 1.5 V, VIL ≤ 0.4 V, max 6 V (AP2112 datasheet, electrical characteristics). The switch ties EN to LDO_VIN (≤ 4.2 V LiPo or 5 V USB), so EN never exceeds the LDO's own input, even with the tier-A jumper cut. An unplugged switch reads 0 V = off. **OK.**

### limb_port_host (hub)

GH-6 contract `limb_port.json`. I2C pull-ups 2.2k to +3V3 (hub only, `"i2c_pullups": true`): about 1.5 mA sink at 3.3 V, within fast mode's 3 mA, and with the GY-521's 4.7k in parallel about 2.2 mA. USBLC6-2SC6 on SDA/SCL at the connector (VBUS pin to +3V3). AUX_INT 10k pull-up (open-drain, active low). POD_3V3 tier-A jumper. **OK.**

## Still OPEN

- ~~Crystal CL~~: 20 pF, load caps changed to 33 pF (2026-12-05).
- FPC footprint orientation check in KiCad (section A-A).
- Rotation offsets in `jlc.py`: community values, verify every part in JLC's assembly preview.
