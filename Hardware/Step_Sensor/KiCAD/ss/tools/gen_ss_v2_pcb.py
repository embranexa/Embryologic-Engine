"""Generate ss_v2.kicad_pcb from the schematic netlist: outline, holes, placement, keep-out, pours, rules.

Run with the system python (needs KiCad's pcbnew module):
    kicad-cli sch export netlist --format kicadsexpr -o /tmp/ss_v2.net ../ss_v2.kicad_sch
    /usr/bin/python3 gen_ss_v2_pcb.py /tmp/ss_v2.net ../ss_v2.kicad_pcb

Board coordinates below are mm from the board's top-left corner (y grows downward = toward the foot).
Mounted vertically on the ankle: top edge = knee end (antenna), bottom short edge = FPC from the insole.
Components face outward; the LiPo sits behind the board (leg side).
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(__file__))
_d = os.path.dirname(os.path.abspath(__file__))   # find Hardware/shared/pcb/hwlib by walking up
while not os.path.isdir(os.path.join(_d, 'shared', 'pcb', 'hwlib')) and os.path.dirname(_d) != _d: _d = os.path.dirname(_d)
sys.path.insert(0, os.path.join(_d, 'shared', 'pcb', 'hwlib'))
import pcbnew
from sexp import parse, find, find1

NET, OUT = sys.argv[1], sys.argv[2]
FPLIB = '/usr/share/kicad/footprints'
W, L = 42.0, 62.0           # board size
OX, OY = 100.0, 100.0       # sheet offset
HOLE_IN = 3.5               # mounting-hole centre inset from edges
BATT = (30.0, 42.0)         # LiPo LP653042 footprint (behind board)

mm = pcbnew.FromMM
def P(x, y): return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))

# ---------------------------------------------------------------- placement
# ref: (x, y, rotation_deg, side)   rotation is KiCad CCW; side 'F' or 'B'
PLACE = {
    # --- ESP32-C3 module: antenna at the top edge (module body top = board edge)
    'U2':  (21.0, 13.21, 0, 'F'),
    # left of module: decoupling + EN + strap pull-ups (pins 1,2,7,8 are on this side)
    'C7':  (8.2, 7.4, 0, 'F'),   'C6':  (8.2, 9.3, 0, 'F'),
    'R12': (8.2, 11.2, 0, 'F'),  'C8':  (8.2, 13.1, 0, 'F'),
    'R10': (8.2, 16.2, 0, 'F'),  'R11': (8.2, 18.1, 0, 'F'),
    # right of module: IO2 strap, TX LED (pins 16, 17 on this side)
    'R13': (33.8, 8.7, 0, 'F'),  'D3':  (37.6, 8.7, 180, 'F'),
    'R9':  (33.8, 10.6, 0, 'F'),
    # --- USB-C on the right long edge, mouth facing out; ESD + CC resistors beside it
    'J2':  (38.35, 27.0, 90, 'F'),
    'U5':  (30.0, 22.8, 0, 'F'),
    'R2':  (30.0, 26.3, 90, 'F'), 'R3': (32.0, 26.3, 90, 'F'),
    # charger cluster below USB
    'U3':  (30.0, 36.0, 0, 'F'),
    'R4':  (30.0, 39.4, 0, 'F'),
    'C1':  (34.8, 34.6, 0, 'F'),  'C2': (34.8, 36.6, 0, 'F'),
    'R5':  (34.8, 38.6, 0, 'F'),  'D2': (38.6, 38.6, 180, 'F'),
    # --- power path + LDO in the middle
    'D1':  (24.0, 30.0, 0, 'F'),
    'Q1':  (19.0, 25.0, 90, 'F'), 'R6': (23.0, 25.0, 90, 'F'),
    'C3':  (15.0, 28.0, 90, 'F'),
    'U4':  (11.0, 28.0, 90, 'F'),
    'C4':  (11.0, 32.6, 0, 'F'),
    # power switch on the left long edge, lever facing out
    'SW1': (2.8, 27.5, 270, 'F'),
    # --- buttons, power LED, battery sense
    'SW3': (6.0, 37.0, 0, 'F'),   'SW2': (14.5, 37.0, 0, 'F'),
    'R14': (19.8, 32.0, 0, 'F'),  'D4': (23.6, 32.0, 180, 'F'),
    'R7':  (20.0, 36.0, 90, 'F'), 'R8': (22.0, 36.0, 90, 'F'), 'C5': (24.0, 36.0, 90, 'F'),
    # LiPo connector on the left edge, opening facing out (lead wraps round from behind)
    'J3':  (5.6, 46.5, 270, 'F'),
    # --- sensor: mux just above the FPC, FPC mouth on the bottom short edge
    'U1':  (21.0, 46.0, 90, 'F'),
    'C9':  (15.0, 42.0, 90, 'F'),  'R1': (28.0, 43.0, 90, 'F'),
    'J1':  (21.0, L - 6.5, 0, 'F'),
    # --- test pads on the back (bring-up only; reachable with the battery out)
    'TP1': (12.0, 22.0, 0, 'B'), 'TP2': (16.0, 22.0, 0, 'B'), 'TP3': (12.0, 42.0, 0, 'B'),
    'TP4': (26.0, 42.0, 0, 'B'), 'TP5': (34.0, 16.0, 0, 'B'), 'TP6': (38.0, 16.0, 0, 'B'),
}

# ---------------------------------------------------------------- netlist
net = parse(open(NET).read())
comps = {}
for c in find(find1(net, 'components'), 'comp'):
    ref = find1(c, 'ref')[1]
    comps[ref] = dict(value=find1(c, 'value')[1], fp=find1(c, 'footprint')[1], uuid=find1(c, 'tstamps')[1])
pinnet = {}
netnames = []
for n in find(find1(net, 'nets'), 'net'):
    name = find1(n, 'name')[1]
    netnames.append(name)
    for node in find(n, 'node'):
        pinnet[(find1(node, 'ref')[1], find1(node, 'pin')[1])] = name
missing = set(comps) - set(PLACE)
assert not missing, f'unplaced: {missing}'

# ---------------------------------------------------------------- board
# Start from an empty file so LoadBoard attaches ss_v2.kicad_pro (rules get saved there)
open(OUT, 'w').write('(kicad_pcb (version 20241229) (generator "pcbnew") (generator_version "9.0"))\n')
board = pcbnew.LoadBoard(OUT)
board.SetCopperLayerCount(2)

ds = board.GetDesignSettings()
# PCBWay standard 2-layer capability with margin
ds.m_MinClearance = mm(0.15)
ds.m_TrackMinWidth = mm(0.15)
ds.m_ViasMinSize = mm(0.6)
ds.m_ViasMinAnnularWidth = mm(0.15)
ds.m_MinThroughDrill = mm(0.2)    # WROOM-02 footprint's GND thermal vias are 0.2 mm (PCBWay standard min)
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

def add_footprint(fpid, x, y, rot=0, side='F'):
    lib, name = fpid.split(':')
    fp = pcbnew.FootprintLoad(os.path.join(FPLIB, lib + '.pretty'), name)
    fp.SetFPIDAsString(fpid) if hasattr(fp, 'SetFPIDAsString') else None
    board.Add(fp)
    fp.SetPosition(P(x, y))
    fp.SetOrientationDegrees(rot)
    if side == 'B':
        fp.Flip(P(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    return fp

for ref, c in sorted(comps.items()):
    x, y, rot, side = PLACE[ref]
    fp = add_footprint(c['fp'], x, y, rot, side)
    lib, name = c['fp'].split(':')
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetReference(ref)
    fp.SetValue(c['value'])
    fp.SetPath(pcbnew.KIID_PATH('/' + c['uuid']))
    fp.SetSheetname('/')
    fp.SetSheetfile('ss_v2.kicad_sch')
    for pad in fp.Pads():
        n = pinnet.get((ref, pad.GetNumber()))
        if n:
            pad.SetNet(nets[n])
    # keep reference text small so the dense areas stay legible
    t = fp.Reference()
    t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
    t.SetTextThickness(mm(0.12))
    fp.Value().SetVisible(False)
    # small passives: reference lives on the fab layer only (assembly drawing), keeps silk readable
    if re.match(r'^(R|C|D|Q|TP)\d', ref) or ref in ('SW2', 'SW3', 'U5', 'J2'):
        t.SetVisible(False)

# mounting holes (NPTH, M2.5) at the four corners
for i, (hx, hy) in enumerate([(HOLE_IN, HOLE_IN), (W - HOLE_IN, HOLE_IN),
                              (HOLE_IN, L - HOLE_IN), (W - HOLE_IN, L - HOLE_IN)]):
    fp = add_footprint('MountingHole:MountingHole_2.7mm_M2.5', hx, hy)
    fp.SetFPID(pcbnew.LIB_ID('MountingHole', 'MountingHole_2.7mm_M2.5'))
    fp.SetReference(f'H{i+1}')
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    fp.SetBoardOnly(True)

# ---------------------------------------------------------------- graphics
def seg(x1, y1, x2, y2, layer, w=0.1):
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(x1, y1)); s.SetEnd(P(x2, y2)); s.SetLayer(layer); s.SetWidth(mm(w))
    board.Add(s)

def rect(x1, y1, x2, y2, layer, w=0.1):
    for a in [(x1, y1, x2, y1), (x2, y1, x2, y2), (x2, y2, x1, y2), (x1, y2, x1, y1)]:
        seg(*a, layer, w)

def text(s, x, y, layer, size=1.0, rot=0, mirror=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(size * 0.15))
    t.SetTextAngleDegrees(rot)
    if mirror: t.SetMirrored(True)
    board.Add(t)

# board outline, 1 mm corner radius
R = 1.0
seg(R, 0, W - R, 0, pcbnew.Edge_Cuts); seg(W, R, W, L - R, pcbnew.Edge_Cuts)
seg(W - R, L, R, L, pcbnew.Edge_Cuts); seg(0, L - R, 0, R, pcbnew.Edge_Cuts)
k = R * (1 - 0.5 ** 0.5)
for (sx, sy), (mx, my), (ex, ey) in [((0, R), (k, k), (R, 0)), ((W - R, 0), (W - k, k), (W, R)),
                                     ((W, L - R), (W - k, L - k), (W - R, L)), ((R, L), (k, L - k), (0, L - R))]:
    a = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
    a.SetArcGeometry(P(sx, sy), P(mx, my), P(ex, ey))
    a.SetLayer(pcbnew.Edge_Cuts); a.SetWidth(mm(0.1)); board.Add(a)

# battery outline (behind the board) on the documentation layer, for enclosure design
bx0 = (W - BATT[0]) / 2
by0 = HOLE_IN + 3.5            # clear of the top standoffs
rect(bx0, by0, bx0 + BATT[0], by0 + BATT[1], pcbnew.Dwgs_User, 0.15)
text('LiPo 30x42 (behind)', W / 2, by0 + BATT[1] - 1.5, pcbnew.Dwgs_User, 0.8)

# silkscreen
text('USB', 39.0, 20.5, pcbnew.F_SilkS, 0.8)
text('PWR', 2.4, 22.5, pcbnew.F_SilkS, 0.8)
text('BAT', 2.4, 41.0, pcbnew.F_SilkS, 0.8)
text('RST', 6.0, 33.6, pcbnew.F_SilkS, 0.8)
text('BOOT', 14.5, 33.6, pcbnew.F_SilkS, 0.8)
text('CHG', 38.6, 40.4, pcbnew.F_SilkS, 0.8)
text('TX', 37.6, 10.5, pcbnew.F_SilkS, 0.8)
text('ON', 23.6, 33.8, pcbnew.F_SilkS, 0.8)
text('STEP SENSOR v2  rev0.1', 21.0, 30.0, pcbnew.B_SilkS, 1.0, mirror=True)
text('KNEE ^', 21.0, 32.0, pcbnew.B_SilkS, 0.8, mirror=True)
for tp in ('TP1', 'TP2', 'TP3', 'TP4', 'TP5', 'TP6'):      # back-side pad labels = net names
    f = board.FindFootprintByReference(tp)
    p = f.GetPosition()
    text(f.GetValue().replace('+', ''), pcbnew.ToMM(p.x) - OX, pcbnew.ToMM(p.y) - OY + 2.0,
         pcbnew.B_SilkS, 0.8, mirror=True)

# J3 polarity marks next to its pins (computed from actual pad positions)
j3 = board.FindFootprintByReference('J3')
for pad in j3.Pads():
    if pad.GetNumber() in ('1', '2'):
        p = pad.GetPosition()
        text('+' if pad.GetNumber() == '1' else '-', pcbnew.ToMM(p.x) - OX + 4.8, pcbnew.ToMM(p.y) - OY,
             pcbnew.F_SilkS, 1.2)

# ---------------------------------------------------------------- zones
def poly_zone(pts, layer=None, layers=None, netname=None, keepout=False, name=''):
    z = pcbnew.ZONE(board)
    if layers:
        ls = pcbnew.LSET()
        for l in layers: ls.AddLayer(l)
        z.SetLayerSet(ls)
    else:
        z.SetLayer(layer)
    o = z.Outline(); o.NewOutline()
    for x, y in pts:
        o.Append(mm(OX + x), mm(OY + y))
    if keepout:
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(True)
        z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowFootprints(False)
    else:
        z.SetNet(nets[netname])
        z.SetLocalClearance(mm(0.25))
        z.SetMinThickness(mm(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.35))
    if name: z.SetZoneName(name)
    board.Add(z)
    return z

# antenna keep-out: under the antenna + 5 mm either side (Espressif guideline)
u2 = board.FindFootprintByReference('U2')
ux = pcbnew.ToMM(u2.GetPosition().x) - OX
uy = pcbnew.ToMM(u2.GetPosition().y) - OY
ka = (ux - 9.11 - 5.0, 0.0, ux + 9.11 + 5.0, uy - 7.4 + 0.4)   # antenna ends ~7.4 mm above pad centre
poly_zone([(ka[0], -1), (ka[2], -1), (ka[2], ka[3]), (ka[0], ka[3])],
          layers=[pcbnew.F_Cu, pcbnew.B_Cu], keepout=True, name='ANTENNA_KEEPOUT')
seg(ka[0], ka[3], ka[2], ka[3], pcbnew.Dwgs_User, 0.1)
text('ANTENNA KEEP-OUT', W / 2, ka[3] - 1.0, pcbnew.Dwgs_User, 0.8)

# GND pour on both layers
outline = [(0, 0), (W, 0), (W, L), (0, L)]
poly_zone(outline, layer=pcbnew.F_Cu, netname='GND', name='GND_F')
poly_zone(outline, layer=pcbnew.B_Cu, netname='GND', name='GND_B')

filler = pcbnew.ZONE_FILLER(board)
filler.Fill(board.Zones())

pcbnew.SaveBoard(OUT, board)
print('footprints', len(board.GetFootprints()), 'nets', len(nets))
