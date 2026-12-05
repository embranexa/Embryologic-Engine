"""Generate ss_v2.kicad_sch: ESP32-C3 step-sensor board (USB-C, LiPo charger, 16-zone mux)."""
import sys, uuid, math, json, os
sys.path.insert(0, os.path.dirname(__file__))
_d = os.path.dirname(os.path.abspath(__file__))   # find Hardware/shared/pcb/hwlib by walking up
while not os.path.isdir(os.path.join(_d, 'shared', 'pcb', 'hwlib')) and os.path.dirname(_d) != _d: _d = os.path.dirname(_d)
sys.path.insert(0, os.path.join(_d, 'shared', 'pcb', 'hwlib'))
from sexp import Q, parse, dump, get_symbol, pins, prop, find, find1

OUT = sys.argv[1]
PROJECT = 'ss_v2'
U = lambda: Q(str(uuid.uuid4()))
# Reuse root + per-reference symbol UUIDs from an existing OUT so PCB footprints stay linked on regen.
ROOT, KEEP = str(uuid.uuid4()), {}
if os.path.exists(OUT):
    _old = parse(open(OUT).read())
    ROOT = str(find1(_old, 'uuid')[1])
    for _s in find(_old, 'symbol'):
        _ref = next((e[2] for e in find(_s, 'property') if e[1] == 'Reference'), None)
        if _ref and find1(_s, 'uuid'): KEEP[str(_ref)] = str(find1(_s, 'uuid')[1])
G = 2.54
snap = lambda v: round(v / 1.27) * 1.27

R0603 = 'Resistor_SMD:R_0603_1608Metric'
C0603 = 'Capacitor_SMD:C_0603_1608Metric'
L0603 = 'LED_SMD:LED_0603_1608Metric'
POWER_NETS = {'GND', '+3V3', 'VBUS', '+BATT'}

# ---------------------------------------------------------------- parts
# (ref, lib, symbol, value, footprint, mpn, manufacturer, purpose, {pin: net}, section)
P = []
def part(ref, lib, sym, value, fp, nets, purpose, section, mpn='', mfr=''):
    P.append(dict(ref=ref, lib=lib, sym=sym, value=value, fp=fp, nets=nets, purpose=purpose,
                  section=section, mpn=mpn, mfr=mfr))

def R(ref, val, a, b, purpose, sec): part(ref, 'Device', 'R', val, R0603, {'1': a, '2': b}, purpose, sec, mfr='Generic')
def C(ref, val, a, b, purpose, sec): part(ref, 'Device', 'C', val, C0603, {'1': a, '2': b}, purpose, sec, mfr='Generic')
def LED(ref, color, a, k, purpose, sec): part(ref, 'Device', 'LED', color, L0603, {'2': a, '1': k}, purpose, sec, mfr='Generic')

# --- 1. USB-C + charger
S1 = 'usb'
part('J2', 'Connector', 'USB_C_Receptacle_USB2.0_16P', 'USB-C', 'Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12',
     {'A1': 'GND', 'A4': 'VBUS', 'A5': 'CC1', 'B5': 'CC2', 'A6': 'USB_DP', 'B6': 'USB_DP', 'A7': 'USB_DN',
      'B7': 'USB_DN', 'A8': None, 'B8': None, 'S1': 'GND', 'A9': 'VBUS', 'B4': 'VBUS', 'B9': 'VBUS', 'B1': 'GND', 'A12': 'GND', 'B12': 'GND'},
     'USB-C: flashing over native USB + 5 V for charging', S1, 'TYPE-C-31-M-12', 'Korean Hroparts Elec')
R('R2', '5.1k', 'CC1', 'GND', 'CC1 pull-down: tells USB-C host this is a 5 V sink', S1)
R('R3', '5.1k', 'CC2', 'GND', 'CC2 pull-down: tells USB-C host this is a 5 V sink', S1)
part('U3', 'Battery_Management', 'MCP73831-2-OT', 'MCP73831', 'Package_TO_SOT_SMD:SOT-23-5',
     {'4': 'VBUS', '2': 'GND', '3': '+BATT', '5': 'CHG_PROG', '1': 'CHG_STAT'},
     'LiPo charger (4.2 V)', S1, 'MCP73831T-2ACI/OT', 'Microchip')
R('R4', '2.7k', 'CHG_PROG', 'GND', 'Sets charge current: 1000/R = ~370 mA (0.45C for 820 mAh LP653042). MCP73831 thermally throttles if hot', S1)
part('U5', 'Power_Protection', 'USBLC6-2SC6', 'USBLC6-2SC6', 'Package_TO_SOT_SMD:SOT-23-6',
     {'1': 'USB_DP', '6': 'USB_DP', '3': 'USB_DN', '4': 'USB_DN', '5': 'VBUS', '2': 'GND'},
     'USB ESD protection: clamps static on D+/D-/VBUS. Place close to J2', S1, 'USBLC6-2SC6', 'STMicroelectronics')
C('C1', '4.7uF', 'VBUS', 'GND', 'Charger input cap (MCP73831 datasheet)', S1)
C('C2', '4.7uF', '+BATT', 'GND', 'Charger output cap (MCP73831 datasheet)', S1)
R('R5', '1k', 'VBUS', 'CHG_LED_A', 'Charge LED current limit', S1)
LED('D2', 'RED', 'CHG_LED_A', 'CHG_STAT', 'Charging indicator: on while charging, off when full', S1)

# --- 2. power path + LDO
S2 = 'pwr'
part('D1', 'Device', 'D_Schottky', 'B5819W', 'Diode_SMD:D_SOD-123', {'2': 'VBUS', '1': 'VSYS'},
     'Power path: USB feeds system; blocks reverse flow into USB', S2, 'B5819W', 'Generic')
part('Q1', 'Transistor_FET', 'AO3401A', 'AO3401A', 'Package_TO_SOT_SMD:SOT-23',
     {'1': 'VBUS', '3': '+BATT', '2': 'VSYS'},
     'Power path: battery feeds system when USB absent; off when USB present (USB never back-feeds LiPo)', S2,
     'AO3401A', 'Alpha & Omega')
R('R6', '100k', 'VBUS', 'GND', 'Pulls Q1 gate low (battery on) when USB unplugged', S2)
C('C3', '10uF', 'VSYS', 'GND', 'LDO input cap (AP2112K datasheet)', S2)
part('SW1', 'Switch', 'SW_SPDT', 'POWER', 'Button_Switch_SMD:SW_SPDT_PCM12',
     {'2': 'LDO_EN', '1': 'VSYS', '3': 'GND'}, 'Power on/off: drives LDO enable', S2, 'PCM12SMTR', 'C&K')
part('U4', 'Regulator_Linear', 'AP2112K-3.3', 'AP2112K-3.3', 'Package_TO_SOT_SMD:SOT-23-5',
     {'1': 'VSYS', '2': 'GND', '3': 'LDO_EN', '5': '+3V3'},
     '3.3 V LDO, 600 mA (handles Wi-Fi TX bursts)', S2, 'AP2112K-3.3TRG1', 'Diodes Incorporated')
C('C4', '10uF', '+3V3', 'GND', 'LDO output cap (AP2112K datasheet)', S2)

# --- 3. battery
S3 = 'bat'
part('J3', 'Connector_Generic_MountingPin', 'Conn_01x02_MountingPin', 'LiPo',
     'Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal',
     {'1': '+BATT', '2': 'GND', 'MP': None}, 'LiPo JST-PH 2.0 (820 mAh LP653042, has PCM protection). Pin1=+ / Pin2=- : Adafruit/SparkFun polarity. Meter-check before first plug-in', S3,
     'S2B-PH-SM4-TB(LF)(SN)', 'JST')
R('R7', '100k', '+BATT', 'VBAT_SENSE', 'Battery divider top: 4.2 V -> 2.1 V for ADC', S3)
R('R8', '100k', 'VBAT_SENSE', 'GND', 'Battery divider bottom', S3)
C('C5', '100nF', 'VBAT_SENSE', 'GND', 'Steadies divider for ADC sampling', S3)

# --- 4. MCU
S4 = 'mcu'
part('U2', 'RF_Module', 'ESP32-C3-WROOM-02', 'ESP32-C3-WROOM-02', 'RF_Module:ESP32-C3-WROOM-02',
     {'1': '+3V3', '9': 'GND', '19': 'GND', '2': 'EN', '15': 'SENSE', '3': 'VBAT_SENSE', '4': 'MUX_S0',
      '5': 'MUX_S1', '6': 'MUX_S2', '10': 'MUX_S3', '17': 'LED_TX', '16': 'IO2', '7': 'IO8', '8': 'BOOT',
      '13': 'USB_DN', '14': 'USB_DP', '18': None, '11': 'U0RXD', '12': 'U0TXD'},
     'MCU: Wi-Fi/ESP-NOW. IO3=SENSE(ADC1), IO4=VBAT(ADC1), IO5/6/7/10=mux select, IO1=TX LED',
     S4, 'ESP32-C3-WROOM-02-N4', 'Espressif')
C('C6', '10uF', '+3V3', 'GND', 'ESP32 bulk decoupling (Espressif guide)', S4)
C('C7', '100nF', '+3V3', 'GND', 'ESP32 decoupling, place at 3V3 pin (Espressif guide)', S4)
R('R12', '10k', '+3V3', 'EN', 'EN pull-up (Espressif guide)', S4)
C('C8', '1uF', 'EN', 'GND', 'EN delay: holds reset until 3V3 is stable (Espressif guide)', S4)
part('SW3', 'Switch', 'SW_Push', 'RESET', 'Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A',
     {'1': 'EN', '2': 'GND'}, 'Reset button', S4, 'TS-1187A-B-A-B', 'XKB Connection')
R('R11', '10k', '+3V3', 'BOOT', 'IO9 strap pull-up: normal boot', S4)
part('SW2', 'Switch', 'SW_Push', 'BOOT', 'Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A',
     {'1': 'BOOT', '2': 'GND'}, 'Hold during reset to enter download mode (usually not needed with native USB)',
     S4, 'TS-1187A-B-A-B', 'XKB Connection')
R('R9', '10k', '+3V3', 'IO2', 'IO2 strap pull-up (must be high at boot)', S4)
R('R10', '10k', '+3V3', 'IO8', 'IO8 strap pull-up (must be high at boot)', S4)
R('R13', '1k', 'LED_TX', 'TX_LED_A', 'TX LED current limit', S4)
LED('D3', 'BLUE', 'TX_LED_A', 'GND', 'Packet-sent indicator (firmware-driven, IO1)', S4)
R('R14', '4.7k', '+3V3', 'PWR_LED_A', 'Power LED, deliberately dim (~0.3 mA) to save battery', S4)
LED('D4', 'GREEN', 'PWR_LED_A', 'GND', 'Power indicator', S4)

# --- 5. sensor
S5 = 'sense'
zone_pins = ['1', '2', '3', '4', '5', '6', '8', '9', '11', '12', '13', '14', '16', '17', '18', '19']
mux_in = ['9', '8', '7', '6', '5', '4', '3', '2', '23', '22', '21', '20', '19', '18', '17', '16']  # I0..I15
# Channel per zone_pins entry, chosen for crossing-free routing with U1 at 180 deg: left FPC group wraps
# up U1's left column (inner J1 pin -> I8 ... outer -> I15), right group wraps the right column (I7 ... I0).
ch_of = [15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0]
geo = [0, 1, 2, 3, 5, 6, 7, 4, 12, 13, 8, 9, 15, 14, 11, 10]  # user's geometric zone index per zone_pins entry
j1 = {p: f'Z{geo[i]}' for i, p in enumerate(zone_pins)}
j1.update({'7': 'SENSE', '15': 'SENSE', '10': None, '20': None, 'MP': 'GND'})
part('J1', 'Connector_Generic_MountingPin', 'Conn_01x20_MountingPin', 'FPC 20P 1.0mm',
     'Connector_FFC-FPC:TE_2-84952-0_1x20-1MP_P1.0mm_Horizontal', j1,
     'Sensor FPC ZIF, bottom contact (confirmed). Nets Zn = geometric zone index',
     S5, '2-84952-0', 'TE Connectivity')
mux = {mux_in[ch_of[i]]: f'Z{geo[i]}' for i in range(16)}
CH_TO_ZONE = [geo[ch_of.index(c)] for c in range(16)]
mux.update({'24': '+3V3', '12': 'GND', '15': 'GND', '1': '+3V3', '10': 'MUX_S0', '11': 'MUX_S1',
            '14': 'MUX_S2', '13': 'MUX_S3'})
part('U1', '74xx', 'CD74HC4067SM', 'CD74HC4067', 'Package_SO:SSOP-24_5.3x8.2mm_P0.65mm', mux,
     '16:1 mux: COM=3V3 powers one zone at a time; return comes back on SENSE', S5, 'CD74HC4067SM96',
     'Texas Instruments')
C('C9', '100nF', '+3V3', 'GND', 'Mux decoupling', S5)
R('R1', '200k', 'SENSE', 'GND', 'Sensor divider pull-down (tuned for C3 ADC). Hand-swappable', S5)

# --- 6. test points
S6 = 'test'
for i, (net, why) in enumerate([('+3V3', '3.3 V rail'), ('GND', 'ground reference'), ('+BATT', 'battery voltage'),
                                ('SENSE', 'sensor return / ADC input'), ('U0TXD', 'ESP serial TX (boot log)'),
                                ('U0RXD', 'ESP serial RX')]):
    part(f'TP{i+1}', 'Connector', 'TestPoint', net, 'TestPoint:TestPoint_Pad_D1.5mm', {'1': net},
         f'Test pad: {why}', S6, mfr='-')

# PWR_FLAGs on nets fed only by passive pins
FLAGS = ['GND', 'VBUS', 'VSYS']  # +BATT is driven by U3 VBAT (power out)

SECTIONS = {
    'usb':   ('USB-C INPUT + LIPO CHARGER', 15, 18, 172, 118),
    'pwr':   ('POWER PATH + 3.3 V REGULATOR', 177, 18, 290, 118),
    'bat':   ('BATTERY + BATTERY SENSE', 295, 18, 405, 80),
    'mcu':   ('ESP32-C3 + BOOT/RESET + LEDS', 15, 123, 200, 245),
    'sense': ('SENSOR: 16:1 MUX + FPC', 205, 123, 405, 245),
    'test':  ('TEST PADS', 295, 84, 405, 118),
}

# ---------------------------------------------------------------- build
libsyms, items, used = {}, [], {}
refcount = {'#PWR': 0, '#FLG': 0}

def text_w(s): return len(s) * 1.0 + 1.5

def place_symbol(lib, name, ref, value, x, y, fp='', extra=None, in_bom=True, hide_ref=False, rot=0):
    key = f'{lib}:{name}'
    if key not in libsyms:
        libsyms[key] = get_symbol(lib, name)
    sym = libsyms[key]
    ps = pins(sym)
    xs = [p['x'] for p in ps] or [0]; ys = [p['y'] for p in ps] or [0]
    top, bot = y - max(ys), y - min(ys)
    def pr(k, v, px, py, hide=False, justify=None):
        eff = [Q('effects') if False else 'effects', ['font', ['size', '1.27', '1.27']]]
        if justify: eff.append(['justify', justify])
        if hide: eff.append(['hide', 'yes'])
        return ['property', Q(k), Q(v), ['at', f'{px:.2f}', f'{py:.2f}', '0'], eff]
    vertical = len(ps) <= 3 and all(p['angle'] in (90.0, 270.0) for p in ps)
    if vertical and not hide_ref:
        props = [pr('Reference', ref, x + 2.54, y - 1.0, justify='left'),
                 pr('Value', value, x + 2.54, y + 1.5, justify='left'),]
    else:
        props = [pr('Reference', ref, x, top - 1.5, hide=hide_ref),
             pr('Value', value, x, bot + 2.0, hide=hide_ref),]
    props += [
             pr('Footprint', fp, x, y, hide=True),
             pr('Datasheet', prop(sym, 'Datasheet') or '', x, y, hide=True),
             pr('Description', prop(sym, 'Description') or '', x, y, hide=True)]
    for k, v in (extra or {}).items():
        props.append(pr(k, v, x, y, hide=True))
    node = ['symbol', ['lib_id', Q(key)], ['at', f'{x:.2f}', f'{y:.2f}', str(rot)], ['unit', '1'],
            ['exclude_from_sim', 'no'], ['in_bom', 'yes' if in_bom else 'no'], ['on_board', 'yes'],
            ['dnp', 'no'], ['uuid', Q(KEEP[ref]) if ref in KEEP else U()]] + props
    for num in sorted({p['number'] for p in ps}):
        node.append(['pin', Q(num), ['uuid', U()]])
    node.append(['instances', ['project', Q(PROJECT), ['path', Q('/' + ROOT), ['reference', Q(ref)], ['unit', '1']]]])
    items.append(node)
    return ps

def wire(x1, y1, x2, y2):
    items.append(['wire', ['pts', ['xy', f'{x1:.2f}', f'{y1:.2f}'], ['xy', f'{x2:.2f}', f'{y2:.2f}']],
                  ['stroke', ['width', '0'], ['type', 'default']], ['uuid', U()]])

def label(net, x, y, ang):
    just = {0: 'left', 90: 'left', 180: 'right', 270: 'right'}[ang]
    items.append(['label', Q(net), ['at', f'{x:.2f}', f'{y:.2f}', str(ang)], ['fields_autoplaced', 'yes'],
                  ['effects', ['font', ['size', '1.27', '1.27']], ['justify', just, 'bottom']], ['uuid', U()]])

def power(net, x, y, out):
    base = 90 if net != 'GND' else 270
    rot = int((out - base) % 360)
    refcount['#PWR'] += 1
    place_symbol('power', net, f"#PWR{refcount['#PWR']:02d}", net, x, y, in_bom=False, hide_ref=True, rot=rot)
    # value text stays visible
    items[-1][[i for i, e in enumerate(items[-1]) if isinstance(e, list) and e[:2] == ['property', 'Value']][0]][4] = \
        ['effects', ['font', ['size', '1.27', '1.27']]]

def text(s, x, y, size=1.27, bold=False):
    f = ['font', ['size', str(size), str(size)]] + ([['bold', 'yes']] if bold else [])
    items.append(['text', Q(s), ['exclude_from_sim', 'no'], ['at', f'{x:.2f}', f'{y:.2f}', '0'],
                  ['effects', f, ['justify', 'left', 'bottom']], ['uuid', U()]])

def rect(x1, y1, x2, y2):
    items.append(['rectangle', ['start', f'{x1:.2f}', f'{y1:.2f}'], ['end', f'{x2:.2f}', f'{y2:.2f}'],
                  ['stroke', ['width', '0'], ['type', 'dash']], ['fill', ['type', 'none']], ['uuid', U()]])

def bbox(p):
    sym = get_symbol(p['lib'], p['sym'])
    ps = pins(sym)
    left = right = up = down = 0.0
    for q in ps:
        net = p['nets'].get(q['number'], '__nc__')
        out = (q['angle'] + 180) % 360
        w = (text_w(net) if net and net not in POWER_NETS else 4) + G
        if out == 180: left = max(left, w)
        elif out == 0: right = max(right, w)
        elif out == 90: up = max(up, w)
        else: down = max(down, w)
    if len(ps) <= 3 and all(q['angle'] in (90.0, 270.0) for q in ps): right = max(right, 9)
    xs = [q['x'] for q in ps]; ys = [q['y'] for q in ps]
    return dict(x0=min(xs) - left - 2, x1=max(xs) + right + 2, y0=-max(ys) - up - 4, y1=-min(ys) + down + 4)

expected = {}   # (ref, pin) -> net
for title_key, (title, x0, y0, x1, y1) in SECTIONS.items():
    rect(x0, y0, x1, y1)
    text(title, x0 + 2, y0 + 4, size=2.0, bold=True)
    cx, cy, rowh = x0 + 3, y0 + 8, 0
    for p in [q for q in P if q['section'] == title_key]:
        b = bbox(p)
        w, h = b['x1'] - b['x0'], b['y1'] - b['y0']
        if cx + w > x1 - 2 and cx > x0 + 3:
            cx, cy, rowh = x0 + 3, cy + rowh + 2, 0
        sx, sy = snap(cx - b['x0']), snap(cy - b['y0'])
        extra = {'MPN': p['mpn'], 'Manufacturer': p['mfr'], 'Purpose': p['purpose']}
        ps = place_symbol(p['lib'], p['sym'], p['ref'], p['value'], sx, sy, p['fp'], extra,
                          in_bom=not p['ref'].startswith('TP'))
        done_pos = set()
        for q in ps:
            num = q['number']
            if num not in p['nets']:
                if q['etype'] == 'no_connect': continue
                raise SystemExit(f"{p['ref']} pin {num} ({q['name']}) unassigned")
            net = p['nets'][num]
            px, py = sx + q['x'], sy - q['y']
            if (round(px, 2), round(py, 2)) in done_pos:
                if net: expected[(p['ref'], num)] = net
                continue
            done_pos.add((round(px, 2), round(py, 2)))
            if net is None:
                items.append(['no_connect', ['at', f'{px:.2f}', f'{py:.2f}'], ['uuid', U()]])
                continue
            expected[(p['ref'], num)] = net
            out = int((q['angle'] + 180) % 360)
            dx, dy = round(math.cos(math.radians(out))), -round(math.sin(math.radians(out)))
            ex, ey = px + dx * G, py + dy * G
            wire(px, py, ex, ey)
            if net in POWER_NETS:
                power(net, ex, ey, out)
            else:
                label(net, ex, ey, out)
        # purpose note under each part
        cx += w + 3
        rowh = max(rowh, h)

# PWR_FLAGs + notes
fx, fy = 300, 290 - 25
rect(15, 250, 290, 282)
text('NOTES', 17, 254, size=2.0, bold=True)
text('PWR_FLAGs (ERC only):', 17, 276)
for i, net in enumerate(FLAGS):
    x = 71.12 + i * 22.86; y = 279.4
    refcount['#FLG'] += 1
    place_symbol('power', 'PWR_FLAG', f"#FLG{refcount['#FLG']:02d}", 'PWR_FLAG', x, y - 2.54, in_bom=False, hide_ref=True)
    wire(x, y - 2.54, x, y)
    if net in POWER_NETS: power(net, x, y, 270)
    else: label(net, x, y, 270)

notes = [
    'ss_v2 - generated draft. Every part has a hidden "Purpose" field (hover or open properties to read why it exists).',
    'Mux channel -> zone: CH_TO_ZONE = {' + ','.join(map(str, CH_TO_ZONE)) + '}. Route with U1 rotated 180 deg.',
    'LAYOUT: WROOM-02 antenna end overhangs board edge, no copper beneath. J3 +/- on silkscreen. U5 next to J2.',
]
for i, n in enumerate(notes):
    text(n, 17, 259 + i * 4)

sch = ['kicad_sch', ['version', '20250114'], ['generator', Q('eeschema')], ['generator_version', Q('9.0')],
       ['uuid', Q(ROOT)], ['paper', Q('A3')],
       ['title_block', ['title', Q('Step Sensor v2 (ESP32-C3)')], ['date', Q('2026-12-01')], ['rev', Q('0.1')],
        ['comment', '1', Q('Generated draft - review before layout')]],
       ['lib_symbols'] + list(libsyms.values())] + items + [
       ['sheet_instances', ['path', Q('/'), ['page', Q('1')]]], ['embedded_fonts', 'no']]
open(OUT, 'w').write(dump(sch) + '\n')
json.dump({f'{r}.{p}': n for (r, p), n in expected.items()}, open(OUT + '.expected.json', 'w'), indent=0)
print('parts', len(P), 'pins wired', len(expected))
