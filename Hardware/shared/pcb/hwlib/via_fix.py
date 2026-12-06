"""Clear vias closer than VIA_PAD_GAP to an SMD pad on an existing, routed board, without re-routing the rest.

    /usr/bin/python3 shared/pcb/hwlib/via_fix.py <board>.kicad_pcb

For boards that were hand-edited or hand-fixed after generation (carrier, hub module), where a full regenerate
would throw the work away. New generator runs don't need it: route() keeps vias off pads with via keep-outs.

1. GND vias that are too close are deleted with their stubs; any other net that owns one is ripped up whole.
2. route(): Freerouting reconnects just those (the rest of the wiring is fixed), with the pad keep-outs.
3. post_route() as for a generated board.
4. Duplicate segments from the SES re-import are removed (a segment lying on a same-net, same-layer, at least as
   wide segment); they read as dangling tracks and inflate USB lengths.
5. A GND via is added to any F.Cu GND pour fragment left without one.
New hole-to-hole warnings from router GND vias are not fixed here: check the DRC summary it prints.
Close the board in KiCad first.
"""
import sys
import pcbnew
import pcbgen

mm = pcbnew.FromMM


def close_vias(b):
    gap = mm(pcbgen.VIA_PAD_GAP)
    smd = [p for f in b.GetFootprints() for p in f.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    out = []
    for v in b.GetTracks():
        if v.GetClass() != 'PCB_VIA' or v.IsLocked():
            continue
        vs = v.GetEffectiveShape(pcbnew.F_Cu)
        if any(p.GetEffectiveShape(pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu).Collide(vs, gap - 1)
               for p in smd):
            out.append(v)
    return out


def rip(pcb):
    b = pcbnew.LoadBoard(pcb)
    kill, nets = {}, set()
    close = close_vias(b)
    for v in close:
        if v.GetNetname() == 'GND':
            kill[v.m_Uuid.AsString()] = v
            pos = v.GetPosition()
            for t in b.GetTracks():
                if t.GetClass() == 'PCB_TRACK' and t.GetNetCode() == v.GetNetCode() and pos in (t.GetStart(), t.GetEnd()):
                    kill[t.m_Uuid.AsString()] = t
        else:
            nets.add(v.GetNetname())
    for t in list(b.GetTracks()):
        if t.m_Uuid.AsString() in kill or (t.GetNetname() in nets and not t.IsLocked()):
            b.Remove(t)
    if close:
        pcbnew.SaveBoard(pcb, b)
    return len(close), sorted(nets)


def _on(p, s, tol=mm(0.002)):
    a, c = s.GetStart(), s.GetEnd()
    d = c - a
    L2 = d.x * d.x + d.y * d.y
    if L2 == 0:
        return (p - a).EuclideanNorm() <= tol
    t = ((p.x - a.x) * d.x + (p.y - a.y) * d.y) / L2
    e = tol / L2 ** 0.5
    if t < -e or t > 1 + e:
        return False
    return (p - pcbnew.VECTOR2I(int(a.x + t * d.x), int(a.y + t * d.y))).EuclideanNorm() <= tol


def dedupe(pcb):
    b = pcbnew.LoadBoard(pcb)
    segs = [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK']
    gone = set()
    for s in sorted(segs, key=lambda t: t.GetLength()):
        for o in segs:
            if (o is s or o.m_Uuid.AsString() in gone or o.GetNetCode() != s.GetNetCode()
                    or o.GetLayer() != s.GetLayer() or o.GetWidth() < s.GetWidth()):
                continue
            if o.GetLength() >= s.GetLength() and _on(s.GetStart(), o) and _on(s.GetEnd(), o):
                gone.add(s.m_Uuid.AsString())
                break
    for t in list(b.GetTracks()):
        if t.m_Uuid.AsString() in gone:
            b.Remove(t)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(pcb, b)
    return len(gone)


def stitch_fragments(pcb):
    b = pcbnew.LoadBoard(pcb)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    gnd = b.FindNet('GND')
    zs = [z for z in b.Zones() if z.GetNetCode() == gnd.GetNetCode() and z.IsOnLayer(pcbnew.F_Cu)]
    if not zs:
        return 0
    clr = b.GetDesignSettings().m_MinClearance
    pads = [p for f in b.GetFootprints() for p in f.Pads()]
    tht = [p.GetPosition() for p in pads if p.GetNetCode() == gnd.GetNetCode() and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    layers = [l for l in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu) if b.IsLayerEnabled(l)]
    added = 0
    fp = zs[0].GetFilledPolysList(pcbnew.F_Cu)
    for i in range(fp.OutlineCount()):
        o = fp.Outline(i)
        vias = [t.GetPosition() for t in b.GetTracks() if t.GetClass() == 'PCB_VIA' and t.GetNetCode() == gnd.GetNetCode()]
        if any(o.PointInside(v) for v in vias + tht):
            continue
        bb = o.BBox()
        done = False
        for yy in range(bb.GetTop(), bb.GetBottom(), mm(0.05)):
            for xx in range(bb.GetLeft(), bb.GetRight(), mm(0.05)):
                pt = pcbnew.VECTOR2I(xx, yy)
                if not o.PointInside(pt):
                    continue
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(pt); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(gnd)
                if not _blocked(b, v, pt, layers, pads, gnd, clr):
                    b.Add(v)
                    added += 1
                    done = True
                    break
            if done:
                break
        if not done:
            print(f'GND pour fragment near ({pcbnew.ToMM(bb.GetX()):.1f}, {pcbnew.ToMM(bb.GetY()):.1f}) mm: no room for a via')
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(pcb, b)
    return added


def _blocked(b, v, pt, layers, pads, gnd, clr):
    for l in layers:
        vs = v.GetEffectiveShape(l)
        for o in list(b.GetTracks()) + pads:
            if not o.IsOnLayer(l):
                continue
            same = o.GetNetCode() == gnd.GetNetCode()
            if o.GetClass() == 'PAD' and o.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                if o.GetEffectiveShape(l).Collide(vs, mm(pcbgen.VIA_PAD_GAP) if same else max(clr, o.GetOwnClearance(l))):
                    return True
            elif not same and o.GetEffectiveShape(l).Collide(vs, max(clr, o.GetOwnClearance(l))):
                return True
            elif o.GetClass() == 'PCB_VIA' and (o.GetPosition() - pt).EuclideanNorm() < mm(0.85):
                return True
            elif o.GetClass() == 'PAD' and o.GetDrillSizeX() and (o.GetPosition() - pt).EuclideanNorm() < mm(0.3) + o.GetDrillSizeX() / 2 + mm(0.25):
                return True
    return False


def main(pcb):
    n, nets = rip(pcb)
    print(f'vias < {pcbgen.VIA_PAD_GAP} mm from SMD pads: {n}' + (f'; nets ripped up: {", ".join(nets)}' if nets else ''))
    if not n:
        return 0
    print(pcbgen.route(pcb, passes=20))
    print(pcbgen.post_route(pcb))
    print('duplicate segments removed:', dedupe(pcb))
    print('GND vias added to orphan pour fragments:', stitch_fragments(pcb))
    b = pcbnew.LoadBoard(pcb)
    print('vias still too close:', len(close_vias(b)))
    print(pcbgen.drc_summary(pcbgen.drc(pcb)))
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
