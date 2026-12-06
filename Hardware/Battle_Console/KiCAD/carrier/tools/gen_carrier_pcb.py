"""Generate carrier.kicad_pcb (backplane) and ../hub_module/hub_module.kicad_pcb from their schematics, autoroute
both, post-route and DRC. Run with KiCad's python, from Battle_Console/KiCAD/carrier/:

    python3 tools/gen_carrier.py
    /usr/bin/python3 tools/gen_carrier_pcb.py [--no-route]

Backplane frame: mm from the board's rear-left corner; x -> right, y -> FORWARD (toward the keyboard well).
In the chassis the board sits in the rear bay with its rear edge 1 mm off the rear wall:
    rear edge   ESP EN switch, 6x USB-A, host USB-C, DC IN (rear-wall cut-outs); must end left of the eDP slot
    right edge  2x 12 V OUT barrel jacks, facing the eDP driver board
    left edge   ESP32-S3-MINI-1 antenna, pointing into the open space beside the corner block
Outline, holes and rear-row order are unchanged from rev 0.1 so carrier_mount.json and the chassis still fit.

The hub module sits on a 2x13 socket (J12) in the middle of the backplane, header on its back side. Its outline
is drawn on the backplane's User.Drawings layer; parts under it must stay below the 8.5 mm socket height.
"""
import json, os, re, sys

_d = os.path.dirname(os.path.abspath(__file__))
while not os.path.isdir(os.path.join(_d, 'shared', 'pcb', 'hwlib')) and os.path.dirname(_d) != _d:
    _d = os.path.dirname(_d)
sys.path.insert(0, os.path.join(_d, 'shared', 'pcb', 'hwlib'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from pcbgen import Board, route, post_route, drc, drc_summary, DEFAULT_CLASSES, ORIGIN, mm, MM
import gen_carrier

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HUB_DIR = os.path.join(os.path.dirname(HERE), 'hub_module')
W, L = 150.0, 62.0
SLOT_X = 134.0           # rear-edge connectors end before here (eDP slot starts at board x ~137)
CHASSIS_X0 = -157.0
REAR_GAP = 1.0
HOLES = [(10.0, 21.0), (10.0, 57.0), (145.5, 16.0), (145.5, 58.0)]   # M3, as rev 0.1
SOCKET_PIN1 = (41.0, 27.0)       # J12 pin 1, backplane frame; pins run +x
HUB_W, HUB_L = 60.0, 38.0        # hub module outline
HUB_AT = (29.0, 22.0)            # hub module top-left corner over the backplane

CLASSES = [
    DEFAULT_CLASSES[0], DEFAULT_CLASSES[1],
    ('Power', 0.8, 0.2, 0.8, 0.4, 0.2, 0.2, ['+12V', '+5V', 'VIN_RAW', 'VIN_F', 'BUCK_SW', 'BUCK_VIN', 'BUCK_VOUT']),
    ('Rail', 0.4, 0.2, 0.6, 0.3, 0.2, 0.2, ['+3V3', 'HUB_3V3', 'ESP_3V3', 'P?_VBUS']),   # 0.4: fits MINI-1 pads
]
# hub module: +3V3 starts at 0.25 mm (USB2514B QFN pads are 0.25 wide at 0.5 pitch); post_route widens it
HUB_CLASSES = [('Default', 0.2, 0.2, 0.6, 0.3, 0.2, 0.2, []), DEFAULT_CLASSES[1],
               ('Rail', 0.25, 0.15, 0.6, 0.3, 0.2, 0.2, ['+3V3'])]


def groups(e):
    g = {}
    for p in e.P:
        g.setdefault(p['section'], []).append(p['ref'])
    return g


def mouth_rot(b, ref):
    """Rotation pointing a connector's mouth at -y: mouth = away from its signal pads."""
    fp = b.load_fp(ref)
    sig = [p.GetPosition() for p in fp.Pads() if re.match(r'^[A-B]?\d+$', p.GetNumber()) and p.GetNumber() not in ('5', 'S1')]
    cy = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
    sx = sum(p.x for p in sig) / len(sig); sy = sum(p.y for p in sig) / len(sig)
    dx, dy = cy.Centre().x - sx, cy.Centre().y - sy
    if abs(dy) >= abs(dx):
        return 180 if dy > 0 else 0
    return 270 if dx > 0 else 90


def edge_place(b, ref, x_left, edge='rear', overhang=0.4, along=None):
    rot = mouth_rot(b, ref)
    if edge == 'right':
        rot = (rot - 90) % 360
    fp = b.add(ref, 0, 0, rot)
    x0, y0, x1, y1 = b.bx(fp)
    if edge == 'rear':
        fp.SetPosition(b.P(x_left - x0, -overhang - y0))
    else:
        fp.SetPosition(b.P(W + overhang - x1, along - (y0 + y1) / 2))
    return b.bx(fp)


def pad_xy(b, ref, num):
    p = next(p for p in b.FP[ref].Pads() if p.GetNumber() == num)
    return MM(p.GetPosition().x) - ORIGIN[0], MM(p.GetPosition().y) - ORIGIN[1]


def socket_rot(b, ref, back):
    """Rotation that makes pins 1 -> 25 run +x and returns the pad offsets {num: (dx, dy)} from pin 1."""
    for rot in (0, 90, 180, 270):
        fp = b.load_fp(ref)
        b.b.Add(fp)                      # Flip needs the board's layer stack
        if back:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(rot)
        pads = {p.GetNumber(): p.GetPosition() for p in fp.Pads()}
        d = {n: (MM(v.x - pads['1'].x), MM(v.y - pads['1'].y)) for n, v in pads.items()}
        b.b.Remove(fp)
        if d['3'][0] > 2.0 and abs(d['3'][1]) < 0.01:
            return rot, d
    raise SystemExit(f'{ref}: no rotation runs the pins along +x')


# ---------------------------------------------------------------- backplane
def backplane():
    sch, pcb = os.path.join(HERE, 'carrier.kicad_sch'), os.path.join(HERE, 'carrier.kicad_pcb')
    G = groups(gen_carrier.backplane(write=False))
    b = Board(sch, pcb, W, L, layers=4, classes=CLASSES)
    b.mounting_holes(HOLES)

    # rear row, left -> right (rev 0.1 order: chassis cut-outs)
    x = 2.0
    row = ['SW1'] + [f'J{4 + i}' for i in range(1, 7)] + ['J4', 'J1']
    EXTRA = {'J4': 1.6, 'J1': 1.4}
    for ref in row:
        x += EXTRA.get(ref, 0.0)
        bb = edge_place(b, ref, x, overhang=0.6 if ref.startswith('J') and ref != 'J1' else 0.4)
        x = bb[2] + 0.5
    rear_end = x - 0.5
    assert rear_end <= SLOT_X, f'rear connectors end at {rear_end:.1f} mm > slot limit {SLOT_X}'
    edge_place(b, 'J2', 0, 'right', overhang=0.4, along=29.0)
    edge_place(b, 'J3', 0, 'right', overhang=0.4, along=44.0)

    # per-port ESD + PTC + bulk, right behind each USB-A
    for n in range(1, 7):
        jx0, _, jx1, jy1 = b.bx(b.FP[f'J{4 + n}'])
        cx = (jx0 + jx1) / 2
        f, c, u = ports_of(G, n)
        b.add(u, cx, jy1 + 2.4, 0, center=True)
        b.add(f, cx - 4.8, jy1 + 2.4, 90, center=True)
        b.add(c, cx + 4.6, jy1 + 2.4, 90, center=True)

    # ESP32-S3-MINI-1: antenna (footprint -y) to the left edge; module body flush with the edge, its keep-out
    # rule area hangs off the board (no copper under the antenna on any layer)
    fp = b.add('U1', 0, 0, 90)
    body_left = 9.8                       # footprint: module top edge at y = -9.8 mm
    fp.SetPosition(b.P(body_left + 0.3, 40.0))
    b.overhang_ok.add('U1')
    b.body['U1'] = (0.0, 40.0 - 8.0, body_left + 0.3 + 10.6, 40.0 + 8.0)   # module body, not its keep-out

    # hub socket: pin 1 at SOCKET_PIN1, pins along +x
    rot, _ = socket_rot(b, 'J12', back=False)
    fp = b.add('J12', 0, 0, rot)
    px, py = pad_xy(b, 'J12', '1')
    fp.SetPosition(b.P(SOCKET_PIN1[0] + (MM(fp.GetPosition().x) - ORIGIN[0] - px),
                       SOCKET_PIN1[1] + (MM(fp.GetPosition().y) - ORIGIN[1] - py)))

    # host USB-C ESD + CC right behind J4
    hx0, _, hx1, hy1 = b.bx(b.FP['J4'])
    b.pack([r for r in G['host'] if r != 'J4'], hx0 - 1.5, hy1 + 0.6, hx1 + 1.5, hy1 + 7.0)

    j1 = b.bx(b.FP['J1'])
    b.pack([r for r in G['p12'] if r not in ('J1', 'J2', 'J3')], 104.0, j1[3] + 1.0, 135.5, 28.0)
    b.pack(G['reg'], 88.5, 29.0, 135.5, L - 0.8)
    # x > 5: the antenna keep-out (no tracks) covers the left 4.5 mm strip beside the module
    b.pack([r for r in G['mcu'] if r not in ('U1', 'SW1')], 5.2, 17.5, 30.5, L - 0.8)
    b.pack([r for r in G['hub'] if r != 'J12'] + G['test'], 31.0, 33.0, 87.0, L - 0.8)
    b.check_placed()

    # hub module outline (reference only) + labels
    hx, hy = HUB_AT
    for (x1, y1, x2, y2) in [(hx, hy, hx + HUB_W, hy), (hx + HUB_W, hy, hx + HUB_W, hy + HUB_L),
                             (hx + HUB_W, hy + HUB_L, hx, hy + HUB_L), (hx, hy + HUB_L, hx, hy)]:
        b.line(x1, y1, x2, y2, pcbnew.Dwgs_User, 0.15)
    b.text('HUB MODULE ABOVE (parts here < 8 mm tall)', hx + HUB_W / 2, hy + HUB_L - 1.5, pcbnew.Dwgs_User, 1.0)
    b.line(-5, -REAR_GAP, W + 10, -REAR_GAP, pcbnew.Dwgs_User)
    b.text('REAR WALL (inner face)', 40, -REAR_GAP - 1.2, pcbnew.Dwgs_User)
    names = {'SW1': 'ESP EN', 'J1': '12V IN', 'J4': 'HOST', 'J2': '12V OUT', 'J3': '12V AUX'}
    for i in range(1, 7):
        names[f'J{4 + i}'] = f'USB{i}'
    for ref, s in names.items():
        x0, y0, x1, y1 = b.bx(b.FP[ref])
        if ref in ('J2', 'J3'):
            b.text(s, x0 - 2.0, (y0 + y1) / 2, pcbnew.F_SilkS, 0.9, rot=90)
    b.text('BATTLE CONSOLE CARRIER rev0.2', 75, 52, pcbnew.B_SilkS, 1.5)
    b.text('REAR EDGE ^', 75, 55, pcbnew.B_SilkS, 1.0)

    b.outline()
    b.gnd_pours()
    b.zone([(16, 15.5), (rear_end - 18, 15.5), (rear_end - 18, 24.5), (16, 24.5)], pcbnew.In2_Cu, '+5V', 'P5V_PORTS', 1)
    b.save()

    def mouth_x(ref):
        keep = {'SW1': ('1', '2', '3'), 'J1': ('1', '2'), 'J4': ('A6', 'A7', 'B6', 'B7')}.get(ref, ('1', '2', '3', '4'))
        xs = [MM(p.GetPosition().x) - ORIGIN[0] for p in b.FP[ref].Pads() if p.GetNumber() in keep]
        return sum(xs) / len(xs)
    mount = {'board_w': W, 'board_l': L, 'chassis_x0': CHASSIS_X0, 'rear_gap': REAR_GAP, 'holes': HOLES, 'hole_d': 3.2,
             'rear_cutouts': [dict(ref=r, x0=b.bx(b.FP[r])[0], x1=b.bx(b.FP[r])[2], xc=mouth_x(r)) for r in row],
             'hub_module': dict(x0=HUB_AT[0], y0=HUB_AT[1], w=HUB_W, l=HUB_L, socket_pin1=SOCKET_PIN1,
                                stack_height_mm=8.5 + 1.6 + 2.0)}
    json.dump(mount, open(os.path.join(HERE, 'carrier_mount.json'), 'w'), indent=1)
    return pcb, rear_end


def ports_of(G, n):
    """The PTC, VBUS cap and ESD of USB-A port n, in emission order: J, F, C, U per port."""
    refs = G['ports']
    i = refs.index(f'J{4 + n}')
    return refs[i + 1:i + 4]


# ---------------------------------------------------------------- hub module
def hub():
    sch, pcb = os.path.join(HUB_DIR, 'hub_module.kicad_sch'), os.path.join(HUB_DIR, 'hub_module.kicad_pcb')
    G = groups(gen_carrier.hub_module(write=False))
    b = Board(sch, pcb, HUB_W, HUB_L, layers=4, classes=HUB_CLASSES)
    # header on the BACK, pin 1 directly over the backplane socket's pin 1 (same top view, no mirroring)
    rot, d_mod = socket_rot(b, 'J1', back=True)
    fp = b.add('J1', 0, 0, rot, back=True)
    px, py = pad_xy(b, 'J1', '1')
    tx, ty = SOCKET_PIN1[0] - HUB_AT[0], SOCKET_PIN1[1] - HUB_AT[1]
    fp.SetPosition(b.P(tx + (MM(fp.GetPosition().x) - ORIGIN[0] - px), ty + (MM(fp.GetPosition().y) - ORIGIN[1] - py)))
    # hub B (P1-P3 + ESP) over the pin-1 end, hub A (HOST, P4-P6) over the far end; parts on the top side
    # rot 270: downstream pins (QFN side 1) face the header; upstream + crystal pins (side 4) face +x
    b.add('U2', 15.0, 19.0, 270, center=True)
    b.add('U1', 44.0, 19.0, 270, center=True)
    b.add('Y2', 24.5, 22.0, 0, center=True)
    b.add('Y1', 53.5, 22.0, 0, center=True)
    b.pack([r for r in G['hdr'] if r != 'J1'], 41.0, 0.8, HUB_W - 0.8, 10.0, gap=1.0)
    b.pack([r for r in G['hubB'] if r not in ('U2', 'Y2')], 0.8, 25.5, 29.0, HUB_L - 0.8, gap=1.0)
    b.pack([r for r in G['hubA'] if r not in ('U1', 'Y1')], 30.0, 25.5, HUB_W - 0.8, HUB_L - 0.8, gap=1.0)
    for ref in ('U1', 'U2'):
        b.via_grid(ref, '37')
        b.tie(ref, '11', '37')           # TEST -> exposed pad (GND)
    b.text('HUB MODULE rev0.2', HUB_W / 2, HUB_L - 1.2, pcbnew.F_SilkS, 1.0)
    b.text('HEADER ON THIS SIDE', HUB_W / 2, HUB_L - 1.2, pcbnew.B_SilkS, 1.0)
    b.outline()
    b.gnd_pours()
    b.save()
    # mating proof: every module header pad sits on the matching backplane socket pad (top view, backplane frame)
    return pcb, d_mod


def mating_check(d_mod):
    bp = pcbnew.LoadBoard(os.path.join(HERE, 'carrier.kicad_pcb'))
    hm = pcbnew.LoadBoard(os.path.join(HUB_DIR, 'hub_module.kicad_pcb'))
    s = {p.GetNumber(): p.GetPosition() for p in bp.FindFootprintByReference('J12').Pads()}
    m = {p.GetNumber(): p.GetPosition() for p in hm.FindFootprintByReference('J1').Pads()}
    off = (mm(HUB_AT[0]), mm(HUB_AT[1]))
    bad = [n for n in s if abs((m[n].x + off[0]) - s[n].x) > mm(0.01) or abs((m[n].y + off[1]) - s[n].y) > mm(0.01)]
    if not hm.FindFootprintByReference('J1').IsFlipped():
        bad.append('J1 not on the back')
    return bad


if __name__ == '__main__':
    pcb_b, rear_end = backplane()
    print(f'backplane placed, rear row ends at x={rear_end:.1f} (limit {SLOT_X})')
    pcb_h, d = hub()
    bad = mating_check(d)
    print('hub module placed; header mating:', 'OK, 26 pads aligned' if not bad else f'MISALIGNED {bad}')
    if bad:
        sys.exit(1)
    if '--no-route' not in sys.argv:
        for p in (pcb_h, pcb_b):
            print(os.path.basename(p), 'routing...')
            print(route(p, passes=int(os.environ.get('PASSES', '40'))))
            print(post_route(p))
            print(drc_summary(drc(p)))
