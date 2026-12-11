"""Predict JLC's SMT DFM placement check offline: overlay JLC's own footprint for every assembled part (EasyEDA
library, fetched by LCSC number) at the CPL position and rotation, and compare it pin by pin with the KiCad pads.

    /usr/bin/python3 smt_check.py <board.kicad_pcb> [<jlc_dir>] [-v] [--fetch]
        jlc_dir defaults to <board dir>/jlc; -v lists OK parts; --fetch downloads footprints not yet cached
        (offline by default: uncached parts are listed as NOT CHECKED)

Checks the files you actually upload (jlc/<name>_bom_jlc.csv + _cpl_jlc.csv) against the .kicad_pcb.
Per part:
  - every JLC pin is sampled on a grid; each sample must land on the KiCad pad with the SAME pad number
    (a pin on a different-numbered pad = rotation / pin-1 error: USBLC6 pin 2 GND vs pin 5 VBUS)
  - pins whose number has no KiCad pad (mounting tabs named differently) only need to land on some pad
  - if a part fails, the other three rotations are tried and the best one is suggested, with the centre offset
Assumes JLC's CPL rotation is counter-clockwise, as KiCad's. Bottom-side parts are skipped (none assembled yet).

The EasyEDA footprints are cached in shared/pcb/easyeda_cache/ (one JSON per LCSC number), so a re-run is offline.
Only LCSC part numbers are sent to easyeda.com.
"""
import csv, json, math, os, re, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.dirname(HERE), 'easyeda_cache')
UNIT = 0.254                      # EasyEDA canvas unit = 10 mil
API = 'https://easyeda.com/api/products/{}/components?version=6.4.19.5'
GRID = 5                          # samples per pad side
_last = 0.0
OFFLINE = False                   # True: cached footprints only (jlc.py); smt_check.py --fetch goes online
_refused = False                  # after one refusal, skip the network for the rest of the run


# ------------------------------------------------------------------ EasyEDA footprint
def fetch(lcsc):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, f'{lcsc}.json')
    if not os.path.exists(path) and OFFLINE:
        raise LookupError(f'{lcsc}: footprint not cached (smt_check.py <pcb> --fetch)')
    if not os.path.exists(path):
        import time, urllib.error
        global _last, _refused
        if _refused:
            raise RuntimeError(f'{lcsc}: not cached, EasyEDA is rate-limiting this run; re-run later')
        d = None
        for wait in (0, 20, 60):             # EasyEDA rate-limits bursts with 403: pace, then back off
            time.sleep(max(wait, 2.0 - (time.time() - _last)))
            _last = time.time()
            req = urllib.request.Request(API.format(lcsc), headers={'User-Agent': 'hwlib-smt-check'})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    d = json.load(r)
                break
            except urllib.error.HTTPError as e:
                if e.code not in (403, 429):
                    raise
        if d is None:
            _refused = True
            raise RuntimeError(f'{lcsc}: EasyEDA refused (rate limit); re-run later, cached parts stay offline')
        if not d.get('success'):
            raise RuntimeError(f'{lcsc}: EasyEDA lookup failed')
        pk = d['result']['packageDetail']
        keep = {'lcsc': lcsc, 'package': pk.get('title'), 'head': pk['dataStr']['head'],
                'shape': [s for s in pk['dataStr']['shape'] if s.startswith('PAD')]}
        json.dump(keep, open(path, 'w'), indent=1)
    return json.load(open(path))


# EasyEDA pad number -> KiCad pad number, for parts whose libraries number the same pads differently.
# TS-1187A (C318884): EasyEDA 1-4; KiCad's XKB footprint numbers each internally shorted row 1,1 / 2,2.
# Pad geometry checked identical 2026-12-10 (EasyEDA 1,2 = KiCad top row 1; 3,4 = bottom row 2).
PIN_MAP = {
    'C318884': {'1': '1', '2': '1', '3': '2', '4': '2'},
}


def jlc_pads(fp):
    """[(number, layer, polygon[(x, y) mm, y DOWN, relative to the footprint origin])]"""
    ox, oy = float(fp['head']['x']), float(fp['head']['y'])
    pmap = PIN_MAP.get(fp.get('lcsc', ''), {})
    out = []
    for s in fp['shape']:
        f = s.split('~')
        shape, x, y, w, h, layer, num = f[1], float(f[2]), float(f[3]), float(f[4]), float(f[5]), f[6], f[8]
        num = pmap.get(num, num)
        rot = float(f[11] or 0)
        pts = [float(v) for v in f[10].split()] if len(f) > 10 and f[10].strip() else []
        if shape in ('RECT', 'POLYGON') and len(pts) >= 6:
            poly = [((pts[i] - ox) * UNIT, (pts[i + 1] - oy) * UNIT) for i in range(0, len(pts), 2)]
        else:                                   # ELLIPSE / OVAL: its bounding rectangle, rotated
            a = math.radians(rot)
            corners = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
            poly = [((x - ox + cx * math.cos(a) - cy * math.sin(a)) * UNIT,
                     (y - oy + cx * math.sin(a) + cy * math.cos(a)) * UNIT) for cx, cy in corners]
        if layer in ('1', '11'):                 # top copper or through-hole
            out.append((num, layer, poly))
    return out


def samples(poly):
    """GRID x GRID points inside the polygon's bounding box, shrunk 10 %, that fall inside the polygon."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    dx, dy = (x1 - x0) * 0.1, (y1 - y0) * 0.1
    pts = [(x0 + dx + (x1 - x0 - 2 * dx) * i / (GRID - 1), y0 + dy + (y1 - y0 - 2 * dy) * j / (GRID - 1))
           for i in range(GRID) for j in range(GRID)]
    return [p for p in pts if inside(p, poly)] or [((x0 + x1) / 2, (y0 + y1) / 2)]


def inside(p, poly):
    x, y, c = p[0], p[1], False
    for i in range(len(poly)):
        (xa, ya), (xb, yb) = poly[i], poly[i - 1]
        if (ya > y) != (yb > y) and x < (xb - xa) * (y - ya) / (yb - ya) + xa:
            c = not c
    return c


# ------------------------------------------------------------------ overlay
def place(pt, mid, rot):
    """footprint-relative point (mm, y down) -> board point (mm, KiCad y down) for a CPL row (Mid Y = -y)."""
    a = math.radians(rot)
    x, y = pt[0], -pt[1]                         # to y-up
    xr, yr = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
    return mid[0] + xr, -(mid[1] + yr)


def score(kpads, jpads, mid, rot, pcbnew):
    """Per-pin results: (number, frac on same-number pad, frac on another pad, frac on nothing, matched?)."""
    by_num = {}
    for p in kpads:
        by_num.setdefault(p.GetNumber(), []).append(p)
    res = []
    for num, layer, poly in jpads:
        pts = [place(q, mid, rot) for q in samples(poly)]
        same = other = none = 0
        for x, y in pts:
            v = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
            hit = [p for p in kpads if p.GetEffectiveShape(pcbnew.F_Cu).Collide(v, 0)]
            if not hit:
                none += 1
            elif num in by_num and any(p.GetNumber() == num for p in hit):
                same += 1
            elif num in by_num:
                other += 1
            else:
                same += 1                        # unmatched number: any pad will do
        n = len(pts)
        cx, cy = place((sum(q[0] for q in poly) / len(poly), sum(q[1] for q in poly) / len(poly)), mid, rot)
        cv = pcbnew.VECTOR2I(pcbnew.FromMM(cx), pcbnew.FromMM(cy))
        chit = [p for p in kpads if p.GetEffectiveShape(pcbnew.F_Cu).Collide(cv, 0)]
        centre_ok = any(p.GetNumber() == num for p in chit) if num in by_num else bool(chit)
        res.append((num, same / n, other / n, none / n, num in by_num, centre_ok))
    return res


def verdict(res):
    # a pin is wrong if its centre misses its own pad or a quarter of it sits on another pin's pad; partial
    # coverage with nothing foreign is only JLC's pads being bigger than KiCad's (harmless)
    bad = [r for r in res if not r[5] or r[2] > 0.25]
    weak = [r for r in res if r not in bad and r[1] < 0.4]
    return ('ERROR' if bad else 'WARN' if weak else 'OK'), bad, weak


def centre_offset(kpads, jpads, mid, rot):
    """Mean (KiCad pad centre - JLC pin centre) over pins with matching numbers, mm (KiCad axes)."""
    import pcbnew
    k = {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for p in kpads}
    d = []
    for num, _, poly in jpads:
        if num in k:
            cx, cy = sum(q[0] for q in poly) / len(poly), sum(q[1] for q in poly) / len(poly)
            bx, by = place((cx, cy), mid, rot)
            d.append((k[num][0] - bx, k[num][1] - by))
    if not d:
        return None
    # the offset most pins agree on (0.1 mm bins): pins numbered differently in the two libraries (USB shells,
    # merged drain pads) would drag a plain mean off
    from collections import Counter
    bins = Counter((round(a / 0.1), round(b / 0.1)) for a, b in d)
    top = bins.most_common(1)[0][0]
    agree = [(a, b) for a, b in d if abs(round(a / 0.1) - top[0]) <= 1 and abs(round(b / 0.1) - top[1]) <= 1]
    return sum(a for a, _ in agree) / len(agree), sum(b for _, b in agree) / len(agree)


def fit(fpk, lcsc, mid, rot):
    """Best CPL (mid, rot) for a cached part: each of the 4 rotations, centred by matching pin numbers, rescored.
    Returns (mid, rot, verdict) of the best OK fit, or None (not cached / pin numbers don't match / nothing fits)."""
    import pcbnew
    try:
        fp = fetch(lcsc)
    except Exception:
        return None
    jp, kp = jlc_pads(fp), [p for p in fpk.Pads() if p.IsOnLayer(pcbnew.F_Cu)]
    v0 = verdict(score(kp, jp, mid, rot, pcbnew))[0]
    if v0 != 'ERROR':
        return mid, rot, v0                     # the rule-based placement already works: leave it alone
    best = None
    for r in (0, 90, 180, 270):
        m, rr = mid, (rot + r) % 360
        for _ in range(2):                      # centre, then re-centre once
            off = centre_offset(kp, jp, m, rr)
            if off is None:
                return None
            m = (m[0] + off[0], m[1] - off[1])
        res = score(kp, jp, m, rr, pcbnew)
        v = verdict(res)[0]
        cov = sum(x[1] for x in res) / len(res)
        if v != 'ERROR' and (best is None or cov > best[3]):
            best = (m, rr, v, cov)
    return best[:3] if best else None


# ------------------------------------------------------------------ main
def check(pcb, jlc_dir=None):
    import pcbnew
    name = os.path.splitext(os.path.basename(pcb))[0]
    jlc_dir = jlc_dir or os.path.join(os.path.dirname(os.path.abspath(pcb)), 'jlc')
    bom = {}
    for row in csv.DictReader(open(os.path.join(jlc_dir, f'{name}_bom_jlc.csv'))):
        for ref in row['Designator'].split(','):
            bom[ref.strip()] = row['LCSC']
    cpl = list(csv.DictReader(open(os.path.join(jlc_dir, f'{name}_cpl_jlc.csv'))))
    board = pcbnew.LoadBoard(pcb)
    lines, errors = [], 0
    for row in cpl:
        ref = row['Designator']
        lcsc = bom.get(ref)
        fpk = board.FindFootprintByReference(ref)
        if not lcsc or fpk is None:
            lines.append(f'  ERROR {ref}: in CPL but {"no LCSC in BOM" if not lcsc else "not on the PCB"}'); errors += 1
            continue
        if row['Layer'].lower().startswith('b'):
            lines.append(f'  SKIP  {ref}: bottom side not checked'); continue
        mid = (float(row['Mid X'].rstrip('mm')), float(row['Mid Y'].rstrip('mm')))
        rot = float(row['Rotation'])
        try:
            fp = fetch(lcsc)
        except LookupError as e:
            lines.append(f'  NOT CHECKED {ref}: {e}')
            continue
        except Exception as e:
            lines.append(f'  NOT CHECKED {ref} {lcsc}: {e}'); errors += 1
            continue
        jp = jlc_pads(fp)
        kp = [p for p in fpk.Pads() if p.IsOnLayer(pcbnew.F_Cu)]
        res = score(kp, jp, mid, rot, pcbnew)
        v, bad, weak = verdict(res)
        tag = f'{ref:5} {lcsc:9} {fp["package"][:34]:34} rot {rot:3.0f}'
        if v == 'OK':
            lines.append(f'  OK    {tag}  {len(res)} pins on their pads'); continue
        msg = f'  {v:5} {tag}  ' + ', '.join(
            f'pin {r[0]}: {r[1]:.0%} own pad' + (f', {r[2]:.0%} on another' if r[2] else '') +
            (f', {r[3]:.0%} on nothing' if r[3] else '') for r in (bad or weak)[:6])
        if v == 'ERROR':
            errors += 1
            best = max(((sum(r[1] for r in score(kp, jp, mid, (rot + d) % 360, pcbnew)), d) for d in (90, 180, 270)))
            off = centre_offset(kp, jp, mid, rot)
            hint = []
            if best[0] > sum(r[1] for r in res) + 0.5:
                hint.append(f'rotation {(rot + best[1]) % 360:.0f} fits better (offset +{best[1]})')
            if off and math.hypot(*off) > 0.1:
                hint.append(f'pins sit {math.hypot(*off):.2f} mm off: move CPL by ({off[0]:+.2f}, {-off[1]:+.2f}) mm')
            msg += ('\n        -> ' + '; '.join(hint)) if hint else ''
        lines.append(msg)
    return errors, lines


def main(argv):
    if not argv:
        sys.exit(__doc__)
    global OFFLINE
    verbose = '-v' in argv
    OFFLINE = '--fetch' not in argv
    argv = [a for a in argv if a not in ('-v', '--fetch')]
    errors, lines = check(argv[0], argv[1] if len(argv) > 1 else None)
    ok = [l for l in lines if l.startswith('  OK')]
    print(f'SMT overlay vs JLC footprints: {os.path.basename(argv[0])}: {len(ok)} of {len(lines)} parts OK')
    print('\n'.join(l for l in lines if verbose or not l.startswith('  OK')))
    print(f'  -> {errors} error(s)')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
