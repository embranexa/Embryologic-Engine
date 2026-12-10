"""Generate carrier.kicad_pcb from its schematic, autoroute, post-route and DRC. Run with KiCad's python, from
Battle_Console/KiCAD/carrier/:

    python3 tools/gen_carrier.py
    /usr/bin/python3 tools/gen_carrier_pcb.py [--no-route | --route-only]

--no-route    place only (the buck power loop is the only copper): hand-route the USB pairs first, lock them
--route-only  skip placement: autoroute what is left of the saved board around the locked tracks, post-route, DRC

Frame: mm from the board's rear-left corner; x -> right, y -> FORWARD (toward the keyboard well).
In the chassis the board sits in the rear bay with its rear edge 1 mm off the rear wall:
    rear edge   5x USB-A (P2-P6), host USB-C, DC IN (rear-wall cut-outs); must end left of the eDP slot
    right edge  12 V OUT barrel jack, facing the eDP driver board
    front edge  internal USB-A INT2 (touchscreen) + INT1 (keyboard), mouths toward the keyboard
Rev 0.5 (2026-12-09): the two USB2514B hubs sit on the board (no hub module, no 2x13 socket: it set the profile),
in the middle bay between the rear row and the front ports: hub B (P2-P5) left, hub A (host, P6, INT1, INT2,
HUBB) right. USB-A are mid-mount HRO U-A-24DS-W-1: each sits in a board notch cut into the outline here. The rear
row now starts at x = 6 (the 17.7 mm wide mid-mount sockets would overrun the eDP slot from x = 27.5); the left
hinge leaf ends near x = 4. The chassis rail is remodelled once the board arrives (carrier_mount.json has the new
cut-outs). The spare 12 V out (J3) is gone.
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
W, L = 150.0, 62.0
REAR_X0 = 6.0            # P2 (J6) courtyard left edge (rev 0.5; was 27.48): clear of the left hinge leaf (x ~4)
FRONT = (('J13', 102.6), ('J5', 120.8))   # internal USB-A (INT2, INT1): courtyard left x; mouths face +y (keyboard)
EDGE_OH = 0.6            # USB-A courtyard past the board edge (body front ~0.35 mm past it), rear and front
SLOT_X = 134.0           # rear-edge connectors end before here (eDP slot starts at board x ~137)
CHASSIS_X0 = -142.0      # chassis placement only (2026-12-07: +15 mm so a 42.7 mm hinge + L-bracket fit the left rear corner)
REAR_GAP = 1.0
HOLES = [(10.0, 21.0), (10.0, 57.0), (145.5, 16.0), (145.5, 58.0)]   # M3, as rev 0.1
MIDMOUNT = 'USB_A_Receptacle_HRO_U-A-24DS-W-1_MidMount'
CUT_HALF_W = 6.6         # mid-mount cut-out half width (footprint Dwgs.User, LCSC footprint)
HUB_C = {'B': (42.0, 31.0), 'A': (72.0, 31.0)}   # hub QFN centres (rot 270: downstream side faces the rear row)
VCC = 'HUB_3V3'
# part heights above the board top by footprint (mm, datasheets / LCSC 3D models), for the chassis check
HEIGHT = {'BarrelJack_XKB_DC-005-5A-2.0_Horizontal': 11.0, MIDMOUNT: 3.8, 'USB_C_Receptacle_HRO_TYPE-C-31-M-12': 3.3,
          'L_Bourns_SRP7028A_7.3x6.6mm': 2.8}

# USB: 90 ohm differential on JLC04161H-7628, L1 over L2 (JLC impedance calculator 2026-12-06: gap 0.10 -> width
# 0.204). The intra-pair 0.10 gap is allowed by <board>.kicad_dru; 0.13 to every other net.
USB_90 = ('USB', 0.20, 0.13, 0.6, 0.3, 0.20, 0.10, ['*_DP', '*_DN'])
CLASSES = [
    DEFAULT_CLASSES[0], USB_90,
    ('Power', 0.8, 0.2, 0.8, 0.4, 0.2, 0.2, ['+12V', '+5V', 'VIN_RAW', 'VIN_F', 'BUCK_SW', 'BUCK_VIN', 'BUCK_VOUT']),
    ('Rail', 0.4, 0.2, 0.6, 0.3, 0.2, 0.2, ['+3V3', 'P?_VBUS']),
    # HUB_3V3 starts at 0.25 mm (USB2514B QFN pads are 0.25 wide at 0.5 pitch); post_route widens it
    ('HubRail', 0.25, 0.15, 0.6, 0.3, 0.2, 0.2, ['HUB_3V3']),
]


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


def notch(b, ref, edge):
    """Board notch for a mid-mount socket: the cut-out spans the socket centre +/- CUT_HALF_W and runs from the
    board edge to the shell-leg row nearest the contacts (the footprint's Dwgs.User cut-out)."""
    legs = [(MM(p.GetPosition().x) - ORIGIN[0], MM(p.GetPosition().y) - ORIGIN[1]) for p in b.FP[ref].Pads()
            if p.GetNumber() == '5']
    cx = sum(x for x, _ in legs) / len(legs)
    d = max(y for _, y in legs) if edge == 'rear' else L - min(y for _, y in legs)
    return (edge, cx - CUT_HALF_W, cx + CUT_HALF_W, d)


def backplane():
    sch, pcb = os.path.join(HERE, 'carrier.kicad_sch'), os.path.join(HERE, 'carrier.kicad_pcb')
    G = groups(gen_carrier.backplane(write=False))
    b = Board(sch, pcb, W, L, layers=4, classes=CLASSES)
    b.mounting_holes(HOLES)
    notches = []

    # rear row, left -> right: P2-P6 (mid-mount), host USB-C, DC IN
    x = REAR_X0
    row = [f'J{4 + i}' for i in range(2, 7)] + ['J4', 'J1']
    EXTRA = {'J4': 1.6, 'J1': 1.4}
    for ref in row:
        x += EXTRA.get(ref, 0.0)
        bb = edge_place(b, ref, x, overhang=0.4 if ref == 'J1' else EDGE_OH)
        if b.FP[ref].GetFPID().GetLibItemName() == MIDMOUNT:
            notches.append(notch(b, ref, 'rear'))
        x = bb[2] + 0.5
    rear_end = x - 0.5
    assert rear_end <= SLOT_X, f'rear connectors end at {rear_end:.1f} mm > slot limit {SLOT_X}'
    edge_place(b, 'J2', 0, 'right', overhang=0.4, along=29.0)

    # per-port ESD + PTC + bulk, right behind each rear USB-A
    for n in range(2, 7):
        jx0, _, jx1, jy1 = b.bx(b.FP[f'J{4 + n}'])
        cx = (jx0 + jx1) / 2
        f, c, u = ports_of(G, f'J{4 + n}')
        # ESD at 90: each line's two pins (1/6, 3/4) stacked along y, so D+/D- run straight through the chip
        # from the socket to the hub; D+ (pins 1/6) on the left, under the socket's D+ pin
        b.add(u, cx, jy1 + 2.4, 90, center=True)
        # PTC left of the ESD, unless that lands on a mounting hole's courtyard (P2 by H1): then right of the cap
        fx = cx - 4.8 if all(abs(cx - 4.8 - hx) > 5.0 or abs(jy1 + 2.4 - hy) > 6.0 for hx, hy in HOLES) else cx + 8.8
        b.add(f, fx, jy1 + 2.4, 90, center=True)
        b.add(c, cx + 4.6, jy1 + 2.4, 90, center=True)

    # internal ports on the front edge, mouths +y; ESD / PTC / cap in a row right behind each
    for ref, x0 in FRONT:
        b.overhang_ok.add(ref)
        fp = b.add(ref, 0, 0, (mouth_rot(b, ref) + 180) % 360)
        a = b.bx(fp)
        fp.SetPosition(b.P(x0 - a[0] + MM(fp.GetPosition().x) - ORIGIN[0],
                           L + EDGE_OH - a[3] + MM(fp.GetPosition().y) - ORIGIN[1]))
        notches.append(notch(b, ref, 'front'))
        jx0, jy0, jx1, _ = b.bx(fp)
        cx = (jx0 + jx1) / 2
        f, c, u = ports_of(G, ref)
        # ESD at 270: the front sockets face the other way, so their D+ pin is on the right; 270 puts the chip's
        # D+ column (pins 1/6) on the right too and the pair runs straight from socket to chip
        b.add(u, cx, jy0 - 2.4, 270, center=True)
        b.add(f, cx + 4.8, jy0 - 2.4, 90, center=True)
        b.add(c, cx - 4.6, jy0 - 2.4, 90, center=True)

    # host USB-C ESD + CC right behind J4
    hx0, _, hx1, hy1 = b.bx(b.FP['J4'])
    b.pack([r for r in G['host'] if r != 'J4'], hx0 - 1.5, hy1 + 0.6, hx1 + 1.5, hy1 + 7.0)
    # ESD array at 90 (rev 0.5, 2026-12-09, as hand-routed): pins 6 / 4 face J4, pin 6 under B6 (D+), pin 4 under
    # B7 (D-), so both lines run straight through it and stay matched (at 180 D+ ran 1.9 mm further than D-).
    # The A6 / A7 contacts tie in above the chip. R14 stands vertical left of it to clear the D+ line.
    esd_host = next(r for r in G['host'] if r.startswith('U'))
    b6 = next(p for p in b.FP['J4'].Pads() if p.GetNumber() == 'B6').GetPosition()
    b.FP[esd_host].SetOrientationDegrees(90)
    b.FP[esd_host].SetPosition(pcbnew.VECTOR2I(b6.x + mm(0.95), b6.y + mm(3.81)))
    b.FP['R14'].SetOrientationDegrees(-90)
    b.FP['R14'].SetPosition(pcbnew.VECTOR2I(b6.x - mm(2.06), b6.y + mm(2.86)))

    j1 = b.bx(b.FP['J1'])
    b.pack([r for r in G['p12'] if r not in ('J1', 'J2')], j1[0] - 2.0, j1[3] + 1.0, 135.5, 28.0)
    buck(b)
    b.pack([r for r in G['reg'] if r not in BUCK], 107.8, 29.0, 135.5, L - 0.8)

    # the hubs: QFN + crystal + decoupling clusters (EVB-style), the rest of each hub packed below it
    placed = []
    for k in ('B', 'A'):
        refs = G['hub' + k]
        u = next(r for r in refs if b.comps[r]['value'] == 'USB2514B')
        y = next(r for r in refs if r.startswith('Y'))
        placed += hub_cluster(b, refs, k, u, y, *HUB_C[k])
        b.via_grid(u, '37')
        b.tie(u, '11', '37')           # TEST -> exposed pad (GND)
    b.pack([r for r in G['hubB'] if r not in placed], 25.0, 40.0, 57.0, L - 0.8, gap=1.0)
    b.pack([r for r in G['hubA'] if r not in placed], 58.0, 40.0, 87.0, L - 0.8, gap=1.0)
    # hub supply jumper, its bulk cap and the test pads: left bay (pack steps around the mounting holes)
    b.pack(G['hub'] + G['test'], 0.8, 24.0, 24.0, L - 0.8, gap=1.0)
    b.check_placed()

    b.line(-5, -REAR_GAP, W + 10, -REAR_GAP, pcbnew.Dwgs_User)
    b.text('REAR WALL (inner face)', 40, -REAR_GAP - 1.2, pcbnew.Dwgs_User)
    names = {'J1': '12V IN', 'J4': 'HOST', 'J2': '12V OUT'}
    for i in range(2, 7):
        names[f'J{4 + i}'] = f'USB{i}'
    names.update({'J5': 'INT1', 'J13': 'INT2'})
    for ref, s in names.items():
        x0, y0, x1, y1 = b.bx(b.FP[ref])
        if ref == 'J2':
            b.text(s, x0 - 2.0, (y0 + y1) / 2, pcbnew.F_SilkS, 0.9, rot=90)
        elif ref in ('J5', 'J13'):
            b.text(s, (x0 + x1) / 2, y0 - 0.9, pcbnew.F_SilkS, 0.9)
    b.text('HUB B', HUB_C['B'][0], HUB_C['B'][1] + 6.5, pcbnew.F_SilkS, 0.9)
    b.text('HUB A', HUB_C['A'][0], HUB_C['A'][1] + 6.5, pcbnew.F_SilkS, 0.9)
    b.text('BATTLE CONSOLE CARRIER rev0.5', 75, 52, pcbnew.B_SilkS, 1.5)
    b.text('REAR EDGE ^', 75, 55, pcbnew.B_SilkS, 1.0)

    # GND pad of every passive, crystal and ESD array gets its own via before routing (via-less pour fragments
    # otherwise); the buck has its own
    esd = [r for r in G['ports'] + G['host'] if r.startswith('U')]
    # (the mid-mount USB-A are left out: their plated shell legs already reach the GND planes, and a fan-out via
    # beside them lands within the edge clearance of their notch)
    skipped = b.gnd_fanout([r for r in b.FP if (re.match(r'^(R|C|D|Y)\d', r) or r in esd) and r not in BUCK])
    if skipped:
        print('GND fan-out: no clear spot for', ' '.join(skipped))
    b.outline(notches=notches)
    # 0.4 mm no-track / no-via band round each notch: the autorouter keeps only 0.2 mm from the outline and
    # post_route pulls vias in from the rectangle's edges only, not from notch edges
    for e, x0, x1, d in notches:
        y0, y1 = (-1.0, d + 0.4) if e == 'rear' else (L - d - 0.4, L + 1.0)
        b.keepout([(x0 - 0.4, y0), (x1 + 0.4, y0), (x1 + 0.4, y1), (x0 - 0.4, y1)], f'NOTCH_{e}_{x0:.0f}')
    b.gnd_pours()
    p6 = b.bx(b.FP['J10'])
    b.zone([(REAR_X0, 13.0), (p6[2], 13.0), (p6[2], 20.5), (REAR_X0, 20.5)], pcbnew.In2_Cu, '+5V', 'P5V_PORTS', 1)
    b.zone([(100.0, 28.8), (140.0, 28.8), (140.0, 49.0), (100.0, 49.0)], pcbnew.In2_Cu, '+5V', 'P5V_FRONT', 1)
    b.save()

    def mouth_x(ref):
        keep = {'J1': ('1', '2'), 'J4': ('A6', 'A7', 'B6', 'B7')}.get(ref, ('1', '2', '3', '4'))
        xs = [MM(p.GetPosition().x) - ORIGIN[0] for p in b.FP[ref].Pads() if p.GetNumber() in keep]
        return sum(xs) / len(xs)
    tall = max((HEIGHT.get(str(fp.GetFPID().GetLibItemName()), 0.0), r) for r, fp in b.FP.items())
    mount = {'board_w': W, 'board_l': L, 'chassis_x0': CHASSIS_X0, 'rear_gap': REAR_GAP, 'holes': HOLES, 'hole_d': 3.2,
             'rear_cutouts': [dict(ref=r, x0=b.bx(b.FP[r])[0], x1=b.bx(b.FP[r])[2], xc=mouth_x(r)) for r in row],
             'tallest_mm': tall[0], 'tallest_ref': tall[1],
             'notches': [dict(edge=e, x0=round(x0, 3), x1=round(x1, 3), depth=round(d, 3)) for e, x0, x1, d in notches],
             'front_ports': {r: dict(x0=b.bx(b.FP[r])[0], x1=b.bx(b.FP[r])[2]) for r, _ in FRONT} | {
                 'overhang': EDGE_OH, 'note': 'internal USB-A (mid-mount), mouths +y (toward the keyboard)'},
             'note': 'rev 0.5: the rear-rail cut-outs follow the new rear row; the rail is remodelled once the board arrives'}
    json.dump(mount, open(os.path.join(HERE, 'carrier_mount.json'), 'w'), indent=1)
    return pcb, rear_end


def ports_of(G, j):
    """The PTC, VBUS cap and ESD of USB-A connector j, in emission order: J, F, C, U per port."""
    refs = G['ports']
    i = refs.index(j)
    return refs[i + 1:i + 4]


# ---------------------------------------------------------------- hubs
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
    vdd = sorted((r for r in on(VCC, 'C') if b.comps[r]['value'] == '100nF'), key=lambda r: int(r[1:]))
    bulk = [r for r in on(VCC, 'C') if b.comps[r]['value'] != '100nF']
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


if __name__ == '__main__':
    pcb = os.path.join(HERE, 'carrier.kicad_pcb')
    if '--route-only' in sys.argv:       # keep placement + every existing (locked) track, route the rest
        print('carrier.kicad_pcb routing around the existing tracks...')
    else:
        pcb, rear_end = backplane()
        print(f'carrier placed, rear row ends at x={rear_end:.1f} (limit {SLOT_X})')
        if '--no-route' in sys.argv:
            sys.exit(0)
        print('carrier.kicad_pcb routing...')
    print(route(pcb, passes=int(os.environ.get('PASSES', '40'))))
    print(post_route(pcb))
    print(drc_summary(drc(pcb)))
