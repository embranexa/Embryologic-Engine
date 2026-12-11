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
WIREPAD_FP = 'TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm'
SJ_FP = 'Jumper:SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm'


class Emitter:
    def __init__(self, P=None, lib=None):
        self.P = P if P is not None else []
        self.lib = parts.by_key(lib)
        self._n = {}

    def _push(self, d):
        if any(p['ref'] == d['ref'] for p in self.P):
            raise ValueError(f"duplicate reference {d['ref']}: give explicit refs before auto-allocated ones")
        self.P.append(d)
        return d

    def ref(self, prefix):
        """Next free reference for a prefix (R -> R1, R2, ...). Skips refs already placed by hand."""
        used = {p['ref'] for p in self.P}
        n = self._n.get(prefix, 0)
        while True:
            n += 1
            if f'{prefix}{n}' not in used:
                self._n[prefix] = n
                return f'{prefix}{n}'

    def retire(self, *refs):
        """Never auto-allocate these refs again (parts removed from a board): the refs after them keep their
        numbers, so the PCB, REMAINING.md and pre-routed clusters stay valid."""
        for r in refs:
            pre = r.rstrip('0123456789')
            self._n[pre] = max(self._n.get(pre, 0), int(r[len(pre):]))

    def part(self, ref, key, nets, purpose, section, value=None, dnp=False):
        if not ref:
            pre = ''.join(c for c in key.split('_')[0] if c.isalpha())
            ref = self.ref({'LED': 'D'}.get(pre, pre))
        if key not in self.lib:
            raise KeyError(f'{ref}: part {key!r} not in parts.csv; add it there first')
        r = self.lib[key]
        if r['status'] == 'candidate':
            raise ValueError(f'{ref}: {key} is a candidate (unverified); approve it in parts.csv before use')
        lib, sym = r['symbol'].split(':', 1)
        return self._push(dict(ref=ref, lib=lib, sym=sym, value=value or r['value'], fp=r['footprint'], nets=nets,
                               purpose=purpose, section=section, mpn=r['mpn'], mfr=r['manufacturer'],
                               lcsc=r['lcsc'], dnp=dnp, key=key, assembly=r.get('assembly', 'smt')))

    def SJ(self, ref, a, b, purpose, section):
        """Normally-closed solder jumper (tier A): copper only, not a BOM part. Cut the bridge to isolate."""
        self._push(dict(ref=ref or self.ref('JP'), lib='Jumper', sym='SolderJumper_2_Bridged', value='NC',
                           fp=SJ_FP, nets={'1': a, '2': b}, purpose=f'Tier-A isolation jumper: {purpose}',
                           section=section, mpn='', mfr='-', lcsc='', dnp=False, key=None))

    def PAD(self, ref, net, why, section):
        """Through-hole wire pad (2.0 mm, 1.0 mm drill): flying leads, COTS modules. Not a BOM part."""
        self._push(dict(ref=ref or self.ref('TP'), lib='Connector', sym='TestPoint', value=net, fp=WIREPAD_FP,
                           nets={'1': net}, purpose=f'Wire pad: {why}', section=section, mpn='', mfr='-',
                           lcsc='', dnp=False, key=None))

    def boundary(self, section, crossings, block):
        """Tier-A boundary (roadmap.md, Modularity tiers): for each (outer_net, inner_net, kind) put an NC solder
        jumper between the two nets, a test pad on each side of a rail, and one on the inner side of a signal.
        kind: 'rail' or 'signal'. High-speed USB pairs must not go through a boundary (impedance): route them
        straight and say so in the block. Returns {outer: inner}."""
        for outer, inner, kind in crossings:
            self.SJ(None, outer, inner, f'{block} {outer}', section)
            if kind == 'rail':
                self.TP(None, outer, f'{block} boundary, supply side', section)
            self.TP(None, inner, f'{block} boundary, block side', section)
        return {o: i for o, i, _ in crossings}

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
        self._push(dict(ref=ref or self.ref('TP'), lib='Connector', sym='TestPoint', value=net, fp=TP_FP, nets={'1': net},
                           purpose=f'Test pad: {why}', section=section, mpn='', mfr='-', lcsc='', dnp=False,
                           key=None))


# ---------------------------------------------------------------- USB

def usb_c(e, r, sec, vbus='VBUS', dp='USB_DP', dn='USB_DN', cc=('CC1', 'CC2'), value=None, purpose=None,
          role='sink', esd='U_USBLC6-2SC6'):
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
    esd_part(e, r['esd'], dp, dn, vbus, f'USB ESD protection on D+/D-/VBUS. Place close to {r["j"]}', sec, esd)


def esd_part(e, ref, a, b, ref_net, purpose, sec, part='U_USBLC6-2SC6', one_channel=True):
    """Two-line ESD array in SOT-23-6. USBLC6-2SC6: each line in on one pin and out on the opposite (1/6, 3/4).
    SRV05-4 (preferred-extended, no feeder fee): one_channel -> ONE channel per line (1, 3), 4 and 6 open, so a
    line sees 3.5 pF typ / 5 pF max, close to the USBLC6's 2.5 / 3.5 pF (use on USB). one_channel=False wires it
    like the USBLC6 (1/6, 3/4): ~7 pF per line, fine where capacitance doesn't matter (I2C: 400 pF budget).
    Pin 5 = VBUS / REF, pin 2 = GND on both."""
    if part == 'U_SRV05-4' and one_channel:
        nets = {'1': a, '3': b, '4': None, '6': None, '5': ref_net, '2': 'GND'}
    else:
        nets = {'1': a, '6': a, '3': b, '4': b, '5': ref_net, '2': 'GND'}
    return e.part(ref, part, nets, purpose, sec)


# ---------------------------------------------------------------- LiPo power

def lipo_charger_mcp73831(e, r, sec, vin='VBUS', bat='+BATT', prog='2.7k', cap='4.7uF',
                          prog_net='CHG_PROG', stat_net='CHG_STAT', led_net='CHG_LED_A', chip='U_MCP73831',
                          shunt_size='0603'):
    """MCP73831 single-cell charger, datasheet typical application, plus charge LED (on while charging).
    I_charge = 1000 / R_prog (mA, R in ohms): 2.7k -> ~370 mA.  r: u, r_prog, c_in, c_out, r_led, d_led
    (+ r_shunt, the CHRG pull-up, with chip='U_TP4054').
    chip='U_TP4054': pin-compatible preferred-extended clone (same pins, same 1000/R_prog). Its CHRG pin is
    open-drain with a ~20 uA weak pull-down once charging ends, where the MCP73831 drives STAT high. A 47k pull-up
    from vin to CHRG (in parallel with the R_led + LED branch) holds that branch below ~0.94 V, so the LED stays
    dark; while charging it adds ~0.1 mA. Pull-up rather than an LED shunt so it can sit anywhere on either net."""
    e.part(r['u'], chip, {'4': vin, '2': 'GND', '3': bat, '5': prog_net, '1': stat_net},
           'LiPo charger (4.2 V)', sec, value='TP4054' if chip == 'U_TP4054' else None)
    if chip == 'U_TP4054':
        e.R(r.get('r_shunt'), '47k', vin, stat_net,
            'CHRG pull-up: keeps the charge LED dark on the TP4054 done-state 20 uA pull-down', sec, size=shunt_size)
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


def ldo_ap2112k(e, r, sec, vin='VSYS', vout='+3V3', en='LDO_EN', switch=True, ext_en=False):
    """AP2112K-3.3 (600 mA, low dropout, LiPo-capable) with optional slide switch on EN.
    ext_en: EN comes from elsewhere (e.g. the host's switch through a module header); no switch here.
    r: c_in, u, c_out, sw (if switch)."""
    e.C(r['c_in'], '10uF', vin, 'GND', 'LDO input cap (AP2112K datasheet)', sec)
    if switch:
        e.part(r['sw'], 'SW_PCM12', {'2': en, '1': vin, '3': 'GND'}, 'Power on/off: drives LDO enable', sec,
               value='POWER')
    e.part(r['u'], 'U_AP2112K-3.3', {'1': vin, '2': 'GND', '3': en if (switch or ext_en) else vin, '5': vout},
           '3.3 V LDO, 600 mA (handles Wi-Fi TX bursts)', sec)
    e.C(r['c_out'], '10uF', vout, 'GND', 'LDO output cap (AP2112K datasheet)', sec)


def battery_divider(e, r, sec, bat='+BATT', sense='VBAT_SENSE', what='Battery', scale='4.2 V -> 2.1 V'):
    """100k/100k halving divider into an ADC1 pin (default: 4.2 V -> 2.1 V), 100 nF for the sampling cap.
    what/scale: label only, for other rails (e.g. 'USB sense', '5 V -> 2.5 V').  r: r_top, r_bot, c."""
    e.R(r['r_top'], '100k', bat, sense, f'{what} divider top: {scale} for ADC', sec)
    e.R(r['r_bot'], '100k', sense, 'GND', f'{what} divider bottom', sec)
    e.C(r['c'], '100nF', sense, 'GND', 'Steadies divider for ADC sampling', sec)


# ---------------------------------------------------------------- ESP32 cores

def _esp_support(e, r, sec, boot_net, bulk_size, buttons, vcc='+3V3'):
    e.C(r['c_bulk'], '10uF', vcc, 'GND', 'ESP32 bulk decoupling (Espressif guide)', sec, size=bulk_size)
    e.C(r['c_dec'], '100nF', vcc, 'GND', 'ESP32 decoupling, place at 3V3 pin (Espressif guide)', sec)
    e.R(r['r_en'], '10k', vcc, 'EN', 'EN pull-up (Espressif guide)', sec)
    e.C(r['c_en'], '1uF', 'EN', 'GND', 'EN delay: holds reset until 3V3 is stable (Espressif guide)', sec)
    e.R(r['r_boot'], '10k', vcc, boot_net, 'Boot strap pull-up: normal boot', sec)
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


def esp32_s3_mini1_core(e, r, sec, pins, usb=('ESP_DP', 'ESP_DN'), bulk_size='0805', buttons=True, vcc='+3V3'):
    """ESP32-S3-MINI-1 + Espressif-guide support: decoupling, EN RC, IO0 boot strap, BOOT/RESET.
    Datasheet v1.7 Table 3-1: GND 1, 2, 42, 43, 46-65; 3V3 = 3; EN = 45; IO0 = 4; native USB on pins
    23 (D-, GPIO19) / 24 (D+, GPIO20). pins: {module pin: net}. Unused GPIO pins are left unconnected.
    Not yet validated on hardware (blocks.csv). r: u, c_bulk, c_dec, r_en, c_en, r_boot, sw_reset, sw_boot."""
    nets = {p: 'GND' for p in MINI1_GND}
    nets.update({'3': vcc, '45': 'EN', '4': 'IO0', '23': usb[1], '24': usb[0]})
    nets.update(pins)
    for n in range(4, 45):
        nets.setdefault(str(n), None)
    e.part(r['u'], 'U_ESP32-S3-MINI-1', nets, 'MCU: Wi-Fi / ESP-NOW, native USB', sec)
    _esp_support(e, r, sec, 'IO0', bulk_size, buttons, vcc)


# ESP32-S3 SuperMini (COTS dev board, ESP32-S3FH4R2, ~23.5 x 18 mm, USB-C, ME6217 3.3 V LDO, ceramic antenna at
# the end opposite the USB). Edge pins, USB end first, top view with the USB up: left edge TX(43) RX(44) 1-7,
# right edge 5V 3V3-side: 5V GND 3V3 13 12 11 10 9 8. User-confirmed against the listing 2026-12-10.
SUPERMINI_L = [43, 44, 1, 2, 3, 4, 5, 6, 7]                 # socket J pin n -> GPIO
SUPERMINI_R = ['5V', 'GND', '3V3', 13, 12, 11, 10, 9, 8]


def esp32_s3_supermini_sockets(e, sec, pins, refs=('J1', 'J7'), vbus='VSYS', vcc='+3V3'):
    """Two 1x9 sockets for a plug-in ESP32-S3 SuperMini (replaces the ESP32-S3-MINI-1, which JLC lists as
    Standard-only). pins: {GPIO: net}; unused GPIOs stay unconnected. The module's 5V pin IS its USB VBUS (no
    diode, per the SuperMini schematic) and feeds its own ME6217 LDO: vbus is both the USB supply out to the hub
    (charger) and the battery input (through the hub's OR diode). 3V3 = the module LDO output, 800 mA: the hub's
    +3V3 rail (pods, LEDs, pull-ups). The module carries its own decoupling, EN RC, BOOT/RESET buttons."""
    left = {str(i + 1): pins.get(g) for i, g in enumerate(SUPERMINI_L)}
    right = {}
    for i, g in enumerate(SUPERMINI_R):
        right[str(i + 1)] = {'5V': vbus, 'GND': 'GND', '3V3': vcc}.get(g) if isinstance(g, str) else pins.get(g)
    used = set(pins) - set(SUPERMINI_L) - {g for g in SUPERMINI_R if not isinstance(g, str)}
    if used:
        raise ValueError(f'GPIOs not on the SuperMini edge: {sorted(used)}')
    e.part(refs[0], 'J_SKT_1x09_2.54', left, 'ESP32-S3 SuperMini socket, left row (TX, RX, GPIO1-7; pin 1 at the '
           'USB end)', sec, value='MINI L')
    e.part(refs[1], 'J_SKT_1x09_2.54', right, 'ESP32-S3 SuperMini socket, right row (5V, GND, 3V3, GPIO13-8; pin 1 '
           'at the USB end)', sec, value='MINI R')


def lipo_switch_or(e, sec, bat='+BATT', sw_net='BATT_SW', gate='PWR_G', out='VSYS', sw_ref=None):
    """LiPo -> P-FET load switch -> Schottky -> out (the SuperMini 5V / VBUS pin). The enclosure-wall switch on
    the GH-3 port (SPST between pins 1 and 2) pulls the gate low = on; open or unplugged = off (100k gate
    pull-up). Only gate current runs down the switch lead. The Schottky ORs the battery with USB: on USB, out
    sits at ~5 V and the diode blocks, so USB runs the board and charges the cell (through the charger, which
    takes out as its input). With the switch off, plugging in USB still powers the ESP (as on any USB board).
    Battery-only, out = V_bat - ~0.3 V into the module's LDO: 3.3 V holds down to a cell at ~3.6 V, then tracks
    it (the ESP32-S3 runs to 3.0 V). AO3401A source on the cell, so its body diode cannot bypass the switch."""
    e.part(None, 'Q_AO3401A', {'1': gate, '2': bat, '3': sw_net}, 'Power switch: P-FET, gate low = on', sec)
    e.R(None, '100k', bat, gate, 'Power switch gate pull-up: off when the switch is open or unplugged', sec)
    e.part(sw_ref, 'J_GH-3_SMD', {'1': gate, '2': 'GND', '3': 'GND', 'MP': 'GND'},
           'Power switch port (switch in the enclosure wall, SPST pins 1-2): closed = on', sec, value='PWR SW')
    e.part(None, 'D_B5819W', {'2': sw_net, '1': out},
           'Battery OR diode into the SuperMini 5V pin: blocks USB from back-feeding the cell', sec)


# ---------------------------------------------------------------- indicators

def status_led(e, r_ref, d_ref, color, src, sink, mid, r_val, purpose, sec):
    """src -> R -> mid -> LED -> sink. GPIO-driven: src=GPIO net, sink=GND. Power LED: src=rail."""
    e.R(r_ref, r_val, src, mid, f'{purpose}: LED current limit', sec)
    e.LED(d_ref, color, mid, sink, purpose, sec)


# ================================================================ Phase 1 blocks (roadmap.md)
# These take an optional refs dict r; any ref left out is auto-allocated (e.ref), which is stable as long as
# the generator emits blocks in the same order. Every datasheet decision is in docs/datasheet_audit.md.

def _g(r, k):
    return (r or {}).get(k)


# ---------------------------------------------------------------- 12 V input

def p12_input_protection(e, sec, vin='VIN_RAW', out='+12V', r=None):
    """Fuse -> reverse-polarity P-FET (ideal diode) -> TVS + bulk. Source: TI SLVA139 P-FET reverse
    protection; carrier REMAINING.md item 3 (TVS SMBJ12A: 13.3 V min breakdown, under the TPS565208's
    19 V abs max more often than the SMBJ15A). The TVS uses a polarised symbol: pad 1 = cathode = +12V.
    r: f, q, r_g, d_z, tvs, c."""
    vf = 'VIN_F'
    e.part(_g(r, 'f'), 'F_5A_NANO2', {'1': vin, '2': vf},
           'Input fuse: eDP board ~1-1.5 A + buck ~2 A at full USB load. Fast 5 A', sec)
    e.part(_g(r, 'q'), 'Q_DMP3013SFV', {'5': vf, '1': out, '2': out, '3': out, '4': 'Q_REV_G'},
           'Reverse-polarity protection (P-FET ideal diode): body diode starts it, then the channel shorts it '
           '(~10 mOhm). Reversed plug = gate off, nothing powers', sec)
    e.R(_g(r, 'r_g'), '10k', 'Q_REV_G', 'GND', 'Pulls the P-FET gate low so it turns on with a correct input', sec)
    e.part(_g(r, 'd_z'), 'D_BZT52C10', {'1': out, '2': 'Q_REV_G'},
           'Clamps P-FET gate-source to 10 V (hot-plug spikes)', sec)
    e.part(_g(r, 'tvs'), 'D_SMBJ12A', {'1': out, '2': 'GND'},
           'Unidirectional TVS on +12V (cathode = pad 1 = +12V): clamps hot-plug ringing on the umbilical. '
           '13.3 V min breakdown', sec)
    e.C(_g(r, 'c'), '10uF 25V', out, 'GND', '+12V bulk at the input', sec, size='1206')


# ---------------------------------------------------------------- 12 V -> 5 V buck (tier A + tier B)

def buck_5v_tps565208(e, sec, vin='+12V', vout='+5V', r=None):
    """TPS565208 12 V -> 5.0 V, datasheet typical application (SLVSE72B §8.2). Tier A: NC jumpers on +12V in
    and +5V out, test pads both sides. Tier B (roadmap D5): four 2.0 mm wire pads VIN / GND / GND / +5V on
    the OUTER nets, so a COTS module (Mini560 / XL4015) solders in after both jumpers are cut.
    Cout: 2 x 22 uF fitted; 2 x 47 uF bulk DNP (datasheet Table 2 allows 20-68 uF; fit only after a clean
    load-step test). Vout = 0.760 x (1 + 56k/10k) = 5.02 V. EN divider 100k/22k: starts at ~8.2 V in."""
    bi, bo = 'BUCK_VIN', 'BUCK_VOUT'
    e.boundary(sec, [(vin, bi, 'rail'), (vout, bo, 'rail')], 'buck')
    e.part(_g(r, 'u'), 'U_TPS565208', {'3': bi, '1': 'GND', '2': 'BUCK_SW', '6': 'BUCK_BST', '4': 'BUCK_FB',
                                       '5': 'BUCK_EN'},
           '12 V -> 5 V, 5 A sync buck: 6 USB ports x 0.5 A + ESP32 + hubs ~3.7 A worst case. '
           'Copy the datasheet layout (§10.2): tight Cin / IC / L loop, short SW node, FB away from SW', sec)
    for _ in range(2):
        e.C(None, '10uF 25V', bi, 'GND', 'Buck input cap at U VIN (datasheet §8.2.2.4: > 10 uF ceramic)', sec, size='1206')
    e.C(None, '100nF', bi, 'GND', 'Buck HF input decoupling, tight to VIN/GND', sec)
    e.C(None, '100nF', 'BUCK_BST', 'BUCK_SW', 'Bootstrap cap (datasheet §8.2.2.5)', sec)
    e.part(_g(r, 'l'), 'L_4.7uH_SRP7028A', {'1': 'BUCK_SW', '2': bo},
           'Buck inductor: datasheet Table 2 range 3.3-4.7 uH at 5 V out; Isat 10 A', sec)
    e.R(None, '56k 1%', bo, 'BUCK_FB', 'Feedback top: Vout = 0.760 V x (1 + 56k/10k) = 5.02 V', sec)
    e.R(None, '10k 1%', 'BUCK_FB', 'GND', 'Feedback bottom', sec)
    e.R(None, '100k', bi, 'BUCK_EN', 'EN divider top: buck starts above ~8.2 V input (UVLO)', sec)
    e.R(None, '22k', 'BUCK_EN', 'GND', 'EN divider bottom', sec)
    for _ in range(2):
        e.C(None, '22uF 10V', bo, 'GND', 'Buck output cap (datasheet Table 2)', sec, size='1206')
    for _ in range(2):
        e.C(None, '47uF 10V', bo, 'GND', 'Bulk for USB hot-plug: DNP (Cout limit 68 uF). Fit after a load-step '
                                           'test', sec, size='1210', dnp=True)
    for net, what in [(vin, 'VIN (12 V)'), ('GND', 'GND'), ('GND', 'GND'), (vout, '+5V out')]:
        e.PAD(None, net, f'COTS buck bypass {what}: cut both buck jumpers, wire a 5 V module here', sec)


# ---------------------------------------------------------------- 5 V -> 3.3 V LDO (carrier)

def ldo_ams1117(e, sec, vin='+5V', vout='+3V3', r=None):
    """AMS1117-3.3 from 5 V only (1.1 V dropout). 10 uF in, 22 uF ceramic out: the datasheet asks for 22 uF
    tantalum, but allows ceramic when ADJ is not bypassed (fixed version). ~0.8 W at 0.5 A: tab on copper."""
    e.C(_g(r, 'c_in'), '10uF', vin, 'GND', 'LDO input cap', sec, size='0805')
    e.part(_g(r, 'u'), 'U_AMS1117-3.3', {'3': vin, '1': 'GND', '2': vout},
           '3.3 V for hubs + ESP32 (~0.5 A peak, ~0.8 W: tab on copper)', sec)
    e.C(_g(r, 'c_out'), '22uF', vout, 'GND', 'LDO output cap (stability)', sec, size='0805')


# ---------------------------------------------------------------- USB hub

def usb_hub_usb2514b(e, sec, tag, up, dn, vbus_det, reset='HUB_RESET_N', reset_rc=True, vcc='+3V3'):
    """One USB2514B (Multi-TT, 4 downstream) per Microchip DS00001692E. Changes vs the old carrier (REMAINING.md
    item 3): no 1M crystal bias (internal, §7.1); CRFILT / PLLFILT 100 nF (Table 3-2); straps CFG_SEL0/1 and
    NON_REM0/1 as four discrete 47k to GND (Table 3-3: 47-100k on LED-shared pins; discrete basic parts avoid
    the extended 47k array); VBUS_DET 100k/100k from a detachable upstream, or tied to +3V3 for a permanently
    attached one (Table 3-2). PRTPWR straps down (BC off), OCS_N up (PTCs protect the ports).
    up: (dp, dn). dn: 4 x (dp, dn). vbus_det: net of the upstream VBUS, or None to tie to +3V3.
    reset_rc: place the 10k / 100 nF RESET_N delay (once per reset net).
    vcc: the hubs' 3.3 V net (a tier-A rail behind a jumper, e.g. HUB_3V3 on the carrier)."""
    s = tag
    nets = {'31': up[0], '30': up[1], '32': f'XO_{s}', '33': f'XI_{s}', '34': f'PLLF_{s}', '35': f'RBIAS_{s}',
            '14': f'CRF_{s}', '26': reset, '27': f'VDET_{s}' if vbus_det else vcc, '11': 'GND', '37': 'GND',
            '5': vcc, '10': vcc, '29': vcc, '36': vcc, '15': vcc, '23': vcc,
            '24': f'CFG0_{s}', '25': f'CFG1_{s}', '22': f'NREM1_{s}', '28': f'NREM0_{s}'}
    for (m, p_), (dp, dm) in zip([('1', '2'), ('3', '4'), ('6', '7'), ('8', '9')], dn):
        nets[m], nets[p_] = dm, dp
    for i, (pp, oc) in enumerate([('12', '13'), ('16', '17'), ('18', '19'), ('20', '21')]):
        nets[pp], nets[oc] = f'PRTPWR{i+1}_{s}', f'OCS{i+1}_{s}'
    e.part(None, 'U_USB2514B', nets, f'USB hub {s} (Multi-TT, 4 downstream). Copy the Microchip EVB layout: '
                                     'decoupling at each VDD pin, crystal within 5 mm', sec)
    e.part(None, 'Y_24MHz_3225', {'1': f'XI_{s}', '3': f'XO_{s}', '2': 'GND', '4': 'GND'},
           'Hub clock: 24 MHz, CL 20 pF (X322524MSB4SI, LCSC C15643 listing; checked 2026-12-05)', sec)
    e.C(None, '33pF', f'XI_{s}', 'GND', 'Crystal load: C = 2 x CL - Cstray = 2 x 20 - ~6 pF ~ 33 pF (Fig. 7-2, Note 7-2)', sec)
    e.C(None, '33pF', f'XO_{s}', 'GND', 'Crystal load', sec)
    e.R(None, '12k 1%', f'RBIAS_{s}', 'GND', 'USB PHY bias reference: 12.0k 1% (Table 3-2)', sec)
    e.C(None, '100nF', f'CRF_{s}', 'GND', 'Core regulator filter, <= 0.1 uF low ESR (Table 3-2)', sec)
    e.C(None, '100nF', f'PLLF_{s}', 'GND', 'PLL regulator filter, <= 0.1 uF low ESR (Table 3-2)', sec)
    for _ in range(4):
        e.C(None, '100nF', vcc, 'GND', 'VDD33 / VDDA33 decoupling: one per supply pin pair, at the pins', sec)
    e.C(None, '4.7uF', vcc, 'GND', 'Hub 3.3 V bulk', sec, size='0805')
    if reset_rc:
        e.R(None, '10k', vcc, reset, 'RESET_N pull-up', sec)
        e.C(None, '100nF', reset, 'GND', 'RESET_N delay: tau 1 ms, holds reset while 3V3 ramps (§5.5.1)', sec)
    if vbus_det:
        e.R(None, '100k', vbus_det, f'VDET_{s}', 'VBUS_DET divider top: 5 V -> 2.5 V (Table 3-2 suggests 2 x 100k)', sec)
        e.R(None, '100k', f'VDET_{s}', 'GND', 'VBUS_DET divider bottom', sec)
    for n, why in [(f'CFG0_{s}', 'CFG_SEL0'), (f'CFG1_{s}', 'CFG_SEL1'), (f'NREM0_{s}', 'NON_REM0 / LOCAL_PWR'),
                   (f'NREM1_{s}', 'NON_REM1')]:
        e.R(None, '47k', n, 'GND', f'{why} strap low: CFG_SEL=00 default config (self-powered), NON_REM=00 all '
                                   'ports removable. 47k: pin is LED-shared (Table 3-3)', sec)
    rn = lambda sigs, common, purpose: e.part(None, 'RN_10k_4x0603',
                                              {**{str(1 + i): x for i, x in enumerate(sigs)},
                                               **{str(8 - i): common for i in range(4)}}, purpose, sec)
    rn([f'PRTPWR{i}_{s}' for i in range(1, 5)], 'GND',
       'PRTPWR / BC_EN straps low = battery charging off; ports always powered through their own PTC')
    rn([f'OCS{i}_{s}' for i in range(1, 5)], vcc, 'OCS_N held inactive: PTCs protect the ports instead')


def usb_a_port_protected(e, sec, n, dp, dn, supply='+5V', j_ref=None, internal=None, j_key='J_USB-A_HRO_U-A-24DS'):
    """Downstream USB-A: PTC 0.75 A hold, 22 uF VBUS bulk behind it, USBLC6 at the connector. j_key: the socket,
    default the HRO U-A-24DS-W-1 mid-mount (rev 0.5, ~3.8 mm above the board, needs a board cut-out); the older
    XKB U231 USB 3.0 receptacle (SuperSpeed pins left open) is still accepted.
    internal: label of a port that faces into the enclosure (e.g. 'INT1' for the keyboard / touchscreen)."""
    vb = f'P{n}_VBUS'
    what = f'Internal port {internal} (inside the enclosure)' if internal else f'Peripheral port {n}'
    if j_key == 'J_USB-A_XKB_U231':
        e.part(j_ref, j_key, {'1': vb, '2': dn, '3': dp, '4': 'GND', '7': 'GND', '10': 'GND',
                              '5': None, '6': None, '8': None, '9': None},
               f'{what}. USB 2.0 only: SuperSpeed pins unconnected', sec,
               value=f'USB-A {internal}' if internal else f'USB-A {n}')
    else:
        e.part(j_ref, j_key, {'1': vb, '2': dn, '3': dp, '4': 'GND', '5': 'GND'},
               f'{what}. Mid-mount: sits in a board cut-out, shell legs to GND', sec,
               value=f'USB-A {internal}' if internal else f'USB-A {n}')
    e.part(None, 'F_PTC_0.75A_1206', {'1': supply, '2': vb},
           f'Port {n} current limit (0.75 A hold): a shorted device trips only its own port', sec)
    e.C(None, '22uF', vb, 'GND', f'Port {n} VBUS bulk (hot-plug)', sec, size='0805')
    e.part(None, 'U_USBLC6-2SC6', {'1': dp, '6': dp, '3': dn, '4': dn, '5': vb, '2': 'GND'},
           f'Port {n} ESD, at the connector', sec)


# ---------------------------------------------------------------- unit distal front end

# Insole (WALFRONT 16-zone) tail, unit_board_plan.md §3.3: pins 7/15 common, 10 NC (-> GND), 20 NC (-> ID).
FPC_ZONE_PINS = ['1', '2', '3', '4', '5', '6', '8', '9', '11', '12', '13', '14', '16', '17', '18', '19']
FPC_GEO = [0, 1, 2, 3, 5, 6, 7, 4, 12, 13, 8, 9, 15, 14, 11, 10]   # geometric zone per FPC_ZONE_PINS entry (ss_v2)
MUX_IN = ['9', '8', '7', '6', '5', '4', '3', '2', '23', '22', '21', '20', '19', '18', '17', '16']  # I0..I15 pins


def distal_mux_read(e, sec, ch_of=None, pd=('10k', '47k', '220k'), fpc_ref=None):
    """unit_board_plan.md §3.2: insole FPC -> CD74HC4067 -> COM with three firmware-switched pull-downs (R_A..R_C
    to PD_A..PD_C: GPIO low = in, hi-Z = out) -> MCP6001 unity buffer -> DISTAL_ADC. Sensors are excited from
    3V3_SNS, an AO3401A load switch (SNS_EN active low, 100k gate pull-up keeps it off through boot). ID pin to
    ID_ADC with a DNP pull-up. ch_of: mux channel per FPC_ZONE_PINS entry (default: ss_v2 order). Pull-downs
    are 0805 for hand-swapping (D7 starting values 10k / 47k / 220k). Returns CH_TO_ZONE for firmware."""
    ch_of = ch_of or [15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0]
    j = {p: f'Z{FPC_GEO[i]}' for i, p in enumerate(FPC_ZONE_PINS)}
    j.update({'7': '3V3_SNS', '15': '3V3_SNS', '10': 'GND', '20': 'ID_ADC', 'MP': 'GND'})
    e.part(fpc_ref, 'J_FPC20_1.0_LCSC', j,
           'Distal FPC (insole tail plugs in directly). Double-sided contacts: tail works either way up, but a '
           'flipped tail reverses pin order: silkscreen the contact side. Nets Zn = geometric zone', sec)
    mux = {MUX_IN[ch_of[i]]: f'Z{FPC_GEO[i]}' for i in range(16)}
    mux.update({'24': '+3V3', '12': 'GND', '15': 'GND', '1': 'MUX_COM', '10': 'S0', '11': 'S1', '14': 'S2', '13': 'S3'})
    e.part(None, 'U_CD74HC4067', mux, '16:1 mux: selected zone -> COM. ~E tied low (always enabled)', sec)
    e.C(None, '100nF', '+3V3', 'GND', 'Mux decoupling', sec)
    for res, gpio in zip(pd, ('PD_A', 'PD_B', 'PD_C')):
        e.R(None, res, 'MUX_COM', gpio, f'Switched pull-down {gpio[-1]}: GPIO low = in, hi-Z = out. '
                                        'Hand-swappable 0805 (D7)', sec, size='0805')
    e.part(None, 'U_MCP6001', {'3': 'MUX_COM', '4': 'DISTAL_ADC', '1': 'DISTAL_ADC', '5': '+3V3', '2': 'GND'},
           'Unity-gain buffer: high source impedance never loads the ESP ADC sample cap', sec)
    e.C(None, '100nF', '+3V3', 'GND', 'Op-amp decoupling', sec)
    e.part(None, 'Q_AO3401A', {'1': 'SNS_EN', '2': '+3V3', '3': '3V3_SNS'},
           '3V3_SNS load switch: on only during a scan (SNS_EN low = on)', sec)
    e.R(None, '100k', '+3V3', 'SNS_EN', 'Gate pull-up: 3V3_SNS off through boot and while SNS_EN floats', sec)
    e.C(None, '1uF', '3V3_SNS', 'GND', '3V3_SNS reservoir (small: limits switch-on inrush from +3V3)', sec)
    e.C(None, '100nF', '3V3_SNS', 'GND', '3V3_SNS HF decoupling at the FPC', sec)
    e.R(None, '10k', '3V3_SNS', 'ID_ADC', 'ID pull-up, DNP: fit if a breakout carries an ID resistor (§3.4)', sec,
        dnp=True)
    return [FPC_GEO[ch_of.index(c)] for c in range(16)]


def fmg_channel(e, sec, excite='3V3_SNS', adc='FMG_ADC', pd='10k'):
    """FMG FSR on GH-2 (pin 1 = FSR_A to the excitation rail, pin 2 = FSR_B to pull-down + ADC1).
    10k 0805 pull-down (hand-swappable), 100 nF for the ADC sample."""
    e.part(None, 'J_GH-2_SMD', {'1': excite, '2': adc, 'MP': 'GND'}, 'FMG FSR (strap on bicep / quad)', sec)
    e.R(None, pd, adc, 'GND', 'FMG divider pull-down. Hand-swappable 0805', sec, size='0805')
    e.C(None, '100nF', adc, 'GND', 'Steadies the FMG divider for ADC sampling', sec)


def ir_led_driver(e, sec, gate='IR_GATE', led_k='LED_K'):
    """Reserved active-marker driver (unit_board_plan.md §5.4), all DNP: low-side AO3400A sinks LED_K through a
    10R 1206 current-set resistor (3.3 V - ~1.5 V Vf -> ~180 mA pulses, strobe only). 100R gate resistor,
    100k gate pull-down keeps it off at boot."""
    e.R(None, '100R', gate, 'IR_G', 'IR gate series resistor (DNP)', sec, dnp=True)
    e.R(None, '100k', 'IR_G', 'GND', 'IR gate pull-down: off at boot (DNP)', sec, dnp=True)
    e.part(None, 'Q_AO3400A', {'1': 'IR_G', '2': 'GND', '3': 'IR_D'}, 'IR LED low-side switch (DNP)', sec, dnp=True)
    e.R(None, '10R', led_k, 'IR_D', 'IR LED current set, pulsed ~180 mA (DNP)', sec, size='1206', dnp=True)



def marker_led_port(e, sec, en='MARKER_EN', supply='VSYS', r_set='33R', ref=None):
    """Always-on IR marker LED on a GH-2 lead (sensor_architecture_spec.md §1.3, P-A1): pin 1 = LED anode through
    the current-set resistor from VSYS, pin 2 = LED cathode, sunk by a low-side AO3400A on a GPIO (blanking,
    off when not tracking, PWM dimming). The resistor sits on the ANODE side so a crushed lead (pin 1 to GND, or
    pin 1 to pin 2) is limited by it (~130 mA at 4.2 V) instead of shorting the cell; 2512 / 1 W covers that
    fault. VSYS is live with the power switch off: the 100k gate pull-down keeps the LED off whenever the ESP is
    unpowered or booting. 33R at V_f ~1.5 V: ~65 mA at 3.7 V, ~80 mA at 4.2 V, ~95 mA on USB (VSYS ~4.7 V);
    set the final value after test T1."""
    e.part(ref, 'J_GH-2_SMD', {'1': 'MARKER_A', '2': 'MARKER_K', 'MP': 'GND'},
           'IR marker LED lead: pin 1 anode, pin 2 cathode', sec, value='MARKER')
    e.R(None, r_set, supply, 'MARKER_A', 'Marker LED current set (anode side, hand-swappable after T1)', sec,
        size='2512')
    e.part(None, 'Q_AO3400A', {'1': 'MARKER_G', '2': 'GND', '3': 'MARKER_K'}, 'Marker LED low-side switch', sec)
    e.R(None, '100R', en, 'MARKER_G', 'Marker gate series resistor', sec)
    e.R(None, '100k', 'MARKER_G', 'GND', 'Marker gate pull-down: LED off while the ESP is off or booting', sec)

GH6_DORSAL = {'1': '+3V3', '2': 'GND', '3': 'SDA', '4': 'SCL', '5': 'IMU_INT', '6': 'LED_K', 'MP': 'GND'}


def imu_dorsal_pod(e, sec):
    """Dorsal pod board: LSM6DSO32 in I2C mode (CS high), address 0x6A (SA0 low), aux master pins grounded
    (datasheet §5 / Table 2 'connect to GND if not used'), INT1 -> IMU_INT, INT2 open. 100 nF on VDD and VDDIO
    (datasheet Fig. 'I2C connection'). Pull-ups live on the host. IR LED wire pads (anode +3V3, cathode
    LED_K) for the reserved active marker."""
    e.part(None, 'U_LSM6DSO32', {'1': 'GND', '2': 'GND', '3': 'GND', '4': 'IMU_INT', '5': '+3V3', '6': 'GND',
                                 '7': 'GND', '8': '+3V3', '9': None, '10': None, '11': None, '12': '+3V3',
                                 '13': 'SCL', '14': 'SDA'},
           'IMU, +-32 g: orientation + strike transients. I2C 0x6A', sec)
    e.C(None, '100nF', '+3V3', 'GND', 'VDD decoupling at pin 8', sec)
    e.C(None, '100nF', '+3V3', 'GND', 'VDDIO decoupling at pin 5', sec)
    e.part(None, 'J_GH-6_SMD', dict(GH6_DORSAL), 'Cable to the unit host (same pinout both ends)', sec)
    e.PAD(None, '+3V3', 'IR LED anode (active marker, reserved)', sec)
    e.PAD(None, 'LED_K', 'IR LED cathode (driver on the host, DNP)', sec)


def i2c_pullups(e, sec, sda='SDA', scl='SCL', value='2.2k'):
    """2.2k pull-ups for 400 kHz over a 10-20 cm cable (unit_board_plan.md §6)."""
    e.R(None, value, '+3V3', sda, 'I2C SDA pull-up (cable to the pod; hub only)', sec)
    e.R(None, value, '+3V3', scl, 'I2C SCL pull-up (cable to the pod; hub only)', sec)


# ---------------------------------------------------------------- Unit Sensor Rev A (unit_board_plan.md v2)

TLA2528_AIN = ['15', '16', '1', '2', '3', '4', '5', '6']       # AIN0..AIN7 pins (SBAS961A section 6)
TLA2528_ADDR = {0x17: ('DECAP', None), 0x16: ('DECAP', '11k'), 0x15: ('DECAP', '33k'), 0x14: ('DECAP', '100k'),
                0x10: (None, None), 0x11: ('GND', '11k'), 0x12: ('GND', '33k'), 0x13: ('GND', '100k')}


def tla2528_adc(e, sec, tag, ain, addr=0x17, addr_net=None, ref=None, sda='SDA', scl='SCL', vdd='+3V3'):
    """TI TLA2528 8-channel 12-bit I2C ADC (SBAS961A). AVDD = DVDD = vdd (AVDD is also the reference, so codes are
    ratiometric to the sensor supply); 1 uF on AVDD, DVDD and DECAP (section 9.1 / 11.1). NC pin 12 floats; the
    exposed pad goes to GND.
    tag: suffix for this chip's private nets (DECAP_<tag>, ADDR_<tag>). ain: 8 nets for AIN0..AIN7 (None = NC).
    addr: on-board strap per Table 2 (SBAS961A: R1 ADDR-DECAP or R2 ADDR-GND, 5 %); addr=0x17 ties ADDR straight to this chip's DECAP (a 0 ohm link: a trace).
    addr_net: instead of an on-board strap, ADDR goes to this net (e.g. the distal port's ADDR_B: the adapter
    fits the resistor to GND). ADDR abs max is 2.1 V: it must only ever see DECAP or GND through a resistor."""
    decap = f'DECAP_{tag}'
    if addr_net:
        a = addr_net
    else:
        to, val = TLA2528_ADDR[addr]
        a = decap if (to == 'DECAP' and val is None) else f'ADDR_{tag}'
        if val:
            e.R(None, val, a, decap if to == 'DECAP' else 'GND',
                f'ADC {tag} address strap -> 0x{addr:02X} (TLA2528 Table 2)', sec)
    nets = {'7': vdd, '8': decap, '9': 'GND', '10': vdd, '11': a, '12': None, '13': scl, '14': sda, '17': 'GND'}
    nets.update({p: n for p, n in zip(TLA2528_AIN, ain)})
    where = f'0x{addr:02X}' if not addr_net else f'address set on {addr_net}'
    e.part(ref, 'U_TLA2528', nets, f'ADC {tag}: 8 x 12-bit, I2C {where}. Ratiometric to {vdd}', sec)
    e.C(None, '1uF', vdd, 'GND', f'ADC {tag} AVDD decoupling at pin 7 (1 uF, datasheet 11.1)', sec)
    e.C(None, '1uF', vdd, 'GND', f'ADC {tag} DVDD decoupling at pin 10', sec)
    e.C(None, '1uF', decap, 'GND', f'ADC {tag} DECAP (internal 1.8 V LDO) at pin 8', sec)


def adc_input_rc(e, sec, ch, ain, r='1k', c='1nF'):
    """1k series + 1 nF to GND at the ADC pin, the 1k isolating the cap from the adapter's source. The 1 nF is the
    charge reservoir for the TLA2528's 12 pF sample cap (CSH, SBAS961A 6.5): a conversion reads the shared charge, so
    it is off by CSH / (C + CSH) = 1.2 % of the step from the previous channel's voltage (tACQ 300 ns is too short
    for a high-impedance source to top the cap up). Firmware runs OSR >= 8 (section 7.3.6 averages repeated samples
    of the SAME channel, so only the first carries the kick: < 0.15 %, ~6 codes worst case). Between scans the cap
    recovers through the source (200k insole pull-down: tau 0.2 ms vs a 5 ms scan). ch: port-side net, ain: ADC-side
    net."""
    e.R(None, r, ch, ain, f'{ch} input series resistor', sec)
    e.C(None, c, ain, 'GND', f'{ch} charge reservoir at the ADC pin (TLA2528 CSH 12 pF)', sec)


def imu_socket_gy521(e, sec, ref=None):
    """IMU socket in the GY-521 1x8 pinout (interfaces/imu_socket.json host side): AD0 tied to GND (MPU6050 0x68),
    XDA/XCL unconnected. Its INT (pin 8) is IMU_INT_SKT, which reaches IMU_INT only through the INT select jumper
    of imu_onboard_lsm6dsv (cut + bridge to use a GY-521 instead of the on-board LSM). 10k IMU_INT pull-down (the
    IMU INT pins must not float high at power-up; push-pull outputs, so the pull-down is harmless). Since
    2026-12-10 the socket is the MPU6050 fallback only: not fitted unless needed."""
    import interfaces as I
    j = I.host(e, 'imu_socket', sec, ref=ref, value='IMU 1x8', nc=('5', '6'))
    e.R(None, '10k', 'IMU_INT', 'GND', 'IMU_INT pull-down (the only one on the bus: pod side)', sec)
    return j


def imu_onboard_lsm6dsv(e, sec, part='U_LSM6DSV', jp_ref=None):
    """LSM6DSV soldered on the pod (JLC Economic; the LSM6DSO32 module was Standard-only). I2C mode (CS high),
    SA0 to GND -> 0x6A (MPU6050 on the fallback socket is 0x68: both may share the bus), SDx/SCx to GND (datasheet
    Table 2: Vdd_IO or GND), OCS_Aux/SDO_Aux and INT2 open (Table 2 allows unconnected). 100 nF on Vdd and Vdd_IO.
    INT select: 3-pad solder jumper, centre = IMU_INT, A = LSM_INT (bridged by a trace as shipped),
    B = IMU_INT_SKT (GY-521 INT). To use a GY-521: cut A-centre, bridge centre-B. Two push-pull INT outputs must
    never share the line."""
    e.part(None, part, {'1': 'GND', '2': 'GND', '3': 'GND', '4': 'LSM_INT', '5': '+3V3', '6': 'GND',
                        '7': 'GND', '8': '+3V3', '9': None, '10': None, '11': None, '12': '+3V3',
                        '13': 'SCL', '14': 'SDA'},
           'IMU LSM6DSV (+-16 g, +-4000 dps), I2C 0x6A, WHO_AM_I 0x70', sec)
    e.C(None, '100nF', '+3V3', 'GND', 'LSM Vdd decoupling at pin 8', sec)
    e.C(None, '100nF', '+3V3', 'GND', 'LSM Vdd_IO decoupling at pin 5', sec)
    e._push(dict(ref=jp_ref or e.ref('JP'), lib='Jumper', sym='SolderJumper_3_Bridged12', value='INT SEL',
                 fp='Jumper:SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm',
                 nets={'1': 'LSM_INT', '2': 'IMU_INT', '3': 'IMU_INT_SKT'},
                 purpose='IMU INT select: LSM (as shipped, A-C bridged) or GY-521 socket (cut A-C, bridge C-B)',
                 section=sec, mpn='', mfr='-', lcsc='', dnp=False, key=None))


def imu_module_lsm6dso32(e, sec, ref=None, part='U_LSM6DSO'):
    """Plug-in IMU module, GY-521 header (interfaces/imu_socket.json module side). LSM6DSO32 in I2C mode (CS high),
    SA0 = header pin 7 (tied low on the pod -> 0x6A), aux master pins SDx/SCx to GND (datasheet Table 2: connect
    to GND if unused), INT1 -> IMU_INT, INT2 open. 100 nF on VDD and VDDIO. No I2C pull-ups (on the hub)."""
    import interfaces as I
    e.part(None, part, {'1': 'IMU_AD0', '2': 'GND', '3': 'GND', '4': 'IMU_INT', '5': '+3V3', '6': 'GND',
                                 '7': 'GND', '8': '+3V3', '9': None, '10': None, '11': None, '12': '+3V3',
                                 '13': 'SCL', '14': 'SDA'},
           'IMU (LSM6DSO +-16 g; LSM6DSO32 +-32 g is pin-identical but Standard-only at JLC). '
           'I2C 0x6A (SA0 low on the pod)', sec)
    e.C(None, '100nF', '+3V3', 'GND', 'VDD decoupling at pin 8', sec)
    e.C(None, '100nF', '+3V3', 'GND', 'VDDIO decoupling at pin 5', sec)
    return I.module(e, 'imu_socket', sec, ref=ref, value='IMU 1x8', nc=('5', '6'))


def power_switch_port(e, sec, vsys='VSYS', en='LDO_EN', ref=None):
    """GH-3 for an enclosure-wall power switch: pin 1 VSYS, pin 2 LDO_EN, pin 3 GND. SPST between pins 1-2 (or
    SPDT common on 2). 100k pull-down on LDO_EN: switch unplugged = off. Cuts the 3.3 V rail (ESP, pod,
    sensors); charging keeps working with the switch off."""
    e.part(ref, 'J_GH-3_SMD', {'1': vsys, '2': en, '3': 'GND', 'MP': 'GND'},
           'Power switch port (switch in the enclosure wall)', sec, value='PWR SW')
    e.R(None, '100k', en, 'GND', 'LDO_EN pull-down: off when the switch is open or unplugged', sec)


def limb_port_host(e, sec, ref=None, esd_ref=None, esd='U_USBLC6-2SC6'):
    """Hub side of interfaces/limb_port.json: GH-6 with the tier-A POD_3V3 jumper + test pads (interfaces.host),
    2.2k I2C pull-ups (the only ones on the bus), USBLC6-2 on SDA/SCL at the connector, 10k AUX_INT pull-up
    (open-drain, active low)."""
    import interfaces as I
    j = I.host(e, 'limb_port', sec, ref=ref, value='LIMB GH-6')
    i2c_pullups(e, sec)
    esd_part(e, esd_ref, 'SDA', 'SCL', '+3V3', f'ESD on the limb cable I2C lines. Place close to {j["ref"]}', sec,
             esd, one_channel=False)     # I2C: capacitance irrelevant, so keep the USBLC6 pin-out (no reroute)
    e.R(None, '10k', '+3V3', 'AUX_INT', 'AUX_INT pull-up (open-drain from active adapters)', sec)
    return j
