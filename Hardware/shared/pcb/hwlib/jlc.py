"""JLCPCB assembly files: BOM (Comment, Designator, Footprint, LCSC) and CPL (Designator, Mid X, Mid Y, Layer,
Rotation), partial turnkey.

    /usr/bin/python3 jlc.py <board.kicad_sch> <board.kicad_pcb> <out_dir>

Excluded from both files: DNP parts, parts with assembly = hand in parts.csv (connectors, switches, coloured LEDs,
headers: hand-soldered, design_principles.md §5.3), and non-BOM symbols (test pads, solder jumpers).
CPL needs pcbnew (KiCad's /usr/bin/python3).

Rotation: JLC's library orientation differs from KiCad's for some packages. ROT_OFFSET holds the corrections;
smt_check.py then overlays JLC's own footprint (EasyEDA, by LCSC number) on the KiCad pads and fails the export on
any pin that misses its same-numbered pad, so wrong rotations, pin-1 flips and centroid offsets show up here.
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
    # SOT-23-5: unit_power SMT DFM 2026-12-05 at 180 gave the same quarter-turn signature; EasyEDA draws it like the
    # SOT-23-6 (pins horizontal, pin 1 bottom-left). Plain SOT-23 stays 180: JLC did not flag Q1 at 180.
    (r'^SOT-23-5', 270),
    # hwlib XUNPU FPC: EasyEDA's footprint is ours turned 180 (pin 1 left, hold-downs below)
    (r'^XUNPU_FPC-1\.0HF-20PWAR', 180),
    (r'^SOT-223', 180), (r'^SOT-23', 180), (r'^SOT-353', 180),
    (r'^QFN-', 270), (r'^SSOP-', 270), (r'^TSSOP-', 270), (r'^SOIC-', 270), (r'^MSOP-', 270),
    (r'^R_Array_Convex_4x0603', 90),
    (r'^(R|C|L|D|LED|Fuse)_\d{4}_', 0), (r'^D_SOD-123', 0), (r'^D_SMB', 0),
]

# footprints whose KiCad origin is not where JLC centres its part model: write the pad-bounding-box centre instead.
# Evidence (unit_host SMT DFM 2026-12-05): USB-C legs 1.42 mm off their holes (origin->pad centre 1.46 mm), MINI-1
# 49 "pin without pad" (origin->pad centre 2.55 mm). Re-run JLC's SMT DFM to confirm.
CENTRE_BY_PADS = [r'^USB_C_Receptacle_HRO_TYPE-C-31-M-12', r'^ESP32-S\d-MINI-1']
# footprints whose JLC origin is midway between the signal-pad row and the hold-down (MP) pads
CENTRE_BY_ROWS = [r'^XUNPU_FPC-1\.0HF-20PWAR']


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
    # One line per LCSC number. JLC's BOM tool leaves duplicate-LCSC lines "Unconfirmed" at quantity 0 (not
    # assembled): unit_hub 2026-12-10, GH-2 FMG/MARKER and TS-1187A RESET/BOOT. Distinct values join in Comment.
    groups, vals = {}, {}
    for ref, f, hit in assembled(sch):
        k = (f.get('Footprint', '').split(':', 1)[-1], hit['lcsc'])
        groups.setdefault(k, []).append(ref)
        v = vals.setdefault(k, [])
        if f.get('Value', '') not in v:
            v.append(f.get('Value', ''))
    with open(path, 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC'])
        for (fp, lcsc), refs in sorted(groups.items(), key=lambda kv: kv[1][0]):
            w.writerow(['/'.join(vals[(fp, lcsc)]), ','.join(sorted(refs)), fp, lcsc])
    return groups


def write_cpl(sch, pcb, path):
    import pcbnew
    import smt_check
    smt_check.OFFLINE = True
    want = {ref: f for ref, f, _ in assembled(sch)}
    lcsc = {ref: h['lcsc'] for ref, _, h in assembled(sch)}
    fitted = []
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
            if any(re.search(p_, str(fp.GetFPID().GetUniStringLibItemName())) for p_ in CENTRE_BY_ROWS):
                sig = [p.GetPosition() for p in fp.Pads() if p.GetNumber().isdigit()]
                mp = [p.GetPosition() for p in fp.Pads() if not p.GetNumber().isdigit()]
                c1 = (sum(q.x for q in sig) / len(sig), sum(q.y for q in sig) / len(sig))
                c2 = (sum(q.x for q in mp) / len(mp), sum(q.y for q in mp) / len(mp))
                pos = pcbnew.VECTOR2I(int((c1[0] + c2[0]) / 2), int((c1[1] + c2[1]) / 2))
            off, known = rot_offset(str(fp.GetFPID().GetUniStringLibItemName()))
            if not known:
                unchecked.add(str(fp.GetFPID().GetUniStringLibItemName()))
            back = fp.IsFlipped()
            rot = (fp.GetOrientationDegrees() + (-off if back else off)) % 360
            mid = (pcbnew.ToMM(pos.x), -pcbnew.ToMM(pos.y))
            if not back and lcsc.get(ref):
                # JLC's own footprint (cached) decides: rotation + centre that put every pin on its own pad
                f = smt_check.fit(fp, lcsc[ref], mid, rot)
                if f and (abs(f[0][0] - mid[0]) > 0.01 or abs(f[0][1] - mid[1]) > 0.01 or f[1] != rot):
                    fitted.append(f'{ref} rot {rot:.0f}->{f[1]:.0f}, centre {f[0][0] - mid[0]:+.2f}/{f[0][1] - mid[1]:+.2f} mm')
                if f:
                    mid, rot = f[0], f[1]
            w.writerow([ref, f'{mid[0]:.3f}mm', f'{mid[1]:.3f}mm', 'Bottom' if back else 'Top', f'{rot:.0f}'])
    if fitted:
        print('CPL fitted to JLC footprints:', '; '.join(fitted))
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
    import smt_check                       # JLC's own footprints over the KiCad pads: rotation, pin 1, centring
    smt_check.OFFLINE = True               # cached footprints only; fetch new ones with smt_check.py --fetch
    errors, lines = smt_check.check(pcb, out)
    bad = [l for l in lines if not l.startswith('  OK')]
    print(f'SMT overlay vs JLC footprints: {len(lines) - len(bad)} of {len(lines)} parts OK' + (':' if bad else ''))
    if bad:
        print('\n'.join(bad))
    return 1 if missing or errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
