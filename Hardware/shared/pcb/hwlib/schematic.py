"""Shared schematic writer: turns a blocks.Emitter part list into a .kicad_sch plus <sch>.expected.json.

Lifted from gen_ss_v2.py (now shared/pcb/reference/ss_v2/) so every generator writes schematics the same way:
parts are placed in titled section boxes, each pin gets a short wire stub ending in a net label (or a power
symbol for POWER_NETS), and every symbol carries hidden MPN / Manufacturer / LCSC / Purpose fields.
<sch>.expected.json (ref.pin -> net) is what checks.py and test_blocks.py read, so they run without KiCad.

    from schematic import write
    write(out_path, project, title, e.P, sections, power_nets={'GND', '+3V3'}, flags=['GND'], notes=[...])

sections: {key: (title, x0, y0, x1, y1)} in mm on the sheet (A3 420 x 297 by default; paper='A2' / 'A1'). Parts go into the section named
by their `section`. A section that overflows its box is reported, not silently clipped.
"""
import json, math, os, uuid

from sexp import Q, parse, dump, get_symbol, pins, prop, find, find1

G = 2.54


def write_fp_lib_table(project_dir):
    """Register Hardware/shared/pcb/footprints/hwlib.pretty as library 'hwlib' for this project."""
    lib = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'footprints', 'hwlib.pretty'))
    open(os.path.join(project_dir, 'fp-lib-table'), 'w').write(
        '(fp_lib_table\n  (version 7)\n  (lib (name "hwlib")(type "KiCad")(uri "${KIPRJMOD}/'
        + os.path.relpath(lib, project_dir) + '")(options "")(descr "Hardware/shared/pcb/footprints"))\n)\n')


def write_sym_lib_table(project_dir):
    """Register Hardware/shared/pcb/symbols/hwlib.kicad_sym as library 'hwlib' for this project."""
    lib = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'symbols', 'hwlib.kicad_sym'))
    open(os.path.join(project_dir, 'sym-lib-table'), 'w').write(
        '(sym_lib_table\n  (version 7)\n  (lib (name "hwlib")(type "KiCad")(uri "${KIPRJMOD}/'
        + os.path.relpath(lib, project_dir) + '")(options "")(descr "Hardware/shared/pcb/symbols"))\n)\n')


def _snap(v):
    return round(v / 1.27) * 1.27


def write(out, project, title, P, sections, power_nets=('GND', '+3V3'), flags=(), notes=(), rev='0.1',
          date='2026-12-05', paper='A3', columns=None):
    """columns: optional [[key, ...], ...]. Then sections may be {key: (title, width)} and each box's height is
    measured from its parts; columns stack top to bottom, left to right."""
    power_nets = set(power_nets)
    U = lambda: Q(str(uuid.uuid4()))
    # keep root + per-reference UUIDs from an existing file so PCB footprints stay linked on regeneration
    root, keep = str(uuid.uuid4()), {}
    if os.path.exists(out):
        old = parse(open(out).read())
        root = str(find1(old, 'uuid')[1])
        for s in find(old, 'symbol'):
            ref = next((e[2] for e in find(s, 'property') if e[1] == 'Reference'), None)
            if ref and find1(s, 'uuid'):
                keep[str(ref)] = str(find1(s, 'uuid')[1])

    libsyms, items = {}, []
    count = {'#PWR': 0, '#FLG': 0}
    nodes = {}          # (x, y) -> net for every pin end / label point: two nets on one point = a silent short

    def text_w(s):
        return len(s) * 1.0 + 1.5

    def place_symbol(lib, name, ref, value, x, y, fp='', extra=None, in_bom=True, hide_ref=False, rot=0, dnp=False):
        key = f'{lib}:{name}'
        if key not in libsyms:
            libsyms[key] = get_symbol(lib, name)
        sym = libsyms[key]
        ps = pins(sym)
        ys = [p['y'] for p in ps] or [0]
        top, bot = y - max(ys), y - min(ys)

        def pr(k, v, px, py, hide=False, justify=None):
            eff = ['effects', ['font', ['size', '1.27', '1.27']]]
            if justify:
                eff.append(['justify', justify])
            if hide:
                eff.append(['hide', 'yes'])
            return ['property', Q(k), Q(v), ['at', f'{px:.2f}', f'{py:.2f}', '0'], eff]

        vertical = len(ps) <= 3 and all(p['angle'] in (90.0, 270.0) for p in ps)
        if vertical and not hide_ref:
            props = [pr('Reference', ref, x + 2.54, y - 1.0, justify='left'),
                     pr('Value', value, x + 2.54, y + 1.5, justify='left')]
        else:
            props = [pr('Reference', ref, x, top - 1.5, hide=hide_ref), pr('Value', value, x, bot + 2.0, hide=hide_ref)]
        props += [pr('Footprint', fp, x, y, hide=True), pr('Datasheet', prop(sym, 'Datasheet') or '', x, y, hide=True),
                  pr('Description', prop(sym, 'Description') or '', x, y, hide=True)]
        for k, v in (extra or {}).items():
            props.append(pr(k, v, x, y, hide=True))
        node = ['symbol', ['lib_id', Q(key)], ['at', f'{x:.2f}', f'{y:.2f}', str(rot)], ['unit', '1'],
                ['exclude_from_sim', 'no'], ['in_bom', 'yes' if in_bom else 'no'], ['on_board', 'yes'],
                ['dnp', 'yes' if dnp else 'no'], ['uuid', Q(keep[ref]) if ref in keep else U()]] + props
        for num in sorted({p['number'] for p in ps}):
            node.append(['pin', Q(num), ['uuid', U()]])
        node.append(['instances', ['project', Q(project), ['path', Q('/' + root), ['reference', Q(ref)], ['unit', '1']]]])
        items.append(node)
        return ps

    segs = []           # (x1, y1, x2, y2, net): a label or pin end ON another net's wire also connects

    def wire(x1, y1, x2, y2, net=None):
        if net:
            segs.append((x1, y1, x2, y2, net))
        items.append(['wire', ['pts', ['xy', f'{x1:.2f}', f'{y1:.2f}'], ['xy', f'{x2:.2f}', f'{y2:.2f}']],
                      ['stroke', ['width', '0'], ['type', 'default']], ['uuid', U()]])

    def claim(net, x, y, what):
        k = (round(x, 2), round(y, 2))
        if nodes.setdefault(k, net) != net:
            raise SystemExit(f'{what}: net {net!r} lands on the point ({x:.2f}, {y:.2f}) already used by '
                             f'{nodes[k]!r} (overlapping sections / flag row: enlarge the paper or reflow columns)')

    def label(net, x, y, ang):
        claim(net, x, y, f'label {net}')
        just = {0: 'left', 90: 'left', 180: 'right', 270: 'right'}[ang]
        items.append(['label', Q(net), ['at', f'{x:.2f}', f'{y:.2f}', str(ang)], ['fields_autoplaced', 'yes'],
                      ['effects', ['font', ['size', '1.27', '1.27']], ['justify', just, 'bottom']], ['uuid', U()]])

    def power(net, x, y, out_ang):
        claim(net, x, y, f'power symbol {net}')
        base = 90 if net != 'GND' else 270
        rot = int((out_ang - base) % 360)
        count['#PWR'] += 1
        place_symbol('power', net, f"#PWR{count['#PWR']:02d}", net, x, y, in_bom=False, hide_ref=True, rot=rot)
        node = items[-1]
        i = [k for k, e in enumerate(node) if isinstance(e, list) and e[:2] == ['property', 'Value']][0]
        node[i][4] = ['effects', ['font', ['size', '1.27', '1.27']]]

    def text(s, x, y, size=1.27, bold=False):
        f = ['font', ['size', str(size), str(size)]] + ([['bold', 'yes']] if bold else [])
        items.append(['text', Q(s), ['exclude_from_sim', 'no'], ['at', f'{x:.2f}', f'{y:.2f}', '0'],
                      ['effects', f, ['justify', 'left', 'bottom']], ['uuid', U()]])

    def rect(x1, y1, x2, y2):
        items.append(['rectangle', ['start', f'{x1:.2f}', f'{y1:.2f}'], ['end', f'{x2:.2f}', f'{y2:.2f}'],
                      ['stroke', ['width', '0'], ['type', 'dash']], ['fill', ['type', 'none']], ['uuid', U()]])

    def bbox(p):
        ps = pins(get_symbol(p['lib'], p['sym']))
        left = right = up = down = 0.0
        for q in ps:
            net = p['nets'].get(q['number'], '__nc__')
            o = (q['angle'] + 180) % 360
            w = (text_w(net) if net and net not in power_nets else 4) + G
            if o == 180: left = max(left, w)
            elif o == 0: right = max(right, w)
            elif o == 90: up = max(up, w)
            else: down = max(down, w)
        if len(ps) <= 3 and all(q['angle'] in (90.0, 270.0) for q in ps):
            right = max(right, 9)
        xs = [q['x'] for q in ps]; ys = [q['y'] for q in ps]
        return dict(x0=min(xs) - left - 2, x1=max(xs) + right + 2, y0=-max(ys) - up - 4, y1=-min(ys) + down + 4)

    if columns:
        X0, Y0, GAP = 15.0, 15.0, 5.0
        boxed, cx = {}, X0
        for col in columns:
            y, wcol = Y0, 0
            for key in col:
                stitle, w = sections[key][0], sections[key][1]
                ccx, ccy, rowh = cx + 3, y + 8, 0
                for p in [q for q in P if q['section'] == key]:
                    b = bbox(p)
                    bw, bh = b['x1'] - b['x0'], b['y1'] - b['y0']
                    if ccx + bw > cx + w - 2 and ccx > cx + 3:
                        ccx, ccy, rowh = cx + 3, ccy + rowh + 2, 0
                    ccx += bw + 3
                    rowh = max(rowh, bh)
                h = ccy + rowh + 3 - y
                boxed[key] = (stitle, cx, y, cx + w, y + h)
                y += h + GAP
                wcol = max(wcol, w)
            cx += wcol + GAP
        sections = boxed
    unknown = {p['section'] for p in P} - set(sections)
    if unknown:
        raise SystemExit(f'parts in undefined sections: {unknown}')
    expected, overflow = {}, []
    for key, (stitle, x0, y0, x1, y1) in sections.items():
        rect(x0, y0, x1, y1)
        text(stitle, x0 + 2, y0 + 4, size=2.0, bold=True)
        cx, cy, rowh = x0 + 3, y0 + 8, 0
        for p in [q for q in P if q['section'] == key]:
            b = bbox(p)
            w, h = b['x1'] - b['x0'], b['y1'] - b['y0']
            if cx + w > x1 - 2 and cx > x0 + 3:
                cx, cy, rowh = x0 + 3, cy + rowh + 2, 0
            if cy + h > y1 + 0.5:
                overflow.append(f"{p['ref']} in '{key}'")
            sx, sy = _snap(cx - b['x0']), _snap(cy - b['y0'])
            extra = {'MPN': p.get('mpn', ''), 'Manufacturer': p.get('mfr', ''), 'LCSC': p.get('lcsc', ''),
                     'Purpose': p.get('purpose', '')}
            if p.get('assembly'):
                extra['JLC_Assembly'] = p['assembly']
            ps = place_symbol(p['lib'], p['sym'], p['ref'], p['value'], sx, sy, p['fp'], extra,
                              in_bom=p.get('key') is not None, dnp=p.get('dnp', False))
            done = set()
            for q in ps:
                num = q['number']
                if num not in p['nets']:
                    if q['etype'] == 'no_connect':
                        continue
                    raise SystemExit(f"{p['ref']} pin {num} ({q['name']}) unassigned")
                net = p['nets'][num]
                px, py = sx + q['x'], sy - q['y']
                if (round(px, 2), round(py, 2)) in done:      # stacked pins (e.g. module GND pads)
                    if net:
                        expected[(p['ref'], num)] = net
                    continue
                done.add((round(px, 2), round(py, 2)))
                if net is None:
                    items.append(['no_connect', ['at', f'{px:.2f}', f'{py:.2f}'], ['uuid', U()]])
                    continue
                expected[(p['ref'], num)] = net
                claim(net, px, py, f"{p['ref']} pin {num}")
                o = int((q['angle'] + 180) % 360)
                dx, dy = round(math.cos(math.radians(o))), -round(math.sin(math.radians(o)))
                ex, ey = px + dx * G, py + dy * G
                wire(px, py, ex, ey, net)
                (power if net in power_nets else label)(net, ex, ey, o)
            cx += w + 3
            rowh = max(rowh, h)
    if overflow:
        raise SystemExit('section overflow (enlarge the box): ' + ', '.join(overflow))

    # notes + PWR_FLAGs along the bottom
    PW, PH = {'A4': (297, 210), 'A3': (420, 297), 'A2': (594, 420), 'A1': (841, 594)}[paper]
    ny = PH - 10 - 6 - 5 * max(len(notes), 1) - 8
    low = [k for k, (_, x0, y0, x1, y1) in sections.items() if y1 > ny - 1 or x1 > PW - 15]
    if low:     # cosmetic unless a flag lands on a section's label: claim() makes that a hard error
        print(f'note: sections {low} overlap the notes / PWR_FLAG strip or run off the {paper} sheet')
    rect(15, ny, PW - 15, PH - 10)
    text('NOTES', 17, ny + 4, size=2.0, bold=True)
    for i, n in enumerate(notes):
        text(n, 17, ny + 9 + i * 5)
    if flags:
        text('PWR_FLAGs (ERC only):', 17, PH - 13)
    for i, net in enumerate(flags):
        x, y = 71.12 + i * 22.86, _snap(PH - 12.5)
        count['#FLG'] += 1
        place_symbol('power', 'PWR_FLAG', f"#FLG{count['#FLG']:02d}", 'PWR_FLAG', x, y - 2.54, in_bom=False, hide_ref=True)
        claim(net, x, y - 2.54, f'PWR_FLAG {net}')
        wire(x, y - 2.54, x, y, net)
        (power if net in power_nets else label)(net, x, y, 270)
    for (px, py), net in nodes.items():
        for x1, y1, x2, y2, wnet in segs:
            if wnet != net and min(x1, x2) - 0.01 <= px <= max(x1, x2) + 0.01 and min(y1, y2) - 0.01 <= py <= max(y1, y2) + 0.01:
                raise SystemExit(f'net {net!r} at ({px:.2f}, {py:.2f}) touches a wire of {wnet!r}: overlapping sections '
                                 f'/ flag row (enlarge the paper or reflow columns)')

    sch = ['kicad_sch', ['version', '20250114'], ['generator', Q('eeschema')], ['generator_version', Q('9.0')],
           ['uuid', Q(root)], ['paper', Q(paper)],
           ['title_block', ['title', Q(title)], ['date', Q(date)], ['rev', Q(rev)],
            ['comment', '1', Q('Generated by hwlib - edit the generator, not this file')]],
           ['lib_symbols'] + list(libsyms.values())] + items + [
           ['sheet_instances', ['path', Q('/'), ['page', Q('1')]]], ['embedded_fonts', 'no']]
    open(out, 'w').write(dump(sch) + '\n')
    if any(p['lib'] == 'hwlib' for p in P):
        write_sym_lib_table(os.path.dirname(os.path.abspath(out)))
    json.dump({f'{r}.{p}': n for (r, p), n in expected.items()}, open(out + '.expected.json', 'w'), indent=0)
    return expected
