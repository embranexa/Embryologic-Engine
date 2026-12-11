"""Place, autoroute, post-route and DRC the Unit Sensor Rev A2 hub. Run with KiCad's python, from Unit_Sensor/KiCAD/:

    python3 tools/gen_unit_hub.py
    /usr/bin/python3 tools/gen_unit_hub_pcb.py [--no-route]

2-layer, JLC standard, M2 holes at the corners. Frame: mm from the top-left corner, x right, y down (top view).
    left edge    ESP32-S3 SuperMini on sockets J7 (5V/GND/3V3 row, upper) + J1 (TX/RX/GPIO1-7 row, lower), its USB-C
                 at the left edge (enclosure-reachable), antenna end inboard (pour-free under it)
    top edge     FMG GH-2 (J5, under the module overhang) + power-switch GH-3 (J3, right of the module)
    bottom edge  IR marker GH-2 (J6, under the module overhang) + limb port GH-6 (J4, cable down to the pod)
    right edge   LiPo PH-2 (J2, cell inside the enclosure)
SMD parts also sit under the module (8.5 mm sockets). Smallest size that packs from SIZES wins.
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
SIZES = [(45.0, 32.0), (48.0, 34.0), (50.0, 35.0), (52.0, 37.0), (55.0, 40.0)]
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
    pts = [(MOD_LEN - MOD_ANT, mod[1]), (MOD_LEN + 0.5, mod[1]), (MOD_LEN + 0.5, mod[3]), (MOD_LEN - MOD_ANT, mod[3])]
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


def place(W, L):
    G = groups(gen_unit_hub.hub(write=False))
    b = Board(SCH, PCB, W, L, layers=2, classes=CLASSES)
    b.tht_clear = 0.6                          # sockets are hand-soldered: keep SMD parts clear of the pins
    yc = L / 2
    # SuperMini: USB end flush with the left edge, pins along +x from the USB end
    b.place_header(R['mod_r'], MOD_P1, yc - MOD_ROW / 2)       # 5V, GND, 3V3, 13..8 (upper row)
    b.place_header(R['mod_l'], MOD_P1, yc + MOD_ROW / 2)       # TX, RX, 1..7 (lower row)
    mod = (0.0, yc - MOD_W / 2, MOD_LEN, yc + MOD_W / 2)
    holes = [(HOLE_IN, HOLE_IN), (W - HOLE_IN, HOLE_IN), (HOLE_IN, L - HOLE_IN), (W - HOLE_IN, L - HOLE_IN)]
    b.mounting_holes(holes, size='M2')
    xr = MOD_LEN + 0.6                                     # right of the module
    # connectors. FMG + marker GH-2 sit under the module's overhang (their leads mate sideways, ~4.5 mm tall
    # under 8.5 mm sockets); switch, limb GH-6 and LiPo to the right of the module.
    b.edge(R['fmg'], 'top', MOD_LEN * 0.45)
    b.edge(R['marker'], 'bottom', MOD_LEN * 0.45)
    b.edge(R['sw'], 'top', (xr + W) / 2)
    b.edge(R['limb'], 'bottom', (xr + W) / 2)
    b.edge(R['bat'], 'right', yc)
    clash(b, holes, [R[k] for k in ('fmg', 'marker', 'sw', 'limb', 'bat', 'mod_l', 'mod_r')])
    # limb-cable I2C ESD right at J4
    esd = next(r for r in G['ext'] if b.comps[r]['value'] == 'SRV05-4')
    x0, y0, x1, y1 = b.bx(b.FP[R['limb']])
    b.add(esd, (x0 + x1) / 2, y0 - 2.0, 0, center=True)
    under = (0.6, yc - MOD_ROW / 2 + 1.0, MOD_LEN - 0.4, yc + MOD_ROW / 2 - 1.0)
    over = (0.6, 0.6, MOD_LEN - 0.4, yc - MOD_ROW / 2 - 1.0)       # above the upper socket row (top edge strip)
    below = (0.6, yc + MOD_ROW / 2 + 1.0, MOD_LEN - 0.4, L - 0.6)
    right = (xr, 0.6, W - 0.6, L - 0.6)
    rest = [r for g in ('mcu', 'chg', 'pwr', 'ext', 'test') for r in G[g] if r not in b.FP]
    pack_into(b, by_area(b, rest), [right, under, over, below])
    b.check_placed()
    # module outline + labels
    x0, y0, x1, y1 = mod
    for (a, c, d, e) in [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]:
        b.line(a, c, d, e, pcbnew.F_Fab, 0.1)
        b.line(a, c, d, e, pcbnew.Dwgs_User, 0.15)
    b.text('ESP32-S3 SUPERMINI ABOVE (USB LEFT)', (x0 + x1) / 2, y0 + 1.0, pcbnew.Dwgs_User, 0.7)
    b.text('USB', 1.6, yc, pcbnew.F_SilkS, 0.8, rot=90)
    b.text('5V', MOD_P1, yc - MOD_ROW / 2 - 2.0, pcbnew.F_SilkS, 0.6)
    b.text('TX', MOD_P1, yc + MOD_ROW / 2 + 2.0, pcbnew.F_SilkS, 0.6)
    b.text('UNIT HUB rev A2', W - 12.0, L - 1.4, pcbnew.B_SilkS, 1.0)
    b.text('2026-12', W - 12.0, L - 2.9, pcbnew.B_SilkS, 0.8)
    x0, y0, x1, y1 = b.bx(b.FP[R['bat']])
    b.text('+', x0 - 0.8, y0 + 1.0, pcbnew.F_SilkS, 1.0)
    for ref, s in ((R['fmg'], 'FMG'), (R['sw'], 'PWR'), (R['limb'], 'POD'), (R['marker'], 'IR')):
        x0, y0, x1, y1 = b.bx(b.FP[ref])
        b.text(s, (x0 + x1) / 2, (y1 + 1.0) if ref not in (R['limb'], R['marker']) else (y0 - 1.0), pcbnew.F_SilkS, 0.8)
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
    yc = (mod[1] + mod[3]) / 2
    d = {'board_w': W, 'board_l': L, 'thickness': 1.6, 'holes': holes, 'hole_d': 2.2,
         'openings': {k: dict(ref=R[k], box=box(R[k])) for k in ('bat', 'sw', 'limb', 'fmg', 'marker')},
         'module': {'what': 'ESP32-S3 SuperMini on 8.5 mm sockets', 'outline': [round(v, 2) for v in mod],
                    'usb_c': {'edge': 'left', 'centre_y': round(yc, 2), 'height_above_board': round(8.5 + 1.6 + 1.6, 1),
                              'note': 'USB-C on the module, ~9 x 3.3 mm, its face at the board left edge'},
                    'antenna_end': 'right end of the module outline (x = %.1f), keep the enclosure wall clear' % MOD_LEN,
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
        print(drc_summary(drc(PCB)))
        g = mask_grazes(PCB)
        print('mask grazes (JLC "opening exposing trace"):', g or 'none')
