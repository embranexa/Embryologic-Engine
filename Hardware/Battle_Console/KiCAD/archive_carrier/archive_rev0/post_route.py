"""After autorouting: widen necked-down power tracks, stitch the GND layers, refill, and check the routing.

    /usr/bin/python3 tools/post_route.py carrier.kicad_pcb            # stitch + refill + save + report
    /usr/bin/python3 tools/post_route.py carrier.kicad_pcb --check    # report only, file untouched

Close the board in KiCad first, or it will overwrite this on its next save.
"""
import sys, collections, subprocess, tempfile, os, re
import pcbnew

PCB = sys.argv[1]
CHECK_ONLY = '--check' in sys.argv
mm, MM = pcbnew.FromMM, pcbnew.ToMM
MIN_W = {'Power': 0.79, 'Rail': 0.49, 'USB': 0.19}
VIA_D, VIA_DRILL, CLR, PITCH = 0.6, 0.3, 0.25, 4.0

b = pcbnew.LoadBoard(PCB)
gnd = b.FindNet('GND')

def fill():
    for z in b.Zones():
        if not z.GetIsRuleArea():
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())

def stitch():
    fill()
    edge = b.GetBoardEdgesBoundingBox()
    keepouts = [z for z in b.Zones() if z.GetIsRuleArea()]
    blockers = []
    for t in b.GetTracks():
        if t.GetNetCode() != gnd.GetNetCode() or t.GetClass() == 'PCB_VIA':   # any via: keep hole-to-hole
            bb = t.GetBoundingBox()
            if t.GetClass() == 'PCB_VIA':
                bb.Inflate(mm(0.2))
            blockers.append(bb)
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if (p.GetNetCode() != gnd.GetNetCode() or p.GetDrillSize().x > 0
                    or p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH):
                blockers.append(p.GetBoundingBox())
        if fp.GetReference().startswith('H'):
            blockers.append(fp.GetBoundingBox())
    gz = {z.GetLayer(): z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetCode() == gnd.GetNetCode()
          and z.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu)}
    r = mm(VIA_D / 2 + CLR)
    added = 0
    y = edge.GetTop() + mm(2.0)
    while y < edge.GetBottom() - mm(2.0):
        x = edge.GetLeft() + mm(2.0)
        while x < edge.GetRight() - mm(2.0):
            pt = pcbnew.VECTOR2I(x, y)
            ok = all(z.HitTestFilledArea(l, pt) for l, z in gz.items())
            ok = ok and not any(k.Outline().Contains(pt) for k in keepouts)
            if ok:
                for bb in blockers:
                    if bb.GetLeft() - r < x < bb.GetRight() + r and bb.GetTop() - r < y < bb.GetBottom() + r:
                        ok = False; break
            if ok:
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(pt); v.SetWidth(mm(VIA_D)); v.SetDrill(mm(VIA_DRILL)); v.SetNet(gnd)
                v.SetViaType(pcbnew.VIATYPE_THROUGH)
                b.Add(v); added += 1
                blockers.append(v.GetBoundingBox())
            x += mm(PITCH)
        y += mm(PITCH)
    fill()
    return added

def widen():
    """Autorouters neck power tracks down to the minimum width. Widen each thin Power/Rail segment to the
    widest of (class width .. 0.25 mm) that still clears every other-net copper item by CLR_W."""
    CLR_W = mm(0.2)
    edge = b.GetBoardEdgesBoundingBox(); edge.Inflate(-mm(0.3))
    targets = {'Power': 0.8, 'Rail': 0.5}
    others = []
    for t in b.GetTracks():
        others.append((t, t.GetNetCode(), None))
    for fp in b.GetFootprints():
        for p in fp.Pads():
            others.append((p, p.GetNetCode(), 'pad'))
    changed = 0
    for t in list(b.GetTracks()):
        if t.GetClass() == 'PCB_VIA':
            continue
        cls = t.GetNet().GetNetClassName()
        if cls not in targets or MM(t.GetWidth()) >= targets[cls] - 0.01:
            continue
        layer, net, w0 = t.GetLayer(), t.GetNetCode(), t.GetWidth()
        best = None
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

def report():
    w = collections.defaultdict(collections.Counter); lens = collections.Counter()
    vias = collections.Counter(); inner = collections.Counter()
    for t in b.GetTracks():
        n = str(t.GetNetname())
        if t.GetClass() == 'PCB_VIA':
            vias[n] += 1; continue
        if pcbnew.LayerName(t.GetLayer()).startswith('In'): inner[n] += 1
        w[n][round(MM(t.GetWidth()), 2)] += MM(t.GetLength()); lens[n] += MM(t.GetLength())
    print(f"tracks on inner layers: {dict(inner) or 'none'}")
    narrow = []
    for n, ni in b.GetNetsByName().items():
        n, c = str(n), ni.GetNetClassName()
        if c in MIN_W:
            thin = sum(l for wd, l in w[n].items() if wd < MIN_W[c])
            if thin > 1.0: narrow.append(f"{n} ({c}): {thin:.0f} mm below {MIN_W[c] + 0.01:.1f} mm")
    print('narrow class tracks:', '; '.join(narrow) or 'none')
    print('USB pairs (length mm, skew; USB 2.0 HS wants skew < ~1.25 mm):')
    for n in sorted(lens):
        if n.endswith('_DP'):
            m = n[:-3] + '_DN'
            flag = '  <-- tune' if abs(lens[n] - lens[m]) > 1.25 else ''
            print(f"   {n[1:-3]:5s} {lens[n]:5.1f} / {lens[m]:5.1f}  skew {abs(lens[n] - lens[m]):4.1f}{flag}")
    print('GND vias:', vias['GND'])
    out = os.path.join(tempfile.gettempdir(), 'carrier_post_route_drc.rpt')
    tmp = PCB if not CHECK_ONLY else PCB
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--schematic-parity', '-o', out, tmp], capture_output=True)
    txt = open(out).read()
    counts = collections.Counter(re.findall(r'^\[(\w+)\]', txt, re.M))
    print('DRC:', dict(counts), '|', ' '.join(re.findall(r'Found (\d+ [\w ]+?) \*\*', txt)))

if not CHECK_ONLY:
    print('thin power segments widened:', widen())
    print('stitching vias added:', stitch())
    pcbnew.SaveBoard(PCB, b)
report()
