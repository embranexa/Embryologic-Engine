"""Pre-order design checks that ERC/DRC can't do (design_principles.md ★1, ★2).

    python3 checks.py                 run every board listed in Hardware/shared/pcb/boards.json
    python3 checks.py ss_v2           one board

Per board:
  1. ESP32 pin rules: analog nets on ADC1 only, nothing on module-internal pins, USB D+/D- on the right
     GPIOs, and a report of everything attached to strapping pins.
  2. Single-pin nets (a label typo or a forgotten connection).
  3. BOM audit against parts.csv (bom.audit).

Input is the generator's <board>.kicad_sch.expected.json (ref.pin -> net), so it runs without KiCad.
Exit 1 if any ERROR. WARN/INFO lines are for review.

Pin tables are typed in from the Espressif module datasheets. A module that isn't in MODULES can't be
checked: add its table first, from the datasheet, and check it against the KiCad symbol.
"""
import json, os, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bom

HW = os.path.normpath(os.path.join(HERE, '..', '..', '..'))      # Hardware/
BOARDS = os.path.join(HERE, '..', 'boards.json')


def _gpio_map(pairs):
    return {str(p): g for p, g in pairs}

MODULES = {
    # ESP32-C3-WROOM-02 (datasheet pin table). pin -> GPIO number; non-GPIO pins omitted.
    'ESP32-C3-WROOM-02': dict(
        pins=_gpio_map([(3, 4), (4, 5), (5, 6), (6, 7), (7, 8), (8, 9), (10, 10), (11, 20), (12, 21),
                        (13, 18), (14, 19), (15, 3), (16, 2), (17, 1), (18, 0)]),
        adc1={0, 1, 2, 3, 4}, adc2={5},
        strap={2: 'must be high at boot', 8: 'must be high for download boot', 9: 'BOOT: low = download mode'},
        internal={},
        usb_dn=18, usb_dp=19,
        warn={0: 'XTAL_32K_P (fine as GPIO unless an external 32 kHz crystal is used)',
              1: 'XTAL_32K_N (fine as GPIO unless an external 32 kHz crystal is used)'}),
    # ESP32-S3-WROOM-1 (datasheet pin table).
    'ESP32-S3-WROOM-1': dict(
        pins=_gpio_map([(4, 4), (5, 5), (6, 6), (7, 7), (8, 15), (9, 16), (10, 17), (11, 18), (12, 8),
                        (13, 19), (14, 20), (15, 3), (16, 46), (17, 9), (18, 10), (19, 11), (20, 12),
                        (21, 13), (22, 14), (23, 21), (24, 47), (25, 48), (26, 45), (27, 0), (28, 35),
                        (29, 36), (30, 37), (31, 38), (32, 39), (33, 40), (34, 41), (35, 42), (36, 44),
                        (37, 43), (38, 2), (39, 1)]),
        adc1=set(range(1, 11)), adc2=set(range(11, 21)),
        strap={0: 'BOOT: low = download mode', 3: 'JTAG signal source select',
               45: 'VDD_SPI voltage select: must match the flash', 46: 'boot mode / ROM log: keep low or floating'},
        # Octal-PSRAM variants (…R8, …R16V) use GPIO35-37 internally. Set variant_octal_psram in boards.json.
        internal_octal={35: 'octal PSRAM', 36: 'octal PSRAM', 37: 'octal PSRAM'},
        internal={},
        usb_dn=19, usb_dp=20,
        warn={39: 'JTAG MTCK by default', 40: 'JTAG MTDO by default', 41: 'JTAG MTDI by default',
              42: 'JTAG MTMS by default'}),
    # ESP32-S3-MINI-1 (datasheet v1.7, Table 3-1). Checked against KiCad RF_Module:ESP32-S3-MINI-1: all 65
    # pins match (pins 23/24 are named USB_D-/USB_D+ there). GND = 1, 2, 42, 43, 46-65; 3V3 = 3; EN = 45.
    'ESP32-S3-MINI-1': dict(
        pins=_gpio_map([(4, 0), (5, 1), (6, 2), (7, 3), (8, 4), (9, 5), (10, 6), (11, 7), (12, 8), (13, 9),
                        (14, 10), (15, 11), (16, 12), (17, 13), (18, 14), (19, 15), (20, 16), (21, 17),
                        (22, 18), (23, 19), (24, 20), (25, 21), (26, 26), (27, 47), (28, 33), (29, 34),
                        (30, 48), (31, 35), (32, 36), (33, 37), (34, 38), (35, 39), (36, 40), (37, 41),
                        (38, 42), (39, 43), (40, 44), (41, 45), (44, 46)]),
        adc1=set(range(1, 11)), adc2=set(range(11, 21)),
        strap={0: 'BOOT: low = download mode', 3: 'JTAG signal source select',
               45: 'VDD_SPI voltage select: must match the flash', 46: 'boot mode / ROM log: keep low or floating'},
        # -N4R2 (quad PSRAM) uses GPIO26 as PSRAM CS (Table 3-1 note b). Set variant_quad_psram in boards.json.
        internal_quad_psram={26: 'PSRAM CS on -N4R2'},
        internal={},
        usb_dn=19, usb_dp=20,
        warn={39: 'JTAG MTCK by default', 40: 'JTAG MTDO by default', 41: 'JTAG MTDI by default',
              42: 'JTAG MTMS by default'}),
}

PASSIVE_OK_ON_STRAP = ('R', 'SW', 'C', 'TP')     # pull resistors, BOOT button, RC delay, test pad


def load_boards():
    with open(BOARDS) as fh:
        return json.load(fh)


def check_board(name, cfg):
    out = []   # (level, msg)
    netmap = json.load(open(os.path.join(HW, cfg['netlist'])))
    by_net = defaultdict(list)
    for refpin, net in netmap.items():
        if net:
            by_net[net].append(refpin)
    analog = set(cfg.get('analog_nets', []))

    for ref, mod_name in cfg.get('modules', {}).items():
        mod = MODULES.get(mod_name)
        if mod is None:
            out.append(('ERROR', f'{ref}: no pin table for module {mod_name}: add it to MODULES first'))
            continue
        internal = dict(mod['internal'])
        if cfg.get('variant_octal_psram'):
            internal.update(mod.get('internal_octal', {}))
        if cfg.get('variant_quad_psram'):
            internal.update(mod.get('internal_quad_psram', {}))
        seen_analog = set()
        for pin, g in sorted(mod['pins'].items(), key=lambda kv: kv[1]):
            net = netmap.get(f'{ref}.{pin}')
            if not net:
                continue
            others = [rp for rp in by_net[net] if not rp.startswith(ref + '.')]
            tag = f'{ref} pin {pin} (GPIO{g}) = {net}'
            if g in internal:
                out.append(('ERROR', f'{tag}: pin used inside the module ({internal[g]})'))
            if net in analog:
                seen_analog.add(net)
                if g in mod['adc2']:
                    out.append(('ERROR', f'{tag}: analog net on ADC2, unusable while Wi-Fi/ESP-NOW runs'))
                elif g not in mod['adc1']:
                    out.append(('ERROR', f'{tag}: analog net on a pin with no ADC'))
                else:
                    out.append(('OK', f'{tag}: ADC1'))
            if g in mod['strap']:
                bad = [rp for rp in others if not rp.split('.')[0].rstrip('0123456789').startswith(PASSIVE_OK_ON_STRAP)]
                lvl = 'WARN' if bad else 'INFO'
                out.append((lvl, f'{tag}: strapping pin ({mod["strap"][g]}); attached: {", ".join(others) or "nothing"}'
                                 + (f'; review non-passive load {", ".join(bad)}' if bad else '')))
            if g in mod.get('warn', {}):
                out.append(('WARN', f'{tag}: {mod["warn"][g]}'))
            up = net.upper()
            if any(s in up for s in ('_DP', 'D+', '_DN', 'D-')) and ('USB' in up or 'ESP_D' in up or up.endswith(('_DP', '_DN'))):
                want = mod['usb_dp'] if ('_DP' in up or 'D+' in up) else mod['usb_dn']
                if g != want:
                    out.append(('ERROR', f'{tag}: USB net on GPIO{g}, expected GPIO{want}'))
                else:
                    out.append(('OK', f'{tag}: USB polarity'))
        for net in analog - seen_analog:
            out.append(('ERROR', f'analog net {net} not found on any checked module pin'))

    nc_ok = set(cfg.get('single_pin_ok', []))
    for net, rps in sorted(by_net.items()):
        if len(rps) == 1 and net not in nc_ok:
            out.append(('WARN', f'net {net} has only one pin ({rps[0]})'))

    if cfg.get('schematic'):
        for p in bom.audit(os.path.join(HW, cfg['schematic'])):
            out.append(('BOM', p))
    return out


def main(argv):
    boards = load_boards()
    names = argv or list(boards)
    errors = 0
    for n in names:
        res = check_board(n, boards[n])
        counts = defaultdict(int)
        print(f'=== {n}')
        for lvl, msg in res:
            counts[lvl] += 1
            if lvl != 'BOM':
                print(f'  {lvl:<5} {msg}')
        bomlines = [m for l, m in res if l == 'BOM']
        if bomlines:
            kinds = defaultdict(int)
            for m in bomlines:
                kinds[m.split()[0]] += 1
            print('  BOM   ' + ', '.join(f'{k} x{v}' for k, v in sorted(kinds.items()))
                  + '   (python3 bom.py <sch> --audit for detail)')
        errors += counts['ERROR']
        print(f'  -> {counts["ERROR"]} error(s), {counts["WARN"]} warning(s)')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
