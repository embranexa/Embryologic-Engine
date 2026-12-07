"""Place, autoroute, post-route and DRC the five Unit Sensor Rev A boards. Run with KiCad's python, from
Unit_Sensor/KiCAD/:

    python3 tools/gen_unit.py
    /usr/bin/python3 tools/gen_unit_pcb.py [--no-route] [board ...]

All 2-layer, JLC standard. GND is routed as tracks (no pours during autorouting), then poured and stitched. Modules (power, front end) mount on the host with their header on the BACK side; their
outlines are drawn on the host's User.Drawings layer and every header pad is checked against the host socket.
The host is bench-sized (Rev A) but carries exactly the Rev B connector set and pinout.
"""
import os, sys

_d = os.path.dirname(os.path.abspath(__file__))
while not os.path.isdir(os.path.join(_d, 'shared', 'pcb', 'hwlib')) and os.path.dirname(_d) != _d:
    _d = os.path.dirname(_d)
sys.path.insert(0, os.path.join(_d, 'shared', 'pcb', 'hwlib'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from pcbgen import Board, route, post_route, drc, drc_summary, mating, write_fp_lib_table, add_gnd_pours
import gen_unit

KI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAILS = ['+3V3', 'VSYS', '+BATT', 'VBUS', '3V3_SNS', 'PM_VBUS', 'PM_BATT', 'PM_VSYS', 'PM_3V3', 'FE_3V3', 'FE_3V3_SNS']
# ESP32-S3 USB is full speed (12 Mb/s): impedance isn't critical on these short 2-layer runs
CLASSES = [('Default', 0.2, 0.2, 0.6, 0.3, 0.2, 0.2, []),
           ('USB', 0.25, 0.15, 0.6, 0.3, 0.25, 0.15, ['*_DP', '*_DN']),
           ('Rail', 0.3, 0.2, 0.6, 0.3, 0.2, 0.2, RAILS)]
# dorsal pod: the LGA-14 pads are 0.15 mm apart, so the pod uses JLC's 0.127 mm minimum clearance
POD_CLASSES = [('Default', 0.127, 0.127, 0.6, 0.3, 0.2, 0.2, []), ('Rail', 0.25, 0.127, 0.6, 0.3, 0.2, 0.2, RAILS)]

HOST_W, HOST_L = 80.0, 56.0
PWR_SOCKET = (28.0, 44.0)                       # host J3 pin 1
PWR_AT, PWR_W, PWR_L = (22.0, 34.0), 28.0, 22.0  # power module outline over the host (ends at the host's bottom edge)
FE_SOCKET = (40.0, 12.0)                        # host J4 pin 1
FE_AT, FE_W, FE_L = (36.0, 3.0), 40.0, 27.0     # front-end module outline over the host


def groups(e):
    g = {}
    for p in e.P:
        g.setdefault(p['section'], []).append(p['ref'])
    return g


def path(name):
    return os.path.join(KI, name, f'{name}.kicad_sch'), os.path.join(KI, name, f'{name}.kicad_pcb')


def outline_dwg(b, x, y, w, l, label):
    for (x1, y1, x2, y2) in [(x, y, x + w, y), (x + w, y, x + w, y + l), (x + w, y + l, x, y + l), (x, y + l, x, y)]:
        b.line(x1, y1, x2, y2, pcbnew.Dwgs_User, 0.15)
    b.text(label, x + w / 2, y + l - 1.5, pcbnew.Dwgs_User, 0.9)


def host():
    sch, pcb = path('unit_host')
    G = groups(gen_unit.host(write=False))
    b = Board(sch, pcb, HOST_W, HOST_L, layers=2, classes=CLASSES)
    b.mounting_holes([(3.5, 45.0), (76.5, 3.5), (76.5, 52.5)])
    # ESP32-S3-MINI-1, antenna (footprint -y) at the left edge; its keep-out rule area covers the left 4.5 mm
    fp = b.add('U1', 0, 0, 90)
    fp.SetPosition(b.P(10.1, 16.0))
    b.overhang_ok.add('U1')
    b.body['U1'] = (0.0, 8.0, 20.8, 24.0)
    b.edge('J1', 'bottom', 12.0)          # USB-C
    b.edge('SW1', 'bottom', 23.0)         # power switch
    b.edge('J2', 'bottom', 56.0)          # LiPo PH-2: clear of the power module (x 22-50) and its socket J3
    b.edge('J5', 'right', 33.5)           # dorsal GH-6
    fmg_j = next(r for r in G['ext'] if r.startswith('J') and r != 'J5')
    b.edge(fmg_j, 'right', 43.5)          # FMG GH-2
    b.place_header('J3', *PWR_SOCKET)
    b.place_header('J4', *FE_SOCKET)
    b.pack([r for r in G['mcu'] if r != 'U1'], 5.2, 24.8, 26.0, 42.0)
    b.pack([r for r in G['ext'] if r not in ('J5', fmg_j)], 56.0, 30.0, 74.0, 54.5)
    b.pack([r for r in G['pwr'] if r not in ('J1', 'J2', 'SW1', 'J3')], 5.2, 30.0, 55.0, 50.5)
    b.pack([r for r in G['fe'] if r != 'J4'] + G['test'], 22.0, 18.0, 74.0, 34.0)
    outline_dwg(b, *PWR_AT, PWR_W, PWR_L, 'POWER MODULE')
    outline_dwg(b, *FE_AT, FE_W, FE_L, 'FRONT-END MODULE')
    b.text('UNIT SENSOR HOST rev A', 40, 54.0, pcbnew.B_SilkS, 1.2)
    b.outline()
    b.save()
    return pcb


def module(name, at, w, l, socket, place):
    sch, pcb = path(name)
    G = groups({'unit_power': gen_unit.power, 'unit_frontend': lambda write: gen_unit.frontend(write)[0]}[name](write=False))
    b = Board(sch, pcb, w, l, layers=2, classes=CLASSES)
    b.tht_clear = 1.0               # header pins are hand-soldered from the front: keep SMD parts >= ~2 mm away
    write_fp_lib_table(os.path.dirname(pcb))
    b.place_header('J1', socket[0] - at[0], socket[1] - at[1], back=True)
    place(b, G)
    b.text('HEADER ON THIS SIDE', w / 2, l - 1.2, pcbnew.B_SilkS, 0.8)
    b.outline()
    b.save()
    return pcb


def place_power(b, G):
    b.text('POWER rev A', 12, 1.2, pcbnew.F_SilkS, 0.8)
    b.pack([r for g in ('chg', 'ldo', 'hdr') for r in G[g] if r != 'J1'], 0.8, 2.2, PWR_W - 0.8, PWR_L - 0.8)


def place_frontend(b, G):
    b.edge('J2', 'right', FE_L / 2)     # insole tail enters from the module's right edge
    u = next(r for r in G['fe'] if r.startswith('U') and b.comps[r]['value'] == 'CD74HC4067')
    b.add(u, 25.0, 19.5, 90, center=True)  # >= 2 mm from the hand-soldered header pins
    # MUX_COM is the high-impedance analog node (mux common, switched pull-downs, buffer input, test pad): all of it
    # beside U1 pin 1 (bottom-left at rot 90) and pre-wired, ~12 mm instead of wherever packing put it
    on = lambda r, pin: b.pinnet.get((r, pin), '').endswith('MUX_COM')
    pds = sorted((r for r in G['fe'] if r.startswith('R') and on(r, '1')), key=lambda r: int(r[1:]))
    buf = next(r for r in G['fe'] if b.comps[r]['value'] == 'MCP6001')
    tp = next(r for g in G.values() for r in g if r.startswith('TP') and on(r, '1'))
    assert len(pds) == 3 and on(buf, '3'), (pds, buf)
    b.add(buf, 18.0, 23.5, 180, center=True)   # pin 3 (+IN) top-right, toward U1 pin 1
    for i, r in enumerate(pds):
        b.add(r, 9.9 + 2.3 * i, 19.99, 90, center=True)   # MUX_COM pad at the bottom, PD_x pad up toward the header
    b.add(tp, 17.9, 19.6, center=True)
    dec = sorted((r for r in G['fe'] if r.startswith('C') and b.comps[r]['value'] == '100nF' and
                  b.pinnet.get((r, '1')) == '+3V3'), key=lambda r: int(r[1:]))
    assert len(dec) == 2, dec
    b.add(dec[0], 18.9, 15.6, 180, center=True)    # U1 VCC (pin 24, top-left)
    b.add(dec[1], 14.2, 24.6, 180, center=True)    # U2 VDD (pin 5, bottom-left at rot 180)
    bus = b.pad_pt(pds[0], '1')[1]
    p3, p1 = b.pad_pt(buf, '3'), b.pad_pt(u, '1')
    b.wire([(pds[0], '1'), (pds[-1], '1'), (p3[0], bus), (buf, '3'), (p1[0], p3[1]), (u, '1')], 0.25)
    b.wire([(tp, '1'), (b.pad_pt(tp, '1')[0], bus)], 0.25)
    b.text('FRONT END rev A', 10, 1.2, pcbnew.F_SilkS, 0.8)
    b.text('INSOLE CONTACTS: CHECK SIDE', FE_W - 14, 1.2, pcbnew.F_SilkS, 0.7)
    b.pack([r for r in G['fe'] + G['hdr'] if r not in b.FP], 0.8, 2.2, 27.0, FE_L - 0.8)


def loopback():
    sch, pcb = path('loopback')
    G = groups(gen_unit.loopback(gen_unit.frontend(write=False)[1], write=False)[0])
    b = Board(sch, pcb, 34.0, 30.0, layers=2, classes=CLASSES)
    write_fp_lib_table(os.path.dirname(pcb))
    b.edge('J1', 'left', 15.0)
    b.pack(G['res'], 7.5, 1.0, 33.2, 29.2, gap=0.8)
    b.text('LOOPBACK rev A', 20, 28.6, pcbnew.B_SilkS, 1.0)
    b.outline()
    b.save()
    return pcb


def pod():
    sch, pcb = path('dorsal_pod')
    G = groups(gen_unit.pod(write=False))
    b = Board(sch, pcb, 20.0, 16.0, layers=2, classes=POD_CLASSES)
    j = next(r for r in G['pod'] if r.startswith('J'))
    u = next(r for r in G['pod'] if r.startswith('U'))
    b.edge(j, 'left', 8.0)
    b.add(u, 12.0, 6.0, 90, center=True)    # I2C pins (top row) face the GH-6 on the left
    b.pack([r for r in G['pod'] if r not in (j, u)], 8.5, 9.0, 19.2, 15.2, gap=0.8)
    b.text('POD', 15.5, 1.5, pcbnew.F_SilkS, 0.8)
    b.outline()
    b.save()
    return pcb


BOARDS = {
    'unit_host': host,
    'unit_power': lambda: module('unit_power', PWR_AT, PWR_W, PWR_L, PWR_SOCKET, place_power),
    'unit_frontend': lambda: module('unit_frontend', FE_AT, FE_W, FE_L, FE_SOCKET, place_frontend),
    'loopback': loopback,
    'dorsal_pod': pod,
}

if __name__ == '__main__':
    names = [a for a in sys.argv[1:] if not a.startswith('--')] or list(BOARDS)
    pcbs = {}
    for n in names:
        pcbs[n] = BOARDS[n]()
        print(n, 'placed')
    host_pcb = path('unit_host')[1]
    for n, ref_at in (('unit_power', PWR_AT), ('unit_frontend', FE_AT)):
        if os.path.exists(path(n)[1]) and os.path.exists(host_pcb):
            hs = {'unit_power': 'J3', 'unit_frontend': 'J4'}[n]
            bad = mating(host_pcb, hs, path(n)[1], 'J1', ref_at)
            print(f'{n} header on host {hs}:', 'OK, pads aligned' if not bad else f'MISALIGNED {bad}')
            if bad:
                sys.exit(1)
    if '--no-route' not in sys.argv:
        for n, p in pcbs.items():
            print(n, 'routing...')
            route(p, passes=40)
            add_gnd_pours(p)            # after routing: GND was routed as tracks (2-layer)
            print(post_route(p))
            print(drc_summary(drc(p)))
