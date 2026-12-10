r"""Generate the Battle Console carrier schematics from hwlib blocks (roadmap.md Phase 2):

    python3 tools/gen_carrier.py            (from Battle_Console/KiCAD/carrier/)

writes  carrier/carrier.kicad_sch            the carrier (one board since rev 0.5)

12 V barrel -> fuse -> reverse-polarity P-FET -> +12V -> barrel out (eDP driver)
                                                   \-> TPS565208 buck (+ COTS bypass pads) -> +5V -> 7x USB-A + AMS1117 -> +3V3
Host USB-C (data only) -> hub A (USB2514B, MTT) -> P6, INT1, INT2 + hub B -> P2-P5.
Rev 0.5 (2026-12-09): the hub module is merged onto the carrier (no 2x13 socket: it set the profile); hubs on
HUB_3V3 behind a tier-A jumper. Ports remapped so each hub serves the ports nearest it. Mid-mount USB-A (HRO
U-A-24DS-W-1, board cut-outs). The spare 12 V output (J3) is gone. ESP_DP/DN renamed INT2_DP/DN. The old hub module
is in ../archive_hub_module/.
Rev 0.4 (2026-12-08): rear row 5x USB-A (P2-P6); internal INT1 (P1, J5) + INT2 (hub B port 4, J13) on the front edge.
Rev 0.3 (2026-12-06): no ESP on the console. The receiver is a portable ESP32-S3 dongle (LILYGO T-Dongle-S3) in
any USB-A port; hub B's fourth port (ESP_DP/DN on the hub-module header) is left unconnected on the backplane.
Tier-A jumpers at the buck and hub-supply boundaries (test pads both sides). The rev 0.1 single-board carrier
is in archive_rev0/.
"""
import os, sys

_d = os.path.dirname(os.path.abspath(__file__))
while not os.path.isdir(os.path.join(_d, 'shared', 'pcb', 'hwlib')) and os.path.dirname(_d) != _d:
    _d = os.path.dirname(_d)
sys.path.insert(0, os.path.join(_d, 'shared', 'pcb', 'hwlib'))
import blocks as B, schematic

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))           # .../KiCAD/carrier
POWER = ('GND', '+3V3', '+5V', '+12V')
BARREL = 'J_BARREL_DC-005-5A'   # XKB DC-005-5A-2.0 (C381116): 5 A, 11 mm tall, JLC stock (user, 2026-12-09)


def backplane(write=True):
    e = B.Emitter()
    # rev 0.3 removed the ESP32-S3-MINI-1 section; its refs stay retired so every other part keeps its number
    e.retire('U1', 'C3', 'R5', 'D3', 'SW3', 'J11', 'JP1', 'TP2')
    e.retire('J3', 'J12')       # rev 0.5: spare 12 V out and the hub-module socket

    S = 'p12'
    e.part('J1', BARREL, {'1': 'VIN_RAW', '2': 'GND', '3': None},
           'DC IN from the umbilical: 5.5 x 2.1 mm, centre positive, 12 V >= 3 A brick. Rear edge', S, value='DC IN 12V')
    e.part('J2', BARREL, {'1': '+12V', '2': 'GND', '3': None},
           '12 V to the eDP driver board (male-male 5.5 x 2.1 jumper)', S, value='12V OUT eDP')
    B.p12_input_protection(e, S)
    B.status_led(e, None, None, 'RED', '+12V', 'GND', 'LED12_A', '4.7k', '+12V present', S)

    S = 'reg'
    B.buck_5v_tps565208(e, S)
    B.ldo_ams1117(e, S)
    B.status_led(e, None, None, 'GREEN', '+5V', 'GND', 'LED5_A', '2.2k', '+5V present', S)

    S = 'host'
    B.usb_c(e, dict(j='J4', r_cc1=None, r_cc2=None, esd=None), S, vbus='HOST_VBUS', dp='HOST_DP', dn='HOST_DN',
            value='HOST USB-C', role='device',
            purpose='USB uplink from the PC. HOST_VBUS only feeds hub A VBUS_DET, never +5V (no backfeed)')


    S = 'ports'
    # internal USB-A on the front edge: INT1 (J5, net P1) = keyboard, INT2 (J13) = touchscreen (USB-A to C cable)
    B.usb_a_port_protected(e, S, 1, 'P1_DP', 'P1_DN', j_ref='J5', internal='INT1')
    for n in range(2, 7):
        B.usb_a_port_protected(e, S, n, f'P{n}_DP', f'P{n}_DN', j_ref=f'J{4 + n}')
    B.usb_a_port_protected(e, S, 7, 'INT2_DP', 'INT2_DN', j_ref='J13', internal='INT2')

    S = 'test'
    e.TP(None, 'GND', 'ground', S)
    e.TP(None, 'GND', 'ground', S)

    # rev 0.5: the hubs, emitted last so every earlier ref keeps its number. Tier A: HUB_3V3 behind an NC jumper
    # from +3V3 (test pads both sides). USB pairs go straight, never through a boundary.
    S = 'hub'
    e.boundary(S, [('+3V3', 'HUB_3V3', 'rail')], 'hubs')
    e.C(None, '10uF', 'HUB_3V3', 'GND', 'HUB_3V3 bulk behind the jumper (two hubs, ~200 mA)', S, size='0805')
    e.TP(None, 'HOST_VBUS', 'host VBUS (is the PC connected?)', S)
    e.TP(None, 'HUB_RESET_N', 'hold low to reset both hubs', S)
    # hub A sits nearest the host, the internal ports and P6; hub B serves the rear-left ports P2-P5. Port order:
    # at rot 270 (gen_carrier_pcb.py) downstream ports 1 -> 4 run right -> left along the side facing the rear row.
    # INT2 on port 1, INT1 on port 2 (swapped 2026-12-09) so the two front pairs reach U11 / U5 without crossing
    B.usb_hub_usb2514b(e, 'hubA', 'A', ('HOST_DP', 'HOST_DN'),
                       [('INT2_DP', 'INT2_DN'), ('P1_DP', 'P1_DN'), ('P6_DP', 'P6_DN'), ('HUBB_DP', 'HUBB_DN')],
                       'HOST_VBUS', reset='HUB_RESET_N', reset_rc=True, vcc='HUB_3V3')
    B.usb_hub_usb2514b(e, 'hubB', 'B', ('HUBB_DP', 'HUBB_DN'),
                       [('P5_DP', 'P5_DN'), ('P4_DP', 'P4_DN'), ('P3_DP', 'P3_DN'), ('P2_DP', 'P2_DN')],
                       None, reset='HUB_RESET_N', reset_rc=False, vcc='HUB_3V3')

    sections = {'p12': ('12 V INPUT, PROTECTION + OUTPUTS', 200),
                'reg': ('5 V BUCK (+ COTS BYPASS) + 3.3 V LDO', 200), 'host': ('HOST USB-C (DATA ONLY)', 190),
                'hub': ('HUB SUPPLY (TIER A) + TEST PADS', 190), 'ports': ('USB-A: 5 REAR (P2-P6) + 2 INTERNAL (INT1 = P1, INT2)', 190),
                'test': ('TEST PADS', 190), 'hubA': ('HUB A - USB2514B (upstream = host): INT1, INT2, P6, HUBB', 190),
                'hubB': ('HUB B - USB2514B (upstream = hub A): P5-P2', 190)}
    notes = [
        'Battle Console carrier rev 0.5 - generated by tools/gen_carrier.py from hwlib blocks. Every part has a hidden Purpose field.',
        'USB tree: host USB-C -> hub A -> INT1, INT2, P6, HUBB; hub B -> P5, P4, P3, P2. Both USB2514B are Multi-TT.',
        'Rev 0.5: hub module merged onto the board; mid-mount USB-A in board cut-outs; spare 12 V out removed; ESP_DP/DN renamed INT2_DP/DN.',
        'Internal USB-A on the front edge: INT1 = keyboard (P1, J5), INT2 = touchscreen via a USB-A to C cable (J13).',
        'No ESP on the console (2026-12-06): the receiver is a portable ESP32-S3 dongle in any USB-A port. Refs of the removed ESP section are retired.',
        'HOST_VBUS never joins +5V: the board is self-powered from 12 V. Tier-A jumpers (JPn, NC) isolate the buck and the hub supply (HUB_3V3).',
        'Buck bypass: cut both buck jumpers, wire a 5 V COTS module (Mini560 / XL4015) to the VIN / GND / GND / +5V pads.',
        'LAYOUT: USB pairs 90 ohm (0.20 / 0.10 mm on JLC04161H-7628), length-matched < 1.25 mm. Hub layout per the Microchip EVB: crystal within 5 mm, decoupling at the pins.',
    ]
    out = os.path.join(HERE, 'carrier.kicad_sch')
    if write:
      schematic.write(out, 'carrier', 'Battle Console carrier (12V / buck / 2x USB2514B / USB-A)', e.P, sections,
                    power_nets=POWER, flags=['GND', '+12V', '+5V', 'VIN_RAW', 'BUCK_VIN', 'BUCK_VOUT', 'HUB_3V3']
                    + [f'P{i}_VBUS' for i in range(1, 8)],
                    notes=notes, rev='0.5', paper='A1',
                    columns=[['p12', 'reg', 'test'], ['host', 'hub', 'hubA'], ['hubB'], ['ports']])
      schematic.write_fp_lib_table(HERE)          # rev 0.5: the mid-mount USB-A footprint lives in hwlib
    return e


if __name__ == '__main__':
    e = backplane()
    print(f'carrier: {len(e.P)} parts')
