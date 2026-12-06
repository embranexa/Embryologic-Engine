"""Shared circuit blocks for schematic generators (design_principles.md ★3).

Every part is emitted through parts.csv (Emitter.part raises KeyError for anything not listed), so MPN,
manufacturer, LCSC, symbol and footprint come from one place. Each block's metadata (source reference,
layout sensitivity, validation status, replacement path) lives in Hardware/shared/pcb/blocks.csv under
the same block id as the function name.

Output format matches the generators' P list: dict(ref, lib, sym, value, fp, nets, purpose, section,
mpn, mfr) plus lcsc and dnp. A generator does `e = Emitter(P)` and calls blocks with its own refs, so
references stay stable across regenerations (the PCB stays linked).

test_blocks.py proves each block reproduces the board it came from, pin for pin.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parts

TP_FP = 'TestPoint:TestPoint_Pad_D1.5mm'


class Emitter:
    def __init__(self, P=None, lib=None):
        self.P = P if P is not None else []
        self.lib = parts.by_key(lib)

    def part(self, ref, key, nets, purpose, section, value=None, dnp=False):
        if key not in self.lib:
            raise KeyError(f'{ref}: part {key!r} not in parts.csv; add it there first')
        r = self.lib[key]
        if r['status'] == 'candidate':
            raise ValueError(f'{ref}: {key} is a candidate (unverified); approve it in parts.csv before use')
        lib, sym = r['symbol'].split(':', 1)
        self.P.append(dict(ref=ref, lib=lib, sym=sym, value=value or r['value'], fp=r['footprint'], nets=nets,
                           purpose=purpose, section=section, mpn=r['mpn'], mfr=r['manufacturer'],
                           lcsc=r['lcsc'], dnp=dnp, key=key))
        return self.P[-1]

    # two-terminal shorthands: key derived from value + size, e.g. R('R1', '10k', ...) -> R_10k_0603
    def R(self, ref, value, a, b, purpose, section, size='0603', dnp=False):
        v, *tol = value.split()
        key = f'R_{v}_1pct_{size}' if tol == ['1%'] else f'R_{v}_{size}'
        return self.part(ref, key, {'1': a, '2': b}, purpose, section, value=value, dnp=dnp)

    def C(self, ref, value, a, b, purpose, section, size='0603', dnp=False):
        return self.part(ref, f'C_{value.replace(" ", "")}_{size}', {'1': a, '2': b}, purpose, section,
                         value=value, dnp=dnp)

    def LED(self, ref, color, anode, cathode, purpose, section):
        return self.part(ref, f'LED_{color}_0603', {'2': anode, '1': cathode}, purpose, section)

    def TP(self, ref, net, why, section):
        """Test pad: not a BOM part (no parts.csv entry)."""
        self.P.append(dict(ref=ref, lib='Connector', sym='TestPoint', value=net, fp=TP_FP, nets={'1': net},
                           purpose=f'Test pad: {why}', section=section, mpn='', mfr='-', lcsc='', dnp=False,
                           key=None))


# ---------------------------------------------------------------- USB

def usb_c(e, r, sec, vbus='VBUS', dp='USB_DP', dn='USB_DN', cc=('CC1', 'CC2'), value=None, purpose=None,
          role='sink'):
    """USB-C 2.0 receptacle + CC pull-downs + USBLC6 ESD on D+/D-/VBUS.
    r: j, r_cc1, r_cc2, esd. role 'sink' (powered from USB) or 'device' (data only; VBUS just sensed)."""
    e.part(r['j'], 'J_USB-C_HRO-31-M-12',
           {'A1': 'GND', 'B1': 'GND', 'A12': 'GND', 'B12': 'GND', 'S1': 'GND',
            'A4': vbus, 'A9': vbus, 'B4': vbus, 'B9': vbus, 'A5': cc[0], 'B5': cc[1],
            'A6': dp, 'B6': dp, 'A7': dn, 'B7': dn, 'A8': None, 'B8': None},
           purpose or 'USB-C 2.0 receptacle', sec, value=value)
    why = 'tells USB-C host this is a 5 V sink' if role == 'sink' else 'identifies the board as a USB device'
    e.R(r['r_cc1'], '5.1k', cc[0], 'GND', f'CC1 pull-down: {why}', sec)
    e.R(r['r_cc2'], '5.1k', cc[1], 'GND', f'CC2 pull-down: {why}', sec)
    e.part(r['esd'], 'U_USBLC6-2SC6', {'1': dp, '6': dp, '3': dn, '4': dn, '5': vbus, '2': 'GND'},
           f'USB ESD protection on D+/D-/VBUS. Place close to {r["j"]}', sec)


# ---------------------------------------------------------------- LiPo power

def lipo_charger_mcp73831(e, r, sec, vin='VBUS', bat='+BATT', prog='2.7k', cap='4.7uF',
                          prog_net='CHG_PROG', stat_net='CHG_STAT', led_net='CHG_LED_A'):
    """MCP73831 single-cell charger, datasheet typical application, plus charge LED (on while charging).
    I_charge = 1000 / R_prog (mA, R in ohms): 2.7k -> ~370 mA.  r: u, r_prog, c_in, c_out, r_led, d_led."""
    e.part(r['u'], 'U_MCP73831', {'4': vin, '2': 'GND', '3': bat, '5': prog_net, '1': stat_net},
           'LiPo charger (4.2 V)', sec)
    e.R(r['r_prog'], prog, prog_net, 'GND', 'Sets charge current: 1000/R mA', sec)
    e.C(r['c_in'], cap, vin, 'GND', 'Charger input cap (MCP73831 datasheet)', sec)
    e.C(r['c_out'], cap, bat, 'GND', 'Charger output cap (MCP73831 datasheet)', sec)
    e.R(r['r_led'], '1k', vin, led_net, 'Charge LED current limit', sec)
    e.LED(r['d_led'], 'RED', led_net, stat_net, 'Charging indicator: on while charging, off when full', sec)


def power_path(e, r, sec, usb='VBUS', bat='+BATT', sys_='VSYS'):
    """Load sharing (Microchip AN1149 style): Schottky from USB, P-FET from battery that turns off while USB
    is present, so USB never back-feeds the LiPo.  r: d, q, r_gate."""
    e.part(r['d'], 'D_B5819W', {'2': usb, '1': sys_}, 'Power path: USB feeds system; blocks reverse flow', sec)
    e.part(r['q'], 'Q_AO3401A', {'1': usb, '3': bat, '2': sys_},
           'Power path: battery feeds system when USB absent; off when USB present', sec)
    e.R(r['r_gate'], '100k', usb, 'GND', 'Pulls P-FET gate low (battery on) when USB unplugged', sec)


def ldo_ap2112k(e, r, sec, vin='VSYS', vout='+3V3', en='LDO_EN', switch=True):
    """AP2112K-3.3 (600 mA, low dropout, LiPo-capable) with optional slide switch on EN.
    r: c_in, u, c_out, sw (if switch)."""
    e.C(r['c_in'], '10uF', vin, 'GND', 'LDO input cap (AP2112K datasheet)', sec)
    if switch:
        e.part(r['sw'], 'SW_PCM12', {'2': en, '1': vin, '3': 'GND'}, 'Power on/off: drives LDO enable', sec,
               value='POWER')
    e.part(r['u'], 'U_AP2112K-3.3', {'1': vin, '2': 'GND', '3': en if switch else vin, '5': vout},
           '3.3 V LDO, 600 mA (handles Wi-Fi TX bursts)', sec)
    e.C(r['c_out'], '10uF', vout, 'GND', 'LDO output cap (AP2112K datasheet)', sec)


def battery_divider(e, r, sec, bat='+BATT', sense='VBAT_SENSE'):
    """100k/100k: 4.2 V -> 2.1 V into an ADC1 pin, 100 nF for the sampling cap.  r: r_top, r_bot, c."""
    e.R(r['r_top'], '100k', bat, sense, 'Battery divider top: 4.2 V -> 2.1 V for ADC', sec)
    e.R(r['r_bot'], '100k', sense, 'GND', 'Battery divider bottom', sec)
    e.C(r['c'], '100nF', sense, 'GND', 'Steadies divider for ADC sampling', sec)


# ---------------------------------------------------------------- ESP32 cores

def _esp_support(e, r, sec, boot_net, bulk_size, buttons):
    e.C(r['c_bulk'], '10uF', '+3V3', 'GND', 'ESP32 bulk decoupling (Espressif guide)', sec, size=bulk_size)
    e.C(r['c_dec'], '100nF', '+3V3', 'GND', 'ESP32 decoupling, place at 3V3 pin (Espressif guide)', sec)
    e.R(r['r_en'], '10k', '+3V3', 'EN', 'EN pull-up (Espressif guide)', sec)
    e.C(r['c_en'], '1uF', 'EN', 'GND', 'EN delay: holds reset until 3V3 is stable (Espressif guide)', sec)
    e.R(r['r_boot'], '10k', '+3V3', boot_net, 'Boot strap pull-up: normal boot', sec)
    if buttons:
        e.part(r['sw_reset'], 'SW_TS-1187A', {'1': 'EN', '2': 'GND'}, 'Reset button', sec, value='RESET')
        e.part(r['sw_boot'], 'SW_TS-1187A', {'1': boot_net, '2': 'GND'},
               'Hold during reset for download mode (rarely needed with native USB)', sec, value='BOOT')


def esp32_c3_wroom02_core(e, r, sec, pins, bulk_size='0603', buttons=True):
    """ESP32-C3-WROOM-02 + Espressif-guide support: decoupling, EN RC, IO9 boot strap, IO2/IO8 strap
    pull-ups, BOOT/RESET. pins: {module pin: net} for the application GPIOs.
    r: u, c_bulk, c_dec, r_en, c_en, r_boot, r_io2, r_io8, sw_reset, sw_boot."""
    nets = {'1': '+3V3', '9': 'GND', '19': 'GND', '2': 'EN', '8': 'BOOT', '16': 'IO2', '7': 'IO8',
            '13': 'USB_DN', '14': 'USB_DP'}
    nets.update(pins)
    e.part(r['u'], 'U_ESP32-C3-WROOM-02', nets, 'MCU: Wi-Fi / ESP-NOW', sec)
    _esp_support(e, r, sec, 'BOOT', bulk_size, buttons)
    e.R(r['r_io2'], '10k', '+3V3', 'IO2', 'IO2 strap pull-up (must be high at boot)', sec)
    e.R(r['r_io8'], '10k', '+3V3', 'IO8', 'IO8 strap pull-up (must be high at boot)', sec)


def esp32_s3_wroom1_core(e, r, sec, pins, usb=('ESP_DP', 'ESP_DN'), bulk_size='0805', buttons=True):
    """ESP32-S3-WROOM-1 + Espressif-guide support: decoupling, EN RC, IO0 boot strap, BOOT/RESET.
    Native USB on module pins 13 (D-, GPIO19) / 14 (D+, GPIO20). pins: {module pin: net}.
    r: u, c_bulk, c_dec, r_en, c_en, r_boot, sw_reset, sw_boot."""
    nets = {'1': 'GND', '40': 'GND', '41': 'GND', '2': '+3V3', '3': 'EN', '27': 'IO0',
            '13': usb[1], '14': usb[0]}
    nets.update(pins)
    for n in range(4, 40):
        nets.setdefault(str(n), None)
    e.part(r['u'], 'U_ESP32-S3-WROOM-1', nets, 'MCU: Wi-Fi / ESP-NOW, native USB', sec)
    _esp_support(e, r, sec, 'IO0', bulk_size, buttons)


MINI1_GND = ('1', '2', '42', '43') + tuple(str(n) for n in range(46, 66))   # 46-65: centre thermal pads


def esp32_s3_mini1_core(e, r, sec, pins, usb=('ESP_DP', 'ESP_DN'), bulk_size='0805', buttons=True):
    """ESP32-S3-MINI-1 + Espressif-guide support: decoupling, EN RC, IO0 boot strap, BOOT/RESET.
    Datasheet v1.7 Table 3-1: GND 1, 2, 42, 43, 46-65; 3V3 = 3; EN = 45; IO0 = 4; native USB on pins
    23 (D-, GPIO19) / 24 (D+, GPIO20). pins: {module pin: net}. Unused GPIO pins are left unconnected.
    Not yet validated on hardware (blocks.csv). r: u, c_bulk, c_dec, r_en, c_en, r_boot, sw_reset, sw_boot."""
    nets = {p: 'GND' for p in MINI1_GND}
    nets.update({'3': '+3V3', '45': 'EN', '4': 'IO0', '23': usb[1], '24': usb[0]})
    nets.update(pins)
    for n in range(4, 45):
        nets.setdefault(str(n), None)
    e.part(r['u'], 'U_ESP32-S3-MINI-1', nets, 'MCU: Wi-Fi / ESP-NOW, native USB', sec)
    _esp_support(e, r, sec, 'IO0', bulk_size, buttons)


# ---------------------------------------------------------------- indicators

def status_led(e, r_ref, d_ref, color, src, sink, mid, r_val, purpose, sec):
    """src -> R -> mid -> LED -> sink. GPIO-driven: src=GPIO net, sink=GND. Power LED: src=rail."""
    e.R(r_ref, r_val, src, mid, f'{purpose}: LED current limit', sec)
    e.LED(d_ref, color, mid, sink, purpose, sec)
