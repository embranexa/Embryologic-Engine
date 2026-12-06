"""JLCPCB assembly files: BOM (Comment, Designator, Footprint, LCSC) and CPL (Designator, Mid X, Mid Y, Layer,
Rotation), partial turnkey.

    /usr/bin/python3 jlc.py <board.kicad_sch> <board.kicad_pcb> <out_dir>

Excluded from both files: DNP parts, parts with assembly = hand in parts.csv (connectors, switches, coloured LEDs,
headers: hand-soldered, design_principles.md §5.3), and non-BOM symbols (test pads, solder jumpers).
CPL needs pcbnew (KiCad's /usr/bin/python3).

Rotation: JLC's library orientation differs from KiCad's for some packages. ROT_OFFSET holds the commonly used
corrections (community tables, e.g. jlc-kicad-tools); they are NOT verified for these boards. Every footprint not
in the table is listed as UNCHECKED, and all of them must be eyeballed in JLC's assembly preview (roadmap Phase 4).
"""
import csv, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bom
import parts as PARTS

# footprint name regex -> degrees added to KiCad rotation (CCW). Community values: verify in the JLC preview.
ROT_OFFSET = [
    # SOT-23-6: unit_host SMT DFM 2026-12-05 at 180 put 2 pins on no pad and 4 half on (= 90 deg off). 270 matches
    # EasyEDA's horizontal SOT-23-6 drawing; the 90/270 choice decides pin 1, so CHECK the pin-1 dot in the preview
    (r'^SOT-23-6', 270),
    (r'^SOT-223', 180), (r'^SOT-23', 180), (r'^SOT-353', 180),
    (r'^QFN-', 270), (r'^SSOP-', 270), (r'^TSSOP-', 270), (r'^SOIC-', 270), (r'^MSOP-', 270),
    (r'^R_Array_Convex_4x0603', 90),
    (r'^(R|C|L|D|LED|Fuse)_\d{4}_', 0), (r'^D_SOD-123', 0), (r'^D_SMB', 0),
]

# footprints whose KiCad origin is not where JLC centres its part model: write the pad-bounding-box centre instead.
# Evidence (unit_host SMT DFM 2026-12-05): USB-C legs 1.42 mm off their holes (origin->pad centre 1.46 mm), MINI-1
# 49 "pin without pad" (origin->pad centre 2.55 mm). Re-run JLC's SMT DFM to confirm.
CENTRE_BY_PADS = [r'^USB_C_Receptacle_HRO_TYPE-C-31-M-12', r'^ESP32-S\d-MINI-1']


def rot_offset(fp):
    name = fp.split(':', 1)[-1]
    for pat, deg in ROT_OFFSET:
        if re.search(pat, name):
            return deg, True
    return 0, False


def assembled(sch):
    """[(ref, fields, parts.csv row)] for every part JLC places."""
    lib = PARTS.load()
    out = []
    for f in bom.symbols(sch):
        if f.get('dnp'):
            continue
        hit = PARTS.match(lib, f.get('Value', ''), f.get('Footprint', ''), f.get('MPN', ''))
        if hit is None or hit.get('assembly') == 'hand':
            continue
        out.append((f['Reference'], f, hit))
    return out


def write_bom(sch, path):
    groups = {}
    for ref, f, hit in assembled(sch):
        k = (f.get('Value', ''), f.get('Footprint', '').split(':', 1)[-1], hit['lcsc'])
        groups.setdefault(k, []).append(ref)
    with open(path, 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC'])
        for (val, fp, lcsc), refs in sorted(groups.items(), key=lambda kv: kv[1][0]):
            w.writerow([val, ','.join(sorted(refs)), fp, lcsc])
    return groups


def write_cpl(sch, pcb, path):
    import pcbnew
    want = {ref: f for ref, f, _ in assembled(sch)}
    board = pcbnew.LoadBoard(pcb)
    unchecked, missing = set(), set(want)
    with open(path, 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        for fp in board.GetFootprints():
            ref = fp.GetReference()
            if ref not in want:
                continue
            missing.discard(ref)
            pos = fp.GetPosition()
            if any(re.search(p_, str(fp.GetFPID().GetUniStringLibItemName())) for p_ in CENTRE_BY_PADS):
                xs = [v for p in fp.Pads() for v in (p.GetBoundingBox().GetLeft(), p.GetBoundingBox().GetRight())]
                ys = [v for p in fp.Pads() for v in (p.GetBoundingBox().GetTop(), p.GetBoundingBox().GetBottom())]
                pos = pcbnew.VECTOR2I(int((min(xs) + max(xs)) / 2), int((min(ys) + max(ys)) / 2))
            off, known = rot_offset(str(fp.GetFPID().GetUniStringLibItemName()))
            if not known:
                unchecked.add(str(fp.GetFPID().GetUniStringLibItemName()))
            back = fp.IsFlipped()
            rot = (fp.GetOrientationDegrees() + (-off if back else off)) % 360
            w.writerow([ref, f'{pcbnew.ToMM(pos.x):.3f}mm', f'{-pcbnew.ToMM(pos.y):.3f}mm',
                        'Bottom' if back else 'Top', f'{rot:.0f}'])
    return sorted(unchecked), sorted(missing)


def main(argv):
    if len(argv) != 3:
        sys.exit(__doc__)
    sch, pcb, out = argv
    os.makedirs(out, exist_ok=True)
    name = os.path.splitext(os.path.basename(sch))[0]
    g = write_bom(sch, os.path.join(out, f'{name}_bom_jlc.csv'))
    print(f'BOM: {len(g)} lines, {sum(len(v) for v in g.values())} placements')
    unchecked, missing = write_cpl(sch, pcb, os.path.join(out, f'{name}_cpl_jlc.csv'))
    if missing:
        print('ERROR: in BOM but not on the PCB:', ', '.join(missing))
    if unchecked:
        print('UNCHECKED rotation (no offset rule; check in the JLC preview):', ', '.join(unchecked))
    return 1 if missing else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
