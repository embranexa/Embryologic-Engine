"""Shared PCB generation: board setup, placement helpers, zones, autorouting, post-route clean-up and DRC.
Needs KiCad's pcbnew module, so run board generators with /usr/bin/python3.

Lifted from Battle_Console/KiCAD/carrier/tools/gen_carrier_pcb.py and post_route.py so every board is built the
same way:

    from pcbgen import Board, route, post_route, drc
    b = Board(sch, pcb, w=60, l=40, layers=2, classes=CLASSES)
    b.add('U1', 20, 15, rot=90)            # mm from the board's top-left corner
    b.pack(['C1', 'C2'], x0, y0, x1, y1)   # shelf-pack the rest into a region
    b.outline(); b.gnd_pours(); b.save()
    route(pcb); post_route(pcb); print(drc(pcb))

Board frame: x right, y down (KiCad's), origin at the board's top-left corner (ORIGIN offset on the sheet).
Footprints from the 'hwlib' library resolve to Hardware/shared/pcb/footprints/hwlib.pretty, and write_fp_lib_table
registers that path in the project so KiCad finds it too.
"""
import collections, json, os, re, subprocess, tempfile

import pcbnew
from sexp import parse, find, find1

HERE = os.path.dirname(os.path.abspath(__file__))
FPLIB = '/usr/share/kicad/footprints'
HWLIB_FP = os.path.normpath(os.path.join(HERE, '..', 'footprints'))
FREEROUTING = os.path.expanduser('~/.local/share/kicad/9.0/3rdparty/plugins/app_freerouting_kicad-plugin/jar/'
                                 'freerouting-2.6.0.jar')
ORIGIN = (100.0, 100.0)
mm, MM = pcbnew.FromMM, pcbnew.ToMM

# name, track, clearance, via_d, via_drill, diff_w, diff_gap, patterns. USB: 90 ohm on JLC04161H-7628 outer layer
# (~0.19 / 0.13 mm, a rough default; the carrier uses 0.20 / 0.10 from JLC's calculator, see gen_carrier_pcb.py).
DEFAULT_CLASSES = [
    ('Default', 0.2, 0.15, 0.6, 0.3, 0.2, 0.2, []),
    ('USB', 0.19, 0.13, 0.6, 0.3, 0.19, 0.13, ['*_DP', '*_DN']),
    ('Power', 0.8, 0.2, 0.8, 0.4, 0.2, 0.2, []),
    ('Rail', 0.5, 0.2, 0.6, 0.3, 0.2, 0.2, ['+3V3']),
]


def fp_path(lib):
    return os.path.join(HWLIB_FP if lib == 'hwlib' else FPLIB, lib + '.pretty')


def write_project(pro_path, classes):
    """Net classes into <board>.kicad_pro (kept if the file exists; only net_settings is replaced)."""
    pro = json.load(open(pro_path)) if os.path.exists(pro_path) else {}
    pro.setdefault('meta', {'filename': os.path.basename(pro_path), 'version': 3})
    base = {"bus_width": 12, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
            "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)", "wire_width": 6,
            "diff_pair_via_gap": 0.25}
    cl = []
    for i, (n, tw, c, vd, vdr, dw, dg, _) in enumerate(classes):
        cl.append(dict(base, name=n, track_width=tw, clearance=c, via_diameter=vd, via_drill=vdr,
                       diff_pair_width=dw, diff_pair_gap=dg, priority=2147483647 if n == 'Default' else i))
    pro['net_settings'] = {'classes': cl, 'meta': {'version': 4}, 'net_colors': None, 'netclass_assignments': None,
                           'netclass_patterns': [{'netclass': n, 'pattern': q} for n, *_, ps in classes for p in ps
                                                 for q in ([p] if p.startswith('*') else [p, '/' + p])]}
    json.dump(pro, open(pro_path, 'w'), indent=2)


from schematic import write_fp_lib_table    # noqa: E402,F401  (re-export)


def netlist(sch):
    """(comps {ref: dict(value, fp, uuid)}, pinnet {(ref, pin): net}, net names) via kicad-cli."""
    path = os.path.join(tempfile.gettempdir(), os.path.basename(sch) + '.net')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', path, sch],
                   check=True, capture_output=True)
    net = parse(open(path).read())
    comps = {}
    for c in find(find1(net, 'components'), 'comp'):
        ref = str(find1(c, 'ref')[1])
        dnp = any(find1(p, 'name') and str(find1(p, 'name')[1]) == 'dnp' for p in find(c, 'property'))
        comps[ref] = dict(value=str(find1(c, 'value')[1]), fp=str(find1(c, 'footprint')[1]),
                          uuid=str(find1(c, 'tstamps')[1]), dnp=dnp)
    pinnet, names = {}, []
    for n in find(find1(net, 'nets'), 'net'):
        name = str(find1(n, 'name')[1])
        names.append(name)
        for node in find(n, 'node'):
            pinnet[(str(find1(node, 'ref')[1]), str(find1(node, 'pin')[1]))] = name
    return comps, pinnet, names


class Board:
    def __init__(self, sch, out, w, l, layers=2, classes=DEFAULT_CLASSES, planes=True):
        self.sch, self.out, self.w, self.l = sch, out, w, l
        self.dir = os.path.dirname(os.path.abspath(out))
        write_project(os.path.splitext(out)[0] + '.kicad_pro', classes)
        self.comps, self.pinnet, names = netlist(sch)
        open(out, 'w').write('(kicad_pcb (version 20241229) (generator "pcbnew") (generator_version "9.0"))\n')
        self.b = b = pcbnew.LoadBoard(out)
        b.SetCopperLayerCount(layers)
        self.layers = layers
        if layers == 4 and planes:     # inner layers are GND planes: the autorouter keeps signals outside
            b.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
            b.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
        ds = b.GetDesignSettings()
        ds.m_MinClearance = mm(0.127)
        ds.m_TrackMinWidth = mm(0.127)
        ds.m_ViasMinSize = mm(0.5)
        ds.m_ViasMinAnnularWidth = mm(0.13)
        ds.m_MinThroughDrill = mm(0.2)
        ds.m_CopperEdgeClearance = mm(0.3)
        ds.m_HoleClearance = mm(0.25)
        ds.m_HoleToHoleMin = mm(0.5)
        ds.m_SilkClearance = mm(0.0)
        ds.SetBoardThickness(mm(1.6))
        self.nets = {}
        for n in names:
            ni = pcbnew.NETINFO_ITEM(b, n)
            b.Add(ni)
            self.nets[n] = ni
        self.FP, self.holes = {}, []
        self.overhang_ok = set()       # refs allowed past the outline (e.g. a module's off-board antenna keep-out)
        self.body = {}                 # ref -> (x0, y0, x1, y1): packing obstacle instead of the courtyard
        self.tht_clear = 0.0           # extra keep-clear (mm) around through-hole parts when packing: iron access
                                       # for hand-soldered headers (JLC DFM "THT to SMD")
        self.sheetfile = os.path.basename(sch)

    # ------------------------------------------------------------ geometry
    def P(self, x, y):
        return pcbnew.VECTOR2I(mm(ORIGIN[0] + x), mm(ORIGIN[1] + y))

    def bx(self, fp):
        c = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
        bb = c.BBox() if c.OutlineCount() else fp.GetBoundingBox(False)
        return (MM(bb.GetLeft()) - ORIGIN[0], MM(bb.GetTop()) - ORIGIN[1],
                MM(bb.GetRight()) - ORIGIN[0], MM(bb.GetBottom()) - ORIGIN[1])

    def load_fp(self, ref):
        lib, name = self.comps[ref]['fp'].split(':')
        fp = pcbnew.FootprintLoad(fp_path(lib), name)
        if fp is None:
            raise SystemExit(f'{ref}: footprint {lib}:{name} not found')
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        return fp

    def add(self, ref, x, y, rot=0, back=False, center=False):
        """Place ref at (x, y) mm (footprint origin, or courtyard centre with center=True)."""
        if ref in self.FP:
            raise SystemExit(f'{ref} placed twice')
        c = self.comps[ref]
        fp = self.load_fp(ref)
        self.b.Add(fp)
        fp.SetReference(ref)
        fp.SetValue(c['value'])
        fp.SetPath(pcbnew.KIID_PATH('/' + c['uuid']))
        fp.SetSheetname('/')
        fp.SetSheetfile(self.sheetfile)
        if back:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(self.P(x, y))
        if center:
            x0, y0, x1, y1 = self.bx(fp)
            fp.SetPosition(self.P(2 * x - (x0 + x1) / 2, 2 * y - (y0 + y1) / 2))
        for pad in fp.Pads():
            n = self.pinnet.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(self.nets[n])
        t = fp.Reference()
        t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        t.SetTextThickness(mm(0.12))
        fp.Value().SetVisible(False)
        if re.match(r'^(R|C|D|TP|RN|F|Y|JP|L|Q)\d', ref):
            t.SetVisible(False)
        if c.get('dnp'):
            fp.SetDNP(True)
        self.FP[ref] = fp
        return fp

    def place_box(self, ref, x0, y0, rot=0, back=False):
        """Put a footprint's courtyard top-left corner at (x0, y0). Returns its courtyard box."""
        fp = self.add(ref, 0, 0, rot, back)
        bx0, by0, _, _ = self.bx(fp)
        fp.SetPosition(self.P(-bx0 + x0, -by0 + y0))
        return self.bx(fp)

    def pack(self, refs, x0, y0, x1, y1, gap=0.5, rot=0, back=False):
        """Shelf-pack refs into the region, stepping around mounting holes and already-placed parts."""
        cx, cy, rowh = x0, y0, 0.0
        for ref in refs:
            fp = self.add(ref, 0, 0, rot, back)
            bx0, by0, bx1, by1 = self.bx(fp)
            w, h = bx1 - bx0, by1 - by0
            while True:
                if cx + w > x1 and cx > x0:
                    cx, cy, rowh = x0, cy + rowh + gap, 0.0
                if cy + h > y1 + 1e-6:
                    raise SystemExit(f'pack overflow at {ref} in ({x0},{y0})-({x1},{y1})')
                blk = self._blocked(cx, cy, cx + w, cy + h, back, skip=ref)
                if blk is None:
                    break
                cx = blk + gap
            fp.SetPosition(self.P(cx - bx0, cy - by0))
            cx += w + gap
            rowh = max(rowh, h)

    def _blocked(self, x0, y0, x1, y1, back, skip):
        """Right edge of the first obstacle overlapping the box, or None."""
        for hx, hy, r in self.holes:
            if x0 - r < hx < x1 + r and y0 - r < hy < y1 + r:
                return hx + r
        for ref, fp in self.FP.items():
            if ref == skip or (fp.IsFlipped() != back and not self._tht(fp)):
                continue
            a = self.body.get(ref) or self.bx(fp)
            if self.tht_clear and self._tht(fp):
                m = self.tht_clear
                a = (a[0] - m, a[1] - m, a[2] + m, a[3] + m)
            if a[0] < x1 and x0 < a[2] and a[1] < y1 and y0 < a[3]:
                return a[2]
        return None

    @staticmethod
    def _tht(fp):
        return any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in fp.Pads())

    def place_rest(self, x0, y0, x1, y1, gap=0.5, back=False):
        """Pack every component not yet placed."""
        rest = [r for r in self.comps if r not in self.FP]
        key = lambda r: (''.join(c for c in r if c.isalpha()), int(''.join(c for c in r if c.isdigit()) or 0))
        self.pack(sorted(rest, key=key), x0, y0, x1, y1, gap, back=back)

    # ------------------------------------------------------------ board items
    def outline(self, r=1.0, notches=()):
        """Rectangular outline with rounded corners. notches: (edge, x0, x1, depth) cut-outs open to the rear
        (edge 'rear', y = 0) or front (edge 'front', y = L) edge, e.g. for mid-mount connectors. Their inner
        corners are left sharp: the fab mills them with its smallest bit radius."""
        W, L, b = self.w, self.l, self.b

        def seg(x1, y1, x2, y2):
            s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(self.P(x1, y1)); s.SetEnd(self.P(x2, y2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1))
            b.Add(s)

        def edge(y, sign, cuts):
            x = r
            for x0, x1, d in sorted(cuts):
                assert r < x0 < x1 < W - r and x0 >= x, f'notch {x0:.2f}-{x1:.2f} overlaps a corner or another notch'
                seg(x, y, x0, y); seg(x0, y, x0, y + sign * d); seg(x0, y + sign * d, x1, y + sign * d)
                seg(x1, y + sign * d, x1, y)
                x = x1
            seg(x, y, W - r, y)
        edge(0, 1, [(x0, x1, d) for e, x0, x1, d in notches if e == 'rear'])
        edge(L, -1, [(x0, x1, d) for e, x0, x1, d in notches if e == 'front'])
        seg(W, r, W, L - r); seg(0, L - r, 0, r)
        k = r * (1 - 0.5 ** 0.5)
        for (sx, sy), (mx, my), (ex, ey) in [((0, r), (k, k), (r, 0)), ((W - r, 0), (W - k, k), (W, r)),
                                             ((W, L - r), (W - k, L - k), (W - r, L)), ((r, L), (k, L - k), (0, L - r))]:
            a = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_ARC)
            a.SetArcGeometry(self.P(sx, sy), self.P(mx, my), self.P(ex, ey))
            a.SetLayer(pcbnew.Edge_Cuts); a.SetWidth(mm(0.1)); b.Add(a)

    def mounting_holes(self, pts, size='M3'):
        name, d = {'M3': ('MountingHole_3.2mm_M3', 3.2), 'M2': ('MountingHole_2.2mm_M2', 2.2)}[size]
        for i, (hx, hy) in enumerate(pts):
            fp = pcbnew.FootprintLoad(fp_path('MountingHole'), name)
            fp.SetFPID(pcbnew.LIB_ID('MountingHole', name))
            self.b.Add(fp)
            fp.SetPosition(self.P(hx, hy))
            fp.SetReference(f'H{i + 1}')
            fp.Reference().SetVisible(False)
            fp.Value().SetVisible(False)
            fp.SetBoardOnly(True)
            self.holes.append((hx, hy, d / 2 + 2.0))

    def text(self, s, x, y, layer=pcbnew.F_SilkS, size=1.0, rot=0):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s); t.SetPosition(self.P(x, y)); t.SetLayer(layer)
        size = max(size, 0.8)          # JLC: text >= 0.8 mm high, stroke >= 0.15 mm
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(max(0.15, size * 0.15)))
        t.SetTextAngleDegrees(rot)
        if layer in (pcbnew.B_SilkS, pcbnew.B_Fab):
            t.SetMirrored(True)
        self.b.Add(t)

    def line(self, x1, y1, x2, y2, layer=pcbnew.Dwgs_User, w=0.15):
        s = pcbnew.PCB_SHAPE(self.b, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(self.P(x1, y1)); s.SetEnd(self.P(x2, y2)); s.SetLayer(layer); s.SetWidth(mm(w))
        self.b.Add(s)

    def zone(self, pts, layer, net, name, prio=0):
        z = pcbnew.ZONE(self.b)
        z.SetLayer(layer)
        o = z.Outline(); o.NewOutline()
        for px, py in pts:
            o.Append(mm(ORIGIN[0] + px), mm(ORIGIN[1] + py))
        z.SetNet(self.nets[net])
        z.SetLocalClearance(mm(0.25)); z.SetMinThickness(mm(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetAssignedPriority(prio)
        z.SetZoneName(name)
        self.b.Add(z)
        return z

    def keepout(self, pts, name, layers=('F.Cu', 'B.Cu')):
        z = pcbnew.ZONE(self.b)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False)
        z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowFootprints(False)   # KiCad 9 name (was ...ZoneFills)
        ls = pcbnew.LSET()
        for l in layers:
            ls.AddLayer(self.b.GetLayerID(l))
        z.SetLayerSet(ls)
        o = z.Outline(); o.NewOutline()
        for px, py in pts:
            o.Append(mm(ORIGIN[0] + px), mm(ORIGIN[1] + py))
        z.SetZoneName(name)
        self.b.Add(z)

    def gnd_pours(self, net='GND'):
        box = [(0, 0), (self.w, 0), (self.w, self.l), (0, self.l)]
        layers = [pcbnew.F_Cu, pcbnew.B_Cu] + ([pcbnew.In1_Cu, pcbnew.In2_Cu] if self.layers == 4 else [])
        for l in layers:
            self.zone(box, l, net, f'GND_{pcbnew.LayerName(l).replace(".", "")}')

    def via_grid(self, ref, pad, n=3, pitch=1.2, net='GND'):
        """Locked via grid under an exposed pad (QFN thermal / only ground)."""
        p = next(p for p in self.FP[ref].Pads() if p.GetNumber() == pad)
        c = p.GetPosition()
        k = (n - 1) / 2
        for i in range(n):
            for j in range(n):
                v = pcbnew.PCB_VIA(self.b)
                v.SetPosition(pcbnew.VECTOR2I(c.x + mm(pitch * (i - k)), c.y + mm(pitch * (j - k))))
                v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(self.nets[net])
                v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLocked(True)
                self.b.Add(v)

    def pad_pt(self, ref, num):
        """Board-frame (x, y) mm of a pad's centre."""
        p = next(p for p in self.FP[ref].Pads() if p.GetNumber() == num)
        return MM(p.GetPosition().x) - ORIGIN[0], MM(p.GetPosition().y) - ORIGIN[1]

    def wire(self, pts, width, layer=pcbnew.F_Cu):
        """Locked track through pts, laid before autorouting so the router can't stretch a loop that must stay
        tight (switching-regulator power loop). A point is (x, y) mm or (ref, pad); the net is the first pad's."""
        xy = [self.pad_pt(*p) if isinstance(p[0], str) else p for p in pts]
        net = next(next(q for q in self.FP[p[0]].Pads() if q.GetNumber() == p[1]).GetNet()
                   for p in pts if isinstance(p[0], str))
        for (x1, y1), (x2, y2) in zip(xy, xy[1:]):
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(self.P(x1, y1)); t.SetEnd(self.P(x2, y2)); t.SetWidth(mm(width))
            t.SetNet(net); t.SetLayer(layer); t.SetLocked(True)
            self.b.Add(t)

    def via(self, x, y, net='GND'):
        """Locked through via at (x, y) mm."""
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(self.P(x, y)); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(self.nets[net])
        v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLocked(True)
        self.b.Add(v)

    def gnd_fanout(self, refs, net='GND', width=0.3):
        """Before routing: a locked via + stub beside the GND pad of each small SMD part in refs, so the router
        can't box the pad into a pour fragment with no way to the planes (dense strap/decoupling rows).
        Tries outward along the part's axis first, then sideways; skips a pad with no clear spot."""
        pads = [p for f in self.FP.values() for p in f.Pads()]
        vias = [t.GetPosition() for t in self.b.GetTracks() if t.GetClass() == 'PCB_VIA']
        skipped = []
        for ref in refs:
            fp = self.FP[ref]
            if fp.IsFlipped():
                continue
            for pad in fp.Pads():
                if pad.GetNetname() != net or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                    continue
                c, fc = pad.GetPosition(), fp.GetPosition()
                ax = c - fc
                n = ax.EuclideanNorm() or 1
                ux, uy = ax.x / n, ax.y / n
                half = max(pad.GetSize().x, pad.GetSize().y) / 2
                done = False
                for d in (half + mm(0.75), half + mm(1.0), half + mm(1.3)):
                    for vx, vy in ((ux, uy), (-uy, ux), (uy, -ux)):
                        pt = pcbnew.VECTOR2I(int(c.x + vx * d), int(c.y + vy * d))
                        t = pcbnew.PCB_TRACK(self.b)
                        t.SetStart(c); t.SetEnd(pt); t.SetWidth(mm(width)); t.SetNet(self.nets[net])
                        t.SetLayer(pcbnew.F_Cu); t.SetLocked(True)
                        ts = t.GetEffectiveShape(pcbnew.F_Cu)
                        if self._via_ok(pt, pads, vias, pad) and not any(
                                p.GetNetCode() != pad.GetNetCode() and p.IsOnLayer(pcbnew.F_Cu)
                                and p.GetEffectiveShape(pcbnew.F_Cu).Collide(ts, mm(0.2)) for p in pads):
                            self.b.Add(self._mkvia(pt, net))
                            self.b.Add(t)
                            vias.append(pt)
                            done = True
                            break
                    if done:
                        break
                if not done:
                    skipped.append(f'{ref}.{pad.GetNumber()}')
        return skipped

    def _mkvia(self, pt, net):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(pt); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(self.nets[net])
        v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLocked(True)
        return v

    def _via_ok(self, pt, pads, vias, own):
        x, y = MM(pt.x) - ORIGIN[0], MM(pt.y) - ORIGIN[1]
        if not (0.8 < x < self.w - 0.8 and 0.8 < y < self.l - 0.8):
            return False
        v = self._mkvia(pt, 'GND')
        vs = v.GetEffectiveShape(pcbnew.F_Cu)
        for p in pads:
            same = p.GetNetCode() == own.GetNetCode()
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                if (p.GetPosition() - pt).EuclideanNorm() < p.GetDrillSizeX() / 2 + mm(0.15 + 0.25 + 0.3):
                    return False
                continue
            gap = VIA_PAD_GAP if same else 0.25
            for l in (pcbnew.F_Cu, pcbnew.B_Cu):
                if p.IsOnLayer(l) and p.GetEffectiveShape(l).Collide(vs, mm(gap)):
                    return False
        return all((q - pt).EuclideanNorm() >= mm(0.85) for q in vias)

    def mouth_rot(self, ref):
        """Rotation that points a connector's mouth at -y: mouth = the courtyard side away from its signal pads."""
        fp = self.load_fp(ref)
        sig = [p.GetPosition() for p in fp.Pads()
               if re.match(r'^[A-B]?\d+$', p.GetNumber()) and p.GetNumber() not in ('S1',)]
        cy = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
        sx = sum(p.x for p in sig) / len(sig); sy = sum(p.y for p in sig) / len(sig)
        dx, dy = cy.Centre().x - sx, cy.Centre().y - sy
        if abs(dy) >= abs(dx):
            return 180 if dy > 0 else 0
        return 270 if dx > 0 else 90

    def edge(self, ref, side, along, overhang=0.4):
        """Connector against a board edge, mouth outward, centred at `along` (x for top/bottom, y for left/right).
        overhang: how far the courtyard passes the edge."""
        rot = (self.mouth_rot(ref) + {'top': 0, 'bottom': 180, 'right': 270, 'left': 90}[side]) % 360
        fp = self.add(ref, 0, 0, rot)
        x0, y0, x1, y1 = self.bx(fp)
        o = fp.GetPosition()
        ox, oy = MM(o.x) - ORIGIN[0], MM(o.y) - ORIGIN[1]
        if side == 'top':
            nx, ny = along - (x0 + x1) / 2, -overhang - y0
        elif side == 'bottom':
            nx, ny = along - (x0 + x1) / 2, self.l + overhang - y1
        elif side == 'left':
            nx, ny = -overhang - x0, along - (y0 + y1) / 2
        else:
            nx, ny = self.w + overhang - x1, along - (y0 + y1) / 2
        fp.SetPosition(self.P(ox + nx, oy + ny))
        # keep every copper pad >= 0.35 mm inside the edge (copper-to-edge 0.3 + margin)
        pb = [p.GetBoundingBox() for p in fp.Pads() if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH]
        if pb:
            px0 = min(MM(q.GetLeft()) for q in pb) - ORIGIN[0]; px1 = max(MM(q.GetRight()) for q in pb) - ORIGIN[0]
            py0 = min(MM(q.GetTop()) for q in pb) - ORIGIN[1]; py1 = max(MM(q.GetBottom()) for q in pb) - ORIGIN[1]
            sx = sy = 0.0
            if side == 'top' and py0 < 0.35: sy = 0.35 - py0
            if side == 'bottom' and py1 > self.l - 0.35: sy = self.l - 0.35 - py1
            if side == 'left' and px0 < 0.35: sx = 0.35 - px0
            if side == 'right' and px1 > self.w - 0.35: sx = self.w - 0.35 - px1
            if sx or sy:
                fp.SetPosition(self.P(ox + nx + sx, oy + ny + sy))
        self.overhang_ok.add(ref)
        return self.bx(fp)

    def header_rot(self, ref, back):
        """Rotation that runs a header's pins 1 -> 3 along +x (pin 3 = next column of a 2-row header, or two
        pins along a 1-row header)."""
        for rot in (0, 90, 180, 270):
            fp = self.load_fp(ref)
            self.b.Add(fp)                      # Flip needs the board's layer stack
            if back:
                fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            fp.SetOrientationDegrees(rot)
            pads = {p.GetNumber(): p.GetPosition() for p in fp.Pads()}
            self.b.Remove(fp)
            dx, dy = MM(pads['3'].x - pads['1'].x), MM(pads['3'].y - pads['1'].y)
            if dx > 2.0 and abs(dy) < 0.01:
                return rot
        raise SystemExit(f'{ref}: no rotation runs the pins along +x')

    def place_header(self, ref, x, y, back=False):
        """Header / socket with pin 1 at (x, y) and pins running +x. Module headers go on the back (back=True):
        same KiCad numbering as the host socket, so pin n lands on pin n."""
        fp = self.add(ref, 0, 0, self.header_rot(ref, back), back=back)
        p1 = next(p for p in fp.Pads() if p.GetNumber() == '1').GetPosition()
        o = fp.GetPosition()
        fp.SetPosition(self.P(x + MM(o.x - p1.x), y + MM(o.y - p1.y)))
        return fp

    def tie(self, ref, pin, to_pin, width=0.25):
        """Locked stub from a pad to the nearest point of another pad of the same part and net, laid before
        autorouting (e.g. QFN TEST/GND pin -> exposed pad), so the router can't wall it in."""
        fp = self.FP[ref]
        a = next(p for p in fp.Pads() if p.GetNumber() == pin)
        q = next(p for p in fp.Pads() if p.GetNumber() == to_pin and p.IsOnLayer(pcbnew.F_Cu if not fp.IsFlipped() else pcbnew.B_Cu))
        c, qb = a.GetPosition(), q.GetBoundingBox()
        e = pcbnew.VECTOR2I(min(max(c.x, qb.GetLeft() + mm(0.3)), qb.GetRight() - mm(0.3)),
                            min(max(c.y, qb.GetTop() + mm(0.3)), qb.GetBottom() - mm(0.3)))
        t = pcbnew.PCB_TRACK(self.b)
        t.SetStart(c); t.SetEnd(e); t.SetWidth(mm(width)); t.SetNet(a.GetNet())
        t.SetLayer(pcbnew.B_Cu if fp.IsFlipped() else pcbnew.F_Cu); t.SetLocked(True)
        self.b.Add(t)

    def check_placed(self):
        missing = set(self.comps) - set(self.FP)
        if missing:
            raise SystemExit(f'unplaced: {sorted(missing)}')
        x = [r for r, fp in self.FP.items() if r not in self.overhang_ok and not self._inside(fp)]
        if x:
            raise SystemExit(f'off the board: {x}')

    def _inside(self, fp, tol=1.0):
        x0, y0, x1, y1 = self.bx(fp)
        return x0 > -tol and y0 > -tol and x1 < self.w + tol and y1 < self.l + tol

    def save(self, fill=True):
        self.check_placed()
        self.b.BuildConnectivity()
        pcbnew.SaveBoard(self.out, self.b)
        if fill:     # fill from a fresh load: in-session fills miss knock-outs around flipped THT pads
            b2 = pcbnew.LoadBoard(self.out)
            pcbnew.ZONE_FILLER(b2).Fill(b2.Zones())
            pcbnew.SaveBoard(self.out, b2)


# ---------------------------------------------------------------- routing
def _via_keepouts(b, margin=None):
    """DSN via_keepout rects (um, y up) around every SMD pad: pad bounding box grown by VIA_PAD_GAP."""
    m = (VIA_PAD_GAP if margin is None else margin) * 1000.0
    out = []
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            bb = p.GetBoundingBox()
            lay = 'F.Cu' if p.IsOnLayer(pcbnew.F_Cu) else 'B.Cu'
            x1, x2 = bb.GetLeft() / 1000.0 - m, bb.GetRight() / 1000.0 + m
            y1, y2 = -bb.GetBottom() / 1000.0 - m, -bb.GetTop() / 1000.0 + m
            out.append(f'    (via_keepout "" (rect {lay} {x1:.1f} {y1:.1f} {x2:.1f} {y2:.1f}))\n')
    return ''.join(out)


def route(pcb, passes=40, timeout=1800):
    """Freerouting, headless: DSN export -> route -> SES import -> save. Returns the router's last log lines."""
    b = pcbnew.LoadBoard(pcb)
    base = os.path.splitext(pcb)[0]
    dsn, ses = base + '.dsn', base + '.ses'
    if not pcbnew.ExportSpecctraDSN(b, dsn):
        raise SystemExit('DSN export failed')
    # KiCad's DSN has no control section, and Freerouting then drops vias straight into SMD pads (solder wicking,
    # JLC DFM "via in pad"): forbid it
    txt = open(dsn).read()
    if 'via_at_smd' not in txt:
        txt = txt.replace('(structure', '(structure\n    (control (via_at_smd off))', 1)
    # via_at_smd only stops vias ON a pad; Freerouting then parks same-net vias 0.005-0.03 mm off the pad edge
    # (clearance rules don't apply within a net). JLC DFM flags those ("pad spacing", "mask opening exposing
    # trace"), so every SMD pad gets a via keep-out of its box + VIA_PAD_GAP
    if 'via_keepout' not in txt:
        txt = txt.replace('    (via "', _via_keepouts(b) + '    (via "', 1)
    # Freerouting spaces vias by copper clearance only (0.15 mm -> drills 0.45 mm apart); ask for a via-to-via
    # copper gap that gives HOLE_GAP between 0.3 mm drills on 0.6 mm vias
    if os.environ.get('HW_VIA_VIA', '1') == '1' and '(type via_via)' not in txt:
        txt = txt.replace('(type smd_smd))', f'(type smd_smd))\n      (clearance {(HOLE_GAP - 0.3) * 1000:.0f} (type via_via))', 1)
    open(dsn, 'w').write(txt)
    # analytics off for every run (overrides only, the user's freerouting.json is left alone); optimizer off:
    # it spends minutes for ~1 % and the USB pairs get hand-tuned in KiCad anyway
    r = subprocess.run(['java', '-Djava.awt.headless=true', '-jar', FREEROUTING, '--gui.enabled=false',
                        '--usage_and_diagnostic_data.disable_analytics=true', '--profile.allow_telemetry=false',
                        '--profile.allow_contact=false', '--router.optimizer.enabled=false',
                        # otherwise the router infers via-in-pad from the board's own (thermal-grid) vias
                        '--router.autorouter.via_in_pad=false', '--router.autorouter.via_touching_pad=false',
                        f'--router.autorouter.max_passes={passes}', '-de', dsn, '-do', ses],
                       capture_output=True, text=True, timeout=timeout)
    if not os.path.exists(ses):
        raise SystemExit('freerouting produced no session:\n' + (r.stdout + r.stderr)[-3000:])
    b = pcbnew.LoadBoard(pcb)
    if not pcbnew.ImportSpecctraSES(b, ses):
        raise SystemExit('SES import failed')
    pcbnew.SaveBoard(pcb, b)
    for f in (dsn, ses):
        os.remove(f)
    return '\n'.join(l for l in (r.stdout + r.stderr).splitlines() if 'pass' in l.lower() or 'unrouted' in l.lower())[-1500:]


def add_gnd_pours(pcb, net='GND'):
    """GND pours on every copper layer of a saved (routed) board. 2-layer boards are routed without pours, so
    Freerouting routes GND as tracks and connectivity never depends on pour fragments; the pours go on after."""
    b = pcbnew.LoadBoard(pcb)
    bb = b.GetBoardEdgesBoundingBox()
    layers = [l for l in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu) if b.IsLayerEnabled(l)]
    for l in layers:
        z = pcbnew.ZONE(b)
        z.SetLayer(l)
        o = z.Outline(); o.NewOutline()
        for x, y in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()), (bb.GetRight(), bb.GetBottom()),
                     (bb.GetLeft(), bb.GetBottom())):
            o.Append(x, y)
        z.SetNet(b.FindNet(net))
        z.SetLocalClearance(mm(0.25)); z.SetMinThickness(mm(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetZoneName(f'GND_{pcbnew.LayerName(l).replace(".", "")}')
        b.Add(z)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(pcb, b)


# ---------------------------------------------------------------- post-route
VIA_PAD_GAP = 0.15                 # mm, via edge to any SMD pad, same net included
HOLE_GAP = 0.5                    # drill-to-drill minimum (KiCad hole_to_hole default, JLC via spacing)


def post_route(pcb, check_only=False, pitch=4.0):
    """Widen necked-down Power/Rail tracks, stitch the GND pours, refill, save; then report.
    check_only: report without modifying the file."""
    b = pcbnew.LoadBoard(pcb)
    gnd = b.FindNet('GND')
    out = []

    def fill():
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())

    def classes():
        return {str(n): ni.GetNetClassName() for n, ni in b.GetNetsByName().items()}

    def widen():
        CLR_W = mm(0.2)
        # 0.3 copper-to-edge + margin: the edge box includes the Edge.Cuts line width (a widened rail landed 0.286 mm
        # from the unit hub's top edge with -0.3)
        edge = b.GetBoardEdgesBoundingBox(); edge.Inflate(-mm(0.36))
        targets = {'Power': 0.8, 'Rail': 0.5}
        others = [(t, t.GetNetCode(), None) for t in b.GetTracks()]
        for fp in b.GetFootprints():
            others += [(p, p.GetNetCode(), 'pad') for p in fp.Pads()]
        changed = 0
        for t in list(b.GetTracks()):
            if t.GetClass() == 'PCB_VIA':
                continue
            cls = t.GetNet().GetNetClassName()
            if cls not in targets or MM(t.GetWidth()) >= targets[cls] - 0.01:
                continue
            layer, net, w0, best = t.GetLayer(), t.GetNetCode(), t.GetWidth(), None
            for wmm in [w for w in (0.8, 0.6, 0.5, 0.4, 0.3, 0.25) if w <= targets[cls] and mm(w) > w0]:
                t.SetWidth(mm(wmm))
                bb = t.GetBoundingBox()
                if not (edge.Contains(bb.GetOrigin()) and edge.Contains(bb.GetEnd())):
                    continue
                sh = t.GetEffectiveShape()
                bb.Inflate(CLR_W)
                hit = False
                for o, onet, kind in others:
                    if onet == net or o is t or not bb.Intersects(o.GetBoundingBox()):
                        continue
                    if kind == 'pad':
                        if not o.IsOnLayer(layer):
                            continue
                        osh = o.GetEffectiveShape(layer)
                    elif o.GetClass() == 'PCB_VIA':
                        osh = o.GetEffectiveShape(layer)
                    else:
                        if o.GetLayer() != layer:
                            continue
                        osh = o.GetEffectiveShape()
                    if sh.Collide(osh, CLR_W):
                        hit = True; break
                if not hit:
                    best = wmm; break
            t.SetWidth(mm(best) if best else w0)
            changed += bool(best)
        return changed

    def stitch():
        fill()
        VIA_D, CLR = 0.6, 0.25
        edge = b.GetBoardEdgesBoundingBox()
        keepouts = [z for z in b.Zones() if z.GetIsRuleArea()]
        blockers = []
        for t in b.GetTracks():
            if t.GetNetCode() != gnd.GetNetCode() or t.GetClass() == 'PCB_VIA':
                bb = t.GetBoundingBox()
                if t.GetClass() == 'PCB_VIA':
                    bb.Inflate(mm(0.2))
                blockers.append(bb)
        for fp in b.GetFootprints():
            for p in fp.Pads():
                # every pad blocks, GND SMD pads included: a via in an SMD pad wicks solder (JLC DFM "via in pad").
                # Deliberate thermal grids under exposed pads are placed by Board.via_grid, not here.
                blockers.append(p.GetBoundingBox())
            if fp.GetReference().startswith('H'):
                blockers.append(fp.GetBoundingBox())
        gz = {z.GetLayer(): z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetCode() == gnd.GetNetCode()
              and z.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu)}
        if len(gz) < 2:
            return 0
        r = mm(VIA_D / 2 + CLR)
        added = 0
        y = edge.GetTop() + mm(2.0)
        while y < edge.GetBottom() - mm(2.0):
            x = edge.GetLeft() + mm(2.0)
            while x < edge.GetRight() - mm(2.0):
                pt = pcbnew.VECTOR2I(x, y)
                # the whole via ring must sit in the pour (which already keeps the edge clearance): a centre-only
                # test let vias hang 0.3 mm past the pour beside board notches (carrier rev 0.5 mid-mount USB-A)
                ring = [pt] + [pcbnew.VECTOR2I(x + int(mm(VIA_D / 2) * dx), y + int(mm(VIA_D / 2) * dy))
                               for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (.71, .71), (.71, -.71), (-.71, .71), (-.71, -.71))]
                ok = all(z.HitTestFilledArea(l, q) for l, z in gz.items() for q in ring)
                ok = ok and not any(k.Outline().Contains(pt) for k in keepouts)
                if ok:
                    for bb in blockers:
                        if bb.GetLeft() - r < x < bb.GetRight() + r and bb.GetTop() - r < y < bb.GetBottom() + r:
                            ok = False; break
                if ok:
                    v = pcbnew.PCB_VIA(b)
                    v.SetPosition(pt); v.SetWidth(mm(VIA_D)); v.SetDrill(mm(0.3)); v.SetNet(gnd)
                    v.SetViaType(pcbnew.VIATYPE_THROUGH)
                    b.Add(v); added += 1
                    blockers.append(v.GetBoundingBox())
                x += mm(pitch)
            y += mm(pitch)
        fill()
        return added

    def hits(pt, r=mm(0.3 + 0.2), via=True):
        for t in b.GetTracks():
            if t.GetNetCode() != gnd.GetNetCode() and t.GetEffectiveShape(t.GetLayer() if t.GetClass() != 'PCB_VIA'
                                                                           else pcbnew.F_Cu).Collide(pt, r):
                return True
            if via and t.GetClass() == 'PCB_VIA' and (t.GetPosition() - pt).EuclideanNorm() < mm(0.6 + 0.5):
                return True              # hole-to-hole
        for fp in b.GetFootprints():
            for p in fp.Pads():
                if p.GetNetCode() == gnd.GetNetCode() and p.GetDrillSize().x == 0 and not via:
                    continue             # a GND track may run onto a GND pad; a via may not sit in one
                for l in (pcbnew.F_Cu, pcbnew.B_Cu):
                    if p.IsOnLayer(l) and p.GetEffectiveShape(l).Collide(pt, r):
                        return True
        return False

    def gnd_components():
        return _gnd_components(b, gnd)

    def islands():
        """Join every GND pour fragment group to the main group: a via where a stray fragment overlaps main-group
        copper on another layer; failing that, fan out the fragment's SMD pads."""
        fill()
        added = 0
        for _ in range(8):
            frags, root = gnd_components()
            if not frags:
                return added
            sizes = {}
            for k, r_ in enumerate(root):
                l, P, i = frags[k]
                sizes[r_] = sizes.get(r_, 0) + P.Outline(i).Area()
            main = max(sizes, key=sizes.get)
            groups = {}
            for k in range(len(frags)):
                if root[k] != main:
                    groups.setdefault(root[k], []).append(k)
            if not groups:
                return added
            for r_, ks in groups.items():
                ks.sort(key=lambda k: -frags[k][1].Outline(frags[k][2]).Area())
                ok = False
                for k in ks:
                    l, P, i = frags[k]
                    bb = P.Outline(i).BBox()
                    step = mm(0.25)
                    y = bb.GetTop()
                    while y <= bb.GetBottom() and not ok:
                        x = bb.GetLeft()
                        while x <= bb.GetRight() and not ok:
                            pt = pcbnew.VECTOR2I(x, y)
                            ring = [pcbnew.VECTOR2I(x + dx, y + dy) for dx in (-mm(0.3), 0, mm(0.3)) for dy in (-mm(0.3), 0, mm(0.3))]
                            if all(P.Contains(q, i) for q in ring):
                                # any GND copper of another group on another layer: each via merges two groups
                                other = [m for m in range(len(frags)) if root[m] != r_ and frags[m][0] != l
                                         and all(frags[m][1].Contains(q, frags[m][2]) for q in ring)]
                                if other and not hits(pt):
                                    v = pcbnew.PCB_VIA(b)
                                    v.SetPosition(pt); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(gnd)
                                    v.SetViaType(pcbnew.VIATYPE_THROUGH)
                                    b.Add(v); added += 1; ok = True
                            x += step
                        y += step
                    if ok:
                        break
                if not ok:
                    for k in ks:
                        added += fanout(frags[k][1], frags[k][2], frags[k][0], [])
            fill()
        return added

    def fanout(polys, i, layer, vias):
        """Fragment too small for a via: give each GND SMD pad in it a short track to a new via."""
        import math
        n = 0
        for fp in b.GetFootprints():
            for p in fp.Pads():
                if p.GetNetCode() != gnd.GetNetCode() or p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH \
                        or not p.IsOnLayer(layer):
                    continue
                pb = p.GetBoundingBox(); pb.Inflate(mm(0.05))
                probe = [pcbnew.VECTOR2I(int(pb.GetLeft() + pb.GetWidth() * fx), int(pb.GetTop() + pb.GetHeight() * fy))
                         for fx in (0, 0.5, 1) for fy in (0, 0.5, 1)]
                if not any(polys.Contains(q, i) for q in probe):
                    continue
                c = p.GetPosition()
                # first choice: a straight track to another GND pad of the same part (QFN pin -> exposed pad)
                mates = sorted([q for q in fp.Pads() if q.GetNumber() != p.GetNumber() and q.GetNetCode() == gnd.GetNetCode()
                                and q.IsOnLayer(layer)], key=lambda q: (q.GetPosition() - c).EuclideanNorm())
                linked = False
                for q in mates[:2]:
                    qb = q.GetBoundingBox()      # aim at the nearest point of the mate pad, not its centre
                    e = pcbnew.VECTOR2I(min(max(c.x, qb.GetLeft() + mm(0.2)), qb.GetRight() - mm(0.2)),
                                        min(max(c.y, qb.GetTop() + mm(0.2)), qb.GetBottom() - mm(0.2)))
                    steps = [pcbnew.VECTOR2I(int(c.x + (e.x - c.x) * f), int(c.y + (e.y - c.y) * f))
                             for f in (0.15, 0.3, 0.45, 0.6, 0.75, 0.9)]
                    if any(hits(s_, mm(0.1 + 0.15), via=False) for s_ in steps):
                        continue
                    t = pcbnew.PCB_TRACK(b)
                    t.SetStart(c); t.SetEnd(e); t.SetWidth(mm(0.2)); t.SetLayer(layer); t.SetNet(gnd)
                    b.Add(t); n += 1; linked = True
                    break
                if linked:
                    continue
                for rad in (0.9, 1.2, 1.5, 1.8, 2.1, 2.4, 2.7, 3.0):
                    for k in range(24):
                        a = 2 * math.pi * k / 24
                        pt = pcbnew.VECTOR2I(int(c.x + mm(rad) * math.cos(a)), int(c.y + mm(rad) * math.sin(a)))
                        steps = [pcbnew.VECTOR2I(int(c.x + (pt.x - c.x) * f), int(c.y + (pt.y - c.y) * f))
                                 for f in (0.35, 0.5, 0.65, 0.8)]
                        if hits(pt) or any(hits(q, mm(0.1 + 0.2), via=False) for q in steps):
                            continue
                        t = pcbnew.PCB_TRACK(b)
                        t.SetStart(c); t.SetEnd(pt); t.SetWidth(mm(0.2)); t.SetLayer(layer); t.SetNet(gnd)
                        b.Add(t)
                        v = pcbnew.PCB_VIA(b)
                        v.SetPosition(pt); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(gnd)
                        v.SetViaType(pcbnew.VIATYPE_THROUGH)
                        b.Add(v); vias.append(pt); n += 1
                        break
                    else:
                        continue
                    break
        return n

    def via_gap():
        """Freerouting parks vias 0.01-0.03 mm from their own SMD pad (legal in KiCad, JLC DFM "pad spacing" and
        "mask opening exposing trace"). Push each such via straight away from the pad until the gap is VIA_PAD_GAP,
        dragging its track ends along; keep the move only if the via and the dragged tracks clear every other-net
        item by the board clearance and every SMD pad by VIA_PAD_GAP. Freerouting also packs vias by copper
        clearance only, which can leave drills < 0.5 mm apart (KiCad hole_to_hole, JLC minimum): those are pushed
        straight away from the nearest such via the same way."""
        import math
        clr = b.GetDesignSettings().m_MinClearance
        gap = mm(VIA_PAD_GAP)
        smd = [p for f in b.GetFootprints() for p in f.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
        allpads = [p for f in b.GetFootprints() for p in f.Pads()]
        moved, stuck = 0, []

        def hole_gap(a, pos, o):
            return (o.GetPosition() - pos).EuclideanNorm() - (a.GetDrillValue() + o.GetDrillValue()) / 2

        vias = [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
        for v in [t for t in vias if not t.IsLocked()]:
            vs = v.GetEffectiveShape(pcbnew.F_Cu)
            near = [p for p in smd if p.GetEffectiveShape(pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu)
                    .Collide(vs, gap - 1)]
            close = [o for o in vias if o is not v and o.m_Uuid.AsString() != v.m_Uuid.AsString()
                     and hole_gap(v, v.GetPosition(), o) < mm(HOLE_GAP)]
            if not near and not close:
                continue
            if near:
                p0 = min(near, key=lambda p: (p.GetPosition() - v.GetPosition()).EuclideanNorm())
                label = f'{p0.GetParentFootprint().GetReference()}.{p0.GetNumber()}'
            else:
                p0 = min(close, key=lambda o: (o.GetPosition() - v.GetPosition()).EuclideanNorm())
                label = f'via {p0.GetNetname()}/{v.GetNetname()}'
            old = v.GetPosition()
            d = old - p0.GetPosition()
            n = math.hypot(d.x, d.y) or 1.0
            ends = [(t, t.GetStart() == old) for t in b.GetTracks()
                    if t.GetClass() != 'PCB_VIA' and t.GetNetCode() == v.GetNetCode() and old in (t.GetStart(), t.GetEnd())]
            ok = False
            ux, uy = d.x / n, d.y / n
            angs = (0, 45, -45, 90, -90) if near else (0, 45, -45, 90, -90, 135, -135, 180)
            cands = [(step, ang) for step in (0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.8) for ang in angs]
            for step, ang in cands:
                ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
                dx, dy = ux * ca - uy * sa, ux * sa + uy * ca
                new = pcbnew.VECTOR2I(int(old.x + dx * mm(step)), int(old.y + dy * mm(step)))
                v.SetPosition(new)
                for t, st in ends:
                    t.SetStart(new) if st else t.SetEnd(new)
                vs = v.GetEffectiveShape(pcbnew.F_Cu)
                bad = any(p.GetEffectiveShape(pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu).Collide(vs, gap - 1)
                          for p in smd)
                movers = [v] + [t for t, _ in ends]
                for m in movers:
                    if bad:
                        break
                    for l in ((pcbnew.F_Cu, pcbnew.B_Cu) if m is v else (m.GetLayer(),)):
                        ms = m.GetEffectiveShape(l)
                        if any(o.GetNetCode() != m.GetNetCode() and o.IsOnLayer(l) and o.GetEffectiveShape(l).Collide(
                                   ms, max(clr, m.GetOwnClearance(l), o.GetOwnClearance(l)) - 1)
                               for o in list(b.GetTracks()) + allpads):
                            bad = True; break
                        if m is v and any(o.m_Uuid.AsString() != v.m_Uuid.AsString() and
                                          hole_gap(v, new, o) < mm(HOLE_GAP + 0.05) for o in vias):
                            bad = True; break     # hole-to-hole
                if not bad:
                    ok = True; break
            if ok:
                moved += 1
            else:
                v.SetPosition(old)
                for t, st in ends:
                    t.SetStart(old) if st else t.SetEnd(old)
                stuck.append(label)
        return moved, stuck

    def min_width():
        """Freerouting necks tracks below the board minimum to squeeze past fine-pitch pads: restore the minimum."""
        wmin, n = b.GetDesignSettings().m_TrackMinWidth, 0
        for t in b.GetTracks():
            if t.GetClass() != 'PCB_VIA' and t.GetWidth() < wmin:
                t.SetWidth(wmin); n += 1
        return n

    def edge_vias():
        """Freerouting keeps only its default clearance (0.2 mm) from the outline: pull any via whose copper is
        within 0.3 mm of the board edge straight inward, dragging the ends of its tracks along. Board edge = the
        outline's bounding box (rectangular boards)."""
        e = b.GetBoardEdgesBoundingBox()
        lw = mm(0.05)                              # Edge.Cuts line half-width margin
        lo_x, lo_y = e.GetLeft() + lw + mm(0.3), e.GetTop() + lw + mm(0.3)
        hi_x, hi_y = e.GetRight() - lw - mm(0.3), e.GetBottom() - lw - mm(0.3)
        n = 0
        for v in [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']:
            p, r = v.GetPosition(), v.GetWidth(pcbnew.F_Cu) // 2
            nx = min(max(p.x, lo_x + r), hi_x - r)
            ny = min(max(p.y, lo_y + r), hi_y - r)
            if (nx, ny) == (p.x, p.y):
                continue
            q = pcbnew.VECTOR2I(nx, ny)
            for t in b.GetTracks():
                if t.GetClass() == 'PCB_VIA' or t.GetNetCode() != v.GetNetCode():
                    continue
                if t.GetStart() == p:
                    t.SetStart(q)
                if t.GetEnd() == p:
                    t.SetEnd(q)
            v.SetPosition(q)
            n += 1
        return n

    if not check_only:
        out.append(f'vias pulled in from the board edge: {edge_vias()}')
        out.append(f'necked tracks restored to minimum width: {min_width()}')
        out.append(f'thin power segments widened: {widen()}')
        out.append(f'stitching vias added: {stitch()}')
        out.append(f'island vias added: {islands()}')
        vs_ = [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
        close0 = sum(1 for i, x in enumerate(vs_) for y in vs_[i + 1:] if (x.GetPosition() - y.GetPosition()).EuclideanNorm()
                     - (x.GetDrillValue() + y.GetDrillValue()) / 2 < mm(HOLE_GAP))
        out.append(f'via pairs with drills < {HOLE_GAP} mm apart, as routed: {close0}')
        moved, stuck = via_gap()
        for _ in range(3):                 # a moved via can unblock its neighbours: retry the stuck ones
            if not stuck:
                break
            m2, stuck = via_gap()
            moved += m2
        fill()                             # pours around the moved vias
        out.append(f'vias nudged off SMD pads (< {VIA_PAD_GAP} mm) / apart (drills < {HOLE_GAP} mm): {moved}' + (f', still close: {stuck}' if stuck else ''))
        pcbnew.SaveBoard(pcb, b)
    bad = pad_vias(b)
    out.append(f'vias in SMD pads: {len(bad)}' + (f'  {bad}' if bad else ''))
    out += usb_skew(b)
    return '\n'.join(out)


def mask_grazes(pcb, tol=0.05):
    """Same-net tracks that run past a pad (not ending on it) with their edge < tol mm from the pad copper, and
    other-net tracks closer than that to a pad's mask opening. JLC DFM reports both as "solder mask opening
    exposing trace" (danger at ~0.02 mm, e.g. unit_hub Q1 pad 1 on 2026-12-10): a track that leaves its pad
    diagonally then runs along the pad edge. Fix by exiting the pad's end before turning. Returns a list of
    (gap_mm, ref, pad, net) and prints nothing."""
    b = pcbnew.LoadBoard(pcb) if isinstance(pcb, str) else pcb
    iu = pcbnew.FromMM
    def gap(sa, sb, hi=0.5):
        if sa.Collide(sb, 0):
            return -1.0
        if not sa.Collide(sb, iu(hi)):
            return hi
        lo, h = 0.0, hi
        for _ in range(14):
            m = (lo + h) / 2
            if sa.Collide(sb, iu(m)):
                h = m
            else:
                lo = m
        return h
    tracks = [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK']
    out = []
    for f in b.GetFootprints():
        for p in f.Pads():
            for lay, mlay in ((pcbnew.F_Cu, pcbnew.F_Mask), (pcbnew.B_Cu, pcbnew.B_Mask)):
                if not p.IsOnLayer(mlay):
                    continue
                try:
                    m = MM(p.GetSolderMaskExpansion(mlay))
                except TypeError:
                    m = MM(p.GetSolderMaskExpansion())
                ps = p.GetEffectiveShape(lay)
                for t in tracks:
                    if t.GetLayer() != lay:
                        continue
                    g = gap(ps, t.GetEffectiveShape())
                    if g >= m + tol or (g < 0 and t.GetNetname() == p.GetNetname()):
                        continue
                    out.append((round(g - m, 3), f.GetReference(), p.GetNumber(), p.GetNetname()))
    return sorted(set(out))


def pad_vias(b):
    """Unlocked vias touching an SMD pad (Board.via_grid's thermal vias are locked, so they're allowed)."""
    smd = [(f.GetReference(), p) for f in b.GetFootprints() for p in f.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    out = []
    for v in b.GetTracks():
        if v.GetClass() == 'PCB_VIA' and not v.IsLocked():
            out += [f'{r}.{p.GetNumber()}' for r, p in smd if p.HitTest(v.GetPosition(), v.GetWidth(pcbnew.F_Cu) // 2)]
    return out


def usb_skew(b):
    lens = collections.Counter()
    for t in b.GetTracks():
        if t.GetClass() != 'PCB_VIA':
            lens[str(t.GetNetname()).lstrip('/')] += MM(t.GetLength())
    out = []
    for n in sorted(lens):
        if n.endswith('_DP') and n[:-3] + '_DN' in lens:
            m = n[:-3] + '_DN'
            sk = abs(lens[n] - lens[m])
            out.append(f'   USB {n[:-3]:6s} {lens[n]:5.1f} / {lens[m]:5.1f} mm  skew {sk:4.1f}' + ('  <-- tune' if sk > 1.25 else ''))
    return (['USB pairs (length DP / DN, skew; HS wants < 1.25 mm):'] + out) if out else []


def drc(pcb, parity=True):
    """kicad-cli DRC -> {'errors': {type: n}, 'warnings': {...}, 'unconnected': n, 'parity': n}."""
    path = os.path.join(tempfile.gettempdir(), os.path.basename(pcb) + '.drc.json')
    cmd = ['kicad-cli', 'pcb', 'drc', '--format', 'json', '--severity-all', '-o', path, pcb]
    if parity:
        cmd.insert(3, '--schematic-parity')
    subprocess.run(cmd, capture_output=True)
    d = json.load(open(path))
    res = {'errors': collections.Counter(), 'warnings': collections.Counter()}
    for v in d.get('violations', []):
        res['errors' if v['severity'] == 'error' else 'warnings'][v['type']] += 1
    res['unconnected'] = len(d.get('unconnected_items', []))
    res['parity'] = len(d.get('schematic_parity', []))
    res['raw'] = d
    return res


def drc_summary(res):
    return (f"DRC errors {dict(res['errors'])} | warnings {dict(res['warnings'])} | unconnected {res['unconnected']}"
            f" | parity {res['parity']}")


def mating(host_pcb, host_ref, mod_pcb, mod_ref, mod_origin):
    """[] if every module header pad sits on the host socket pad with the same number, the module board's
    top-left corner being at mod_origin (mm, host frame); else the problems."""
    hb, mb = pcbnew.LoadBoard(host_pcb), pcbnew.LoadBoard(mod_pcb)
    s = {p.GetNumber(): p.GetPosition() for p in hb.FindFootprintByReference(host_ref).Pads()}
    mf = mb.FindFootprintByReference(mod_ref)
    m = {p.GetNumber(): p.GetPosition() for p in mf.Pads()}
    ox, oy = mm(mod_origin[0]), mm(mod_origin[1])
    bad = [n for n in s if n not in m or abs(m[n].x + ox - s[n].x) > mm(0.01) or abs(m[n].y + oy - s[n].y) > mm(0.01)]
    if not mf.IsFlipped():
        bad.append(f'{mod_ref} not on the back')
    if hb.FindFootprintByReference(host_ref).IsFlipped():
        bad.append(f'{host_ref} not on the front')
    return bad


def _gnd_components(b, gnd):
    """Union-find over GND copper: pour fragments on every layer, joined by through vias, PTH pads and GND
    tracks (and SMD pads touching a fragment). Returns (fragments, root_of) with fragments = [(zone, layer, i)]."""
    frags = []
    for z in b.Zones():
        if z.GetIsRuleArea() or z.GetNetCode() != gnd.GetNetCode():
            continue
        polys = z.GetFilledPolysList(z.GetLayer())
        for i in range(polys.OutlineCount()):
            frags.append((z.GetLayer(), polys, i))
    parent = list(range(len(frags)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a

    def union(ids):
        ids = [find(a) for a in ids]
        for a in ids[1:]:
            parent[a] = ids[0]

    def at(pt, layers):
        return [k for k, (l, P, i) in enumerate(frags) if l in layers and P.Contains(pt, i)]
    copper = [l for l in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu) if b.IsLayerEnabled(l)]
    for t in b.GetTracks():
        if t.GetNetCode() != gnd.GetNetCode():
            continue
        if t.GetClass() == 'PCB_VIA':
            union(at(t.GetPosition(), copper))
        else:
            union(at(t.GetStart(), [t.GetLayer()]) + at(t.GetEnd(), [t.GetLayer()]))
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetNetCode() != gnd.GetNetCode():
                continue
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                union(at(p.GetPosition(), copper))
    # GND tracks joined end to end (a track run between two fragments)
    segs = [t for t in b.GetTracks() if t.GetNetCode() == gnd.GetNetCode() and t.GetClass() != 'PCB_VIA']
    for _ in range(3):
        for t in segs:
            ends = []
            for u in segs:
                if u.GetLayer() == t.GetLayer() and (u.GetStart() in (t.GetStart(), t.GetEnd()) or u.GetEnd() in (t.GetStart(), t.GetEnd())):
                    ends += at(u.GetStart(), [u.GetLayer()]) + at(u.GetEnd(), [u.GetLayer()])
            union(ends)
    return frags, [find(k) for k in range(len(frags))]

