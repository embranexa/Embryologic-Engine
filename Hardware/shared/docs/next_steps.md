# Hardware: Next Steps

2026-12-04. Open actions after the restructure and shared-library setup. Background: `design_principles.md` (★ = priority principle). Tick items off here as they're done.

## Shared library (`Hardware/shared/pcb/`)

- [ ] **Look up LCSC numbers for every `parts.csv` row** (★1). All are blank. `python3 hwlib/bom.py <sch> --audit` lists each one (NO_LCSC). Confirm stock and basic/extended class while at it.
- [ ] **Fill in the blank MPNs** (★1): 0603 LEDs (all colors), the 1206/1210 carrier capacitors (10uF 25V, 22uF 10V, 47uF 10V), and the 1x06 expansion header.
- [ ] **Replace the expensive / long-lead lines** (★1), each flagged `replace` in `parts.csv`:
  - [ ] TE 2-84952-0 FPC → an LCSC-stocked 1.0 mm 20P bottom-contact ZIF (check footprint and contact side)
  - [ ] C&K PCM12SMTR → MSK12C02-class (needs a new footprint)
  - [ ] ROHM LEDs → generic 0603 (consider one color)
  - [ ] B5819W → a pinned cheap maker's MPN
- [ ] **Add the ESP32-S3-MINI-1 pin table to `hwlib/checks.py` `MODULES`** (★2), from the Espressif datasheet, and check it against the KiCad symbol. Then approve `U_ESP32-S3-MINI-1` in `parts.csv`. Needed before the unit board schematic.
- [ ] **Have generators write an `LCSC` symbol field** so it reaches the PCBWay BOM export.

## Battle Console carrier

- [ ] **Clear the datasheet VERIFY items** (`Battle_Console/KiCAD/carrier/REMAINING.md` item 3): USB2514B straps / RBIAS / VBUS_DET / crystal, TPS565208 feedback / inductor / caps. Put the PDFs in the repo first.
- [ ] **Move the carrier generator onto `hwlib/blocks.py`** (★3). `test_blocks.py` already shows the blocks match the host USB-C + ESP32-S3 sections.
- [ ] **Split the carrier into backplane (+ ESP32) / power / hub sub-boards** (★4): separate projects or KiKit panel regions, NC solder jumpers at each boundary, standard pin-outs. COTS buck module pads on the power block.
- [ ] Fix the two via spacing errors and tune USB length matching (REMAINING.md items 1–2), after the split.

## Unit Sensor

- [ ] Bring up ss_v2 when it arrives: power path, charger, insole front end. Update `blocks.csv` status to `validated` for what works.
- [ ] Breadboard the distal front end (buffered mux, FSR + bend sensor + pot on adjacent channels). Choose the op-amp and load switch.
- [ ] Plan rev A as a modular validation board (★4), with the same pin-out as the wearable rev B.
- [ ] Write the unit board generator from `hwlib/blocks.py` and add it to `boards.json`.

## Ordering

- [ ] Find out what the ~$57 outside the PCBWay quote was (shipping / duties / fees).
- [ ] Quote the next order at quantity 2 / 5 / 10, partial turnkey, batched (carrier blocks + unit boards + adapters in one shipment), at PCBWay and JLC.

## Firmware

- [ ] Reinstall the ESP-IDF Python environment (`~/esp/esp-idf/install.sh`; `idf5.5_py3.14_env` is missing), then build `Step_Sensor/firmware` once to confirm it finds the shared components (`EXTRA_COMPONENT_DIRS`).
- [ ] Write the shared `health` component (bring-up self-test + pre-show diagnostics) and the loopback distal adapter (design_principles.md §9).

## Housekeeping

- [ ] Recreate `Battle_Console/.venv`: its `activate` script still points at the old path (`.venv/bin/python` still works).
- [ ] Fix `Battle_Console/chassis/build_lower.py`: it imports from `level1/`, which now lives in `legacy/` (broken before the restructure).
- [ ] Decide whether `Step_Sensor/firmware/CMakeLists.txt` should stay gitignored: it now holds the shared-component path, which is lost if it isn't tracked.
