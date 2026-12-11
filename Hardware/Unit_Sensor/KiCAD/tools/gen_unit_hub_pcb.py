"""Place, autoroute, post-route and DRC the Unit Sensor Rev A hub. Run with KiCad's python, from Unit_Sensor/KiCAD/:

    python3 tools/gen_unit_hub.py
    /usr/bin/python3 tools/gen_unit_hub_pcb.py [--no-route]

2-layer, JLC standard, M2 holes at the corners. Frame: mm from the top-left corner, x right, y down (top view).
    top edge     FMG GH-2 (J5, toward the forearm / calf strap) + power-switch GH-3 (J3)
    bottom edge  limb port GH-6 (J4, cable down to the pod) + IR marker GH-2 (J6, lead to the LED)
    left edge    USB-C (J1) + LiPo PH-2 (J2): enclosure-reachable short edge
    right edge   ESP32-S3-MINI-1 antenna, nothing beyond it (short edge, keep-out off-board)
Target 50 x 35 mm; if the parts don't pack, grow in steps to the 55 x 40 mm limit (rev_a_run_plan.md M4) and
report the size reached. GND is routed as tracks, then poured and stitched (as the v1 unit boards).
"""
import json, os, sys

_d = os.path.dirname(os.path.abspath(__file__))
while not os.path.isdir(os.path.join(_d, 'shared', 'pcb', 'hwlib')) and os.path.dirname(_d) != _d:
    _d = os.path.dirname(_d)
sys.path.insert(0, os.path.join(_d, 'shared', 'pcb', 'hwlib'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from pcbgen import Board, route, post_route, drc, drc_summary, add_gnd_pours, MM, ORIGIN
import gen_unit_hub

KI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCH = gen_unit_hub.OUT
PCB = os.path.join(KI, 'unit_hub', 'unit_hub.kicad_pcb')
RAILS = ['+3V3', 'VSYS', '+BATT', 'VBUS', 'CHG_VIN', 'LDO_VIN', 'POD_3V3']
CLASSES = [('Default', 0.2, 0.2, 0.6, 0.3, 0.2, 0.2, []),
           ('USB', 0.25, 0.15, 0.6, 0.3, 0.25, 0.15, ['USB_DP', 'USB_DN']),   # full speed: short 2-layer run
           ('Rail', 0.3, 0.2, 0.6, 0.3, 0.2, 0.2, RAILS)]
SIZES = [(50.0, 35.0), (52.0, 37.0), (55.0, 40.0)]
HOLE_IN = 2.6                    # M2 hole centre from each edge
R = gen_unit_hub.REFS


def groups(e):
    g = {}
    for p in e.P:
        g.setdefault(p['section'], []).append(p['ref'])
    return g


def by_area(b, refs):
    """Largest footprint first: the shelf packer wastes less row height that way (the 2512 marker resistor
    didn't fit at 52 x 37 in schematic order)."""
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


def place(W, L):
    G = groups(gen_unit_hub.hub(write=False))
    b = Board(SCH, PCB, W, L, layers=2, classes=CLASSES)
    # ESP32-S3-MINI-1: antenna (footprint -y) to the right edge. Its 'Antenna' keep-out rule area covers the right
    # ~4.9 mm strip over the board's full height (and hangs off-board), so the right-hand holes sit inboard of it
    yc = L / 2
    fp = b.add(R['mcu'], 0, 0, 270)
    fp.SetPosition(b.P(W - 10.1, yc))
    b.overhang_ok.add(R['mcu'])
    mx0 = W - 20.8
    b.body[R['mcu']] = (mx0, yc - 8.0, W, yc + 8.0)
    ko = min(MM(z.GetBoundingBox().GetLeft()) - ORIGIN[0] for z in fp.Zones())
    xr = ko - 2.45 - 0.3                      # M2 hole courtyard (r 2.45) clear of the keep-out
    holes = [(HOLE_IN, HOLE_IN), (xr, HOLE_IN), (HOLE_IN, L - HOLE_IN), (xr, L - HOLE_IN)]
    b.mounting_holes(holes, size='M2')
    # connectors
    b.edge(R['fmg'], 'top', 9.5)
    b.edge(R['sw'], 'top', 19.5)
    b.edge(R['limb'], 'bottom', 15.0)
    b.edge(R['marker'], 'bottom', 26.0)
    b.edge(R['usb'], 'left', 12.0)
    b.edge(R['bat'], 'left', L - 10.0)
    # ESD arrays at their connectors (USB-C data/VBUS, limb-cable I2C)
    esd = lambda sec: next(r for r in G[sec] if b.comps[r]['value'] in ('USBLC6-2SC6', 'SRV05-4'))
    x0, y0, x1, y1 = b.bx(b.FP[R['usb']])
    b.add(esd('usb'), x1 + 1.9, (y0 + y1) / 2, 90, center=True)
    x0, y0, x1, y1 = b.bx(b.FP[R['limb']])
    b.add(esd('ext'), (x0 + x1) / 2, y0 - 2.0, 0, center=True)
    # ESP decoupling right at the 3V3 pin (pin 3), then the rest of the MCU support in the strips beside the module
    p3 = b.pad_pt(R['mcu'], '3')
    caps = [r for r in G['mcu'] if r.startswith('C')]
    near = (p3[0] - 7.5, p3[1] - 3.5, mx0 - 0.3, p3[1] + 3.5)
    left = (5.8, 5.2, mx0 - 0.3, L - 5.2)                   # between the left connectors and the module
    top = (mx0, 0.6, ko - 0.2, yc - 8.3)       # above the module, left of the antenna keep-out
    bot = (mx0, yc + 8.3, ko - 0.2, L - 0.6)   # below it
    pack_into(b, caps, [near, left])
    rest_mcu = [r for r in G['mcu'] if r not in b.FP]
    pack_into(b, rest_mcu, [top, bot, left])
    usb = [r for r in G['usb'] if r not in b.FP]
    pwr = [r for r in G['pwr'] if r not in b.FP]
    ext = [r for r in G['ext'] if r not in b.FP]
    pack_into(b, by_area(b, usb + pwr), [left, bot, top])
    pack_into(b, by_area(b, ext + G['test']), [left, bot, top])
    b.check_placed()
    # silkscreen
    b.text('UNIT HUB rev A', W / 2 - 6, L - 1.4, pcbnew.B_SilkS, 1.0)
    b.text('2026-12', W / 2 - 6, L - 2.9, pcbnew.B_SilkS, 0.8)
    x0, y0, x1, y1 = b.bx(b.FP[R['bat']])
    b.text('+', x1 + 0.8, y0 + 1.0, pcbnew.F_SilkS, 1.0)
    for ref, s in ((R['fmg'], 'FMG'), (R['sw'], 'PWR'), (R['limb'], 'POD'), (R['marker'], 'IR')):
        x0, y0, x1, y1 = b.bx(b.FP[ref])
        b.text(s, (x0 + x1) / 2, (y1 + 1.0) if ref not in (R['limb'], R['marker']) else (y0 - 1.0), pcbnew.F_SilkS, 0.8)
    b.outline()
    b.save()
    return b, holes


def mount_json(W, L, holes):
    """Outline, holes and connector openings for the enclosure draft (M8)."""
    bb = pcbnew.LoadBoard(PCB)
    def box(ref):
        bx = bb.FindFootprintByReference(ref).GetBoundingBox(False)
        return [round(MM(bx.GetLeft()) - ORIGIN[0], 2), round(MM(bx.GetTop()) - ORIGIN[1], 2),
                round(MM(bx.GetRight()) - ORIGIN[0], 2), round(MM(bx.GetBottom()) - ORIGIN[1], 2)]
    d = {'board_w': W, 'board_l': L, 'thickness': 1.6, 'holes': holes, 'hole_d': 2.2,
         'openings': {k: dict(ref=R[k], box=box(R[k])) for k in ('usb', 'bat', 'sw', 'limb', 'fmg', 'marker')},
         'antenna_edge': 'right', 'tallest_part_mm': 3.2,
         'note': 'Top-view mm from the top-left corner. Boxes are footprint bounding boxes (body + pads).'}
    json.dump(d, open(os.path.join(KI, 'unit_hub', 'unit_hub_mount.json'), 'w'), indent=1)


if __name__ == '__main__':
    for W, L in SIZES:
        try:
            b, holes = place(W, L)
            break
        except SystemExit as ex:
            print(f'{W} x {L}: {ex}')
    else:
        sys.exit('does not fit 55 x 40 mm')
    print(f'unit_hub placed at {W} x {L} mm')
    mount_json(W, L, holes)
    if '--no-route' not in sys.argv:
        print('routing...')
        print(route(PCB, passes=40))
        add_gnd_pours(PCB)
        print(post_route(PCB))
        print(drc_summary(drc(PCB)))
