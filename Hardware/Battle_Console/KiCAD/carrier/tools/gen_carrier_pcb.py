"""Generate carrier.kicad_pcb from the schematic: outline, 4-layer stack, net classes, placement, keep-out, planes.

Run with the system python (needs KiCad's pcbnew module), from the carrier/ folder:
    python3 tools/gen_carrier.py carrier.kicad_sch
    /usr/bin/python3 tools/gen_carrier_pcb.py carrier.kicad_sch carrier.kicad_pcb

Board frame: mm from the board's rear-left corner; x -> right, y -> FORWARD (toward the keyboard well).
In the chassis (Hardware/Battle_Console/chassis) the board sits in the rear bay with its rear edge 1 mm off the
rear wall and its left edge just right of the rear-left corner block:
    rear edge   DC IN, host USB-C, 6x USB-A, ESP32 EN switch (all through rear-wall cut-outs)
    right edge  2x 12 V OUT barrel jacks, facing the eDP driver board
    left edge   ESP32-S3 antenna, pointing into the open space beside the corner block
The rear-edge connectors must stay left of the 40 mm eDP ribbon slot in the rear wall (x < SLOT_X).
"""
import sys, os, re, json, subprocess, tempfile
sys.path.insert(0, os.path.dirname(__file__))
_d = os.path.dirname(os.path.abspath(__file__))   # find Hardware/shared/pcb/hwlib by walking up
while not os.path.isdir(os.path.join(_d, 'shared', 'pcb', 'hwlib')) and os.path.dirname(_d) != _d: _d = os.path.dirname(_d)
sys.path.insert(0, os.path.join(_d, 'shared', 'pcb', 'hwlib'))
import pcbnew
from sexp import parse, find, find1

SCH, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(OUT))
FPLIB = '/usr/share/kicad/footprints'
W, L = 150.0, 62.0
OX, OY = 100.0, 100.0
SLOT_X = 134.0           # rear-edge connectors end before here (eDP slot starts at board x ~137)
CHASSIS_X0 = -157.0      # board left edge in chassis X (see chassis/build_lower.py)
REAR_GAP = 1.0           # board rear edge to rear wall inner face
HOLES = [(10.0, 21.0), (10.0, 57.0), (145.5, 16.0), (145.5, 58.0)]   # M3

mm = pcbnew.FromMM
def P(x, y): return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
def bx(fp):
    c = fp.GetCourtyard(pcbnew.F_CrtYd if not fp.IsFlipped() else pcbnew.B_CrtYd)
    b = c.BBox() if c.OutlineCount() else fp.GetBoundingBox(False)
    return (pcbnew.ToMM(b.GetLeft()) - OX, pcbnew.ToMM(b.GetTop()) - OY,
            pcbnew.ToMM(b.GetRight()) - OX, pcbnew.ToMM(b.GetBottom()) - OY)

# ---------------------------------------------------------------- project file: net classes
CLASSES = [
    # name, track, clearance, via_d, via_drill, diff_w, diff_gap, patterns
    ('Default', 0.2, 0.15, 0.6, 0.3, 0.2, 0.2, []),
    ('USB', 0.2, 0.15, 0.6, 0.3, 0.2, 0.2, ['*_DP', '*_DN']),   # ~90 ohm diff on the 4-layer stack below
    ('Power', 0.8, 0.2, 0.8, 0.4, 0.2, 0.2, ['+12V', '+5V', 'VIN_RAW', 'VIN_F', 'BUCK_SW']),
    ('Rail', 0.5, 0.2, 0.6, 0.3, 0.2, 0.2, ['+3V3', 'P?_VBUS', 'HOST_VBUS']),
]
pro_path = os.path.join(HERE, 'carrier.kicad_pro')
pro = json.load(open(pro_path)) if os.path.exists(pro_path) else {}
pro.setdefault('meta', {'filename': 'carrier.kicad_pro', 'version': 3})
base = {"bus_width": 12, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
        "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)", "wire_width": 6,
        "diff_pair_via_gap": 0.25}
classes = []
for i, (n, tw, cl, vd, vdr, dw, dg, _) in enumerate(CLASSES):
    c = dict(base, name=n, track_width=tw, clearance=cl, via_diameter=vd, via_drill=vdr,
             diff_pair_width=dw, diff_pair_gap=dg, priority=2147483647 if n == 'Default' else i)
    classes.append(c)
pro['net_settings'] = {'classes': classes, 'meta': {'version': 4}, 'net_colors': None,
                       'netclass_assignments': None,
                       # label nets are named '/NAME' in the netlist: match both spellings
                       'netclass_patterns': [{'netclass': n, 'pattern': q} for n, *_, ps in CLASSES for p in ps
                                             for q in ([p] if p.startswith('*') else [p, '/' + p])]}
json.dump(pro, open(pro_path, 'w'), indent=2)

# ---------------------------------------------------------------- netlist
net_path = os.path.join(tempfile.gettempdir(), 'carrier_gen.net')
subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', net_path, SCH],
               check=True, capture_output=True)
net = parse(open(net_path).read())
comps = {}
for c in find(find1(net, 'components'), 'comp'):
    ref = find1(c, 'ref')[1]
    comps[ref] = dict(value=find1(c, 'value')[1], fp=find1(c, 'footprint')[1], uuid=find1(c, 'tstamps')[1])
pinnet, netnames = {}, []
for n in find(find1(net, 'nets'), 'net'):
    name = find1(n, 'name')[1]
    netnames.append(name)
    for node in find(n, 'node'):
        pinnet[(find1(node, 'ref')[1], find1(node, 'pin')[1])] = name

# ---------------------------------------------------------------- board
open(OUT, 'w').write('(kicad_pcb (version 20241229) (generator "pcbnew") (generator_version "9.0"))\n')
board = pcbnew.LoadBoard(OUT)
board.SetCopperLayerCount(4)
# inner layers are planes: the autorouter must keep signals on F.Cu/B.Cu so the GND reference stays solid
board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
ds = board.GetDesignSettings()
ds.m_MinClearance = mm(0.15)
ds.m_TrackMinWidth = mm(0.15)
ds.m_ViasMinSize = mm(0.5)
ds.m_ViasMinAnnularWidth = mm(0.13)
ds.m_MinThroughDrill = mm(0.2)
ds.m_CopperEdgeClearance = mm(0.3)
ds.m_HoleClearance = mm(0.25)
ds.m_HoleToHoleMin = mm(0.5)
ds.m_SilkClearance = mm(0.0)
ds.SetBoardThickness(mm(1.6))

nets = {}
for name in netnames:
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    nets[name] = ni

FP = {}
def add(ref, x, y, rot=0):
    c = comps[ref]
    lib, name = c['fp'].split(':')
    fp = pcbnew.FootprintLoad(os.path.join(FPLIB, lib + '.pretty'), name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    board.Add(fp)
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(P(x, y))
    fp.SetReference(ref)
    fp.SetValue(c['value'])
    fp.SetPath(pcbnew.KIID_PATH('/' + c['uuid']))
    fp.SetSheetname('/')
    fp.SetSheetfile('carrier.kicad_sch')
    for pad in fp.Pads():
        n = pinnet.get((ref, pad.GetNumber()))
        if n:
            pad.SetNet(nets[n])
    t = fp.Reference()
    t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
    t.SetTextThickness(mm(0.12))
    fp.Value().SetVisible(False)
    if re.match(r'^(R|C|D|TP|RN|F|Y)\d', ref):
        t.SetVisible(False)
    FP[ref] = fp
    return fp

def mouth_rot(ref):
    """Rotation that points a connector's mouth at -y (the rear edge): mouth = away from its signal pads."""
    c = comps[ref]
    lib, name = c['fp'].split(':')
    fp = pcbnew.FootprintLoad(os.path.join(FPLIB, lib + '.pretty'), name)
    sig = [p.GetPosition() for p in fp.Pads() if re.match(r'^[A-B]?\d+$', p.GetNumber()) and p.GetNumber() not in ('5', 'S1')]
    cy = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
    sx = sum(p.x for p in sig) / len(sig); sy = sum(p.y for p in sig) / len(sig)
    dx, dy = cy.Centre().x - sx, cy.Centre().y - sy
    if abs(dy) >= abs(dx):
        return 180 if dy > 0 else 0
    return 270 if dx > 0 else 90    # KiCad CCW: +x mouth rotated 90 -> -y

def edge_place(ref, x_left, edge='rear', overhang=0.4, along=None):
    """Put a connector's courtyard against an edge, mouth outward. Returns the courtyard's far side."""
    rot = mouth_rot(ref)
    if edge == 'right':
        rot = (rot - 90) % 360           # mouth -y -> +x
    fp = add(ref, 0, 0, rot)
    x0, y0, x1, y1 = bx(fp)
    if edge == 'rear':
        fp.SetPosition(P(x_left - x0, -overhang - y0))
    else:
        fp.SetPosition(P(W + overhang - x1, along - (y0 + y1) / 2))
    return bx(fp)

# --- rear-edge connector row, left -> right
x = 2.0
row = ['SW1'] + [f'J{4 + i}' for i in range(1, 7)] + ['J4', 'J1']
EXTRA = {'J4': 1.6, 'J1': 1.4}      # room between rear-wall cut-outs (USB-C/barrel openings pass the plug overmould)
for ref in row:
    x += EXTRA.get(ref, 0.0)
    b = edge_place(ref, x, overhang=0.6 if ref.startswith('J') and ref not in ('J1',) else 0.4)
    x = b[2] + 0.5
assert x - 0.5 <= SLOT_X, f'rear connectors end at {x:.1f} mm > slot limit {SLOT_X}'
REAR_END = x - 0.5

# --- 12 V outs on the right edge
edge_place('J2', 0, 'right', overhang=0.4, along=29.0)
edge_place('J3', 0, 'right', overhang=0.4, along=44.0)

# --- per-port ESD + PTC + bulk cap, right behind each USB-A
for i in range(1, 7):
    j = FP[f'J{4 + i}']
    jx0, _, jx1, jy1 = bx(j)
    cx = (jx0 + jx1) / 2
    add(f'U{5 + i}', cx, jy1 + 2.4, 0)
    add(f'F{1 + i}', cx - 4.6, jy1 + 2.4, 90)
    add(f'C{60 + i}', cx + 4.4, jy1 + 2.4, 90)

# --- ESP32-S3: antenna to the left edge (module top edge = board edge, keep-out hangs off-board)
add('U12', 12.8, 40.0, 90)

# --- hubs
HUB_Y = 33.0
add('U5', 55.0, HUB_Y, 0)     # hub B (feeds USB-A 4-6 + ESP32)
add('U4', 92.0, HUB_Y, 0)     # hub A (host side)

# --- input protection next to DC IN / host ESD next to USB-C
jb = bx(FP['J1']); cb = bx(FP['J4'])
add('U3', (cb[0] + cb[2]) / 2, cb[3] + 2.2, 0)
add('R8', cb[0] + 1.0, cb[3] + 4.6, 0)
add('R9', cb[2] - 1.0, cb[3] + 4.6, 0)

# shelf packer for everything else
def pack(refs, x0, y0, x1, y1, gap=0.5, rot=0):
    cx, cy, rowh = x0, y0, 0.0
    for ref in refs:
        fp = add(ref, 0, 0, rot)
        bx0, by0, bx1, by1 = bx(fp)
        w, h = bx1 - bx0, by1 - by0
        while True:
            if cx + w > x1 and cx > x0:
                cx, cy, rowh = x0, cy + rowh + gap, 0.0
            hit = [hx for hx, hy in HOLES if cx - 3.7 < hx < cx + w + 3.7 and cy - 3.7 < hy < cy + h + 3.7]
            if not hit:
                break
            cx = max(hit) + 3.8                    # step past the mounting hole's courtyard
        fp.SetPosition(P(cx - bx0, cy - by0))
        cx += w + gap
        rowh = max(rowh, h)
        if cy + h > y1 + 1e-6:
            raise SystemExit(f'pack overflow at {ref} in region ({x0},{y0})-({x1},{y1})')

pack(['F1', 'Q1', 'D2', 'C1', 'D1', 'R1', 'R2', 'D3'], jb[0] - 14.0, jb[3] + 1.0, W - 1.0, jb[3] + 10.0)
pack(['U1', 'L1', 'C2', 'C3', 'C4', 'C5', 'R3', 'R4', 'R5', 'R6', 'C6', 'C7', 'C8', 'C9',
      'U2', 'C10', 'C11', 'R7', 'D4'], 104.0, 37.0, W - 14.5, L - 1.0)
hubs = {'U4': [], 'U5': []}
for ref in comps:
    m = re.match(r'^[A-Z]+(\d+)$', ref)
    if m and 100 <= int(m.group(1)) < 200: hubs['U4'].append(ref)
    if m and 200 <= int(m.group(1)) < 300: hubs['U5'].append(ref)
order = lambda rs: sorted(rs, key=lambda r: (not r.startswith('Y'), not r.startswith('C'), r))
pack(order(hubs['U5']), 41.0, HUB_Y + 5.0, 70.0, L - 6.0)
pack(order(hubs['U4']), 78.0, HUB_Y + 5.0, 103.0, L - 6.0)
pack(['C70', 'C71', 'R70', 'C72', 'R71', 'SW2', 'SW3', 'R72', 'D5', 'R73', 'D6', 'R74', 'D7'],
     30.5, 27.0, 40.5, L - 1.0)
pack(['J11'], 14.0, L - 4.1, 30.0, L - 0.2, rot=90)   # right of hole H2
pack([f'TP{i}' for i in range(1, 6)], 41.0, L - 4.0, 76.0, L - 0.5)

# hub exposed pads are their ONLY ground: 3x3 locked via grid into the inner GND planes
for ref in ('U4', 'U5'):
    ep = next(p for p in FP[ref].Pads() if p.GetNumber() == '37')
    c = ep.GetPosition()
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(c.x + mm(1.2 * i), c.y + mm(1.2 * j)))
            v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(nets['GND'])
            v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLocked(True)
            board.Add(v)

missing = set(comps) - set(FP)
assert not missing, f'unplaced: {missing}'

# mounting holes
for i, (hx, hy) in enumerate(HOLES):
    fp = pcbnew.FootprintLoad(os.path.join(FPLIB, 'MountingHole.pretty'), 'MountingHole_3.2mm_M3')
    fp.SetFPID(pcbnew.LIB_ID('MountingHole', 'MountingHole_3.2mm_M3'))
    board.Add(fp)
    fp.SetPosition(P(hx, hy))
    fp.SetReference(f'H{i+1}')
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    fp.SetBoardOnly(True)

# ---------------------------------------------------------------- graphics
def seg(x1, y1, x2, y2, layer, w=0.1):
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(x1, y1)); s.SetEnd(P(x2, y2)); s.SetLayer(layer); s.SetWidth(mm(w))
    board.Add(s)

def text(s, x, y, layer, size=1.0, rot=0, mirror=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(size * 0.15))
    t.SetTextAngleDegrees(rot)
    if mirror: t.SetMirrored(True)
    board.Add(t)

R = 1.0
seg(R, 0, W - R, 0, pcbnew.Edge_Cuts); seg(W, R, W, L - R, pcbnew.Edge_Cuts)
seg(W - R, L, R, L, pcbnew.Edge_Cuts); seg(0, L - R, 0, R, pcbnew.Edge_Cuts)
k = R * (1 - 0.5 ** 0.5)
for (sx, sy), (mx, my), (ex, ey) in [((0, R), (k, k), (R, 0)), ((W - R, 0), (W - k, k), (W, R)),
                                     ((W, L - R), (W - k, L - k), (W - R, L)), ((R, L), (k, L - k), (0, L - R))]:
    a = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
    a.SetArcGeometry(P(sx, sy), P(mx, my), P(ex, ey))
    a.SetLayer(pcbnew.Edge_Cuts); a.SetWidth(mm(0.1)); board.Add(a)

# rear wall + eDP slot on the drawing layer, for reference
seg(-5, -REAR_GAP, W + 10, -REAR_GAP, pcbnew.Dwgs_User, 0.15)
text('REAR WALL (inner face)', 40, -REAR_GAP - 1.2, pcbnew.Dwgs_User, 1.0)
seg(SLOT_X + 3, -REAR_GAP, SLOT_X + 3, -REAR_GAP - 4, pcbnew.Dwgs_User, 0.15)
text('eDP slot ->', SLOT_X + 3, -REAR_GAP - 5, pcbnew.Dwgs_User, 0.8)

# silkscreen labels on the rear row (read from the front of the board)
names = {'SW1': 'ESP EN', 'J1': '12V IN', 'J4': 'HOST', 'J2': '12V OUT', 'J3': '12V AUX'}
for i in range(1, 7): names[f'J{4 + i}'] = f'USB{i}'
for ref, s in names.items():
    x0, y0, x1, y1 = bx(FP[ref])
    if ref in ('J2', 'J3'):
        text(s, x0 - 2.0, (y0 + y1) / 2, pcbnew.F_SilkS, 0.9, rot=90)
    else:
        text(s, (x0 + x1) / 2, y1 + (5.6 if ref.startswith('J') and ref not in ('J1', 'J4') else 1.2),
             pcbnew.F_SilkS, 0.9)
text('LAPDOCK CARRIER rev0.1', 75, 52, pcbnew.B_SilkS, 1.5, mirror=True)
text('REAR EDGE ^  (connectors face the rear wall)', 75, 55, pcbnew.B_SilkS, 1.0, mirror=True)

# ---------------------------------------------------------------- zones
def zone(pts, layer, netname, name, prio=0):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    o = z.Outline(); o.NewOutline()
    for px, py in pts: o.Append(mm(OX + px), mm(OY + py))
    z.SetNet(nets[netname])
    z.SetLocalClearance(mm(0.25)); z.SetMinThickness(mm(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)        # solid: no starved thermals, fine for reflow
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetAssignedPriority(prio)
    z.SetZoneName(name)
    board.Add(z)

outline = [(0, 0), (W, 0), (W, L), (0, L)]
zone(outline, pcbnew.In1_Cu, 'GND', 'GND_IN1')          # solid reference plane under every signal on F.Cu
zone(outline, pcbnew.In2_Cu, 'GND', 'GND_IN2')
zone(outline, pcbnew.F_Cu, 'GND', 'GND_F')
zone(outline, pcbnew.B_Cu, 'GND', 'GND_B')
# +5V island on In2 under the buck/port area: feeds the port PTCs with short vias
zone([(16, 15.5), (REAR_END - 18, 15.5), (REAR_END - 18, 24.5), (16, 24.5)], pcbnew.In2_Cu, '+5V', 'P5V_PORTS', 1)

board.BuildConnectivity()
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(OUT, board)

def mouth_x(ref):
    """Board x of a rear connector's mouth axis (mean of its signal pins)."""
    keep = {'SW1': ('1', '2', '3'), 'J1': ('1', '2'), 'J4': ('A6', 'A7', 'B6', 'B7')}.get(ref, ('1', '2', '3', '4'))
    xs = [pcbnew.ToMM(p.GetPosition().x) - OX for p in FP[ref].Pads() if p.GetNumber() in keep]
    return sum(xs) / len(xs)

# chassis hand-off: where the board and its holes sit in the chassis frame
mount = {'board_w': W, 'board_l': L, 'chassis_x0': CHASSIS_X0, 'rear_gap': REAR_GAP,
         'holes': HOLES, 'hole_d': 3.2,
         'rear_cutouts': [dict(ref=r, x0=bx(FP[r])[0], x1=bx(FP[r])[2], xc=mouth_x(r)) for r in row]}
json.dump(mount, open(os.path.join(HERE, 'carrier_mount.json'), 'w'), indent=1)
print('footprints', len(board.GetFootprints()), 'nets', len(nets), f'rear row ends at x={REAR_END:.1f} (limit {SLOT_X})')
