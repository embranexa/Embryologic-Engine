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
    return compare('ss_v2 power + USB + MCU blocks', e.P, 'Step_Sensor/KiCAD/ss/ss_v2.kicad_sch',
                   'Step_Sensor/KiCAD/ss/ss_v2.kicad_sch.expected.json')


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
    return compare('carrier host USB + ESP32-S3 blocks', e.P, 'Battle_Console/KiCAD/carrier/carrier.kicad_sch',
                   'Battle_Console/KiCAD/carrier/carrier.kicad_sch.expected.json')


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


if __name__ == '__main__':
    ok = [ss_v2(), carrier(), mini1()]
    sys.exit(0 if all(ok) else 1)
