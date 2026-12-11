"""Pre-order design checks that ERC/DRC can't do (design_principles.md ★1, ★2).

    python3 checks.py                 run every board listed in Hardware/shared/pcb/boards.json
    python3 checks.py carrier         one board

Per board:
  1. ESP32 pin rules: analog nets on ADC1 only, nothing on module-internal pins, USB D+/D- on the right
     GPIOs, and a report of everything attached to strapping pins.
  2. Single-pin nets (a label typo or a forgotten connection).
  3. BOM audit against parts.csv (bom.audit).
  4. Interface contracts (boards.json "interfaces"): header pins carry exactly the contract nets; each host rail
     with a host_net goes through a tier-A jumper with test pads on both sides; with a PCB, the module header is
     on B.Cu and the host socket on F.Cu (pin n over pin n, no mirroring).
  5. Tier-A boundaries: every solder jumper has a test pad on its block side.
  6. JLC: every assembled part has an LCSC number; the extended (feeder-fee) part count is reported.
  7. Unit Sensor bus rules (unit_board_plan.md v2): TLA2528 ADDR only ever sees its own DECAP or GND through a
     resistor (abs max 2.1 V) or the distal port's ADDR_B pin; every TLA2528 input has its series R + cap to GND
     and no CHn port net touches an ADC pin directly; exactly one IMU_INT pull-down, on the board that hosts
     imu_socket; I2C pull-ups only on a board marked "i2c_pullups": true (the hub).
     Contract pins listed under "unconnected" in boards.json must be open; cable contracts want F.Cu on both ends.
  8. Netlist parity (needs kicad-cli; skipped without it): the netlist KiCad itself reads from the .kicad_sch must
     equal the generator's expected.json pin for pin. Catches a label landing on another net's wire, which ERC
     only reports as a warning and which the PCB then inherits (the unit hub's VBAT_SENSE / LDO_VIN short,
     caught 2026-12-06).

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
import interfaces
import parts as PARTS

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
    # ESP32-S3 SuperMini (COTS board on two 1x9 sockets; blocks.SUPERMINI_L/R): socket pin -> GPIO. Only the
    # GPIO3 strap reaches the edge (GPIO0 is the module's BOOT button, 45/46 are back pads).
    'SUPERMINI-L': dict(
        pins=_gpio_map([(1, 43), (2, 44), (3, 1), (4, 2), (5, 3), (6, 4), (7, 5), (8, 6), (9, 7)]),
        adc1=set(range(1, 11)), adc2=set(range(11, 21)),
        strap={3: 'JTAG signal source select'}, internal={}, usb_dn=19, usb_dp=20, warn={}),
    'SUPERMINI-R': dict(
        pins=_gpio_map([(4, 13), (5, 12), (6, 11), (7, 10), (8, 9), (9, 8)]),
        adc1=set(range(1, 11)), adc2=set(range(11, 21)),
        strap={}, internal={}, usb_dn=19, usb_dp=20, warn={}),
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
    seen_analog = set()            # across all modules (a SuperMini is two socket rows)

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

    out += check_interfaces(cfg, netmap, by_net)
    out += check_jumpers(netmap, by_net)
    syms = list(bom.symbols(os.path.join(HW, cfg['schematic']))) if cfg.get('schematic') else []
    out += check_unit_bus(cfg, netmap, by_net, syms)
    if cfg.get('schematic'):
        out += check_netlist(os.path.join(HW, cfg['schematic']), netmap)
        for p in bom.audit(os.path.join(HW, cfg['schematic'])):
            out.append(('BOM', p))
        out += check_jlc(os.path.join(HW, cfg['schematic']))
    return out


def _refs_on(by_net, net, prefix):
    return {rp.split('.')[0] for rp in by_net.get(net, []) if rp.split('.')[0].rstrip('0123456789') == prefix}


def pcb_layers(pcb_path):
    """{ref: layer} from a .kicad_pcb, read as text (no pcbnew needed)."""
    from sexp import parse, find, find1
    tree = parse(open(pcb_path).read())
    out = {}
    for fp in find(tree, 'footprint'):
        ref = next((str(e[2]) for e in find(fp, 'property') if str(e[1]) == 'Reference'), None)
        lay = find1(fp, 'layer')
        if ref and lay:
            out[ref] = str(lay[1])
    return out


def check_interfaces(cfg, netmap, by_net):
    out = []
    layers = None
    if cfg.get('pcb') and os.path.exists(os.path.join(HW, cfg['pcb'])):
        layers = pcb_layers(os.path.join(HW, cfg['pcb']))
    for itf in cfg.get('interfaces', []):
        c = interfaces.load(itf['contract'])
        ref, side = itf['ref'], itf['side']
        nc = itf.get('unconnected', [])
        want = interfaces.host_nets(c, nc) if side == 'host' else interfaces.module_nets(c, nc)
        bad = [f'pin {pin}: {netmap.get(f"{ref}.{pin}")!r} (contract {net!r})' for pin, net in want.items()
               if netmap.get(f'{ref}.{pin}') != net]
        extra = [k for k in netmap if k.startswith(ref + '.') and k.split('.', 1)[1] not in want
                 and k.split('.', 1)[1] != 'MP']
        tag = f'{ref} = {itf["contract"]} {side}'
        if nc:
            out.append(('INFO', f'{tag}: pins {", ".join(map(str, nc))} left unconnected (boards.json)'))
        if bad or extra:
            out.append(('ERROR', f'{tag}: pinout differs from the contract: ' + '; '.join(bad + [f'{x} not in contract' for x in extra])))
        else:
            out.append(('OK', f'{tag}: {len(want)} pins match the contract'))
        if side == 'host':
            for p in c['pins']:
                hn = p.get('host_net')
                if p['kind'] != 'rail' or not hn:
                    continue
                jp = _refs_on(by_net, hn, 'JP') & _refs_on(by_net, p['net'], 'JP')
                if not jp:
                    out.append(('ERROR', f'{tag}: rail {p["net"]} -> {hn} has no tier-A jumper'))
                for n in (p['net'], hn):
                    if not _refs_on(by_net, n, 'TP'):
                        out.append(('ERROR', f'{tag}: boundary rail {n} has no test pad'))
        if layers is not None:
            want_layer = 'F.Cu' if (side == 'host' or interfaces.is_cable(c)) else 'B.Cu'
            got = layers.get(ref)
            if got != want_layer:
                why = 'cable end' if interfaces.is_cable(c) else 'header mating, no mirroring'
                out.append(('ERROR', f'{tag}: footprint on {got}, must be {want_layer} ({why})'))
    return out


TLA2528_PINS = dict(decap='8', addr='11', ain=['15', '16', '1', '2', '3', '4', '5', '6'])


def _two_terminal(netmap, prefix, dnp):
    """{ref: (net1, net2)} for fitted R / C parts."""
    out = {}
    for k, v in netmap.items():
        ref, pin = k.split('.', 1)
        if ref.rstrip('0123456789') == prefix and pin in ('1', '2') and ref not in dnp:
            out.setdefault(ref, [None, None])[int(pin) - 1] = v
    return {r: tuple(n) for r, n in out.items()}


def check_unit_bus(cfg, netmap, by_net, syms):
    out = []
    dnp = {f['Reference'] for f in syms if f.get('dnp')}
    res = _two_terminal(netmap, 'R', dnp)
    cap = _two_terminal(netmap, 'C', dnp)
    distal = {i['ref'] for i in cfg.get('interfaces', []) if i['contract'] == 'distal_port'}
    adcs = sorted(f['Reference'] for f in syms if f.get('lib_id') == 'hwlib:TLA2528')
    for u in adcs:
        decap = netmap.get(f'{u}.{TLA2528_PINS["decap"]}')
        addr = netmap.get(f'{u}.{TLA2528_PINS["addr"]}')
        if not addr:
            out.append(('INFO', f'{u}: ADDR open -> 0x10'))
        elif addr == decap:
            out.append(('OK', f'{u}: ADDR tied to its DECAP -> 0x17'))
        else:
            bad = []
            for rp in by_net[addr]:
                ref, pin = rp.split('.', 1)
                if ref == u:
                    continue
                if ref in res:
                    other = res[ref][1] if res[ref][0] == addr else res[ref][0]
                    if other not in ('GND', decap):
                        bad.append(f'{ref} to {other}')
                elif ref in distal and pin == '24':
                    continue
                elif ref.rstrip('0123456789') == 'TP':
                    continue
                else:
                    bad.append(rp)
            if bad:
                out.append(('ERROR', f'{u}: ADDR net {addr} reaches {", ".join(bad)} (abs max 2.1 V: only a resistor '
                                     f'to GND / its DECAP, or the distal ADDR_B pin)'))
            else:
                out.append(('OK', f'{u}: ADDR {addr} only sees GND/DECAP resistors or the distal ADDR_B pin'))
        for i, pin in enumerate(TLA2528_PINS['ain']):
            n = netmap.get(f'{u}.{pin}')
            if not n or n == 'GND':
                continue
            if n.startswith('CH') and n[2:].isdigit():
                out.append(('ERROR', f'{u} AIN{i} = {n}: port net straight onto the ADC pin, no input RC'))
                continue
            rs = [r for r, ab in res.items() if n in ab and any(x and x.startswith('CH') for x in ab)]
            cs = [c for c, ab in cap.items() if n in ab and 'GND' in ab]
            if not rs or not cs:
                out.append(('ERROR', f'{u} AIN{i} = {n}: missing input RC (series R from a CHn net: {rs or "none"}, '
                                     f'cap to GND: {cs or "none"})'))
    if adcs:
        out.append(('OK', f'TLA2528 input RC checked on {", ".join(adcs)}'))

    # adapter ID (distal_port module side): ADDR_B is the pod's ADC B ADDR pin (abs max 2.1 V). It may only see
    # header pin 24 and at most one fitted resistor to GND, whose value sets the adapter ID (open = 0x10)
    ids = {'11k': '0x11', '33k': '0x12', '100k': '0x13'}
    for i in cfg.get('interfaces', []):
        if i['contract'] != 'distal_port' or i['side'] != 'module':
            continue
        addr = netmap.get(f'{i["ref"]}.24')
        rid, bad = [], []
        for rp in by_net.get(addr, []) if addr else []:
            ref, pin = rp.split('.', 1)
            if ref == i['ref']:
                continue
            if ref in res and set(res[ref]) == {addr, 'GND'}:
                rid.append(ref)
            elif ref in dnp or ref.rstrip('0123456789') == 'TP':
                continue
            else:
                bad.append(rp)
        vals = {f['Reference']: f.get('Value', '') for f in syms}
        got = vals.get(rid[0], '').split()[0] if len(rid) == 1 else None
        want = cfg.get('adapter_id')
        if bad or len(rid) > 1:
            out.append(('ERROR', f'{i["ref"]} ADDR_B reaches {", ".join(bad + rid[1:])}: only one ID resistor to GND '
                                 f'(abs max 2.1 V at the pod ADC)'))
        elif want and (got or 'open') != want:
            out.append(('ERROR', f'adapter ID resistor {rid[0] if rid else "none"} = {got or "open"}, '
                                 f'boards.json adapter_id = {want}'))
        elif got and got not in ids:
            out.append(('ERROR', f'adapter ID resistor {rid[0]} = {got}: not an ID value ({", ".join(ids)})'))
        else:
            out.append(('OK', f'adapter ID {rid[0] + " = " + got if got else "open"} -> ADC B at '
                              f'{ids.get(got, "0x10")}'))

    if 'IMU_INT' in by_net:
        pd = [r for r, ab in res.items() if set(ab) == {'IMU_INT', 'GND'}]
        hosts_imu = any(i['contract'] == 'imu_socket' and i['side'] == 'host' for i in cfg.get('interfaces', []))
        want = 1 if hosts_imu else 0
        if len(pd) != want:
            out.append(('ERROR', f'IMU_INT pull-downs: {pd or "none"}; want {want} on this board '
                                 f'(exactly one per system, on the board hosting imu_socket)'))
        elif pd:
            out.append(('OK', f'IMU_INT pull-down {pd[0]}'))

    rails = {n for n in by_net if n.startswith('+') or n.endswith('3V3')}
    pu = [r for r, ab in res.items() if ({'SDA', 'SCL'} & set(ab)) and (set(ab) & rails)]
    if pu and not cfg.get('i2c_pullups'):
        out.append(('ERROR', f'I2C pull-ups {", ".join(sorted(pu))} on a board not marked "i2c_pullups" (hub only)'))
    elif cfg.get('i2c_pullups'):
        out.append(('OK' if len(pu) == 2 else 'ERROR', f'I2C pull-ups on the bus master: {", ".join(sorted(pu)) or "none"}'))
    return out


def kicad_netlist(sch):
    """{ref.pin: net} as KiCad reads the schematic (kicad-cli), or None if kicad-cli isn't installed."""
    import shutil, subprocess, tempfile
    from sexp import parse, find, find1
    if not shutil.which('kicad-cli'):
        return None
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, 'n.net')
        subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', out, sch],
                       capture_output=True)
        tree = parse(open(out).read())
    got = {}
    for net in find(find1(tree, 'nets') or [], 'net'):
        name = str(find1(net, 'name')[1]).lstrip('/')
        if name.startswith('unconnected-'):
            continue
        for node in find(net, 'node'):
            got[f"{find1(node, 'ref')[1]}.{find1(node, 'pin')[1]}"] = name
    return got


def check_netlist(sch, netmap):
    got = kicad_netlist(sch)
    if got is None:
        return [('INFO', 'netlist parity skipped (no kicad-cli)')]
    want = {k: v for k, v in netmap.items() if v}
    bad = [f'{k}: KiCad {got.get(k)!r}, generator {v!r}' for k, v in sorted(want.items()) if got.get(k) != v]
    bad += [f'{k}: KiCad {v!r}, generator open' for k, v in sorted(got.items())
            if k not in want and not k.startswith('#')]
    if bad:
        return [('ERROR', f'schematic netlist differs from the generator ({len(bad)}): ' + '; '.join(bad[:8]))]
    return [('OK', f'netlist parity: {len(want)} pins as generated')]


def check_jumpers(netmap, by_net):
    out = []
    jps = sorted({k.split('.')[0] for k in netmap if k.split('.')[0].rstrip('0123456789') == 'JP'})
    sel = [jp for jp in jps if f'{jp}.3' in netmap]          # 3-pad selectors (e.g. the pod IMU INT select)
    for jp in sel:
        out.append(('INFO', f'{jp}: selector jumper, common {netmap.get(jp + ".2")} = '
                            f'{netmap.get(jp + ".1")} (bridged) or {netmap.get(jp + ".3")}'))
    jps = [jp for jp in jps if jp not in sel]
    for jp in jps:
        inner = netmap.get(f'{jp}.2')
        if inner and not _refs_on(by_net, inner, 'TP'):
            out.append(('WARN', f'{jp}: tier-A jumper with no test pad on its block side ({inner})'))
    if jps:
        out.append(('INFO', f'{len(jps)} tier-A jumpers'))
    return out


def check_jlc(sch_path):
    """Every SMT-assembled part needs an LCSC number; count unique extended parts (JLC feeder fee)."""
    lib = PARTS.load()
    out, ext, hand = [], set(), set()
    for f in bom.symbols(sch_path):
        hit = PARTS.match(lib, f.get('Value', ''), f.get('Footprint', ''), f.get('MPN', ''))
        if hit is None:
            continue
        if f.get('dnp'):
            continue
        if hit.get('assembly') == 'hand':
            hand.add(hit['key'])
            continue
        if not hit['lcsc']:
            out.append(('ERROR', f'{f["Reference"]}: {hit["key"]} is SMT-assembled but has no LCSC number'))
        if hit.get('jlc_class') not in ('basic', 'preferred'):
            ext.add(hit['key'])
    out.append(('INFO', f'JLC extended parts (feeder fee each): {len(ext)}: {", ".join(sorted(ext))}'))
    if hand:
        out.append(('INFO', f'hand-solder (not assembled): {", ".join(sorted(hand))}'))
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
