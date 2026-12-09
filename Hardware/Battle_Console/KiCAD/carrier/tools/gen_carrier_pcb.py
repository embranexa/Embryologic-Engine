"""Generate carrier.kicad_pcb (backplane) and ../hub_module/hub_module.kicad_pcb from their schematics, autoroute
both, post-route and DRC. Run with KiCad's python, from Battle_Console/KiCAD/carrier/:

    python3 tools/gen_carrier.py
    /usr/bin/python3 tools/gen_carrier_pcb.py [backplane|hub] [--no-route | --route-only]

--no-route    place only (the buck power loop is the only copper): hand-route the USB pairs first, lock them
--route-only  skip placement: autoroute what is left of the saved board around the locked tracks, post-route, DRC

Backplane frame: mm from the board's rear-left corner; x -> right, y -> FORWARD (toward the keyboard well).
In the chassis the board sits in the rear bay with its rear edge 1 mm off the rear wall:
    rear edge   6x USB-A, host USB-C, DC IN (rear-wall cut-outs); must end left of the eDP slot
    right edge  2x 12 V OUT barrel jacks, facing the eDP driver board
Rev 0.4 (2026-12-08): rear row is P2-P6 (J6-J10) + host + DC IN at their rev 0.3 x positions; P1 (J5 = INT1) and
hub B's 4th port (J13 = INT2) are internal USB-A on the front edge for the keyboard + touchscreen. The hub socket is
a low-profile part (SKT_H) so the stack is lower; the hub module itself is unchanged.
Outline, holes and every connector x position are unchanged from rev 0.1/0.2 so carrier_mount.json and the
chassis still fit. Rev 0.3 (2026-12-06) removed the ESP32-S3-MINI-1 and its EN switch (SW1 was the first rear
cut-out); the USB-A row keeps its old x positions, so the chassis only loses the switch slot.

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
REAR_X0 = 27.48          # USB2 (J6) left edge, as in rev 0.3 (rev 0.4 moved J5 to the front edge)
FRONT = (('J13', 102.6), ('J5', 118.7))   # internal USB-A (INT2, INT1): courtyard left x; mouths face +y (keyboard)
FRONT_OH = 2.5           # front overhang: the socket's pins clear the tracks behind it
FRONT_PARTS_Y = 43.2     # PTC / cap / ESD row behind the front sockets
SKT_H = 5.0              # hub socket body height (low profile; was 8.5). Parts under the module stay below SKT_H - 1
SLOT_X = 134.0           # rear-edge connectors end before here (eDP slot starts at board x ~137)
CHASSIS_X0 = -142.0      # chassis placement only (2026-12-07: +15 mm so a 42.7 mm hinge + L-bracket fit the left rear corner)
REAR_GAP = 1.0
HOLES = [(10.0, 21.0), (10.0, 57.0), (145.5, 16.0), (145.5, 58.0)]   # M3, as rev 0.1
SOCKET_PIN1 = (41.0, 27.0)       # J12 pin 1, backplane frame; pins run +x
HUB_W, HUB_L = 60.0, 38.0        # hub module outline
HUB_AT = (29.0, 22.0)            # hub module top-left corner over the backplane

# USB: 90 ohm differential on JLC04161H-7628, L1 over L2 (JLC impedance calculator 2026-12-06: gap 0.10 -> width
# 0.204). The intra-pair 0.10 gap is allowed by <board>.kicad_dru; 0.13 to every other net.
USB_90 = ('USB', 0.20, 0.13, 0.6, 0.3, 0.20, 0.10, ['*_DP', '*_DN'])
CLASSES = [
    DEFAULT_CLASSES[0], USB_90,
    ('Power', 0.8, 0.2, 0.8, 0.4, 0.2, 0.2, ['+12V', '+5V', 'VIN_RAW', 'VIN_F', 'BUCK_SW', 'BUCK_VIN', 'BUCK_VOUT']),
    ('Rail', 0.4, 0.2, 0.6, 0.3, 0.2, 0.2, ['+3V3', 'HUB_3V3', 'P?_VBUS']),
]
# hub module: +3V3 starts at 0.25 mm (USB2514B QFN pads are 0.25 wide at 0.5 pitch); post_route widens it
HUB_CLASSES = [('Default', 0.2, 0.2, 0.6, 0.3, 0.2, 0.2, []), USB_90,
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
BUCK = ['U2', 'L1', 'C5', 'C6', 'C7', 'C8', 'R8', 'R9', 'R10', 'R11', 'C9', 'C10', 'C11', 'C12']


def buck(b, x=102.0, y=35.0):
    """TPS565208 buck placed and its power loop pre-routed (datasheet section 10.2): input caps on VIN/GND, SW pad
    0.8 mm from the inductor, BST cap straight across, FB/EN dividers on pins 4/5, output caps on the inductor's
    VOUT end. SOT-23-6 rot 0: pins 1 GND, 2 SW, 3 VIN on the left, 4 FB, 5 EN, 6 BST on the right.
    The locked tracks keep the router from stretching the loop; it only joins them to the rest."""
    b.add('U2', x, y, 0, center=True)
    b.add('L1', x - 6.8, y, 180, center=True)          # pad 1 (SW) faces pin 2
    b.add('C7', x - 0.4, y + 2.7, 0, center=True)      # 100 nF right under VIN
    b.add('C5', x - 0.1, y + 4.9, 0, center=True)      # 10 uF bulk
    b.add('C6', x - 0.1, y + 7.6, 0, center=True)
    b.add('C8', x + 0.6, y - 3.2, 180, center=True)    # BST: pad 1 by pin 6, pad 2 to SW
    b.add('R11', x + 4.0, y - 2.4, 0, center=True)     # EN -> GND
    b.add('R10', x + 4.0, y - 0.7, 180, center=True)   # VIN -> EN, EN end by pin 5
    b.add('R8', x + 4.0, y + 1.0, 180, center=True)    # VOUT -> FB, FB end by pin 4
    b.add('R9', x + 4.0, y + 2.7, 0, center=True)      # FB -> GND
    for ref, dx in (('C9', -13.6), ('C10', -10.9), ('C11', -7.75), ('C12', -4.15)):
        b.add(ref, x + dx, y + 6.15, 270, center=True)  # VOUT pad up, toward L1 pad 2
    b.wire([('U2', '2'), ('L1', '1')], 0.8)                                       # SW
    b.wire([('U2', '3'), ('C7', '1'), ('C5', '1'), ('C6', '1')], 0.6)             # VIN spine
    b.wire([('U2', '6'), ('C8', '1')], 0.4)                                       # BST
    c8 = b.pad_pt('C8', '2'); l1 = b.pad_pt('L1', '1')
    b.wire([('C8', '2'), (l1[0] + 1.1, c8[1]), (l1[0] + 1.1, l1[1] - 1.4)], 0.4)  # BST cap -> SW
    g = b.pad_pt('U2', '1')
    b.via(g[0] - 0.25, g[1] - 1.1)
    b.wire([('U2', '1'), (g[0] - 0.25, g[1] - 1.1)], 0.4)                         # GND pin straight to the planes
    for ref in ('C7', 'C5', 'C6'):
        px, py = b.pad_pt(ref, '2')
        b.via(px + 1.1, py)
        b.wire([(ref, '2'), (px + 1.1, py)], 0.6)
    vo = [b.pad_pt(r, '1') for r in ('C9', 'C10', 'C11', 'C12')]
    lx, _ = b.pad_pt('L1', '2')
    b.wire([('L1', '2'), (lx, vo[0][1])], 0.8)
    b.wire([('C9', '1'), ('C12', '1')], 0.8)                                      # VOUT bus through all four


def backplane():
    sch, pcb = os.path.join(HERE, 'carrier.kicad_sch'), os.path.join(HERE, 'carrier.kicad_pcb')
    G = groups(gen_carrier.backplane(write=False))
    b = Board(sch, pcb, W, L, layers=4, classes=CLASSES)
    b.mounting_holes(HOLES)

    # rear row, left -> right (rev 0.1 order: chassis cut-outs)
    x = REAR_X0
    row = [f'J{4 + i}' for i in range(2, 7)] + ['J4', 'J1']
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
    for n in range(2, 7):
        jx0, _, jx1, jy1 = b.bx(b.FP[f'J{4 + n}'])
        cx = (jx0 + jx1) / 2
        f, c, u = ports_of(G, f'J{4 + n}')
        # ESD at 90: each line's two pins (1/6, 3/4) stacked along y, so D+/D- run straight through the chip
        # from the socket to the hub (at 0 they sat side by side and D- had to cross D+); D+ (pins 1/6) on the left,
        # under the socket's D+ pin
        b.add(u, cx, jy1 + 2.4, 90, center=True)
        b.add(f, cx - 4.8, jy1 + 2.4, 90, center=True)
        b.add(c, cx + 4.6, jy1 + 2.4, 90, center=True)

    # internal ports on the front edge, mouths +y; their PTC / cap / ESD in a row behind (ESD nearest the pads)
    for ref, x0 in FRONT:
        b.overhang_ok.add(ref)
        fp = b.add(ref, 0, 0, (mouth_rot(b, ref) + 180) % 360)
        a = b.bx(fp)
        fp.SetPosition(b.P(x0 - a[0] + MM(fp.GetPosition().x) - ORIGIN[0],
                           L + FRONT_OH - a[3] + MM(fp.GetPosition().y) - ORIGIN[1]))
    xs = {'J13': (111.6, 115.6, 118.6), 'J5': (124.4, 121.4, 128.4)}      # ESD, PTC, cap courtyard left x
    for ref, _ in FRONT:
        f, c, u = ports_of(G, ref)
        for r, x0 in zip((u, f, c), xs[ref]):
            # ESD at 270, not 90: the front sockets face the other way, so their D+ pin is on the right; 270 puts the
            # chip's D+ column (pins 1/6) on the right too and the pair runs straight from socket to chip
            fp = b.add(r, 0, 0, 270 if r == u else 90)
            a = b.bx(fp)
            fp.SetPosition(b.P(x0 - a[0] + MM(fp.GetPosition().x) - ORIGIN[0],
                               FRONT_PARTS_Y - a[1] + MM(fp.GetPosition().y) - ORIGIN[1]))

    # hub socket: pin 1 at SOCKET_PIN1, pins along +x
    rot, _ = socket_rot(b, 'J12', back=False)
    fp = b.add('J12', 0, 0, rot)
    px, py = pad_xy(b, 'J12', '1')
    fp.SetPosition(b.P(SOCKET_PIN1[0] + (MM(fp.GetPosition().x) - ORIGIN[0] - px),
                       SOCKET_PIN1[1] + (MM(fp.GetPosition().y) - ORIGIN[1] - py)))

    # host USB-C ESD + CC right behind J4
    hx0, _, hx1, hy1 = b.bx(b.FP['J4'])
    b.pack([r for r in G['host'] if r != 'J4'], hx0 - 1.5, hy1 + 0.6, hx1 + 1.5, hy1 + 7.0)
    # ESD array: GND (pin 2) faces +x, the open side; at rot 0 it faced the CC resistors and got no fan-out via,
    # leaving its pour fragment unconnected (rev 0.3 first route)
    esd_host = next(r for r in G['host'] if r.startswith('U'))
    b.FP[esd_host].SetOrientationDegrees(180)

    j1 = b.bx(b.FP['J1'])
    b.pack([r for r in G['p12'] if r not in ('J1', 'J2', 'J3')], 104.0, j1[3] + 1.0, 135.5, 28.0)
    buck(b)
    b.pack([r for r in G['reg'] if r not in BUCK], 107.8, 29.0, 135.5, L - 0.8)
    # hub test pads + jumper beside the regulators, not under the module (outline x 29-89, y 22-60)
    b.pack([r for r in G['hub'] if r != 'J12'] + G['test'], HUB_AT[0] + HUB_W + 0.3, 45.0, 135.5, L - 0.8)
    # nothing you have to reach (button, test pad, jumper, connector) under the module
    under = [r for r, fp in b.FP.items() if re.match(r'^(SW|TP|JP|J)\d', r) and r != 'J12' and
             (lambda x0, y0, x1, y1: x0 < HUB_AT[0] + HUB_W and x1 > HUB_AT[0] and y0 < HUB_AT[1] + HUB_L and y1 > HUB_AT[1])(*b.bx(fp))]
    assert not under, f'under the hub module: {under}'
    b.check_placed()

    # hub module outline (reference only) + labels
    hx, hy = HUB_AT
    for (x1, y1, x2, y2) in [(hx, hy, hx + HUB_W, hy), (hx + HUB_W, hy, hx + HUB_W, hy + HUB_L),
                             (hx + HUB_W, hy + HUB_L, hx, hy + HUB_L), (hx, hy + HUB_L, hx, hy)]:
        b.line(x1, y1, x2, y2, pcbnew.Dwgs_User, 0.15)
    b.text(f'HUB MODULE ABOVE (parts here < {SKT_H - 1:.0f} mm tall)', hx + HUB_W / 2, hy + HUB_L - 1.5, pcbnew.Dwgs_User, 1.0)
    b.line(-5, -REAR_GAP, W + 10, -REAR_GAP, pcbnew.Dwgs_User)
    b.text('REAR WALL (inner face)', 40, -REAR_GAP - 1.2, pcbnew.Dwgs_User)
    names = {'J1': '12V IN', 'J4': 'HOST', 'J2': '12V OUT', 'J3': '12V AUX'}
    for i in range(2, 7):
        names[f'J{4 + i}'] = f'USB{i}'
    names.update({'J5': 'INT1', 'J13': 'INT2'})
    for ref, s in names.items():
        x0, y0, x1, y1 = b.bx(b.FP[ref])
        if ref in ('J2', 'J3'):
            b.text(s, x0 - 2.0, (y0 + y1) / 2, pcbnew.F_SilkS, 0.9, rot=90)
        elif ref in ('J5', 'J13'):
            b.text(s, (x0 + x1) / 2, y0 - 0.9, pcbnew.F_SilkS, 0.9)
    b.text('BATTLE CONSOLE CARRIER rev0.4', 75, 52, pcbnew.B_SilkS, 1.5)
    b.text('REAR EDGE ^', 75, 55, pcbnew.B_SilkS, 1.0)

    # GND pad of every passive and ESD array gets its own via before routing (port 1's ESD GND pin, between its
    # D+/D- pins, got boxed into a via-less pour fragment otherwise); the buck has its own
    esd = [r for r in G['ports'] + G['host'] if r.startswith('U')]
    # USB-A GND pins too: rev 0.3's first route left USB1's pin 4 on a via-less F.Cu fragment
    usb_a = [f'J{4 + n}' for n in range(1, 7)] + ['J13']
    skipped = b.gnd_fanout([r for r in b.FP if (re.match(r'^(R|C|D|Y)\d', r) or r in esd + usb_a) and r not in BUCK])
    if skipped:
        print('GND fan-out: no clear spot for', ' '.join(skipped))
    b.outline()
    b.gnd_pours()
    b.zone([(27.0, 15.5), (rear_end - 18, 15.5), (rear_end - 18, 24.5), (27.0, 24.5)], pcbnew.In2_Cu, '+5V', 'P5V_PORTS', 1)
    b.zone([(100.0, 28.8), (134.0, 28.8), (134.0, 49.6), (100.0, 49.6)], pcbnew.In2_Cu, '+5V', 'P5V_FRONT', 1)
    b.save()

    def mouth_x(ref):
        keep = {'J1': ('1', '2'), 'J4': ('A6', 'A7', 'B6', 'B7')}.get(ref, ('1', '2', '3', '4'))
        xs = [MM(p.GetPosition().x) - ORIGIN[0] for p in b.FP[ref].Pads() if p.GetNumber() in keep]
        return sum(xs) / len(xs)
    mount = {'board_w': W, 'board_l': L, 'chassis_x0': CHASSIS_X0, 'rear_gap': REAR_GAP, 'holes': HOLES, 'hole_d': 3.2,
             'rear_cutouts': [dict(ref=r, x0=b.bx(b.FP[r])[0], x1=b.bx(b.FP[r])[2], xc=mouth_x(r)) for r in row],
             'hub_module': dict(x0=HUB_AT[0], y0=HUB_AT[1], w=HUB_W, l=HUB_L, socket_pin1=SOCKET_PIN1,
                                stack_height_mm=SKT_H + 1.6 + 2.0),
             'front_ports': {r: dict(x0=b.bx(b.FP[r])[0], x1=b.bx(b.FP[r])[2]) for r, _ in FRONT} | {
                 'overhang': FRONT_OH, 'note': 'internal USB-A, mouths +y (toward the keyboard)'}}
    json.dump(mount, open(os.path.join(HERE, 'carrier_mount.json'), 'w'), indent=1)
    return pcb, rear_end


def ports_of(G, j):
    """The PTC, VBUS cap and ESD of USB-A connector j, in emission order: J, F, C, U per port."""
    refs = G['ports']
    i = refs.index(j)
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
    placed = hub_cluster(b, G['hubB'], 'B', 'U2', 'Y2', 15.0, 19.0) + hub_cluster(b, G['hubA'], 'A', 'U1', 'Y1', 44.0, 19.0)
    b.pack([r for r in G['hdr'] if r != 'J1'], 41.0, 0.8, HUB_W - 0.8, 10.0, gap=1.0)
    b.pack([r for r in G['hubB'] if r not in placed], 0.8, 25.5, 29.0, HUB_L - 0.8, gap=1.0)
    b.pack([r for r in G['hubA'] if r not in placed], 30.0, 25.5, HUB_W - 0.8, HUB_L - 0.8, gap=1.0)
    for ref in ('U1', 'U2'):
        b.via_grid(ref, '37')
        b.tie(ref, '11', '37')           # TEST -> exposed pad (GND)
    # every passive / crystal GND pad gets its own via before routing: the strap rows got boxed into via-less
    # pour fragments otherwise
    skipped = b.gnd_fanout([r for r in b.FP if re.match(r'^(R|C|Y)\d', r)])
    if skipped:
        print('GND fan-out: no clear spot for', ' '.join(skipped))
    b.text('HUB MODULE rev0.2', HUB_W / 2, HUB_L - 1.2, pcbnew.F_SilkS, 1.0)
    b.text('HEADER ON THIS SIDE', HUB_W / 2, HUB_L - 1.2, pcbnew.B_SilkS, 1.0)
    b.outline()
    b.gnd_pours()
    b.save()
    # mating proof: every module header pad sits on the matching backplane socket pad (top view, backplane frame)
    return pcb, d_mod


def hub_cluster(b, refs, k, u, y, cx, cy):
    """USB2514B (QFN-36 rot 270) with its crystal, filter caps and decoupling placed around it; returns the refs
    placed. Pin sides at rot 270: 1-9 top (downstream USB, to the header), 10-18 left, 19-27 bottom, 28-36 right
    (HOST/HUBB pair, XO 32, XI 33, PLLF 34, RBIAS 35). VDD33 pins 5, 10, 15, 23, 29, 36 (27 too on hub B):
    the four 100 nF go on the corners: pin 36, pin 29, pins 15 + 23, pin 10; pin 5 (between the downstream pairs)
    shares the top ones.
    Crystal at rot 270 puts XI (pad 1) and XO (pad 3) within 5 mm of pins 33/32, above the upstream pair's
    escape at y + 0.5..1.0."""
    def on(tail, pre):
        return [r for r in refs if r.startswith(pre) and any(b.pinnet.get((r, p), '').endswith(tail) for p in ('1', '2'))]
    vdd = sorted((r for r in on('+3V3', 'C') if b.comps[r]['value'] == '100nF'), key=lambda r: int(r[1:]))
    bulk = [r for r in on('+3V3', 'C') if b.comps[r]['value'] != '100nF']
    assert len(vdd) == 4 and len(bulk) == 1, (u, vdd, bulk)
    spots = [(y, 7.0, -1.65, 270),
             (on('XI_' + k, 'C')[0], 10.5, -3.0, 0),
             (on('XO_' + k, 'C')[0], 10.5, -0.4, 0),
             (on('PLLF_' + k, 'C')[0], 9.0, -5.4, 180),
             (on('RBIAS_' + k, 'R')[0], 9.0, -7.1, 180),
             (on('CRF_' + k, 'C')[0], -5.4, 0.0, 180),
             (vdd[0], 5.15, -4.6, 0),        # pin 36, top-right corner
             (vdd[1], 5.15, 3.6, 0),         # pin 29, bottom-right corner
             (vdd[2], -5.15, 3.6, 180),      # pins 15 + 23, bottom-left corner (straight below walls in pins 22/24/25)
             (vdd[3], -5.15, -3.4, 180),     # pin 10, top-left corner
             (bulk[0], -8.6, -3.4, 180)]
    b.add(u, cx, cy, 270, center=True)
    for ref, dx, dy, rot in spots:
        b.add(ref, cx + dx, cy + dy, rot, center=True)
    return [u] + [s[0] for s in spots]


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
    # optional board names (backplane, hub) regenerate just those; default both
    want = [a for a in sys.argv[1:] if not a.startswith('--')] or ['backplane', 'hub']
    pcb_b, pcb_h = os.path.join(HERE, 'carrier.kicad_pcb'), os.path.join(HUB_DIR, 'hub_module.kicad_pcb')
    if '--route-only' in sys.argv:       # keep placement + every existing (locked) track, route the rest
        for p in [x for x, n in ((pcb_h, 'hub'), (pcb_b, 'backplane')) if n in want]:
            print(os.path.basename(p), 'routing around the existing tracks...')
            print(route(p, passes=int(os.environ.get('PASSES', '40'))))
            print(post_route(p))
            print(drc_summary(drc(p)))
        sys.exit(0)
    if 'backplane' in want:
        pcb_b, rear_end = backplane()
        print(f'backplane placed, rear row ends at x={rear_end:.1f} (limit {SLOT_X})')
    if 'hub' in want:
        pcb_h, _ = hub()
    bad = mating_check(None)
    print('hub module placed; header mating:', 'OK, 26 pads aligned' if not bad else f'MISALIGNED {bad}')
    if bad:
        sys.exit(1)
    if '--no-route' not in sys.argv:
        for p in [x for x, n in ((pcb_h, 'hub'), (pcb_b, 'backplane')) if n in want]:
            print(os.path.basename(p), 'routing...')
            print(route(p, passes=int(os.environ.get('PASSES', '40'))))
            print(post_route(p))
            print(drc_summary(drc(p)))
