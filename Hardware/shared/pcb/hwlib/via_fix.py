"""Clear vias closer than VIA_PAD_GAP to an SMD pad on an existing, routed board, without re-routing the rest.

    /usr/bin/python3 shared/pcb/hwlib/via_fix.py <board>.kicad_pcb

For boards that were hand-edited or hand-fixed after generation (carrier, hub module), where a full regenerate
would throw the work away. New generator runs don't need it: route() keeps vias off pads with via keep-outs.

1. GND vias that are too close are deleted with their stubs; any other net that owns one is ripped up whole.
2. route(): Freerouting reconnects just those (the rest of the wiring is fixed), with the pad keep-outs.
3. post_route() as for a generated board.
4. Duplicate segments from the SES re-import are removed (a segment lying on a same-net, same-layer, at least as
   wide segment); they read as dangling tracks and inflate USB lengths.
5. A GND via is added to any F.Cu GND pour fragment left without one; an SMD GND pad whose fragment has no room
   for one gets a via just outside it and a short track (fanout_pads).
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


def fanout_pads(pcb, reach=2.5, width=0.25):
    """SMD GND pads whose pour fragment has no via (boxed in by tracks, too small for one inside): a via at the
    nearest clear spot within reach mm, joined by a straight or L-shaped track that clears every other net."""
    b = pcbnew.LoadBoard(pcb)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    gnd = b.FindNet('GND')
    g = gnd.GetNetCode()
    clr = b.GetDesignSettings().m_MinClearance
    pads = [p for f in b.GetFootprints() for p in f.Pads()]
    layers = [l for l in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu) if b.IsLayerEnabled(l)]
    tht = [p.GetPosition() for p in pads if p.GetNetCode() == g and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    orphans = []
    for z in b.Zones():
        if z.GetNetCode() != g or not z.IsOnLayer(pcbnew.F_Cu):
            continue
        fp = z.GetFilledPolysList(pcbnew.F_Cu)
        vias = [t.GetPosition() for t in b.GetTracks() if t.GetClass() == 'PCB_VIA' and t.GetNetCode() == g]
        for i in range(fp.OutlineCount()):
            o = fp.Outline(i)
            if not any(o.PointInside(v) for v in vias + tht):
                orphans += [p for p in pads if p.GetNetCode() == g and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD
                            and p.IsOnLayer(pcbnew.F_Cu) and o.PointInside(p.GetPosition())]
    done, failed = [], []
    for pad in orphans:
        c = pad.GetPosition()
        cands = sorted(((dx, dy) for dx in range(-int(reach * 10), int(reach * 10) + 1)
                        for dy in range(-int(reach * 10), int(reach * 10) + 1)
                        if 0.5 <= (dx * dx + dy * dy) ** 0.5 / 10 <= reach), key=lambda d: d[0] ** 2 + d[1] ** 2)
        ok = False
        for dx, dy in cands:
            pt = pcbnew.VECTOR2I(c.x + mm(dx / 10), c.y + mm(dy / 10))
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(pt); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(gnd)
            if _blocked(b, v, pt, layers, pads, gnd, clr):
                continue
            for path in ([c, pt], [c, pcbnew.VECTOR2I(pt.x, c.y), pt], [c, pcbnew.VECTOR2I(c.x, pt.y), pt]):
                segs = []
                for p0, p1 in zip(path, path[1:]):
                    if p0 == p1:
                        continue
                    t = pcbnew.PCB_TRACK(b)
                    t.SetStart(p0); t.SetEnd(p1); t.SetWidth(mm(width)); t.SetLayer(pcbnew.F_Cu); t.SetNet(gnd)
                    segs.append(t)
                if not any(_track_hits(b, t, pads, g, clr) for t in segs):
                    b.Add(v)
                    for t in segs:
                        b.Add(t)
                    ok = True
                    break
            if ok:
                break
        (done if ok else failed).append(f'{pad.GetParentFootprint().GetReference()}.{pad.GetNumber()}')
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(pcb, b)
    return done, failed


def _track_hits(b, t, pads, g, clr):
    ts = t.GetEffectiveShape(pcbnew.F_Cu)
    for o in list(b.GetTracks()) + pads:
        if o.GetNetCode() == g or not o.IsOnLayer(pcbnew.F_Cu):
            continue
        need = max(clr, o.GetOwnClearance(pcbnew.F_Cu), t.GetOwnClearance(pcbnew.F_Cu)) + mm(0.01)
        if o.GetEffectiveShape(pcbnew.F_Cu).Collide(ts, need):
            return True
    return False


def _blocked(b, v, pt, layers, pads, gnd, clr):
    for l in layers:
        vs = v.GetEffectiveShape(l)
        for o in list(b.GetTracks()) + pads:
            if not o.IsOnLayer(l):
                continue
            same = o.GetNetCode() == gnd.GetNetCode()
            need = max(clr, o.GetOwnClearance(l), v.GetOwnClearance(l)) + mm(0.01)
            if o.GetClass() == 'PAD' and o.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                if o.GetEffectiveShape(l).Collide(vs, mm(pcbgen.VIA_PAD_GAP) if same else need):
                    return True
            elif not same and o.GetEffectiveShape(l).Collide(vs, need):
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
    print('GND pads fanned out (joined, no room):', *fanout_pads(pcb))
    b = pcbnew.LoadBoard(pcb)
    print('vias still too close:', len(close_vias(b)))
    print(pcbgen.drc_summary(pcbgen.drc(pcb)))
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
