"""BOM extraction + audit straight from a generated .kicad_sch (no KiCad needed).

    python3 bom.py <board.kicad_sch>            grouped BOM as CSV on stdout
    python3 bom.py <board.kicad_sch> --audit    check every line against parts.csv (exit 1 on problems)

The schematic is the source of truth for part data (generators write MPN / Manufacturer / Purpose / LCSC
into symbol fields); the PCBWay plugin export is downstream of it. Fix part data in the generator.
"""
import csv, os, sys
from collections import OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, find, find1
import parts as P


def symbols(sch_path):
    """Yield {field: value} for every placed, in-BOM symbol (power symbols and TPs excluded)."""
    tree = parse(open(sch_path).read())
    for s in find(tree, 'symbol'):
        if not find1(s, 'lib_id'):
            continue
        inbom = find1(s, 'in_bom')
        if inbom and str(inbom[1]) == 'no':
            continue
        f = {str(e[1]): str(e[2]) for e in find(s, 'property')}
        if f.get('Reference', '#').startswith('#'):
            continue
        f['lib_id'] = str(find1(s, 'lib_id')[1])
        dnp = find1(s, 'dnp')
        f['dnp'] = bool(dnp and str(dnp[1]) == 'yes')
        yield f


def grouped(sch_path):
    """One row per (value, footprint, MPN), refs merged, natural ref order."""
    g = OrderedDict()
    for f in symbols(sch_path):
        k = (f.get('Value', ''), f.get('Footprint', ''), f.get('MPN', ''))
        row = g.setdefault(k, dict(refs=[], value=k[0], footprint=k[1], mpn=k[2],
                                   manufacturer=f.get('Manufacturer', ''), lcsc=f.get('LCSC', ''),
                                   lib_id=f['lib_id']))
        row['refs'].append(f['Reference'])
    key = lambda r: (''.join(c for c in r if c.isalpha()), int(''.join(c for c in r if c.isdigit()) or 0))
    for row in g.values():
        row['refs'].sort(key=key)
    return list(g.values())


def audit(sch_path):
    """Return a list of problem strings: unresolved parts, Generic / missing MPN, missing LCSC, flagged status."""
    lib = P.load()
    probs = []
    for row in grouped(sch_path):
        refs = ','.join(row['refs'])
        hit = P.match(lib, row['value'], row['footprint'], row['mpn'])
        if hit is None:
            probs.append(f"UNLISTED   {refs}: {row['value']} / {row['footprint']} / MPN '{row['mpn']}' not in parts.csv")
            continue
        if not hit['mpn']:
            probs.append(f"NO_MPN     {refs}: {hit['key']} has no MPN in parts.csv")
        if not hit['lcsc']:
            probs.append(f"NO_LCSC    {refs}: {hit['key']} has no LCSC number")
        if hit['status'] in ('replace', 'verify'):
            probs.append(f"{hit['status'].upper():<10} {refs}: {hit['key']}: {hit['notes']}")
        if not row['mpn'] or row['manufacturer'] == 'Generic':
            probs.append(f"GENERIC    {refs}: schematic says MPN '{row['mpn']}' / {row['manufacturer']}; "
                         f"generator should emit {hit['mpn'] or '(MPN TBD)'}")
    return probs


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sch = sys.argv[1]
    if '--audit' in sys.argv:
        pr = audit(sch)
        print('\n'.join(pr) if pr else 'BOM audit clean')
        sys.exit(1 if pr else 0)
    w = csv.writer(sys.stdout)
    w.writerow(['Designator', 'Qty', 'Value', 'Footprint', 'MPN', 'Manufacturer', 'LCSC'])
    for r in grouped(sch):
        w.writerow([', '.join(r['refs']), len(r['refs']), r['value'], r['footprint'], r['mpn'],
                    r['manufacturer'], r['lcsc']])
