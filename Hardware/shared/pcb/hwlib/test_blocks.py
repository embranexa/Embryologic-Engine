"""Prove each shared block reproduces the board it was lifted from, pin for pin.

    python3 test_blocks.py

Rebuilds blocks with the original boards' refs/nets and compares every emitted part against that board's
generated netlist (<sch>.expected.json) and schematic fields (value, footprint, symbol). If a block is
edited, this shows exactly where it now differs from the proven board.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blocks as B, bom
from checks import HW


def compare(name, emitted, sch, netlist):
    exp = json.load(open(os.path.join(HW, netlist)))
    fields = {f['Reference']: f for f in bom.symbols(os.path.join(HW, sch))}
    bad = []
    for p in emitted:
        ref = p['ref']
        if ref not in fields:
            bad.append(f'{ref}: not on board'); continue
        f = fields[ref]
        for what, mine, theirs in [('value', p['value'], f.get('Value')), ('footprint', p['fp'], f.get('Footprint')),
                                   ('symbol', f"{p['lib']}:{p['sym']}", f.get('lib_id'))]:
            if mine != theirs:
                bad.append(f'{ref}: {what} {mine!r} != board {theirs!r}')
        mine_pins = {k: v for k, v in p['nets'].items() if v}
        board_pins = {k.split('.', 1)[1]: v for k, v in exp.items() if k.split('.', 1)[0] == ref and v}
        for pin in sorted(set(mine_pins) | set(board_pins)):
            if mine_pins.get(pin) != board_pins.get(pin):
                bad.append(f'{ref}.{pin}: block {mine_pins.get(pin)!r} != board {board_pins.get(pin)!r}')
    print(f'{name}: {len(emitted)} parts, ' + ('MATCH' if not bad else f'{len(bad)} MISMATCH'))
    for b in bad:
        print('   ', b)
    return not bad


def ss_v2():
    e = B.Emitter()
    B.usb_c(e, dict(j='J2', r_cc1='R2', r_cc2='R3', esd='U5'), 'usb')
    B.lipo_charger_mcp73831(e, dict(u='U3', r_prog='R4', c_in='C1', c_out='C2', r_led='R5', d_led='D2'), 'usb')
    B.power_path(e, dict(d='D1', q='Q1', r_gate='R6'), 'pwr')
    B.ldo_ap2112k(e, dict(c_in='C3', sw='SW1', u='U4', c_out='C4'), 'pwr')
    B.battery_divider(e, dict(r_top='R7', r_bot='R8', c='C5'), 'bat')
    B.esp32_c3_wroom02_core(e, dict(u='U2', c_bulk='C6', c_dec='C7', r_en='R12', c_en='C8', r_boot='R11',
                                    r_io2='R9', r_io8='R10', sw_reset='SW3', sw_boot='SW2'), 'mcu',
                            pins={'15': 'SENSE', '3': 'VBAT_SENSE', '4': 'MUX_S0', '5': 'MUX_S1', '6': 'MUX_S2',
                                  '10': 'MUX_S3', '17': 'LED_TX', '11': 'U0RXD', '12': 'U0TXD'})
    B.status_led(e, 'R13', 'D3', 'BLUE', 'LED_TX', 'GND', 'TX_LED_A', '1k', 'Packet-sent indicator', 'mcu')
    B.status_led(e, 'R14', 'D4', 'GREEN', '+3V3', 'GND', 'PWR_LED_A', '4.7k', 'Power indicator', 'mcu')
    return compare('ss_v2 power + USB + MCU blocks', e.P, 'shared/pcb/reference/ss_v2/ss_v2.kicad_sch',
                   'shared/pcb/reference/ss_v2/ss_v2.kicad_sch.expected.json')


def carrier():
    e = B.Emitter()
    B.usb_c(e, dict(j='J4', r_cc1='R8', r_cc2='R9', esd='U3'), 'host', vbus='HOST_VBUS', dp='HOST_DP',
            dn='HOST_DN', value='HOST USB-C', role='device')
    B.esp32_s3_wroom1_core(e, dict(u='U12', c_bulk='C70', c_dec='C71', r_en='R70', c_en='C72', r_boot='R71',
                                   sw_reset='SW2', sw_boot='SW3'), 'mcu',
                           pins={'4': 'EXP_IO4', '5': 'EXP_IO5', '24': 'LED_A', '25': 'LED_B',
                                 '36': 'U0RXD', '37': 'U0TXD'})
    B.status_led(e, 'R72', 'D5', 'BLUE', 'LED_A', 'GND', 'LEDA_A', '1k', 'ESP-NOW packet received', 'mcu')
    B.status_led(e, 'R73', 'D6', 'YELLOW', 'LED_B', 'GND', 'LEDB_A', '1k', 'Link lost / error', 'mcu')
    B.status_led(e, 'R74', 'D7', 'GREEN', '+3V3', 'GND', 'LED33_A', '1k', '+3V3 present', 'mcu')
    return compare('carrier host USB + ESP32-S3 blocks', e.P, 'Battle_Console/KiCAD/archive_carrier/archive_rev0/carrier.kicad_sch',
                   'Battle_Console/KiCAD/archive_carrier/archive_rev0/carrier.kicad_sch.expected.json')


def mini1():
    """No board uses the MINI-1 core yet, so check it against the KiCad symbol and the checks.py pin rules."""
    import re
    from checks import MODULES
    e = B.Emitter()
    B.esp32_s3_mini1_core(e, dict(u='U1', c_bulk='C1', c_dec='C2', r_en='R1', c_en='C3', r_boot='R2',
                                  sw_reset='SW1', sw_boot='SW2'), 'mcu', pins={'5': 'DISTAL_ADC'})
    u = e.P[0]
    sym = open('/usr/share/kicad/symbols/RF_Module.kicad_sym').read()
    i = sym.index('(symbol "ESP32-S3-MINI-1"')
    blk = sym[i:sym.find('\n\t(symbol "', i + 10)]
    names = dict((num, n) for n, num in re.findall(r'\(pin \w+ \w+.*?\(name "([^"]*)".*?\(number "([^"]*)"', blk, re.S))
    mod = MODULES['ESP32-S3-MINI-1']
    bad = []
    if set(u['nets']) != set(names):
        bad.append(f'pin set differs from symbol: {sorted(set(u["nets"]) ^ set(names), key=int)}')
    for pin, net in u['nets'].items():
        nm = names.get(pin, '')
        if nm == 'GND' and net != 'GND':
            bad.append(f'pin {pin} is GND on the symbol, block has {net!r}')
        if net == 'GND' and nm != 'GND':
            bad.append(f'pin {pin} tied to GND but symbol calls it {nm}')
        if pin in mod['pins']:
            g = mod['pins'][pin]
            want = {19: 'USB_D-', 20: 'USB_D+', 43: 'TXD0', 44: 'RXD0'}.get(g, f'IO{g}')
            if nm != want:
                bad.append(f'pin {pin}: checks.py says GPIO{g}, symbol says {nm}')
    for pin, nm in names.items():
        if nm.startswith('IO') and pin not in mod['pins']:
            bad.append(f'symbol pin {pin} ({nm}) missing from checks.py table')
    if u['nets']['23'] != 'ESP_DN' or u['nets']['24'] != 'ESP_DP' or u['nets']['3'] != '+3V3' or u['nets']['45'] != 'EN':
        bad.append('power / EN / USB pin assignment wrong')
    print(f'ESP32-S3-MINI-1 core vs KiCad symbol + checks.py: {len(e.P)} parts, ' + ('MATCH' if not bad else f'{len(bad)} MISMATCH'))
    for b in bad:
        print('   ', b)
    return not bad


FP_DIRS = ['/usr/share/kicad/footprints', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'footprints')]


def fp_pads(fp):
    """Set of numbered pads in a footprint (lib:name), read from the .kicad_mod."""
    import re
    lib, name = fp.split(':', 1)
    for d in FP_DIRS:
        f = os.path.join(d, f'{lib}.pretty', f'{name}.kicad_mod')
        if os.path.exists(f):
            return {m for m in re.findall(r'\(pad "([^"]*)"', open(f).read()) if m}
    raise FileNotFoundError(fp)


def new_blocks():
    """Phase 1 blocks have no proven board to compare against. Each is rendered through schematic.write (catches
    unknown symbols, unassigned pins) and every part's symbol pins are checked against its footprint's pads."""
    import interfaces as I
    e = B.Emitter()
    B.p12_input_protection(e, 'a')
    B.buck_5v_tps565208(e, 'a')
    B.ldo_ams1117(e, 'a')
    B.usb_hub_usb2514b(e, 'b', 'A', ('HOST_DP', 'HOST_DN'), [(f'P{i}_DP', f'P{i}_DN') for i in range(1, 5)], 'HOST_VBUS')
    B.usb_hub_usb2514b(e, 'b', 'B', ('P1_DP', 'P1_DN'), [(f'Q{i}_DP', f'Q{i}_DN') for i in range(1, 5)], None,
                       reset_rc=False)
    B.usb_a_port_protected(e, 'c', 1, 'P2_DP', 'P2_DN')
    ch2z = B.distal_mux_read(e, 'c')
    B.fmg_channel(e, 'c')
    B.ir_led_driver(e, 'c')
    B.imu_dorsal_pod(e, 'd')
    B.i2c_pullups(e, 'd')
    B.esp32_s3_mini1_core(e, {k: None for k in ('u', 'c_bulk', 'c_dec', 'r_en', 'c_en', 'r_boot', 'sw_reset', 'sw_boot')},
                          'd', pins={})
    for c in ('distal_port',):          # hub_module contract archived 2026-12-09 (hub merged onto the carrier)
        I.host(e, c, 'e')
        I.module(e, c, 'e')
    bad = coverage(e, 'abcde')
    if sorted(ch2z) != list(range(16)):
        bad.append(f'CH_TO_ZONE is not a permutation: {ch2z}')
    print(f'Phase 1 blocks (render + symbol/footprint pin coverage): {len(e.P)} parts, '
          + ('MATCH' if not bad else f'{len(bad)} MISMATCH'))
    for b in bad:
        print('   ', b)
    return not bad


def coverage(e, secs):
    """Duplicate refs, symbol pins vs footprint pads, and a schematic.write render."""
    import tempfile
    import schematic
    from sexp import get_symbol, pins
    bad = []
    refs = [p['ref'] for p in e.P]
    dup = {r for r in refs if refs.count(r) > 1}
    if dup:
        bad.append(f'duplicate refs {sorted(dup)}')
    seen = set()
    for p in e.P:
        k = (p['lib'], p['sym'], p['fp'])
        if k in seen:
            continue
        seen.add(k)
        sp = {q['number'] for q in pins(get_symbol(p['lib'], p['sym']))}
        pads = fp_pads(p['fp'])
        used = {n for n, net in p['nets'].items() if net}
        if used - pads:
            bad.append(f"{p['ref']} {p['sym']} / {p['fp']}: pins {sorted(used - pads)} have no pad")
        if pads - sp:
            bad.append(f"{p['ref']} {p['sym']} / {p['fp']}: pads {sorted(pads - sp)} have no symbol pin")
    with tempfile.TemporaryDirectory() as d:
        try:
            schematic.write(os.path.join(d, 't.kicad_sch'), 't', 'test', e.P,
                            {k: (k, 2100 * i, 0, 2100 * i + 2000, 2000) for i, k in enumerate(secs)}, power_nets=('GND', '+3V3', '+5V', '+12V'))
        except SystemExit as ex:
            bad.append(f'schematic.write: {ex}')
    return bad


def _netmap(P):
    return {f"{p['ref']}.{k}": v for p in P for k, v in p['nets'].items()}


def _bus(P, cfg):
    """Run checks.check_unit_bus on emitted parts (no schematic needed)."""
    from collections import defaultdict
    from checks import check_unit_bus
    nm = _netmap(P)
    by = defaultdict(list)
    for k, v in nm.items():
        if v:
            by[v].append(k)
    syms = [dict(Reference=p['ref'], lib_id=f"{p['lib']}:{p['sym']}", dnp=p['dnp']) for p in P]
    return check_unit_bus(cfg, nm, by, syms)


def rev_a():
    """Unit Sensor Rev A blocks: render + pin coverage, contract pinouts, and the checks.py bus rules fire on a
    good pod/hub and on deliberately broken copies."""
    import interfaces as I
    bad = []
    # pod-like: two ADCs, 16 input RCs, IMU socket, limb port module side, distal socket
    pod = B.Emitter()
    B.tla2528_adc(pod, 'a', 'A', [f'AIN_A{i}' for i in range(8)], addr=0x17)
    B.tla2528_adc(pod, 'a', 'B', [f'AIN_B{i}' for i in range(8)], addr_net='ADDR_B')
    for ch in range(16):
        B.adc_input_rc(pod, 'a', f'CH{ch}', f'AIN_{"AB"[ch // 8]}{ch % 8}')
    B.imu_socket_gy521(pod, 'b', ref='J3')
    I.module(pod, 'limb_port', 'b', ref='J1')
    I.host(pod, 'distal_port', 'b', ref='J2')
    podcfg = dict(interfaces=[dict(contract='distal_port', side='host', ref='J2'),
                              dict(contract='imu_socket', side='host', ref='J3'),
                              dict(contract='limb_port', side='module', ref='J1')])
    # hub-like
    hub = B.Emitter()
    B.limb_port_host(hub, 'c', ref='J1')
    B.power_switch_port(hub, 'c')
    B.marker_led_port(hub, 'c')
    B.tla2528_adc(hub, 'c', 'X', [None] * 8, addr=0x12)     # strap path coverage only
    hubcfg = dict(i2c_pullups=True, interfaces=[dict(contract='limb_port', side='host', ref='J1')])
    imu = B.Emitter()
    B.imu_module_lsm6dso32(imu, 'd', ref='J1')
    for e, secs in ((pod, 'ab'), (hub, 'c'), (imu, 'd')):
        bad += coverage(e, secs)
    # contract pinouts
    from checks import check_interfaces
    from collections import defaultdict
    for e, cfg in ((pod, podcfg), (hub, hubcfg),
                   (imu, dict(interfaces=[dict(contract='imu_socket', side='module', ref='J1', unconnected=['5', '6'])]))):
        for itf in cfg['interfaces']:
            if itf['contract'] == 'imu_socket':
                itf.setdefault('unconnected', ['5', '6'])
        nm = _netmap(e.P); by = defaultdict(list)
        for k, v in nm.items():
            if v:
                by[v].append(k)
        bad += [m for l, m in check_interfaces(cfg, nm, by) if l == 'ERROR']
    # bus rules: clean on the good boards
    for e, cfg, nm in ((pod, podcfg, 'pod'), (hub, hubcfg, 'hub'), (imu, {}, 'imu module')):
        bad += [f'{nm}: {m}' for l, m in _bus(e.P, cfg) if l == 'ERROR']
    # ...and firing on broken copies
    def broken(mutate, cfg, expect):
        import copy
        P = copy.deepcopy(pod.P)
        mutate(P)
        errs = [m for l, m in _bus(P, cfg) if l == 'ERROR']
        if not any(expect in m for m in errs):
            bad.append(f'rule did not fire: {expect!r} (got {errs})')
    def addr_to_rail(P):
        next(p for p in P if p['sym'] == 'TLA2528' and p['nets']['11'] == 'ADDR_B')['nets']['11'] = '+3V3'
    def addr_r_to_rail(P):
        P.append(dict(ref='R99', lib='Device', sym='R', nets={'1': 'ADDR_B', '2': '+3V3'}, dnp=False))
    def ch_direct(P):
        next(p for p in P if p['sym'] == 'TLA2528')['nets']['15'] = 'CH0'
    def no_cap(P):
        P[:] = [p for p in P if not (p['sym'] == 'C' and p['nets'].get('1') == 'AIN_A3')]
    def two_pd(P):
        P.append(dict(ref='R98', lib='Device', sym='R', nets={'1': 'IMU_INT', '2': 'GND'}, dnp=False))
    def pullup(P):
        P.append(dict(ref='R97', lib='Device', sym='R', nets={'1': '+3V3', '2': 'SDA'}, dnp=False))
    broken(addr_to_rail, podcfg, 'ADDR net +3V3')
    broken(addr_r_to_rail, podcfg, 'R99 to +3V3')
    broken(ch_direct, podcfg, 'no input RC')
    broken(no_cap, podcfg, 'missing input RC')
    broken(two_pd, podcfg, 'IMU_INT pull-downs')
    broken(pullup, podcfg, 'not marked "i2c_pullups"')
    # nc on a rail must be refused
    try:
        I.host(B.Emitter(), 'limb_port', 'x', nc=('1',))
        bad.append('nc on a rail pin was accepted')
    except ValueError:
        pass
    n = len(pod.P) + len(hub.P) + len(imu.P)
    print(f'Rev A blocks (render, pin coverage, contracts, bus rules +6 negative cases): {n} parts, '
          + ('MATCH' if not bad else f'{len(bad)} MISMATCH'))
    for b in bad:
        print('   ', b)
    return not bad


if __name__ == '__main__':
    ok = [ss_v2(), carrier(), mini1(), new_blocks(), rev_a()]
    sys.exit(0 if all(ok) else 1)
