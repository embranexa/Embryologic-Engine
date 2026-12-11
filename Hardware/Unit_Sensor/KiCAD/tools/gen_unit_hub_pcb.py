"""Place, autoroute, post-route and DRC the Unit Sensor Rev A2 hub. Run with KiCad's python, from Unit_Sensor/KiCAD/:

    python3 tools/gen_unit_hub.py
    /usr/bin/python3 tools/gen_unit_hub_pcb.py [--no-route]

2-layer, JLC standard, M2 holes at the corners. Frame: mm from the top-left corner, x right, y down (top view).
Rev A3 (2026-12-10) leg-axis layout: the long edge (x) runs along the leg; cables leave through the short edges.
    top edge     ESP32-S3 SuperMini on sockets, centred, USB-C at the top edge (enclosure-reachable), pins running
                 down; J7 (5V/GND/3V3 row) on the right, J1 (TX/RX/GPIO1-7 row) on the left; antenna end inboard
                 (pour-free under it)
    left edge    FMG GH-2 (J5)
    right edge   limb port GH-6 (J4, cable to the pod) + IR marker GH-2 (J6, lead runs beside the pod cable)
    bottom edge  LiPo PH-2 (J2, cell under the board) + power-switch GH-3 (J3, internal lead to the wall switch)
SMD parts also sit under the module (8.5 mm sockets). Smallest size that packs from SIZES wins; the board only
grows in x (along the leg), never in y (across it).
GND is routed as tracks, then poured and stitched (as the v1 unit boards).
MEASURE BEFORE ORDERING: MOD_ROW (row spacing) and MOD_P1 (pin 1 from the USB end) on a real SuperMini.
"""
import json, os, sys

_d = os.path.dirname(os.path.abspath(__file__))
while not os.path.isdir(os.path.join(_d, 'shared', 'pcb', 'hwlib')) and os.path.dirname(_d) != _d:
    _d = os.path.dirname(_d)
sys.path.insert(0, os.path.join(_d, 'shared', 'pcb', 'hwlib'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from pcbgen import Board, route, post_route, drc, drc_summary, add_gnd_pours, mask_grazes, MM, ORIGIN, mm
import gen_unit_hub

KI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCH = gen_unit_hub.OUT
PCB = os.path.join(KI, 'unit_hub', 'unit_hub.kicad_pcb')
RAILS = ['+3V3', 'VSYS', '+BATT', 'BATT_SW', 'CHG_VIN', 'POD_3V3']
CLASSES = [('Default', 0.2, 0.2, 0.6, 0.3, 0.2, 0.2, []),
           ('Rail', 0.3, 0.2, 0.6, 0.3, 0.2, 0.2, RAILS)]
SIZES = [(48.0, 34.0), (50.0, 34.0), (52.0, 34.0), (55.0, 34.0), (58.0, 34.0)]   # grow along the leg only
HOLE_IN = 2.6                    # M2 hole centre from each edge
# ESP32-S3 SuperMini (blocks.SUPERMINI_L/R). Seller figures: 23.5 x 18 mm, 2.54 mm pitch, 9 pins a side.
MOD_LEN, MOD_W = 23.5, 18.0
MOD_ROW = 15.24                  # pin row to pin row (MEASURE)
MOD_P1 = 1.6                     # pin 1 centre from the USB end (MEASURE; 9 pins centred on 23.5 mm)
MOD_ANT = 4.5                    # antenna end strip kept free of pour (ceramic chip antenna + its match)
MOD_H = 8.5 + 1.6 + 3.3          # socket + module PCB + USB-C shell above the hub top
R = gen_unit_hub.REFS


def groups(e):
    g = {}
    for p in e.P:
        g.setdefault(p['section'], []).append(p['ref'])
    return g


def by_area(b, refs):
    """Largest footprint first: the shelf packer wastes less row height that way."""
    def area(r):
        fp = b.add(r, 0, 0, 0)
        x0, y0, x1, y1 = b.bx(fp)
        b.b.Remove(b.FP.pop(r))
        return -(x1 - x0) * (y1 - y0)
    return sorted(refs, key=area)


def pack_into(b, refs, regions, gap=0.5):
    """Pack refs into the first region with room for each, in order (a ref that overflows one region moves on)."""
    for ref in refs:
        for reg in regions:
            try:
                b.pack([ref], *reg, gap=gap)
                break
            except SystemExit:
                b.b.Remove(b.FP.pop(ref))
        else:
            raise SystemExit(f'pack overflow at {ref}')


def pour_keepout(pcb, mod):
    """No copper pour on either layer (tracks, vias and pads allowed) under the SuperMini antenna, which sits
    ~10 mm above the hub; socket pins 8-9 and their tracks live there too. Added AFTER routing: the DSN export
    turns any rule area into a full keep-out, which walls the router off those pins."""
    bb = pcbnew.LoadBoard(pcb)
    y0, y1 = MOD_LEN - MOD_ANT, MOD_LEN + 0.5          # module runs down from the top edge; antenna at its far end
    pts = [(mod[0], y0), (mod[2], y0), (mod[2], y1), (mod[0], y1)]
    z = pcbnew.ZONE(bb)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False)
    z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for px, py in pts:
        o.Append(mm(ORIGIN[0] + px), mm(ORIGIN[1] + py))
    z.SetZoneName('SuperMini antenna (no pour)')
    bb.Add(z)
    pcbnew.SaveBoard(pcb, bb)


def neck_grazes(pcb, grazes, width=0.3, reach=0.6):
    """post_route widens rail tracks to 0.5 mm, which on a 0402 pad lays the track edge on the pad edge (JLC
    'mask opening exposing trace'). Neck the same-net segments that end on or near each grazed pad back to the
    rail minimum. Returns the number of segments changed."""
    bb = pcbnew.LoadBoard(pcb)
    n = 0
    for _, ref, num, net in grazes:
        for pad in bb.FindFootprintByReference(ref).Pads():
            if pad.GetNumber() != num:
                continue
            box = pad.GetBoundingBox()
            box.Inflate(mm(reach))
            for t in bb.GetTracks():
                if (t.GetClass() == 'PCB_TRACK' and t.GetNetname() == net and t.GetWidth() > mm(width) + 1
                        and t.IsOnLayer(pad.GetPrincipalLayer()) and (box.Contains(t.GetStart()) or box.Contains(t.GetEnd()))):
                    t.SetWidth(mm(width))
                    n += 1
    if n:
        pcbnew.ZONE_FILLER(bb).Fill(bb.Zones())    # refill the existing pours around the narrowed segments
        pcbnew.SaveBoard(pcb, bb)
    return n


def clash(b, holes, refs, gap=0.2):
    """SystemExit (-> next size) if any two of refs, or a ref and a hole (r 2.45 + gap), overlap."""
    bx = {r: b.bx(b.FP[r]) for r in refs}
    for i, a in enumerate(refs):
        A = bx[a]
        for c in refs[i + 1:]:
            C = bx[c]
            if A[0] < C[2] + gap and C[0] < A[2] + gap and A[1] < C[3] + gap and C[1] < A[3] + gap:
                raise SystemExit(f'{a} overlaps {c}')
        for hx, hy in holes:
            r = 2.45 + gap
            if A[0] - r < hx < A[2] + r and A[1] - r < hy < A[3] + r:
                raise SystemExit(f'{a} overlaps the hole at ({hx}, {hy})')


def header_down(b, ref, x, y):
    """Socket with pin 1 at (x, y) and pins running +y (down from the top edge)."""
    for rot in (0, 90, 180, 270):
        fp = b.add(ref, 0, 0, rot)
        pads = {p.GetNumber(): p.GetPosition() for p in fp.Pads()}
        dx, dy = MM(pads['2'].x - pads['1'].x), MM(pads['2'].y - pads['1'].y)
        if dy > 2.0 and abs(dx) < 0.01:
            o, p1 = fp.GetPosition(), pads['1']
            fp.SetPosition(b.P(x + MM(o.x - p1.x), y + MM(o.y - p1.y)))
            return fp
        b.b.Remove(b.FP.pop(ref))
    raise SystemExit(f'{ref}: no rotation runs its pins down')


def place(W, L):
    G = groups(gen_unit_hub.hub(write=False))
    b = Board(SCH, PCB, W, L, layers=2, classes=CLASSES)
    b.tht_clear = 0.6                          # sockets are hand-soldered: keep SMD parts clear of the pins
    xc = W / 2 + 1.0                           # 1 mm right of centre: room for J2 between the left hole and J1
    # SuperMini: USB end flush with the top edge, pins running down. Turning the USB-left layout 90 deg clockwise
    # puts the 5V/GND/3V3 row (was upper) on the right and the TX/RX row (was lower) on the left.
    header_down(b, R['mod_r'], xc + MOD_ROW / 2, MOD_P1)
    header_down(b, R['mod_l'], xc - MOD_ROW / 2, MOD_P1)
    mod = (xc - MOD_W / 2, 0.0, xc + MOD_W / 2, MOD_LEN)
    holes = [(HOLE_IN, HOLE_IN), (W - HOLE_IN, HOLE_IN), (HOLE_IN, L - HOLE_IN), (W - HOLE_IN, L - HOLE_IN)]
    b.mounting_holes(holes, size='M2')
    # connectors: FMG out the left short edge; pod cable + marker lead out the right short edge (both run to the
    # hand / foot); LiPo and the switch lead stay inside, on the bottom edge either side of the module's end.
    b.edge(R['fmg'], 'left', L / 2)
    b.edge(R['limb'], 'right', 12.0)
    b.edge(R['marker'], 'right', L - 9.5)
    b.edge(R['bat'], 'bottom', (HOLE_IN + 2.65 + mod[0]) / 2)
    b.edge(R['sw'], 'bottom', mod[2])            # centred on the module's right edge, clear of J6
    clash(b, holes, [R[k] for k in ('fmg', 'marker', 'sw', 'limb', 'bat', 'mod_l', 'mod_r')])
    # limb-cable I2C ESD right at J4 (inboard of it)
    esd = next(r for r in G['ext'] if b.comps[r]['value'] == 'SRV05-4')
    x0, y0, x1, y1 = b.bx(b.FP[R['limb']])
    b.add(esd, x0 - 2.0, (y0 + y1) / 2, 90, center=True)
    left = (0.6, 0.6, mod[0] - 0.6, L - 0.6)
    right = (mod[2] + 0.6, 0.6, W - 0.6, L - 0.6)
    under = (xc - MOD_ROW / 2 + 1.0, 0.6, xc + MOD_ROW / 2 - 1.0, MOD_LEN - 0.4)   # between the socket rows
    below = (0.6, MOD_LEN + 0.6, W - 0.6, L - 0.6)
    rest = [r for g in ('mcu', 'chg', 'pwr', 'ext', 'test') for r in G[g] if r not in b.FP]
    pack_into(b, by_area(b, rest), [right, left, under, below])
    b.check_placed()
    # module outline + labels
    x0, y0, x1, y1 = mod
    for (a, c, d, e) in [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]:
        b.line(a, c, d, e, pcbnew.F_Fab, 0.1)
        b.line(a, c, d, e, pcbnew.Dwgs_User, 0.15)
    b.text('ESP32-S3 SUPERMINI ABOVE (USB TOP)', xc, y1 - 1.0, pcbnew.Dwgs_User, 0.7)
    b.text('USB', xc, 1.4, pcbnew.F_SilkS, 0.8)
    b.text('5V', xc + MOD_ROW / 2 + 2.2, MOD_P1, pcbnew.F_SilkS, 0.6)
    b.text('TX', xc - MOD_ROW / 2 - 2.2, MOD_P1, pcbnew.F_SilkS, 0.6)
    b.text('UNIT HUB rev A3', xc, L - 1.4, pcbnew.B_SilkS, 1.0)
    b.text('2026-12', xc, L - 2.9, pcbnew.B_SilkS, 0.8)
    fp = b.FP[R['bat']]
    p = {q.GetNumber(): q.GetPosition() for q in fp.Pads()}
    ux = 1 if p['1'].x > p['2'].x else -1                       # '+' beyond pad 1, along the pin axis
    b.text('+', MM(p['1'].x) - ORIGIN[0] + ux * 1.6, MM(p['1'].y) - ORIGIN[1], pcbnew.F_SilkS, 1.0)
    for ref, s in ((R['fmg'], 'FMG'), (R['sw'], 'PWR'), (R['limb'], 'POD'), (R['marker'], 'IR')):
        x0, y0, x1, y1 = b.bx(b.FP[ref])
        b.text(s, (x0 + x1) / 2, y0 - 1.0, pcbnew.F_SilkS, 0.8)
    b.outline()
    b.save()
    return b, holes, mod


def mount_json(W, L, holes, mod):
    """Outline, holes, the module envelope and connector openings for the enclosure draft (M8)."""
    bb = pcbnew.LoadBoard(PCB)
    def box(ref):
        bx = bb.FindFootprintByReference(ref).GetBoundingBox(False)
        return [round(MM(bx.GetLeft()) - ORIGIN[0], 2), round(MM(bx.GetTop()) - ORIGIN[1], 2),
                round(MM(bx.GetRight()) - ORIGIN[0], 2), round(MM(bx.GetBottom()) - ORIGIN[1], 2)]
    xc = (mod[0] + mod[2]) / 2
    d = {'board_w': W, 'board_l': L, 'thickness': 1.6, 'holes': holes, 'hole_d': 2.2,
         'openings': {k: dict(ref=R[k], box=box(R[k])) for k in ('bat', 'sw', 'limb', 'fmg', 'marker')},
         'module': {'what': 'ESP32-S3 SuperMini on 8.5 mm sockets', 'outline': [round(v, 2) for v in mod],
                    'usb_c': {'edge': 'top', 'centre_x': round(xc, 2), 'height_above_board': round(8.5 + 1.6 + 1.6, 1),
                              'note': 'USB-C on the module, ~9 x 3.3 mm, its face at the board top edge'},
                    'antenna_end': 'bottom end of the module outline (y = %.1f), inboard; no metal over it' % MOD_LEN,
                    'top_above_board': round(MOD_H, 1)},
         'tallest_part_mm': round(MOD_H, 1),
         'note': 'Top-view mm from the top-left corner. Boxes are footprint bounding boxes (body + pads). '
                 'Module figures from the seller: measure MOD_ROW / MOD_P1 / USB height before the enclosure.'}
    json.dump(d, open(os.path.join(KI, 'unit_hub', 'unit_hub_mount.json'), 'w'), indent=1)


if __name__ == '__main__':
    for W, L in SIZES:
        try:
            b, holes, mod = place(W, L)
            break
        except SystemExit as ex:
            print(f'{W} x {L}: {ex}')
    else:
        sys.exit('does not fit 55 x 40 mm')
    print(f'unit_hub placed at {W} x {L} mm')
    mount_json(W, L, holes, mod)
    if '--no-route' not in sys.argv:
        print('routing...')
        print(route(PCB, passes=int(os.environ.get('HUB_PASSES', '40'))))
        pour_keepout(PCB, mod)
        add_gnd_pours(PCB)
        print(post_route(PCB))
        g = mask_grazes(PCB)
        if g:
            print('mask grazes before necking:', g, '-> segments necked to 0.3 mm:', neck_grazes(PCB, g))
        print(drc_summary(drc(PCB)))
        g = mask_grazes(PCB)
        print('mask grazes (JLC "opening exposing trace"):', g or 'none')
