# Phase 4 verification gate

Run 2026-12-05 on the generated boards (commit 27c71a9). Re-run after any KiCad edit, from `Hardware/`:

```
/usr/bin/python3 shared/pcb/hwlib/checks.py            # every board in boards.json
python3 shared/pcb/hwlib/bom.py <board>.kicad_sch --audit
```

## Automated results

| Board | checks.py | ERC | DRC errors | Unconnected | Parity | DRC warnings | BOM audit | Single-pin nets |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Carrier backplane | 0 / 0 | 0 | 0 | 0 | 0 | 38 silk, 2 hole-to-hole | SW_PCM12 `replace` | none |
| Hub module | 0 / 0 | 0 | 0 | 0 | 0 | 2 hole-to-hole | clean | none |
| Unit host | 0 / 0 | 0 | 0 | 0 | 0 | 13 silk, 1 hole-to-hole | SW_PCM12 `replace` | none |
| Unit power | 0 / 0 | 0 | 0 | 0 | 0 | — | clean | none |
| Unit front end | 0 / 0 | 0 | 0 | 0 | 0 | 4 silk / text height | clean | none |
| Loopback | 0 / 0 | 0 | 0 | 0 | 0 | 2 silk / text height | clean | none |
| Dorsal pod | 0 / 0 | 2 warnings (SA0 tied to GND beside a PWR_FLAG) | 0 | 0 | 0 | — | clean | none |

`checks.py` covers:
- ESP32 rules: ADC1 only for analog, no module-internal pins, USB polarity, strapping pins;
- interface contracts: pin by pin, rail jumpers plus test pads, header side;
- tier-A jumpers;
- JLC LCSC presence, extended count and hand-solder list.

`ss_v2` has 1 warning (GPIO1 is XTAL_32K_N), but it's never printed.

**VERIFY tags:** one is left, the hub crystal CL (12 pF assumed; Yangxing X322524MSB4SI datasheet still missing).

## Review checklist

Items marked ✓ were checked against the netlists. The rest need you, in KiCad or on paper.

**Power-on state of enables and straps**
- ✓ ESP EN: RC on both boards. GPIO0 has a pull-up plus the BOOT button. GPIO3/45/46 are unloaded (`checks.py`).
- ✓ Unit `SNS_EN`: 100k gate pull-up, so `3V3_SNS` stays off through boot.
- ✓ Unit `LDO_EN`: driven by the power switch (VSYS or GND), never floating.
- ✓ `IMU_INT` 10k pull-down, so the LSM6DSO32 doesn't latch I3C-only.
- ✓ `IR_GATE`: gate pull-down (the driver is DNP anyway).
- ✓ Hub `RESET_N`: RC on the module plus a header pin from the backplane.

**Polarity**
- ✓ Barrel jacks (PJ-102AH): pin 1 (centre) is +12V. The input runs through the SMBJ12A, cathode on +12V.
- ✓ PH-2: pin 1 is +BATT. **Check your LiPo lead against it before plugging in**: PH-lead polarity isn't standardised between vendors.
- ☐ Silkscreen + marks on the battery and barrel connectors.

**Connector pin 1 and mating**
- ✓ Module headers sit on B.Cu over the host sockets on F.Cu, and pad positions are verified pin by pin (`mating()`): hub module on J12, power on J3, front end on J4.
- ☐ FPC (front end J2, loopback J1): contact side and pin 1 vs datasheet section A-A.
- ☐ GH-6 cable 1:1; FFC pin n to pin n.
- ☐ 1:1 paper print: GH, PH, USB-C, 2.54 mm headers, ESP module (the FPC print is waived).

**JLC (needs the upload)**
- ☐ DFM check.
- ☐ Assembly preview: rotation, polarity and pin 1 of every placed part. `jlc.py` flags these footprints as unchecked:
  - MINI-1;
  - GH-2 and GH-6;
  - HRO USB-C;
  - XUNPU FPC;
  - LGA-14;
  - PowerDI3333-8;
  - SRP7028A;
  - XKB U231;
  - the 3225 crystal.
- ☐ Stock at the order quantity, LSM6DSO32 especially (12 in stock in Oct 2026).
- ☐ Accept the extended-part count (feeder fees).
