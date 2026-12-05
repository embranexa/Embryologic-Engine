# Shared PCB library

Principles behind this folder: `../docs/design_principles.md` (★1 part numbers, ★2 pin rules, ★3 reuse, ★4 partitioning).

| File | What it is |
|---|---|
| `parts.csv` | Approved parts: one row per part with KiCad symbol, footprint, MPN, LCSC, status, last known price, boards that use it. **Every part on every board must resolve here.** |
| `blocks.csv` | Circuit block registry: source reference, layout sensitivity, validation status, risk, replacement path, interface, parts. Block ids match the functions in `hwlib/blocks.py`. |
| `boards.json` | Boards to check: schematic, netlist, ESP modules, analog nets. |
| `hwlib/sexp.py` | KiCad S-expression reader/writer used by all generators |
| `hwlib/parts.py` | `parts.csv` loader / lookup |
| `hwlib/blocks.py` | Shared blocks (`Emitter`, `usb_c`, `lipo_charger_mcp73831`, `power_path`, `ldo_ap2112k`, `battery_divider`, `esp32_c3_wroom02_core`, `esp32_s3_wroom1_core`, `status_led`) |
| `hwlib/checks.py` | Pre-order checks: ESP32 pin rules (ADC1/ADC2, strapping pins, module-internal pins, USB polarity), single-pin nets, BOM audit |
| `hwlib/bom.py` | BOM straight from a `.kicad_sch`, plus `--audit` against `parts.csv` |
| `hwlib/test_blocks.py` | Proves each block reproduces its source board pin for pin |

## Commands (run from `hwlib/`)

```bash
python3 checks.py                       # all boards in boards.json: pin rules + BOM audit; exit 1 on ERROR
python3 checks.py carrier               # one board
python3 bom.py ../../../Battle_Console/KiCAD/carrier/carrier.kicad_sch --audit   # BOM detail
python3 test_blocks.py                  # blocks still match ss_v2 / carrier
```

Run `checks.py` after every regen and before every order.

## Status meanings

- **parts.csv:** `approved` (use it), `candidate` (proposed, unverified; `Emitter` refuses it), `replace` (works, but too expensive or long-lead), `verify` (part or its support values unconfirmed).
- **blocks.csv:** `planned` (not designed yet), `unproven` (designed, not yet working on real hardware), `verify` (open datasheet questions), `validated` (works on real hardware; safe to reuse).

## Using blocks in a generator

```python
_d = os.path.dirname(os.path.abspath(__file__))   # walk up to Hardware/shared/pcb/hwlib
while not os.path.isdir(os.path.join(_d, 'shared', 'pcb', 'hwlib')) and os.path.dirname(_d) != _d: _d = os.path.dirname(_d)
sys.path.insert(0, os.path.join(_d, 'shared', 'pcb', 'hwlib'))
import blocks as B

P = []
e = B.Emitter(P)                                   # same dict format as the existing generators' P list
B.usb_c(e, dict(j='J1', r_cc1='R1', r_cc2='R2', esd='U1'), 'usb')
B.esp32_s3_wroom1_core(e, dict(u='U2', ...), 'mcu', pins={'4': 'SENSE'})
e.R('R10', '10k', 'NET_A', 'GND', 'why this resistor exists', 'mcu')   # -> parts.csv key R_10k_0603
```

Pass refs explicitly so they stay stable across regenerations (the PCB stays linked). Emitted parts also carry `lcsc` and `dnp`. Write `lcsc` into an `LCSC` symbol field so it reaches the BOM export.

## Not yet done

- LCSC numbers: all blank. The audit lists each missing one.
- ss_v2 and carrier generators still define parts inline. ss_v2 is frozen (at fab). The carrier can move to blocks; `test_blocks.py` shows the blocks already match it.
- ESP32-S3-MINI-1 pin table in `checks.py` (needed before the unit board schematic).
