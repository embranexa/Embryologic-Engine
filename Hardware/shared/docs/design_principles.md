# Hardware Design Principles & Fab Optimizations

2026-12-04. Applies to every board in `Hardware/`: Unit Sensor (successor to Step Sensor / ss_v2), Battle Console carrier, and anything after. Principles marked **★** are the high-priority ones.

Related files:
- `Hardware/shared/fab/fab_optimizations.xlsx`: original optimization list
- `Hardware/shared/fab/quotes/`: ss_v2 BOM and PCBWay quote
- `Hardware/shared/pcb/parts.csv`: approved parts list (see ★1)
- `Hardware/shared/pcb/blocks.csv`: circuit block registry (see ★3, ★4, 6)
- `Hardware/shared/pcb/hwlib/`: shared generator library: parts lookup, blocks, pin-rule checks
- `Hardware/shared/pcb/README.md`: how to run the checks and use the blocks

## Problem

Turnkey assembly of ss_v2 cost about **$130 and about 1 month** for 2 boards. The PCBWay quote (T-I6W1299510A) covers $72.58 of that:

| Line | 2 units | Share |
|---|---|---|
| Components | $38.58 | 53% |
| Assembly | $29.00 | 40% |
| PCB | $5.00 | 7% |

The other ~$57 is outside the quote: shipping, duties, fees. **Find out what it is before the next order.**

The prototype is unproven and monolithic: one failed block scraps the whole board and forces a full re-order.

## ★1. Exact part numbers at the source

**Action.** Every part in every generator carries an exact **MPN** and an **LCSC** number, looked up from `parts.csv`. No part goes out as "Generic". The checks in `hwlib` fail the build when one is missing.

Why: on ss_v2, "Generic" let PCBWay choose. It bought ROHM LEDs at up to **$1.46 each** (generic 0603 LEDs cost about $0.01), and TDK/ROHM passives priced at quantity 2. LEDs alone were $2.88 of the $19.29 per-unit parts cost. Missing part numbers also trigger PCBWay's "please confirm Actual Purchase Mfg Part #" step, which costs days.

How the BOM is produced: the generator script (`part()` / `R()` / `C()` calls) writes MPN, Manufacturer and Purpose into the KiCad symbol fields. The PCBWay KiCad plugin exports them from the PCB as `BOM_<board>.kicad_pcb.xls`. **Fix part data in the generator, never in an exported BOM.** Fixes in an export are lost on the next regen.

Known expensive lines to replace (estimates; check prices on LCSC):

| Part | Now ($/unit) | Replacement | Target |
|---|---|---|---|
| TE 2-84952-0 FPC ZIF | 3.61, plus a 7–10 workday lead time | LCSC-stocked 1.0 mm 20P **bottom-contact** equivalent | ~0.20–0.40 |
| C&K PCM12SMTR slide switch (ss_v2 **and** carrier) | 2.26 | MSK12C02-class | ~0.05–0.10 |
| ROHM 0603 LEDs ×3 | 2.88 | Generic LCSC 0603 LEDs, one color | ~0.03 |
| MCP73831 charger | 1.21 | Keep (proven), or TP4054-class | ~0.10 |
| B5819W (R+O) | 0.53 | Generic SOD-123 Schottky | ~0.02 |
| Passives as bought | ~1.98 | LCSC basic parts | ~0.20 |

Target: parts cost about **$19 → $8 per unit**.

## ★2. Pin assignments are checked against peripheral rules, not just pinouts

**Concern.** Symbols, footprints and datasheets confirm that a pin exists and where it is. **They don't confirm that the function you gave it can run on that pin.** ERC accepts any bidirectional pin wired to a net. These errors pass every check available today and only show up on a powered board, usually as a respin.

Failure modes on ESP32 parts:

| Failure | Effect | Example |
|---|---|---|
| Analog net on an **ADC2** pin | Reads fail once Wi-Fi / ESP-NOW is on | Any sensor on S3 GPIO11–20 or C3 GPIO5 |
| Load on a **strapping pin** | Won't boot, or boots into download mode | C3 GPIO2/8/9, S3 GPIO0/3/45/46. ss_v2 needed pull-ups on IO2/IO8 |
| Pin used **inside the module** | Dead pin, or corrupts flash/PSRAM | S3 octal-PSRAM variants use GPIO35–37 |
| Default **JTAG / USB** function | Glitches at boot, or USB lost | S3 GPIO39–42 (JTAG), GPIO19/20 (USB) |
| Symbol vs. footprint **numbering** | Mirrored connector | FPC bottom- vs top-contact (caught on ss_v2) |

**Actions.**
1. `hwlib/checks.py` encodes these rules per module and runs on every generated netlist. It treats ADC2 analog use, flash/PSRAM pins and unexpected strapping-pin loads as errors, and reports every strapping-pin connection for review.
2. Before ordering, flash the planned pin map onto a devkit of the same chip and exercise each assigned pin with its real peripheral: ADC read, I2C scan, GPIO toggle, boot with every load attached.

## ★3. Reuse proven blocks across projects

**Emphasis.** Validate a block once, then reuse it everywhere. Every reused validated block is one fewer new way for a board to fail. Both generators already share nearly identical helpers. `hwlib/blocks.py` now holds the shared blocks, and `blocks.csv` records each block's status.

| Block | Unit Sensor | Carrier | Status |
|---|---|---|---|
| ESP32 core (EN RC delay, strapping pull-ups, decoupling, BOOT/RESET) | S3-MINI-1 (planned) | S3-WROOM-1 | Same chip family: same support circuit, ESP-IDF target and toolchain |
| USB-C + USBLC6 ESD (+ CC pull-downs on sinks) | yes | yes (host) | Identical |
| Status LED + resistor, test pads | yes | yes | Identical |
| Slide switch, tactile buttons | yes | yes | Replace the PCM12 on both (★1) |
| Passives: 10k, 1k, 100nF, 1µF, 10µF | yes | yes | One `parts.csv` entry each |
| 3V3 LDO | AP2112K (from LiPo) | AMS1117 (from 5 V) | **Not shared yet.** AMS1117 dropout rules it out on a LiPo; AP2112K's 600 mA is marginal for the carrier. A ≥1 A low-dropout part could serve both |
| ESP-NOW link | sender | receiver | `shared/firmware/components/espnow_comm` |

Rule: **new boards are built from blocks.** A new block starts as `unproven` in `blocks.csv` and moves to `validated` only after it works on real hardware.

## ★4. Partition for blast radius: sever, replace, reprint only what failed

> **Exception, 2026-12-06 (user decision):** Unit Sensor Rev A is monolithic so it can be worn (a socketed stack is too tall and shakes loose). Tier-A jumpers and test pads stay at the old daughterboard boundaries, and the charger keeps tier-B COTS pads. Partitioning moved to where the design will actually change: the transducer **adapter** behind a frozen port (`interfaces/distal_port.json`).

**Emphasis.** Assume a first revision contains errors. Verification (7) lowers their number; partitioning limits what each one costs. Two goals:

1. **Save the board.** Sever the failed block and get the rest working.
2. **Reprint only the failed block.** It's a small, cheap board, not the whole design.

Swapping in a COTS module only works for some blocks. The general fix is **reprinting that block's own sub-board**.

### 4.1 Mechanism

- **Each risky block is its own sub-board** with its own KiCad project, or its own region of a KiKit panel. A failed block becomes a small reprint, with the other blocks' parts and assembly untouched.
- **Order all blocks together in one cart and one shipment.** Panelize (KiKit) only boards that share a stackup, e.g. the 4-layer carrier and hub module; 2-layer boards go in as separate designs. JLC charges $8.18 per extra design in one PCBA panel (`roadmap.md`, JLC capabilities).
- **Every block boundary has severing points (tier A in `roadmap.md`):** normally-closed solder jumpers in series with each power rail and key signal entering the block. Cut a jumper to isolate the block, measure its current, or feed it from the bench supply.
- **Every boundary has a standard pin-out.** A reprinted block, a COTS stand-in (where one exists), or flying leads all land on the same pads.

### 4.2 Interconnect options

| Interconnect | Height | Cost / assembly | Hand rework | Best for |
|---|---|---|---|---|
| 2.54 mm headers | Tall (~8.5 mm stacked) | Cheapest; through-hole | Easy | Carrier, bench/validation boards |
| 1.27 mm headers | ~5 mm | Cheap | Moderate | Carrier where height matters |
| **Castellated edge** (module-style) | Board thickness only | Castellation fee; reflowed onto host | Hot air, doable | Compact boards, wearables |
| Edge pads without plating (lap joint) | Board thickness | No castellation fee | Hand-soldered | Cheap castellation alternative |
| Board-to-board mezzanine (0.4–0.8 mm) | ~1.5–4 mm | ~$0.5–2 per pair; needs assembly | Hard | Production-grade modular stacks |

USB 2.0 high-speed tolerates a short header or castellation crossing. Keep each D+/D− pair adjacent with a GND pin beside it.

### 4.3 Economics, stated honestly

A reprint still pays one PCB minimum (~$5) and one assembly setup. What partitioning saves is the **parts and setup of every block that worked**, plus the time other blocks would spend blocked. It pays off when the risky blocks are small compared with the rest. On the carrier they are (QFN hubs, buck converter). On a 42 × 62 mm wearable the trade is weaker (4.4).

### 4.4 Proposed partitions

Decided 2026-12-05; `roadmap.md` (Modularity tiers, Boards in this order) is the authoritative list.

**Battle Console carrier** (headers, D6):

| Block | Contents | Risk | Replacement path |
|---|---|---|---|
| Backplane + MCU | USB-A ×6 (PTC + ESD each), barrel jacks, host USB-C, ESP32-S3-MINI-1 | Low | Holds the other blocks |
| Power (inline) | 12 V input protection, TPS565208 buck, AMS1117 3V3 LDO | **High** (layout-sensitive; values datasheet-checked 2026-12-05) | Tier B: wire pads for any COTS 12→5 V module (D5), behind tier-A jumpers |
| USB hub (on the carrier since rev 0.5) | 2× USB2514B + crystals + straps | **High** (HS routing, first build) | Tier A: `HUB_3V3` jumper + test pads. The tier-C module was dropped 2026-12-09: its header stack set the console height, and nothing could stand in for it |

~~Hub module interface~~ (archived with the module, `Battle_Console/KiCAD/archive_hub_module/hub_module_contract.json`).

**Unit Sensor:** headers are fine on the bench but not on the wearable, so **two stages:**
- **Rev A, validation build:** a unit host board plus header-mounted daughterboards for the unproven blocks (power module: charger, power path, LDO; front-end module: distal FPC, mux, switched pull-down, buffer). Pins match the wearable design.
- **Rev B, wearable:** compact and monolithic, built only from blocks marked `validated` in `blocks.csv`. It keeps NC solder jumpers at the old block boundaries for diagnosis.
- Off-board pieces (custom dorsal pod, FMG sensor) and the loopback test adapter are separate boards and get reprinted independently. There is no distal adapter: the insole plugs straight into the front-end module.

**Principle: modular while unproven, monolithic once validated.**

## 5. Ordering strategy

1. **Quantity.** At 2 units, assembly is almost all setup (PCBWay quoted $14.50/unit for ss_v2). The standardized unit sensor gives **one design at quantity 6–8** (4 units + spares). Quote at 2, 5 and 10 to see how the price falls.
2. **Batch orders into one shipment.** Unit boards, adapters, dorsal pods and carrier blocks go into one order so shipping and duties are paid once.
3. **Partial turnkey is the default.** The fab places hard parts (modules, SSOP/QFN, USB-C, small SOT packages). We hand-solder connectors, switches, LEDs and buttons. That removes expensive or long-lead parts and JLC extended-part fees. Full self-assembly (stencil + hot plate for everything) is possible but **not the default**: too much effort and risk for now.
4. **Stock first.** Prefer parts the fab stocks (LCSC for JLC; check PCBWay stock) over parts that need global sourcing. **The slowest part to source sets the lead time**, not the part count. J1 (7–10 workdays) set ss_v2's schedule.
5. **Fab is JLCPCB** (decided 2026-12-05). JLC charges a per-unique-part fee for "extended" parts on Economic PCBA (~$1.50–3; basic and preferred-extended parts are free), so partial turnkey and fewer unique parts keep the cost down. LCSC numbers are mandatory on every part.
6. **Standard specs:** 2-layer (4-layer for carrier), 1.6 mm, 1 oz, green, HASL/ENIG as default.

## 6. Copy proven reference circuits

Where no validated block of our own exists, copy a proven one: an Espressif DevKitC schematic, a datasheet's typical application, or Seeed/Waveshare open designs (they use LCSC-stocked parts). `blocks.csv` records each block's **source reference** and whether it is **layout-sensitive**:

- **Not layout-sensitive** (charger, LDO, power path, mux, dividers): copying the schematic is close to copying the proof.
- **Layout-sensitive** (buck converters, USB high-speed, antenna/RF, crystals): copy the **reference layout too** (loop area, keep-outs, pair routing). Otherwise the copy is unproven.
- Licensing: Adafruit/SparkFun designs are CC-BY-SA (attribution plus share-alike if published) and often use parts from Western distributors with longer lead times. Prefer Espressif and Seeed/Waveshare references.

## 7. Verify before ordering

| Check | Impact | Notes |
|---|---|---|
| Generator assertions (`hwlib/checks.py`) | High | Pin rules (★2), MPN present (★1), every net has ≥2 pins |
| Devkit pin-map test | High | ★2 |
| Datasheet pin-by-pin audit | High | Every VERIFY tag cleared. Carrier USB2514B/TPS565208 checked 2026-12-05; value changes listed in `Hardware/Battle_Console/KiCAD/carrier/REMAINING.md` item 3 |
| Breadboard / COTS breakouts | High | Distal front end: buffered mux, FSR + bend sensor + pot on adjacent channels |
| 1:1 paper footprint print | High | Fine-pitch connectors, pin 1, contact side |
| ERC / DRC to zero | Medium | Necessary, not sufficient: they prove internal consistency, not correctness |
| SPICE | Low | Only for genuinely dynamic circuits. DC dividers don't need it (mux R_on ~70 Ω against 200k is 0.035%) |

## 8. Testability and rework

- **NC solder jumpers instead of 0 Ω resistors** for rail isolation and block boundaries: same function, no BOM line, no placement.
- Test pads (1.0–1.5 mm) on rails, ADC nets, mux address lines and strapping pins. One exposed GND pad for probe clips is enough on small boards.
- Route spare GPIOs and unused mux channels to pads.
- Put critical traces on the top layer between two pads before they drop to a via, so they can be cut and patched.
- DNP footprints for optional RC filters (e.g. mux COM → ADC) and alternate pull-up/pull-down values.
- Silkscreen: revision, pin names, rail voltages, jumper functions.
- Diagnostic LEDs: 3V3 present, charge status, one firmware-driven LED.

## 9. Self-test and field diagnostics

Two related jobs that share firmware:

| | Bring-up self-test | Pre-performance diagnostics (`Hardware/Unit_Sensor/upgrades.md`) |
|---|---|---|
| When | First power-on of a newly built board | Each power-on before a show, after core subsystems were proven |
| Checks | Rails, every mux channel against a **loopback adapter** with known resistors, IMU ID register (WHO_AM_I), battery ADC, radio | Battery charge, which units and sub-units are online (IMU, distal array, proximal channel), live readings, cable and connector continuity |
| Output | PASS/FAIL per subsystem over USB serial | Status to the mobile endpoint / ESP dongle |
| Hardware | Loopback distal adapter (fixed resistors on all 16 channels) | Normal transducers |

Shared firmware: one `health` component that probes each subsystem and produces a status record. The self-test prints it; the field mode sends it over ESP-NOW. Location: `Hardware/shared/firmware/components/` (to write).

## 10. Action list

Superseded 2026-12-05 by `roadmap.md`, which tracks the phased plan (decisions, shared library, carrier, Unit Sensor Rev A, verification, order, firmware, bring-up). Tick items off there.
