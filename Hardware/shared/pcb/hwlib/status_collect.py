"""Collect every automated verification result for every board in boards.json, as JSON on stdout.
Run with KiCad's python (pcbnew); status_sheet.py calls it and builds shared/pcb_status.xlsx from the result.

    /usr/bin/python3 status_collect.py > status.json

Per board: ERC, DRC (errors, warnings by type, unconnected, schematic parity), checks.py, vias in SMD pads, vias closer
than VIA_PAD_GAP to an SMD pad, SMT overlay against JLC's footprints (offline cache), BOM audit, JLC export freshness,
USB pair skew, part counts, size, layers, last commit.
"""
import json, os, re, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))          # Hardware/
sys.path.insert(0, HERE)
import pcbnew
import pcbgen, smt_check

SKIP = {'ss_v2'}                     # never printed (roadmap decision 2026-12-05)
PY = sys.executable


def run(args, cwd=HW):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    return r.stdout + r.stderr


def erc(sch):
    with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as t:
        out = t.name
    run(['kicad-cli', 'sch', 'erc', '--format', 'json', '-o', out, sch])
    try:
        r = json.load(open(out))
    except Exception:
        return {'error': 'ERC did not run'}
    v = [x for s in r.get('sheets', []) for x in s.get('violations', [])]
    return {'errors': sum(x['severity'] == 'error' for x in v), 'warnings': sum(x['severity'] != 'error' for x in v),
            'types': sorted({x['type'] for x in v})}


def drc(pcb):
    r = pcbgen.drc(pcb)
    errs, warns = {}, {}
    for v in r.get('violations', []):
        d = errs if v['severity'] == 'error' else warns
        d[v['type']] = d.get(v['type'], 0) + 1
    return {'errors': errs, 'warnings': warns, 'unconnected': len(r.get('unconnected_items', [])),
            'parity': len(r.get('schematic_parity', []))}


def checks(name):
    out = run([PY, os.path.join(HERE, 'checks.py'), name])
    m = re.search(r'-> (\d+) error\(s\), (\d+) warning\(s\)', out)
    ext = re.search(r'JLC extended parts[^:]*: (\d+)', out)
    hand = re.search(r'hand-solder \(not assembled\): (.*)', out)
    warn = [l.strip() for l in out.splitlines() if l.strip().startswith(('WARN', 'ERROR'))]
    return {'errors': int(m.group(1)) if m else -1, 'warnings': int(m.group(2)) if m else -1,
            'extended': int(ext.group(1)) if ext else 0,
            'hand': [h.strip() for h in hand.group(1).split(',')] if hand else [], 'findings': warn}


def bom_audit(sch):
    out = run([PY, os.path.join(HERE, 'bom.py'), sch, '--audit'])
    if 'BOM audit clean' in out:
        return {'clean': True, 'findings': []}
    return {'clean': False, 'findings': [l.strip() for l in out.splitlines()
                                         if l.strip() and not l.strip().startswith(('OK', 'Debug'))][:8]}


def vias(b):
    gap = pcbnew.FromMM(pcbgen.VIA_PAD_GAP)
    smd = [(f.GetReference(), p) for f in b.GetFootprints() for p in f.Pads()
           if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    close = []
    for v in b.GetTracks():
        if v.GetClass() != 'PCB_VIA' or v.IsLocked():
            continue
        vs = v.GetEffectiveShape(pcbnew.F_Cu)
        for r, p in smd:
            l = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
            sh = p.GetEffectiveShape(l)
            if sh.Collide(vs, gap - 1) and not sh.Collide(vs, 0):
                close.append(f'{r}.{p.GetNumber()}')
    return {'in_pad': pcbgen.pad_vias(b), 'close': sorted(set(close))}


def smt(pcb):
    smt_check.OFFLINE = True
    try:
        errors, lines = smt_check.check(pcb)
    except FileNotFoundError as e:
        return {'error': f'no JLC export ({e.filename})'}
    ok = [l for l in lines if l.startswith('  OK')]
    bad = [l.split()[1] for l in lines if l.startswith('  ERROR')]
    nc = [l.split()[2].rstrip(':') for l in lines if l.startswith('  NOT CHECKED')]
    return {'total': len(lines), 'ok': len(ok), 'errors': bad, 'not_checked': nc}


def jlc_fresh(pcb):
    d = os.path.join(os.path.dirname(pcb), 'jlc')
    n = os.path.splitext(os.path.basename(pcb))[0]
    files = [os.path.join(d, f'{n}_bom_jlc.csv'), os.path.join(d, f'{n}_cpl_jlc.csv')]
    if not all(os.path.exists(f) for f in files):
        return {'present': False, 'fresh': False}
    t = min(os.path.getmtime(f) for f in files)
    return {'present': True, 'fresh': t >= os.path.getmtime(pcb) - 1,
            'exported': time.strftime('%Y-%m-%d %H:%M', time.localtime(t)),
            'placements': sum(1 for _ in open(files[1])) - 1}


def usb(b):
    lines = pcbgen.usb_skew(b)
    pairs = [(m.group(1), float(m.group(2))) for m in (re.search(r'USB (\S+).*skew\s+([\d.]+)', l) for l in lines) if m]
    return {'pairs': len(pairs), 'over_1p25': [p for p, s in pairs if s > 1.25],
            'worst': max((s for _, s in pairs), default=0.0)}


def geometry(b):
    e = b.GetBoardEdgesBoundingBox()
    return {'w': round(pcbnew.ToMM(e.GetWidth()) - 0.1, 1), 'h': round(pcbnew.ToMM(e.GetHeight()) - 0.1, 1),
            'layers': b.GetCopperLayerCount(), 'footprints': len(b.GetFootprints())}


def commit(path):
    rel = os.path.relpath(path, HW)
    log = run(['git', 'log', '-1', '--format=%h %cs', '--', rel]).strip()
    dirty = bool(run(['git', 'status', '--porcelain', '--', rel]).strip())
    return {'last': log, 'dirty': dirty}


def main():
    boards = json.load(open(os.path.join(HW, 'shared', 'pcb', 'boards.json')))
    out = {'generated': time.strftime('%Y-%m-%d %H:%M'), 'boards': {}}
    for name, cfg in boards.items():
        if name in SKIP or not isinstance(cfg, dict) or not cfg.get('pcb'):
            continue
        sch, pcb = os.path.join(HW, cfg['schematic']), os.path.join(HW, cfg['pcb'])
        b = pcbnew.LoadBoard(pcb)
        rec = {'schematic': cfg['schematic'], 'pcb': cfg['pcb'], **geometry(b)}
        rec['erc'] = erc(sch)
        rec['drc'] = drc(pcb)
        rec['checks'] = checks(name)
        rec['vias'] = vias(b)
        rec['smt'] = smt(pcb)
        rec['bom'] = bom_audit(sch)
        rec['jlc'] = jlc_fresh(pcb)
        rec['usb'] = usb(b)
        rec['commit'] = commit(pcb)
        out['boards'][name] = rec
        print(f'collected {name}', file=sys.stderr)
    json.dump(out, sys.stdout, indent=1)


if __name__ == '__main__':
    main()
