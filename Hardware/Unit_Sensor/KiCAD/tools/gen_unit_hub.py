"""Generate the Unit Sensor Rev A hub schematic from hwlib blocks (unit_board_plan.md v2 section 3):

    python3 tools/gen_unit_hub.py          (from Unit_Sensor/KiCAD/)

writes unit_hub/unit_hub.kicad_sch (+ .expected.json for checks.py).

Monolithic wearable hub, identical x4 (one per limb): ESP32-S3-MINI-1, USB-C (charge / flash / profile write),
MCP73831 charger + AN1149 power path + AP2112K LDO, LiPo on JST-PH-2, power-switch port (GH-3, switch in the
enclosure wall), FMG FSR on GH-2 (top edge), limb port GH-6 to the pod (bottom edge, interfaces/limb_port.json),
IR marker LED on GH-2 (bottom edge, sensor_architecture_spec.md P-A1).
Tier-A NC jumpers + test pads at the charger input, the LDO input and POD_3V3 (the boundaries v1 split into
daughterboards); tier-B wire pads (VBUS / +BATT / GND) for a COTS charger board.
"""
import os, sys

_d = os.path.dirname(os.path.abspath(__file__))
while not os.path.isdir(os.path.join(_d, 'shared', 'pcb', 'hwlib')) and os.path.dirname(_d) != _d:
    _d = os.path.dirname(_d)
sys.path.insert(0, os.path.join(_d, 'shared', 'pcb', 'hwlib'))
import blocks as B, schematic

KI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # Unit_Sensor/KiCAD
OUT = os.path.join(KI, 'unit_hub', 'unit_hub.kicad_sch')

# ESP32-S3-MINI-1 module pin -> net (pin = GPIO + 4 for GPIO0-21; checks.py MODULES table governs).
# Analog on ADC1 only (FMG GPIO2, VBAT GPIO4, as v1); I2C on GPIO8/9 as v1; nothing on strapping pins 0/3/45/46
# but the BOOT button; JTAG pins 39-42 free.
HUB_PINS = {
    '6': 'FMG_ADC',       # GPIO2  ADC1_CH1
    '8': 'VBAT_SENSE',    # GPIO4  ADC1_CH3
    '11': 'IMU_INT',      # GPIO7  limb port pin 5 (pull-down lives on the pod)
    '12': 'SDA',          # GPIO8  limb port pin 3
    '13': 'SCL',          # GPIO9  limb port pin 4
    '14': 'AUX_INT',      # GPIO10 limb port pin 6 (open-drain, 10k pull-up here)
    '15': 'MARKER_EN',    # GPIO11 IR marker LED switch (not a strap; JTAG pins 39-42 avoided)
    '25': 'LED_TX',       # GPIO21
    '34': 'LED_AUX',      # GPIO38
    '39': 'U0TXD',        # GPIO43
    '40': 'U0RXD',        # GPIO44
}

# explicit refs: connectors keep stable names for the enclosure and the docs
REFS = dict(mcu='U1', usb='J1', bat='J2', sw='J3', limb='J4', fmg='J5', marker='J6', sw_reset='SW1', sw_boot='SW2')


def hub(write=True):
    e = B.Emitter()
    S = 'mcu'
    B.esp32_s3_mini1_core(e, dict(u=REFS['mcu'], c_bulk=None, c_dec=None, r_en=None, c_en=None, r_boot=None,
                                  sw_reset=REFS['sw_reset'], sw_boot=REFS['sw_boot']), S, pins=HUB_PINS,
                          usb=('USB_DP', 'USB_DN'))
    B.status_led(e, None, None, 'WHITE', 'LED_TX', 'GND', 'TX_LED_A', '1k', 'Packet sent (GPIO21), light pipe', S)
    B.status_led(e, None, None, 'RED', 'LED_AUX', 'GND', 'AUX_LED_A', '1k', 'Status / error (GPIO38)', S)
    e.TP(None, 'U0TXD', 'UART0 TX (boot log)', S)
    e.TP(None, 'U0RXD', 'UART0 RX', S)

    S = 'usb'
    B.usb_c(e, dict(j=REFS['usb'], r_cc1=None, r_cc2=None, esd=None), S, vbus='VBUS', dp='USB_DP', dn='USB_DN',
            purpose='USB-C: 5 V charging + native USB (flashing, serial, NVS profile write)',
            esd='U_SRV05-4')        # preferred-extended (no feeder fee), 2026-12-10
    e.boundary(S, [('VBUS', 'CHG_VIN', 'rail')], 'charger')
    B.lipo_charger_mcp73831(e, dict(u=None, r_prog=None, c_in=None, c_out=None, r_led=None, d_led=None,
                                 r_shunt='R21'), S,       # R21: explicit so R1-R20 keep their PCB links
                            vin='CHG_VIN', bat='+BATT', chip='U_TP4054',
                            shunt_size='0402')   # 0402: the hub stays 52 x 37   # preferred-extended, 2026-12-10
    for net, why in (('VBUS', 'COTS charger input (tier B)'), ('+BATT', 'COTS charger output (tier B)'),
                     ('GND', 'COTS charger ground (tier B)')):
        e.PAD(None, net, why, S)

    S = 'pwr'
    e.part(REFS['bat'], 'J_JST-PH-2_SMD', {'1': '+BATT', '2': 'GND', 'MP': None},
           'LiPo JST-PH 2.0 (cell with PCM, mounted in the hub enclosure). Pin 1 = + / pin 2 = -: Adafruit polarity. '
           'Meter-check before first plug-in', S, value='LiPo')
    B.power_path(e, dict(d=None, q=None, r_gate=None), S, usb='VBUS', bat='+BATT', sys_='VSYS')
    e.boundary(S, [('VSYS', 'LDO_VIN', 'rail')], 'LDO')
    B.ldo_ap2112k(e, dict(c_in=None, u=None, c_out=None), S, vin='LDO_VIN', vout='+3V3', en='LDO_EN',
                  switch=False, ext_en=True)
    B.power_switch_port(e, S, vsys='LDO_VIN', en='LDO_EN', ref=REFS['sw'])
    B.battery_divider(e, dict(r_top=None, r_bot=None, c=None), S)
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

    sections = {'mcu': ('ESP32-S3-MINI-1 + LEDS', 135), 'usb': ('USB-C + CHARGER (tier-A in, tier-B pads)', 135),
                'pwr': ('BATTERY, POWER PATH, LDO + SWITCH PORT', 135), 'ext': ('LIMB PORT (POD) + FMG + IR MARKER', 135),
                'test': ('TEST PADS', 100)}
    notes = ['Unit Sensor Rev A hub - generated by Unit_Sensor/KiCAD/tools/gen_unit_hub.py (unit_board_plan.md v2 section 3).',
             'Limb port J4 = interfaces/limb_port.json host side: I2C pull-ups 2.2k live HERE only; POD_3V3 through tier-A jumper.',
             'Analog on ADC1 only: FMG GPIO2, VBAT GPIO4. I2C GPIO8/9, IMU_INT GPIO7, AUX_INT GPIO10. Nothing on straps but BOOT.',
             'Power switch (enclosure wall) on J3: closed = LDO_EN high. Unplugged = off (100k pull-down). Charging works with it off.',
             'IR marker J6 (GH-2): pin 1 anode via 33R 2512 from VSYS, pin 2 cathode to AO3400A on GPIO11. Live with the switch off; gate pull-down keeps it dark.',
             'Tier A: cut the charger / LDO / POD_3V3 jumpers to bring each block up alone. Tier B: COTS charger on the VBUS/+BATT/GND pads.']
    if write:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        schematic.write(OUT, 'unit_hub', 'Unit Sensor Rev A hub (wearable)', e.P, sections,
                        power_nets=('GND', '+3V3'),
                        flags=['GND', 'VBUS', 'CHG_VIN', 'VSYS', 'LDO_VIN', 'POD_3V3'],   # +3V3, +BATT: driven by LDO / charger outputs
                        notes=notes, rev='A', paper='A2', columns=[['mcu', 'test'], ['usb', 'pwr'], ['ext']])
    return e


if __name__ == '__main__':
    e = hub()
    print(f'unit_hub: {len(e.P)} parts')
