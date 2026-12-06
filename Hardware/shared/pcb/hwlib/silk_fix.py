"""Move visible reference designators off pads, holes, the board edge and each other; hide the ones with no room.

    /usr/bin/python3 shared/pcb/hwlib/silk_fix.py <board>.kicad_pcb [...]

For each footprint whose reference is shown on a silkscreen layer, the current spot is kept if it is clear.
Otherwise these are tried in order:
  - above, below, left and right of the courtyard;
  - at 0 and 90 degrees;
  - then a little further out.
The first spot that is clear wins. A spot is clear when it is:
  - SILK_GAP off every pad and hole, TEXT_GAP off every footprint's silkscreen drawing;
  - inside the board outline by EDGE_GAP;
  - off every other reference already placed.
A reference with no clear spot is hidden (its footprint's fab-layer text still names it).
Prints what it moved and hid. Close the board in KiCad first.
"""
import sys
import pcbnew

mm, MM = pcbnew.FromMM, pcbnew.ToMM
SILK_GAP = 0.2       # text to pad / hole
EDGE_GAP = 0.3       # text to board edge
TEXT_GAP = 0.2       # text to text


def grow(bb, d):
    r = pcbnew.BOX2I(bb.GetPosition(), bb.GetSize())
    r.Inflate(mm(d))
    return r


def main(pcb):
    b = pcbnew.LoadBoard(pcb)
    edge = b.GetBoardEdgesBoundingBox()
    inner = grow(edge, -EDGE_GAP)
    pads = [grow(p.GetBoundingBox(), SILK_GAP) for f in b.GetFootprints() for p in f.Pads()]
    holes = [grow(f.GetBoundingBox(False), SILK_GAP) for f in b.GetFootprints() if f.GetReference().startswith('H')
             and not any(p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD for p in f.Pads())]
    silk = [grow(g.GetBoundingBox(), TEXT_GAP) for f in b.GetFootprints() for g in f.GraphicalItems()
            if g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and g.GetClass() != 'PCB_TEXT']
    obstacles = pads + holes + silk
    placed, moved, hidden = [], [], []

    def clear(t):
        bb = t.GetBoundingBox()
        if not inner.Contains(bb):
            return False
        if any(o.Intersects(bb) for o in obstacles):
            return False
        return not any(grow(o, TEXT_GAP).Intersects(bb) for o in placed)

    refs = [f for f in b.GetFootprints() if f.Reference().IsVisible()
            and f.Reference().GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS)]
    # biggest parts first: they have the most room around them, small ones fill in after
    refs.sort(key=lambda f: -f.GetBoundingBox(False).GetArea())
    for f in refs:
        t = f.Reference()
        if clear(t):
            placed.append(t.GetBoundingBox())
            continue
        c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
        cb = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
        pos0, ang0 = t.GetPosition(), t.GetTextAngleDegrees()
        ok = False
        for extra in (0.0, 0.6, 1.2):
            for ang in (0, 90):
                t.SetTextAngleDegrees(ang)
                w, h = MM(t.GetBoundingBox().GetWidth()), MM(t.GetBoundingBox().GetHeight())
                cx, cy = MM(cb.GetCenter().x), MM(cb.GetCenter().y)
                x0, y0, x1, y1 = MM(cb.GetLeft()), MM(cb.GetTop()), MM(cb.GetRight()), MM(cb.GetBottom())
                g = 0.15 + extra
                for x, y in ((cx, y0 - g - h / 2), (cx, y1 + g + h / 2), (x0 - g - w / 2, cy), (x1 + g + w / 2, cy)):
                    t.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
                    if clear(t):
                        ok = True
                        break
                if ok:
                    break
            if ok:
                break
        if ok:
            placed.append(t.GetBoundingBox())
            moved.append(f.GetReference())
        else:
            t.SetPosition(pos0); t.SetTextAngleDegrees(ang0)
            t.SetVisible(False)
            hidden.append(f.GetReference())
    pcbnew.SaveBoard(pcb, b)
    print(f'{pcb}: moved {len(moved)} {" ".join(sorted(moved))}; hidden {len(hidden)} {" ".join(sorted(hidden))}')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for p in sys.argv[1:]:
        main(p)
