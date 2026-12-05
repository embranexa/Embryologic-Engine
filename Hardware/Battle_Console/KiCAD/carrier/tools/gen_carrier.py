r"""Generate carrier.kicad_sch: lapdock carrier PCB (manual section 2.2).

    python3 gen_carrier.py ../carrier.kicad_sch

12 V barrel in -> fuse -> reverse-polarity P-FET -> +12V -> 2x barrel out (eDP driver + spare)
                                                     \-> 5 A buck -> +5V -> 6x USB-A (PTC each) + LDO -> +3V3
Host USB-C (data only, VBUS isolated) -> hub A (USB2514B, MTT) -> hub B (USB2514B) -> 6x USB-A + ESP32-S3
ESP32-S3-WROOM-1: native USB on hub B port 4 (serial + flashing, no CH340 / auto-reset needed),
EN slide switch for hardware power gating, BOOT/RESET buttons, 2 status LEDs, expansion header.

Same conventions as Hardware/Step_Sensor/KiCAD/ss/tools/gen_ss_v2.py: every part carries a hidden Purpose field,
labels instead of wires, and <out>.expected.json lists every (ref.pin -> net) for netlist checks.
"""
import sys, uuid, math, json, os
sys.path.insert(0, os.path.dirname(__file__))
_d = os.path.dirname(os.path.abspath(__file__))   # find Hardware/shared/pcb/hwlib by walking up
while not os.path.isdir(os.path.join(_d, 'shared', 'pcb', 'hwlib')) and os.path.dirname(_d) != _d: _d = os.path.dirname(_d)
sys.path.insert(0, os.path.join(_d, 'shared', 'pcb', 'hwlib'))
from sexp import Q, parse, dump, get_symbol, pins, prop, find, find1

OUT = sys.argv[1]
PROJECT = 'carrier'
U = lambda: Q(str(uuid.uuid4()))
ROOT, KEEP = str(uuid.uuid4()), {}
if os.path.exists(OUT):        # keep UUIDs so the PCB stays linked across regenerations
    _old = parse(open(OUT).read())
    ROOT = str(find1(_old, 'uuid')[1])
    for _s in find(_old, 'symbol'):
        _ref = next((e[2] for e in find(_s, 'property') if e[1] == 'Reference'), None)
        if _ref and find1(_s, 'uuid'): KEEP[str(_ref)] = str(find1(_s, 'uuid')[1])
G = 2.54
snap = lambda v: round(v / 1.27) * 1.27

R0603 = 'Resistor_SMD:R_0603_1608Metric'
C0603 = 'Capacitor_SMD:C_0603_1608Metric'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
C1206 = 'Capacitor_SMD:C_1206_3216Metric'
C1210 = 'Capacitor_SMD:C_1210_3225Metric'
L0603 = 'LED_SMD:LED_0603_1608Metric'
RN4 = 'Resistor_SMD:R_Array_Convex_4x0603'
POWER_NETS = {'GND', '+3V3', '+5V', '+12V'}

# ---------------------------------------------------------------- parts
P = []
def part(ref, lib, sym, value, fp, nets, purpose, section, mpn='', mfr=''):
    P.append(dict(ref=ref, lib=lib, sym=sym, value=value, fp=fp, nets=nets, purpose=purpose,
                  section=section, mpn=mpn, mfr=mfr))

def R(ref, val, a, b, purpose, sec, fp=R0603): part(ref, 'Device', 'R', val, fp, {'1': a, '2': b}, purpose, sec, mfr='Generic')
def C(ref, val, a, b, purpose, sec, fp=C0603): part(ref, 'Device', 'C', val, fp, {'1': a, '2': b}, purpose, sec, mfr='Generic')
def LED(ref, color, a, k, purpose, sec): part(ref, 'Device', 'LED', color, L0603, {'2': a, '1': k}, purpose, sec, mfr='Generic')
def RN(ref, val, sigs, common, purpose, sec):
    """4x resistor array: R1..R4 from sigs[i] (pins 1-4) to `common` (pins 8-5)."""
    nets = {}
    for i, s in enumerate(sigs):
        nets[str(1 + i)] = s
        nets[str(8 - i)] = common
    part(ref, 'Device', 'R_Pack04', val, RN4, nets, purpose, sec, '4D03WGJ0103T5E', 'UNI-ROYAL')

BARREL = 'Connector_BarrelJack:BarrelJack_CUI_PJ-102AH_Horizontal'

# --- 1. 12 V input + protection + outputs
S = 'p12'
part('J1', 'Connector', 'Barrel_Jack_Switch', 'DC IN 12V', BARREL, {'1': 'VIN_RAW', '2': 'GND', '3': None},
     'DC IN from the umbilical: 5.5 x 2.1 mm, centre positive, 12 V >= 3 A brick. Rear edge', S, 'PJ-102AH', 'CUI Devices')
part('F1', 'Device', 'Fuse', '5A', 'Fuse:Fuse_Littelfuse-NANO2-451_453', {'1': 'VIN_RAW', '2': 'VIN_F'},
     'Input fuse: eDP board ~1-1.5 A + buck ~2 A at full USB load. Fast 5 A', S, '0451005.MRL', 'Littelfuse')
part('Q1', 'Transistor_FET', 'DMP3013SFV', 'DMP3013SFV', 'Package_SON:Diodes_PowerDI3333-8',
     {'5': 'VIN_F', '1': '+12V', '2': '+12V', '3': '+12V', '4': 'Q1_G'},
     'Reverse-polarity protection (P-FET ideal diode): body diode starts it, then channel shorts it (~10 mOhm). '
     'Reversed plug = gate off, nothing powers', S, 'DMP3013SFV-7', 'Diodes Incorporated')
R('R1', '10k', 'Q1_G', 'GND', 'Pulls Q1 gate low so it turns on with a correctly polarised input', S)
part('D1', 'Device', 'D_Zener', '10V', 'Diode_SMD:D_SOD-123', {'1': '+12V', '2': 'Q1_G'},
     'Clamps Q1 gate-source to 10 V (hot-plug spikes)', S, 'BZT52C10', 'Generic')
part('D2', 'Device', 'D_TVS', 'SMBJ15A', 'Diode_SMD:D_SMB', {'1': 'GND', '2': '+12V'},
     'TVS on +12V: clamps hot-plug ringing on the 5 m umbilical (15 V standoff)', S, 'SMBJ15A', 'Littelfuse')
C('C1', '10uF 25V', '+12V', 'GND', '+12V bulk at the input', S, C1206)
part('J2', 'Connector', 'Barrel_Jack_Switch', '12V OUT eDP', BARREL, {'1': '+12V', '2': 'GND', '3': None},
     '12 V to the eDP driver board: male-male 5.5 x 2.1 jumper (manual step 4.2)', S, 'PJ-102AH', 'CUI Devices')
part('J3', 'Connector', 'Barrel_Jack_Switch', '12V OUT AUX', BARREL, {'1': '+12V', '2': 'GND', '3': None},
     'Spare 12 V barrel output (second screen / ring light). Shares the 5 A fuse', S, 'PJ-102AH', 'CUI Devices')
R('R2', '4.7k', '+12V', 'LED12_A', '12 V LED current (~2 mA)', S)
LED('D3', 'RED', 'LED12_A', 'GND', '+12V present', S)

# --- 2. 5 V buck + 3.3 V LDO
S = 'reg'
part('U1', 'Regulator_Switching', 'TPS565208', 'TPS565208', 'Package_TO_SOT_SMD:SOT-23-6',
     {'3': '+12V', '1': 'GND', '2': 'BUCK_SW', '6': 'BUCK_BST', '4': 'BUCK_FB', '5': 'BUCK_EN'},
     '12 V -> 5 V, 5 A sync buck: 6 USB ports x 0.5 A + ESP32 + hubs ~3.7 A worst case', S,
     'TPS565208DDCR', 'Texas Instruments')
C('C2', '10uF 25V', '+12V', 'GND', 'Buck input cap, at U1 VIN (datasheet)', S, C1206)
C('C3', '10uF 25V', '+12V', 'GND', 'Buck input cap, at U1 VIN (datasheet)', S, C1206)
C('C4', '100nF', '+12V', 'GND', 'Buck HF input decoupling, tight to VIN/GND', S)
C('C5', '100nF', 'BUCK_BST', 'BUCK_SW', 'Bootstrap cap (datasheet)', S)
part('L1', 'Device', 'L', '4.7uH', 'Inductor_SMD:L_Bourns_SRP7028A_7.3x6.6mm', {'1': 'BUCK_SW', '2': '+5V'},
     'Buck inductor, Isat > 6 A', S, 'SRP7028A-4R7M', 'Bourns')
R('R3', '56k 1%', '+5V', 'BUCK_FB', 'Feedback top: Vout = 0.76 V x (1 + 56k/10k) = 5.02 V', S)
R('R4', '10k 1%', 'BUCK_FB', 'GND', 'Feedback bottom', S)
R('R5', '100k', '+12V', 'BUCK_EN', 'EN divider top: buck starts above ~9 V input (UVLO)', S)
R('R6', '22k', 'BUCK_EN', 'GND', 'EN divider bottom', S)
C('C6', '22uF 10V', '+5V', 'GND', 'Buck output cap (datasheet)', S, C1206)
C('C7', '22uF 10V', '+5V', 'GND', 'Buck output cap (datasheet)', S, C1206)
C('C8', '47uF 10V', '+5V', 'GND', '+5V bulk for USB hot-plug inrush', S, C1210)
C('C9', '47uF 10V', '+5V', 'GND', '+5V bulk for USB hot-plug inrush', S, C1210)
part('U2', 'Regulator_Linear', 'AMS1117-3.3', 'AMS1117-3.3', 'Package_TO_SOT_SMD:SOT-223-3_TabPin2',
     {'3': '+5V', '1': 'GND', '2': '+3V3'}, '3.3 V for both hubs + ESP32 (~0.5 A peak, ~0.8 W: tab on copper)',
     S, 'AMS1117-3.3', 'Advanced Monolithic Systems')
C('C10', '10uF', '+5V', 'GND', 'LDO input cap', S, C0805)
C('C11', '22uF', '+3V3', 'GND', 'LDO output cap (stability)', S, C0805)
R('R7', '2.2k', '+5V', 'LED5_A', '5 V LED current', S)
LED('D4', 'GREEN', 'LED5_A', 'GND', '+5V present', S)

# --- 3. host USB-C (data only)
S = 'host'
part('J4', 'Connector', 'USB_C_Receptacle_USB2.0_16P', 'HOST USB-C', 'Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12',
     {'A1': 'GND', 'B1': 'GND', 'A12': 'GND', 'B12': 'GND', 'S1': 'GND',
      'A4': 'HOST_VBUS', 'A9': 'HOST_VBUS', 'B4': 'HOST_VBUS', 'B9': 'HOST_VBUS',
      'A5': 'CC1', 'B5': 'CC2', 'A6': 'HOST_DP', 'B6': 'HOST_DP', 'A7': 'HOST_DN', 'B7': 'HOST_DN',
      'A8': None, 'B8': None},
     'USB uplink from the PC. HOST_VBUS only feeds hub A VBUS_DET - never the +5V rail (manual step 4.5: no backfeed)',
     S, 'TYPE-C-31-M-12', 'Korean Hroparts Elec')
R('R8', '5.1k', 'CC1', 'GND', 'CC1 pull-down: identifies the board as a USB device', S)
R('R9', '5.1k', 'CC2', 'GND', 'CC2 pull-down: identifies the board as a USB device', S)
part('U3', 'Power_Protection', 'USBLC6-2SC6', 'USBLC6-2SC6', 'Package_TO_SOT_SMD:SOT-23-6',
     {'1': 'HOST_DP', '6': 'HOST_DP', '3': 'HOST_DN', '4': 'HOST_DN', '5': 'HOST_VBUS', '2': 'GND'},
     'ESD on the uplink. Place at J4', S, 'USBLC6-2SC6', 'STMicroelectronics')

# --- 4/5. hubs (USB2514B: Multi-TT, 4 downstream ports each)
def hub(ref, s, sec, up, dn, vbus_src, n0, why):
    """s = net tag ('A'/'B'); n0 = first ref number for the hub's support parts."""
    k = iter(range(n0, n0 + 60))
    nx = lambda pre: f'{pre}{next(k)}'
    nets = {'30': up[1], '31': up[0], '32': f'XO_{s}', '33': f'XI_{s}', '34': f'PLLF_{s}', '35': f'RBIAS_{s}',
            '14': f'CRF_{s}', '26': f'RST_{s}', '27': f'VDET_{s}', '11': 'GND', '37': 'GND',
            '5': '+3V3', '10': '+3V3', '29': '+3V3', '36': '+3V3', '15': '+3V3', '23': '+3V3',
            '24': f'CFG0_{s}', '25': f'CFG1_{s}', '22': f'NREM1_{s}', '28': f'NREM0_{s}'}
    dmp = [('1', '2'), ('3', '4'), ('6', '7'), ('8', '9')]
    for (m, p_), (dp, dm) in zip(dmp, dn):
        nets[m], nets[p_] = dm, dp
    for i, (pp, oc) in enumerate([('12', '13'), ('16', '17'), ('18', '19'), ('20', '21')]):
        nets[pp], nets[oc] = f'PRTPWR{i+1}_{s}', f'OCS{i+1}_{s}'
    part(ref, 'Interface_USB', 'USB2514B_Bi', 'USB2514B', 'Package_DFN_QFN:QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm',
         nets, why, sec, 'USB2514B/M2', 'Microchip')
    part(nx('Y'), 'Device', 'Crystal_GND24', '24MHz', 'Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm',
         {'1': f'XI_{s}', '3': f'XO_{s}', '2': 'GND', '4': 'GND'}, 'Hub clock: 24 MHz, 12 pF load, +-30 ppm', sec,
         'X322524MSB4SI', 'Yangxing')
    C(nx('C'), '18pF', f'XI_{s}', 'GND', 'Crystal load: 2 x (12 pF - ~3 pF stray)', sec)
    C(nx('C'), '18pF', f'XO_{s}', 'GND', 'Crystal load', sec)
    R(nx('R'), '1M', f'XI_{s}', f'XO_{s}', 'Crystal bias resistor (VERIFY vs datasheet)', sec)
    R(nx('R'), '12k 1%', f'RBIAS_{s}', 'GND', 'USB PHY bias reference (12.0k 1%)', sec)
    C(nx('C'), '1uF', f'CRF_{s}', 'GND', 'Core regulator filter (CRFILT)', sec)
    C(nx('C'), '1uF', f'PLLF_{s}', 'GND', 'PLL regulator filter (PLLFILT)', sec)
    for _ in range(4):
        C(nx('C'), '100nF', '+3V3', 'GND', 'VDD33/VDDA33 decoupling: one per supply pin pair, at the pins', sec)
    C(nx('C'), '4.7uF', '+3V3', 'GND', 'Hub 3.3 V bulk', sec, C0805)
    R(nx('R'), '10k', '+3V3', f'RST_{s}', 'RESET_N pull-up', sec)
    C(nx('C'), '100nF', f'RST_{s}', 'GND', 'RESET_N delay: holds reset while 3V3 ramps', sec)
    R(nx('R'), '47k', vbus_src, f'VDET_{s}', f'VBUS_DET divider top: {vbus_src} 5 V -> 3.4 V', sec)
    R(nx('R'), '100k', f'VDET_{s}', 'GND', 'VBUS_DET divider bottom', sec)
    RN(nx('RN'), '10k', [f'CFG0_{s}', f'CFG1_{s}', f'NREM0_{s}', f'NREM1_{s}'], 'GND',
       'Straps low: CFG_SEL[1:0]=00 default config (self-powered), NON_REM[1:0]=00 all ports removable. '
       'VERIFY pin 28 LOCAL_PWR behaviour vs datasheet', sec)
    RN(nx('RN'), '10k', [f'PRTPWR{i}_{s}' for i in range(1, 5)], 'GND',
       'PRTPWR straps low = battery-charging off; ports are always powered through their own PTC', sec)
    RN(nx('RN'), '10k', [f'OCS{i}_{s}' for i in range(1, 5)], '+3V3',
       'Over-current inputs held inactive: PTCs protect the ports instead', sec)

hub('U4', 'A', 'hubA', ('HOST_DP', 'HOST_DN'),
    [('HUBB_DP', 'HUBB_DN'), ('P1_DP', 'P1_DN'), ('P2_DP', 'P2_DN'), ('P3_DP', 'P3_DN')], 'HOST_VBUS', 100,
    'Hub A (Multi-TT): upstream = host USB-C. DN1 -> hub B, DN2-4 -> USB-A 1-3')
hub('U5', 'B', 'hubB', ('HUBB_DP', 'HUBB_DN'),
    [('P4_DP', 'P4_DN'), ('P5_DP', 'P5_DN'), ('P6_DP', 'P6_DN'), ('ESP_DP', 'ESP_DN')], '+5V', 200,
    'Hub B (Multi-TT): upstream = hub A DN1. DN1-3 -> USB-A 4-6, DN4 -> ESP32-S3 native USB')

# --- 6. USB-A ports
S = 'ports'
for i in range(1, 7):
    dp, dn, vb = f'P{i}_DP', f'P{i}_DN', f'P{i}_VBUS'
    part(f'J{4 + i}', 'Connector', 'USB_A', f'USB-A {i}', 'Connector_USB:USB_A_Receptacle_GCT_USB1046',
         {'1': vb, '2': dn, '3': dp, '4': 'GND', '5': 'GND'},
         f'Peripheral port {i} (keyboard / mouse / webcam / spare). Rear edge', S, 'USB1046-GF-L-A', 'GCT')
    part(f'F{1 + i}', 'Device', 'Polyfuse', '0.75A', 'Fuse:Fuse_1206_3216Metric', {'1': '+5V', '2': vb},
         f'Port {i} current limit (0.75 A hold): a shorted device trips only its own port', S, '1206L075/13.2YR', 'Littelfuse')
    C(f'C{60 + i}', '22uF', vb, 'GND', f'Port {i} VBUS bulk (hot-plug)', S, C0805)
    part(f'U{5 + i}', 'Power_Protection', 'USBLC6-2SC6', 'USBLC6-2SC6', 'Package_TO_SOT_SMD:SOT-23-6',
         {'1': dp, '6': dp, '3': dn, '4': dn, '5': vb, '2': 'GND'}, f'Port {i} ESD, at the connector', S,
         'USBLC6-2SC6', 'STMicroelectronics')

# --- 7. ESP32-S3
S = 'mcu'
esp = {'1': 'GND', '40': 'GND', '41': 'GND', '2': '+3V3', '3': 'EN', '13': 'ESP_DN', '14': 'ESP_DP',
       '27': 'IO0', '36': 'U0RXD', '37': 'U0TXD', '4': 'EXP_IO4', '5': 'EXP_IO5', '24': 'LED_A', '25': 'LED_B'}
for n in [str(i) for i in range(4, 40)]:
    esp.setdefault(n, None)
part('U12', 'RF_Module', 'ESP32-S3-WROOM-1', 'ESP32-S3-WROOM-1', 'RF_Module:ESP32-S3-WROOM-1', esp,
     'ESP-NOW receiver for the wearable sensors. Native USB on hub B DN4 = serial + flashing (no CH340/auto-reset). '
     'Antenna overhangs the board edge, keep-out on both layers. -1U variant (u.FL) is a drop-in for an external antenna',
     S, 'ESP32-S3-WROOM-1-N8', 'Espressif')
C('C70', '10uF', '+3V3', 'GND', 'ESP32 bulk decoupling (Espressif guide)', S, C0805)
C('C71', '100nF', '+3V3', 'GND', 'ESP32 decoupling at the 3V3 pin', S)
R('R70', '10k', '+3V3', 'EN', 'EN pull-up (Espressif guide)', S)
C('C72', '1uF', 'EN', 'GND', 'EN delay: holds reset until 3V3 is stable', S)
part('SW1', 'Switch', 'SW_SPDT', 'ESP EN', 'Button_Switch_SMD:SW_SPDT_PCM12', {'2': 'EN', '1': 'GND', '3': None},
     'Hardware power gate (manual 2.2.4): OFF holds EN low = ESP32 in reset, ~0 mA. Rear edge, lever out', S,
     'PCM12SMTR', 'C&K')
part('SW2', 'Switch', 'SW_Push', 'RESET', 'Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A', {'1': 'EN', '2': 'GND'},
     'Reset button', S, 'TS-1187A-B-A-B', 'XKB Connection')
part('SW3', 'Switch', 'SW_Push', 'BOOT', 'Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A', {'1': 'IO0', '2': 'GND'},
     'Hold during reset for download mode (rarely needed: native USB auto-resets)', S, 'TS-1187A-B-A-B', 'XKB Connection')
R('R71', '10k', '+3V3', 'IO0', 'IO0 strap pull-up: normal boot', S)
R('R72', '1k', 'LED_A', 'LEDA_A', 'Status LED A current', S)
LED('D5', 'BLUE', 'LEDA_A', 'GND', 'ESP-NOW packet received (firmware, IO47)', S)
R('R73', '1k', 'LED_B', 'LEDB_A', 'Status LED B current', S)
LED('D6', 'YELLOW', 'LEDB_A', 'GND', 'Link lost / error (firmware, IO48)', S)
R('R74', '1k', '+3V3', 'LED33_A', '3V3 LED current', S)
LED('D7', 'GREEN', 'LED33_A', 'GND', '+3V3 present', S)
part('J11', 'Connector_Generic', 'Conn_01x06', 'EXPANSION', 'Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical',
     {'1': '+3V3', '2': 'GND', '3': 'U0TXD', '4': 'U0RXD', '5': 'EXP_IO4', '6': 'EXP_IO5'},
     'UART0 boot log + 2 GPIO (e.g. I2C status display). Optional, unpopulated by default', S, '', 'Generic')

# --- 8. test points
S = 'test'
for i, (net, why) in enumerate([('+12V', '12 V rail'), ('+5V', '5 V rail'), ('+3V3', '3.3 V rail'),
                                ('GND', 'ground'), ('HOST_VBUS', 'host VBUS (is the PC connected?)')]):
    part(f'TP{i+1}', 'Connector', 'TestPoint', net, 'TestPoint:TestPoint_Pad_D1.5mm', {'1': net},
         f'Test pad: {why}', S, mfr='-')

FLAGS = ['GND', '+12V', '+5V', 'VIN_RAW'] + [f'P{i}_VBUS' for i in range(1, 7)]

# section: (title, width)
SECTIONS = {
    'p12':   ('12 V INPUT, PROTECTION + OUTPUTS', 190),
    'reg':   ('5 V BUCK + 3.3 V LDO', 190),
    'host':  ('HOST USB-C (DATA ONLY)', 190),
    'hubA':  ('HUB A - USB2514B (MTT)', 190),
    'hubB':  ('HUB B - USB2514B (MTT)', 190),
    'ports': ('USB-A PORTS 1-6', 190),
    'mcu':   ('ESP32-S3 + POWER GATE + LEDS', 190),
    'test':  ('TEST PADS', 190),
}
COLUMNS = [['p12', 'reg', 'host'], ['hubA', 'hubB'], ['ports', 'mcu', 'test']]

# ---------------------------------------------------------------- build
libsyms, items = {}, []
refcount = {'#PWR': 0, '#FLG': 0}

def text_w(s): return len(s) * 1.0 + 1.5

def place_symbol(lib, name, ref, value, x, y, fp='', extra=None, in_bom=True, hide_ref=False, rot=0):
    key = f'{lib}:{name}'
    if key not in libsyms:
        libsyms[key] = get_symbol(lib, name)
    sym = libsyms[key]
    ps = pins(sym)
    ys = [p['y'] for p in ps] or [0]
    top, bot = y - max(ys), y - min(ys)
    def pr(k, v, px, py, hide=False, justify=None):
        eff = ['effects', ['font', ['size', '1.27', '1.27']]]
        if justify: eff.append(['justify', justify])
        if hide: eff.append(['hide', 'yes'])
        return ['property', Q(k), Q(v), ['at', f'{px:.2f}', f'{py:.2f}', '0'], eff]
    vertical = len(ps) <= 3 and all(p['angle'] in (90.0, 270.0) for p in ps)
    if vertical and not hide_ref:
        props = [pr('Reference', ref, x + 2.54, y - 1.0, justify='left'),
                 pr('Value', value, x + 2.54, y + 1.5, justify='left')]
    else:
        props = [pr('Reference', ref, x, top - 1.5, hide=hide_ref),
                 pr('Value', value, x, bot + 2.0, hide=hide_ref)]
    props += [pr('Footprint', fp, x, y, hide=True),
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
    place_symbol('power', net, f"#PWR{refcount['#PWR']:03d}", net, x, y, in_bom=False, hide_ref=True, rot=rot)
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
    ps = pins(get_symbol(p['lib'], p['sym']))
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
    # symbol bodies reach past one-sided pin rows (barrel jacks, USB-A): reserve at least +-8 mm
    return dict(x0=min(min(xs) - left, -8) - 2, x1=max(max(xs) + right, 8) + 2, y0=-max(ys) - up - 4, y1=-min(ys) + down + 4)

def flow(key, x0, y0, width, emit):
    """Row-wrap a section's parts; returns the section height. emit=False only measures."""
    cx, cy, rowh = x0 + 3, y0 + 8, 0
    placed = []
    for p in [q for q in P if q['section'] == key]:
        b = bbox(p)
        w, h = b['x1'] - b['x0'], b['y1'] - b['y0']
        if cx + w > x0 + width - 2 and cx > x0 + 3:
            cx, cy, rowh = x0 + 3, cy + rowh + 2, 0
        placed.append((p, snap(cx - b['x0']), snap(cy - b['y0'])))
        cx += w + 3
        rowh = max(rowh, h)
    height = cy + rowh + 3 - y0
    if emit:
        for p, sx, sy in placed:
            emit_part(p, sx, sy)
    return height

expected = {}
def emit_part(p, sx, sy):
    extra = {'MPN': p['mpn'], 'Manufacturer': p['mfr'], 'Purpose': p['purpose']}
    ps = place_symbol(p['lib'], p['sym'], p['ref'], p['value'], sx, sy, p['fp'], extra,
                      in_bom=not p['ref'].startswith('TP'))
    done = set()
    for q in ps:
        num = q['number']
        if num not in p['nets']:
            if q['etype'] == 'no_connect': continue
            raise SystemExit(f"{p['ref']} pin {num} ({q['name']}) unassigned")
        net = p['nets'][num]
        px, py = sx + q['x'], sy - q['y']
        if (round(px, 2), round(py, 2)) in done:
            if net: expected[(p['ref'], num)] = net
            continue
        done.add((round(px, 2), round(py, 2)))
        if net is None:
            items.append(['no_connect', ['at', f'{px:.2f}', f'{py:.2f}'], ['uuid', U()]])
            continue
        expected[(p['ref'], num)] = net
        out = int((q['angle'] + 180) % 360)
        dx, dy = round(math.cos(math.radians(out))), -round(math.sin(math.radians(out)))
        ex, ey = px + dx * G, py + dy * G
        wire(px, py, ex, ey)
        (power if net in POWER_NETS else label)(net, ex, ey, out)

# unique refs
refs = [p['ref'] for p in P]
dupes = {r for r in refs if refs.count(r) > 1}
assert not dupes, f'duplicate refs {dupes}'

X0, Y0, GAP = 15, 18, 5
col_x, max_y = X0, 0
for col in COLUMNS:
    y = Y0
    wcol = max(SECTIONS[k][1] for k in col)
    for key in col:
        title, w = SECTIONS[key]
        h = flow(key, col_x, y, w, emit=False)
        rect(col_x, y, col_x + w, y + h)
        text(title, col_x + 2, y + 4, size=2.0, bold=True)
        flow(key, col_x, y, w, emit=True)
        y += h + GAP
    max_y = max(max_y, y)
    col_x += wcol + GAP

# notes + PWR_FLAGs
ny = max_y + 2
rect(X0, ny, col_x - GAP, ny + 46)
text('NOTES', X0 + 2, ny + 4, size=2.0, bold=True)
notes = [
    'Lapdock carrier PCB - generated draft (gen_carrier.py). Every part has a hidden "Purpose" field.',
    'USB tree: host USB-C -> hub A (U4) DN1 -> hub B (U5). Ports: A.DN2-4 = USB-A 1-3, B.DN1-3 = USB-A 4-6, B.DN4 = ESP32-S3.',
    'HOST_VBUS never joins +5V: the board is self-powered from 12 V (manual step 4.5).',
    'VERIFY before ordering (datasheet not yet in repo): USB2514B straps (pins 22/24/25/28), RESET_N + VBUS_DET values,',
    '   crystal bias resistor; TPS565208 VFB = 0.760 V and L/Cout table for 5 V out.',
    'LAYOUT: USB pairs 90 ohm differential; ESP32 antenna overhangs the board edge with keep-out on both layers;',
    '   rear edge carries DC IN, host USB-C, 6x USB-A and the EN switch; 12 V OUT jacks face the eDP board.',
]
for i, n in enumerate(notes):
    text(n, X0 + 2, ny + 10 + i * 4)
text('PWR_FLAGs (ERC only):', X0 + 2, ny + 42)
for i, net in enumerate(FLAGS):
    x = snap(X0 + 60 + i * 22); y = snap(ny + 44)
    refcount['#FLG'] += 1
    place_symbol('power', 'PWR_FLAG', f"#FLG{refcount['#FLG']:02d}", 'PWR_FLAG', x, y - 2.54, in_bom=False, hide_ref=True)
    wire(x, y - 2.54, x, y)
    if net in POWER_NETS: power(net, x, y, 270)
    else: label(net, x, y, 270)

sch = ['kicad_sch', ['version', '20250114'], ['generator', Q('eeschema')], ['generator_version', Q('9.0')],
       ['uuid', Q(ROOT)], ['paper', Q('A1')],
       ['title_block', ['title', Q('Lapdock carrier PCB (12V / 2x MTT hub / ESP32-S3)')], ['date', Q('2026-12-03')],
        ['rev', Q('0.1')], ['comment', '1', Q('Generated draft - review before layout')]],
       ['lib_symbols'] + list(libsyms.values())] + items + [
       ['sheet_instances', ['path', Q('/'), ['page', Q('1')]]], ['embedded_fonts', 'no']]
open(OUT, 'w').write(dump(sch) + '\n')
json.dump({f'{r}.{p}': n for (r, p), n in expected.items()}, open(OUT + '.expected.json', 'w'), indent=0)
print('parts', len(P), 'pins wired', len(expected), 'sheet extent', col_x, max_y + 50)
