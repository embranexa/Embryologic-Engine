"""Place, autoroute, post-route and DRC the limb pod. Run with KiCad's python, from Unit_Sensor/KiCAD/:

    python3 tools/gen_unit_pod.py
    /usr/bin/python3 tools/gen_unit_pod_pcb.py [--no-route]

Pod frame (top view, mm from the top-left corner, x right, y down), 40 x 30.5 mm, 2-layer:
    top edge     limb GH-6 (J1), cable up to the hub
    upper band   GY-521 fallback socket J3 (1x8, pin 1 left, not fitted as shipped); a GY-521 lies flat over the
                 pod, body DOWN from its header (toward the distal socket), clear of the GH-6. The LSM6DSV and
                 its INT select jumper sit between the ADCs (the jumper reachable with no GY-521 fitted)
    lower band   distal 2x12 socket J2 (pins along +x, pin 1 left). The adapter plugs in from above and lies at
                 the same height as the IMU module, so it starts 0.5 mm below the module's edge and extends past
                 the pod's bottom edge (its FPC / pins live there)
    holes        two M2 holes inline with the socket ends, both on the pin-1 row: rotated 180 deg they miss by
                 2.54 mm, so an adapter only fits one way. Frozen into interfaces/distal_port.json "geometry".
SMD parts sit under the GY-521 outline and the adapter (8.5 mm socket height).
The imu_module board was retired 2026-12-10 (archive_imu_module/); the GY-521 outline below keeps its frame.
"""
import json, os, sys

_d = os.path.dirname(os.path.abspath(__file__))
while not os.path.isdir(os.path.join(_d, 'shared', 'pcb', 'hwlib')) and os.path.dirname(_d) != _d:
    _d = os.path.dirname(_d)
HWLIB = os.path.join(_d, 'shared', 'pcb', 'hwlib')
sys.path.insert(0, HWLIB)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from pcbgen import Board, route, post_route, drc, drc_summary, add_gnd_pours, mask_grazes, MM, ORIGIN
import gen_unit_pod
import interfaces

KI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = gen_unit_pod.REFS
POD_W, POD_L = 40.0, 30.5
IMU_W, IMU_L = 21.0, 16.0                 # GY-521 outline (fallback module)
IMU_P1 = (1.61, 1.7)                      # header pin 1 from the module's top-left (8 pins centred; 1.7 keeps the
                                          # header's silk outline on the board)
IMU_AT = (POD_W / 2 - 3.5 * 2.54 - IMU_P1[0], 6.8)    # module top-left over the pod (y fixes adapter_top: frozen)
IMU_ROW_Y = IMU_AT[1] + IMU_P1[1]         # pod: IMU socket pin row, below the GH-6 courtyard
ADAPTER_TOP = IMU_AT[1] + IMU_L + 0.5     # adapter top edge (pod frame): 0.5 mm below the module
RAILS = ['+3V3', 'POD_3V3']
POD_CLASSES = [('Default', 0.2, 0.15, 0.6, 0.3, 0.2, 0.2, []), ('Rail', 0.3, 0.15, 0.6, 0.3, 0.2, 0.2, RAILS)]


def groups(e):
    g = {}
    for p in e.P:
        g.setdefault(p['section'], []).append(p['ref'])
    return g


def path(name):
    return os.path.join(KI, name, f'{name}.kicad_sch'), os.path.join(KI, name, f'{name}.kicad_pcb')


def pad_xy(b, ref, num):
    p = next(p for p in b.FP[ref].Pads() if p.GetNumber() == num).GetPosition()
    return round(MM(p.x) - ORIGIN[0], 3), round(MM(p.y) - ORIGIN[1], 3)


def outline_dwg(b, x, y, w, l, label):
    for (x1, y1, x2, y2) in [(x, y, x + w, y), (x + w, y, x + w, y + l), (x + w, y + l, x, y + l), (x, y + l, x, y)]:
        b.line(x1, y1, x2, y2, pcbnew.Dwgs_User, 0.15)
    b.text(label, x + w / 2, y + l / 2, pcbnew.Dwgs_User, 0.9)


def pack_into(b, refs, regions, gap=0.4):
    for ref in refs:
        for reg in regions:
            try:
                b.pack([ref], *reg, gap=gap)
                break
            except SystemExit:
                b.b.Remove(b.FP.pop(ref))
        else:
            raise SystemExit(f'pack overflow at {ref}')


def pod():
    sch, pcb = path('unit_pod')
    G = groups(gen_unit_pod.pod(write=False))
    b = Board(sch, pcb, POD_W, POD_L, layers=2, classes=POD_CLASSES)
    b.tht_clear = 0.8                    # sockets are hand-soldered from the back: keep SMD parts clear of the pins
    b.edge(R['limb'], 'top', POD_W / 2)
    b.place_header(R['imu'], IMU_AT[0] + IMU_P1[0], IMU_ROW_Y)
    # distal socket: pin 1 left, pins along +x, the pin-2 row below the pin-1 row (adapter top edge above both)
    p1x = POD_W / 2 - 5.5 * 2.54
    p1y = ADAPTER_TOP + 1.9
    b.place_header(R['distal'], p1x, p1y)
    if pad_xy(b, R['distal'], '2')[1] < p1y - 0.01:        # pin-2 row came out above: drop the socket a row
        b.FP[R['distal']].Move(b.P(0, 2.54) - b.P(0, 0))
        p1y += 2.54
    dx0, dy0, dx1, dy1 = b.bx(b.FP[R['distal']])
    assert dy1 < POD_L - 0.3, f'distal socket courtyard ends at {dy1:.2f} > {POD_L - 0.3}'
    holes = [(round(dx0 - 2.5, 2), round(p1y, 2)), (round(dx1 + 2.5, 2), round(p1y, 2))]
    assert holes[0][0] - 1.1 >= 0.5 and holes[1][0] + 1.1 <= POD_W - 0.5, f'holes too close to the edge: {holes}'
    b.mounting_holes(holes, size='M2')
    # Each ADC rotated 90 deg: AIN0/1 (pins 15/16) lower-left, AIN2-5 (pins 1-4) along the bottom, AIN6/7 (pins 5/6)
    # lower-right, so its eight inputs face the socket in channel order. Under it a row of 1 nF caps (at the pins),
    # under those a row of 1k resistors, both in channel order, then the socket pins (CH0-7 left, CH8-15 middle).
    sock_top = dy0
    for tag, xc, chans in (('a', 10.0, range(0, 8)), ('b', 30.0, range(8, 16))):
        u = R[f'adc_{tag}']
        b.add(u, xc, 13.6, 90, center=True)
        for i, ch in enumerate(chans):
            rr = next(r for r in G['rc'] if r.startswith('R') and (b.pinnet.get((r, '1')) or '').lstrip('/') == f'CH{ch}')
            cc = next(r for r in G['rc'] if r.startswith('C') and b.pinnet.get((r, '1')) == b.pinnet.get((rr, '2')))
            x = xc + (i - 3.5) * 1.85
            b.add(cc, x, 18.0, 90, center=True)
            b.add(rr, x, sock_top - 0.7 - 1.5, 270, center=True)      # CH pad down, toward the socket
        ux0, uy0, ux1, uy1 = b.bx(b.FP[u])
        caps = [r for r in G['adc'] if r.startswith('C') and any(
            (b.pinnet.get((r, p)) or '').endswith(tag.upper()) or b.pinnet.get((r, p)) == '+3V3' for p in ('1', '2'))]
        mine = [r for r in G['adc'] if r.startswith('C') and r not in b.FP][:3]
        pack_into(b, mine, [(ux1 + 0.4, IMU_ROW_Y + 2.3, ux1 + 5.5, 16.6)])
    left = (0.6, 7.0, 4.8, 16.4)
    right = (35.2, 7.0, POD_W - 0.6, 16.4)
    middle = (14.6, IMU_ROW_Y + 2.3, 25.4, 16.6)
    topl = (0.6, 0.6, b.bx(b.FP[R['limb']])[0] - 0.3, IMU_ROW_Y - 2.2)
    topr = (b.bx(b.FP[R['limb']])[2] + 0.3, 0.6, POD_W - 0.6, IMU_ROW_Y - 2.2)
    # LSM6DSV in the middle between the ADCs, its decoupling packed around it, then the INT select jumper
    lsm = next(r for r in G['imu'] if r.startswith('U'))
    b.add(lsm, POD_W / 2, 12.8, 0, center=True)      # courtyard clear of J3's (and its 0.8 mm THT margin)
    rest = [r for g in ('imu', 'adc', 'port', 'dist') for r in G[g] if r not in b.FP]
    pack_into(b, rest, [middle, left, right, topl, topr])
    b.check_placed()
    outline_dwg(b, *IMU_AT, IMU_W, IMU_L, 'GY-521 FALLBACK ABOVE (if fitted)')
    b.line(0, ADAPTER_TOP, POD_W, ADAPTER_TOP, pcbnew.Dwgs_User, 0.15)
    b.text('ADAPTER BELOW THIS LINE (extends past the bottom edge)', POD_W / 2, ADAPTER_TOP + 0.9, pcbnew.Dwgs_User, 0.6)
    # one line under the socket's pin-2 row (a second line would sit on the socket pads)
    b.text('UNIT POD rev A  2026-12', POD_W / 2, POD_L - 1.0, pcbnew.B_SilkS, 0.8)
    b.FP[R['limb']].Reference().SetVisible(False)     # no room between J1 and the IMU socket outline
    b.text('ADAPTER', p1x - 1.5, p1y - 2.2, pcbnew.F_SilkS, 0.7)
    b.outline()
    b.save()
    geometry = {
        'frame': 'pod top view, mm from the pod top-left corner, x right, y down. Adapters use the same frame: '
                 'their outline spans x 0..pod_w from adapter_top downward; header J (adapter, B.Cu) pin n sits on '
                 'socket pin n.',
        'pod_w': POD_W, 'pod_l': POD_L,
        'socket_pin1': list(pad_xy(b, R['distal'], '1')), 'socket_pin2': list(pad_xy(b, R['distal'], '2')),
        'socket_pin3': list(pad_xy(b, R['distal'], '3')),
        'holes': [list(h) for h in holes], 'hole_d': 2.2,
        'keying': 'both holes on the pin-1 row: rotated 180 deg they land 2.54 mm off',
        'adapter_top': round(ADAPTER_TOP, 2),
        'imu_module_outline': [round(IMU_AT[0], 2), round(IMU_AT[1], 2), IMU_W, IMU_L],
        'stack': 'pod 1.6 + socket 8.5 + header plastic 2.5 + adapter 1.6 (~14.2 mm + parts)',
    }
    return pcb, geometry


def freeze_geometry(geometry):
    """Write the pod's distal-port geometry into the contract once; afterwards only check it (frozen)."""
    p = os.path.join(interfaces.DIR, 'distal_port.json')
    c = json.load(open(p))
    if 'geometry' in c:
        old = {k: c['geometry'].get(k) for k in ('socket_pin1', 'socket_pin2', 'holes', 'adapter_top', 'pod_w')}
        new = {k: geometry.get(k) for k in old}
        if old != new:
            raise SystemExit(f'distal_port geometry is frozen and the pod no longer matches it:\n{old}\n{new}')
        return 'unchanged'
    c['geometry'] = geometry
    json.dump(c, open(p, 'w'), indent=1, ensure_ascii=False)
    return 'written'


if __name__ == '__main__':
    pcb, geo = pod()
    print('unit_pod placed; distal_port geometry', freeze_geometry(geo))
    if '--no-route' not in sys.argv:
        print('routing...')
        print(route(pcb, passes=40))
        add_gnd_pours(pcb)
        print(post_route(pcb))
        print(drc_summary(drc(pcb)))
        g = mask_grazes(pcb)
        print('mask grazes (JLC "opening exposing trace"):', g or 'none')
