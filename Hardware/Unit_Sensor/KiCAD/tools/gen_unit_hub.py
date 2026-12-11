"""Generate the Unit Sensor Rev A hub schematic from hwlib blocks (unit_board_plan.md v2 section 3):

    python3 tools/gen_unit_hub.py          (from Unit_Sensor/KiCAD/)

writes unit_hub/unit_hub.kicad_sch (+ .expected.json for checks.py).

Wearable hub, identical x4 (one per limb), rev A2 (2026-12-10): a plug-in ESP32-S3 SuperMini on two 1x9 sockets
(its USB-C, 3.3 V LDO, buttons and antenna) replaces the ESP32-S3-MINI-1 + USB-C + ESD + LDO, which JLC could
only assemble on Standard. The hub keeps the TP4054 charger (fed from the SuperMini 5V/VBUS pin), the LiPo on
JST-PH-2 behind a P-FET switched from the enclosure-wall switch (GH-3) and a Schottky OR into that 5V pin, FMG FSR
on GH-2 (top edge), limb port GH-6 to the pod (bottom edge, interfaces/limb_port.json), IR marker LED on GH-2
(bottom edge, sensor_architecture_spec.md P-A1).
Tier-A NC jumpers + test pads at the charger input and POD_3V3; tier-B wire pads (VSYS / +BATT / GND) for a COTS
charger board.
"""
import os, sys

_d = os.path.dirname(os.path.abspath(__file__))
while not os.path.isdir(os.path.join(_d, 'shared', 'pcb', 'hwlib')) and os.path.dirname(_d) != _d:
    _d = os.path.dirname(_d)
sys.path.insert(0, os.path.join(_d, 'shared', 'pcb', 'hwlib'))
import blocks as B, schematic

KI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # Unit_Sensor/KiCAD
OUT = os.path.join(KI, 'unit_hub', 'unit_hub.kicad_sch')

# SuperMini GPIO -> net (checks.py MODULES 'SUPERMINI-L' / 'SUPERMINI-R' govern). Analog on ADC1 only (FMG GPIO2,
# VBAT GPIO4, as before); I2C GPIO8/9; nothing on the GPIO3 strap; TX/RX (43/44) free (USB serial replaces UART).
HUB_PINS = {
    1: 'SW_SENSE',      # ADC1_CH0: BATT_SW / 2 (power switch on: cell voltage; off: 0)
    2: 'FMG_ADC',       # ADC1_CH1
    4: 'VBAT_SENSE',    # ADC1_CH3
    5: 'CHG_DET',       # charger CHRG through a Schottky: low = charging
    6: 'USB_SENSE',     # ADC1_CH5: VSYS / 2 (> 2.2 V = USB in)
    7: 'IMU_INT',       # limb port pin 5 (pull-down lives on the pod)
    8: 'SDA',           # limb port pin 3
    9: 'SCL',           # limb port pin 4
    10: 'AUX_INT',      # limb port pin 6 (open-drain, 10k pull-up here)
    11: 'MARKER_EN',    # IR marker LED switch
    12: 'LED_TX',
    13: 'LED_AUX',
}

# explicit refs: connectors keep stable names for the enclosure and the docs (J1/J7 = SuperMini sockets)
REFS = dict(mod_l='J1', mod_r='J7', bat='J2', sw='J3', limb='J4', fmg='J5', marker='J6')


def hub(write=True):
    e = B.Emitter()
    S = 'mcu'
    B.esp32_s3_supermini_sockets(e, S, HUB_PINS, refs=(REFS['mod_l'], REFS['mod_r']), vbus='VSYS', vcc='+3V3')
    e.C(None, '10uF', 'VSYS', 'GND', 'VSYS bulk at the SuperMini 5V pin (battery side of its LDO)', S, size='0805')
    e.C(None, '10uF', '+3V3', 'GND', '+3V3 bulk at the SuperMini 3V3 pin (pod cable, LEDs)', S, size='0805')
    B.status_led(e, None, None, 'WHITE', 'LED_TX', 'GND', 'TX_LED_A', '1k', 'Packet sent (GPIO12), light pipe', S)
    B.status_led(e, None, None, 'RED', 'LED_AUX', 'GND', 'AUX_LED_A', '1k', 'Status / error (GPIO13)', S)

    S = 'chg'
    e.boundary(S, [('VSYS', 'CHG_VIN', 'rail')], 'charger')
    B.lipo_charger_mcp73831(e, dict(u=None, r_prog=None, c_in=None, c_out=None, r_led=None, d_led=None,
                                 r_shunt=None), S,
                            vin='CHG_VIN', bat='+BATT', chip='U_TP4054', shunt_size='0402')
    # charge state to the ESP: CHRG is pulled toward CHG_VIN (5 V on USB), so it reaches GPIO5 through a Schottky
    # (cathode on CHRG) with a 10k pull-up to 3V3: charging -> CHRG low -> GPIO5 ~0.2 V; otherwise the diode blocks
    e.part(None, 'D_B5819W', {'1': 'CHG_STAT', '2': 'CHG_DET'},
           'Charge-state isolation: lets CHRG pull GPIO5 low, blocks the 5 V CHRG pull-up', S)
    e.R(None, '10k', '+3V3', 'CHG_DET', 'CHG_DET pull-up: high = not charging (full, or no USB)', S)
    for net, why in (('VSYS', 'COTS charger input (tier B)'), ('+BATT', 'COTS charger output (tier B)'),
                     ('GND', 'COTS charger ground (tier B)')):
        e.PAD(None, net, why, S)

    S = 'pwr'
    e.part(REFS['bat'], 'J_JST-PH-2_SMD', {'1': '+BATT', '2': 'GND', 'MP': None},
           'LiPo JST-PH 2.0 (cell with PCM, mounted in the hub enclosure). Pin 1 = + / pin 2 = -: Adafruit polarity. '
           'Meter-check before first plug-in', S, value='LiPo')
    B.lipo_switch_or(e, S, bat='+BATT', out='VSYS', sw_ref=REFS['sw'])
    B.battery_divider(e, dict(r_top=None, r_bot=None, c=None), S)
    # power-state senses (ADC1): USB present = VSYS / 2 > ~2.2 V; switch on = BATT_SW / 2 > 0 (the divider also
    # defines BATT_SW while the P-FET is off). Firmware: switch off + USB = charge-only, deep sleep
    B.battery_divider(e, dict(r_top=None, r_bot=None, c=None), S, bat='VSYS', sense='USB_SENSE',
                      what='USB sense', scale='VSYS 5 V -> 2.5 V')
    B.battery_divider(e, dict(r_top=None, r_bot=None, c=None), S, bat='BATT_SW', sense='SW_SENSE',
                      what='Switch sense', scale='BATT_SW 4.2 V -> 2.1 V, 0 when off')
    B.status_led(e, None, None, 'WHITE', '+3V3', 'GND', 'PWR_LED_A', '4.7k', 'Power indicator, dim (~0.3 mA)', S)

    S = 'ext'
    B.limb_port_host(e, S, ref=REFS['limb'], esd='U_SRV05-4')
    e.part(REFS['fmg'], 'J_GH-2_SMD', {'1': '+3V3', '2': 'FMG_ADC', 'MP': 'GND'},
           'FMG FSR (strap on forearm / calf), top edge. Always powered (no sensor rail switch)', S, value='FMG')
    e.R(None, '10k', 'FMG_ADC', 'GND', 'FMG divider pull-down. Hand-swappable 0805', S, size='0805')
    e.C(None, '100nF', 'FMG_ADC', 'GND', 'Steadies the FMG divider for ADC sampling', S)
    B.marker_led_port(e, S, ref=REFS['marker'])

    S = 'test'
    e.TP(None, 'GND', 'ground', S)
    e.TP(None, 'GND', 'ground', S)
    e.TP(None, 'SDA', 'I2C SDA (logic analyser)', S)
    e.TP(None, 'SCL', 'I2C SCL (logic analyser)', S)

    sections = {'mcu': ('ESP32-S3 SUPERMINI SOCKETS + LEDS', 135), 'chg': ('CHARGER (tier-A in, tier-B pads)', 135),
                'pwr': ('BATTERY, SWITCH + OR DIODE', 135), 'ext': ('LIMB PORT (POD) + FMG + IR MARKER', 135),
                'test': ('TEST PADS', 100)}
    notes = ['Unit Sensor Rev A2 hub - generated by Unit_Sensor/KiCAD/tools/gen_unit_hub.py. ESP32-S3 SuperMini on sockets J1/J7 (pin 1 = USB end).',
             'Power: SuperMini 5V pin = its USB VBUS = VSYS. USB in: VSYS 5 V runs the board and feeds the TP4054. Battery: +BATT -> P-FET (switch) -> B5819W -> VSYS.',
             'Limb port J4 = interfaces/limb_port.json host side: I2C pull-ups 2.2k live HERE only; POD_3V3 through tier-A jumper.',
             'Power state: GPIO5 CHG_DET low = charging; GPIO6 USB_SENSE = VSYS/2 (USB in > 2.2 V); GPIO1 SW_SENSE = BATT_SW/2 (0 = switch off). Off + USB = charge-only.',
             'Analog on ADC1 only: FMG GPIO2, VBAT GPIO4, SW GPIO1, USB GPIO6. I2C GPIO8/9, IMU_INT GPIO7, AUX_INT GPIO10, marker GPIO11, LEDs GPIO12/13. GPIO3 strap unused.',
             'Power switch (enclosure wall) on J3: SPST pins 1-2, closed = P-FET gate low = on. Unplugged = off (100k gate pull-up). USB powers the ESP regardless.',
             'IR marker J6 (GH-2): pin 1 anode via 33R 2512 from VSYS, pin 2 cathode to AO3400A on GPIO11. Gate pull-down keeps it dark while the ESP boots.',
             'Tier A: cut the charger / POD_3V3 jumpers to bring each block up alone. Tier B: COTS charger on the VSYS/+BATT/GND pads.']
    if write:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        schematic.write(OUT, 'unit_hub', 'Unit Sensor Rev A2 hub (wearable, SuperMini)', e.P, sections,
                        power_nets=('GND', '+3V3'),
                        flags=['GND', 'VSYS', '+3V3', 'CHG_VIN', 'POD_3V3', 'BATT_SW'],   # +BATT: charger output
                        notes=notes, rev='A2', paper='A2', columns=[['mcu', 'test'], ['chg', 'pwr'], ['ext']])
    return e


if __name__ == '__main__':
    e = hub()
    print(f'unit_hub: {len(e.P)} parts')
