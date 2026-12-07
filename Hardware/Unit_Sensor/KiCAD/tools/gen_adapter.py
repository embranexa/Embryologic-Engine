"""Generate the Unit Sensor Rev A distal adapters from their specs (unit_board_plan.md v2 section 5). Run with
KiCad's python, from Unit_Sensor/KiCAD/:

    /usr/bin/python3 tools/gen_adapter.py [--no-route] [name ...]      (default: every adapters/specs/*.json)

Every adapter is the same frozen template around a spec:
    frame       the pod's frame (interfaces/distal_port.json "geometry"), shifted so the adapter's top-left corner
                is (0, 0): its outline spans x 0..pod_w from the pod's adapter_top downward
    header      J1, 2x12 2.54 mm on the BACK (B.Cu): pin n lands on the pod socket's pin n (checked by mating())
    holes       the two M2 holes from the contract (asymmetric keying: rotated 180 deg the adapter doesn't fit)
    ID          one resistor ADDR_B -> GND (11k / 33k / 100k -> ADC B at 0x11 / 0x12 / 0x13)
    spec        "connector" + "channels" (+ "pulldown")    a transducer connector, pin -> CH map
                "mirror": true + "base"                     FPC pin k takes the base adapter's pin 21-k net
                "dividers" + "breakout"                     per-CH R_top / R_bot pair and breakout headers
Outputs adapters/<name>/<name>.kicad_sch / .kicad_pcb; the surrogate also writes surrogate_expected.json.
"""
import json, os, sys

_d = os.path.dirname(os.path.abspath(__file__))
while not os.path.isdir(os.path.join(_d, 'shared', 'pcb', 'hwlib')) and os.path.dirname(_d) != _d:
    _d = os.path.dirname(_d)
sys.path.insert(0, os.path.join(_d, 'shared', 'pcb', 'hwlib'))
import blocks as B, interfaces as I, schematic

KI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AD = os.path.join(KI, 'adapters')
SPECS = os.path.join(AD, 'specs')
IDS = {'11k': '0x11', '33k': '0x12', '100k': '0x13'}
CLASSES = [('Default', 0.2, 0.15, 0.6, 0.3, 0.2, 0.2, []), ('Rail', 0.3, 0.15, 0.6, 0.3, 0.2, 0.2, ['+3V3'])]
ROW_PITCH = 2.3                           # 0805 rows, rotated 90 deg, in channel order


def load_spec(name):
    s = json.load(open(os.path.join(SPECS, name + '.json')))
    if 'base' in s:
        base = load_spec(s['base'])
        s = {**base, **s}
        if s.get('mirror'):
            s['connector'] = mirror_connector(base['connector'], base['channels'])
            s['channels'] = {ch: str(21 - int(p)) for ch, p in base['channels'].items()}
            s['mirror_of'] = base['name']
    return s


def mirror_connector(c, channels):
    """FPC pin k <- base pin 21-k, for the fixed nets and the open pins alike."""
    c = dict(c)
    c['fixed'] = {(k if k == 'MP' else str(21 - int(k))): v for k, v in c['fixed'].items()}
    c['nc'] = [str(21 - int(k)) for k in c.get('nc', [])]
    return c


def check_spec(s):
    """Every connector pin accounted for once; the mirrored adapter puts left zone n on right zone n's CH."""
    c = s.get('connector')
    if c:
        pins = list(s['channels'].values()) + [k for k in c['fixed'] if k != 'MP'] + c.get('nc', [])
        if sorted(pins, key=int) != [str(i) for i in range(1, 21)]:
            raise SystemExit(f'{s["name"]}: connector pins not covered exactly once: {sorted(pins, key=int)}')
    if s.get('mirror'):
        base = load_spec(s['mirror_of'])
        z = base['zones']
        zone_at_r = {p: z['fpc_geo_zone'][i] for i, p in enumerate(z['fpc_zone_pins'])}
        ch_of_r = {zone_at_r[p]: ch for ch, p in base['channels'].items()}
        ch_of_l = {zone_at_r[str(21 - int(p))]: ch for ch, p in s['channels'].items()}   # left zone n sits on pin 21-p_R(n)
        bad = [n for n in ch_of_r if ch_of_r[n] != ch_of_l.get(n)]
        if bad:
            raise SystemExit(f'{s["name"]}: left zones {bad} do not land on the right adapter\'s CH')
        return f'left zone n on the same CH as right zone n for all {len(ch_of_r)} zones'
    if 'zones' in s:
        z = s['zones']
        zone_at = {p: z['fpc_geo_zone'][i] for i, p in enumerate(z['fpc_zone_pins'])}
        got = [zone_at[s['channels'][f'CH{c}']] for c in range(16)]
        if got != z['ch_to_zone']:
            raise SystemExit(f'{s["name"]}: CH -> zone {got} differs from {z["source"]} {z["ch_to_zone"]}')
        return f'CH -> zone matches {z["source"]}'
    return 'no zone map'


def emit(s):
    e = B.Emitter()
    S = 'port'
    nc = ('21', '22', '23') if 'breakout' not in s else ()
    I.module(e, 'distal_port', S, ref='J1', value='DISTAL 2x12', nc=nc)
    e.R('R1', s['id'], 'ADDR_B', 'GND', f'Adapter ID: ADC B at {IDS[s["id"]]} (abs max 2.1 V on ADDR_B: never a pull-up)',
        S)
    if 'connector' in s:
        c = s['connector']
        nets = {p: ch for ch, p in s['channels'].items()}
        nets.update(c['fixed'])
        nets.update({k: None for k in c.get('nc', [])})
        e.part('J2', c['part'], nets, c['note'] + (f' MIRROR-WIRED: pin k = {s["mirror_of"]} pin 21-k.'
                                                    if s.get('mirror') else ''), 'conn', value=c['value'])
        pd = s['pulldown']
        for i in range(16):
            e.R(f'R{10 + i}', pd['value'], f'CH{i}', 'GND', f'CH{i} zone pull-down (hand-swappable 0805)', 'cond',
                size=pd['size'])
    if 'dividers' in s:
        for i in range(16):
            top, bot = s['dividers'][f'CH{i}']
            e.R(f'R{10 + i}', top or s['dnp_top_value'], '+3V3', f'CH{i}', f'CH{i} R_top' + (' (DNP)' if not top else ''),
                'cond', size='0805', dnp=top is None)
            e.R(f'R{30 + i}', bot, f'CH{i}', 'GND', f'CH{i} R_bot', 'cond', size='0805')
        for h in s['breakout']:
            e.part(h['ref'], h['part'], {str(k + 1): n for k, n in enumerate(h['pins'])}, f'Breakout {h["value"]}',
                   'conn', value=h['value'])
    return e


def write_sch(s, e):
    sch = os.path.join(AD, s['name'], s['name'] + '.kicad_sch')
    os.makedirs(os.path.dirname(sch), exist_ok=True)
    schematic.write_fp_lib_table(os.path.dirname(sch))
    sections = {'port': ('DISTAL PORT (module side, interfaces/distal_port.json) + ID', 120),
                'conn': ('TRANSDUCER CONNECTOR' if 'connector' in s else 'BREAKOUT HEADERS', 150),
                'cond': ('PER-CHANNEL CONDITIONING', 170)}
    notes = [f'{s["title"]} - generated by Unit_Sensor/KiCAD/tools/gen_adapter.py from adapters/specs/{s["name"]}.json.',
             f'ID {s["id"]} ADDR_B -> GND: pod ADC B at {IDS[s["id"]]}.', s['doc'][:300]]
    schematic.write(sch, s['name'], s['title'], e.P, sections, power_nets=('GND', '+3V3'), flags=['GND', '+3V3'],
                    notes=notes, rev='A', paper='A3', columns=[['port', 'conn'], ['cond']])
    return sch


def expected(s):
    """Surrogate self-test: code per CH at 12 bits (AVDD = +3V3 = full scale), ideal and the 1 % window."""
    out = {'adapter': s['name'], 'id': s['id'], 'adc_b_addr': IDS[s['id']], 'bits': 12, 'full_scale': 'AVDD (+3V3)',
           'tolerance_codes': 24, 'firmware': 'OSR >= 8 (TLA2528 averaging)',
           'note': 'Ideal = 4096 * R_bot / (R_top + R_bot), clamped to 4095; 1 % resistors move a reading by <= 20 '
           'codes, ADC offset/gain a few more: +-24 with OSR >= 8. Without averaging add kick_codes: each conversion '
           'reads the 1 nF pod reservoir shared with the 12 pF sample cap, still holding the previous channel in the '
           'auto-sequence (1.2 % of the step). R_top DNP -> 0 (pull-down only).',
           'channels': {}}
    for i in range(16):
        top, bot = s['dividers'][f'CH{i}']
        r = 0.0 if not top else float(bot[:-1]) / (float(top[:-1]) + float(bot[:-1]))
        out['channels'][f'CH{i}'] = {'r_top': top, 'r_bot': bot, 'code': min(4095, round(4096 * r)),
                                     'role': 'open (pull-down only)' if not top else ('pot stand-in (mid-rail)'
                                                                                       if top == bot else 'divider')}
    ch = out['channels']
    for i in range(16):                  # auto-sequence per ADC: CH0..7 on A, CH8..15 on B, wrapping
        prev = ch[f'CH{(i - 1) % 8 + 8 * (i // 8)}']['code']
        ch[f'CH{i}']['kick_codes'] = round(abs(ch[f'CH{i}']['code'] - prev) * 12 / 1012)
    codes = sorted(v['code'] for v in out['channels'].values() if v['r_top'])
    out['min_gap_codes'] = min(b - a for a, b in zip(codes, codes[1:]))
    return out


# ---------------------------------------------------------------- PCB (KiCad python)
def pcb(s, sch):
    import pcbnew
    from pcbgen import Board
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from gen_unit_pod_pcb import pack_into
    geo = I.load('distal_port')['geometry']
    top = geo['adapter_top']
    W, L = s['size']
    assert abs(W - geo['pod_w']) < 1e-6, f'adapter width {W} != pod width {geo["pod_w"]}'
    p1 = (geo['socket_pin1'][0], geo['socket_pin1'][1] - top)
    holes = [(x, y - top) for x, y in geo['holes']]
    out = os.path.join(AD, s['name'], s['name'] + '.kicad_pcb')
    b = Board(sch, out, W, L, layers=2, classes=CLASSES)
    b.tht_clear = 0.8                    # header pins are hand-soldered on this (front) side
    b.place_header('J1', *p1, back=True)
    b.mounting_holes(holes, size='M2')
    hy1 = b.bx(b.FP['J1'])[3]            # header courtyard bottom (back side; its pins come through the front)
    row1 = hy1 + 2.4
    xs = [W / 2 + (i - 7.5) * ROW_PITCH for i in range(16)]
    if 'connector' in s:
        b.edge('J2', s['connector']['edge'], W / 2, overhang=0.0)   # flush: the silk at its mouth stays on the board
        for i in range(16):
            b.add(f'R{10 + i}', xs[i], row1, 90, center=True)
        cy0 = b.bx(b.FP['J2'])[1]
        pack_into(b, ['R1'], [(b.bx(b.FP['J2'])[2] + 0.4, row1 + 2.0, W - 0.6, L - 0.6),
                              (0.6, row1 + 2.0, b.bx(b.FP['J2'])[0] - 0.4, L - 0.6),
                              (0.6, row1 + 1.8, W - 0.6, cy0 - 0.3)])
    else:
        row2 = row1 + 4.0
        for i in range(16):
            b.add(f'R{10 + i}', xs[i], row1, 90, center=True)
            b.add(f'R{30 + i}', xs[i], row2, 90, center=True)
        y = row2 + 4.6
        for h in s['breakout']:
            n = len(h['pins'])
            b.place_header(h['ref'], W / 2 - (n - 1) / 2 * 2.54, y)
            b.text(h['value'], W / 2 - (n - 1) / 2 * 2.54 - 2.6 - 0.3 * len(h['value']), y, pcbnew.F_SilkS, 0.6)
            b.FP[h['ref']].Reference().SetVisible(False)      # the row label names it
            y += 4.0
        assert y - 4.0 + 1.6 < L - 0.5, f'breakout headers run off the board ({y - 4.0 + 1.6:.1f} > {L - 0.5})'
        pack_into(b, ['R1'], [(W - 6.0, row2 + 2.2, W - 0.6, L - 0.6), (0.6, row2 + 2.2, 6.0, L - 0.6)])
    b.check_placed()
    b.text('1', p1[0] - 2.0, p1[1], pcbnew.F_SilkS, 0.8)
    label = f'{s["name"].upper().replace("_", " ")} rev A  ID {s["id"]}'
    if 'breakout' in s:
        b.text(label, W / 2, L - 1.0, pcbnew.F_SilkS, 0.7)
        b.text('POD SIDE (header)', W / 2, L - 1.0, pcbnew.B_SilkS, 0.7)
    else:                                # front: header joints, R row and FPC leave no room; the back is free
        b.text(label, W / 2, L - 2.4, pcbnew.B_SilkS, 0.7)
        b.text('POD SIDE (header)', W / 2, L - 1.2, pcbnew.B_SilkS, 0.7)
    b.outline()
    b.save()
    return out


def run(name, route_it=True):
    s = load_spec(name)
    print(f'{name}: {check_spec(s)}')
    e = emit(s)
    sch = write_sch(s, e)
    print(f'{name}: {len(e.P)} parts')
    if 'dividers' in s:
        x = expected(s)
        json.dump(x, open(os.path.join(AD, name, 'surrogate_expected.json'), 'w'), indent=1)
        print(f'{name}: surrogate_expected.json, min gap {x["min_gap_codes"]} codes')
    try:
        import pcbnew  # noqa: F401
    except ImportError:
        return
    from pcbgen import route, post_route, drc, drc_summary, add_gnd_pours, mating
    p = pcb(s, sch)
    pod = os.path.join(KI, 'unit_pod', 'unit_pod.kicad_pcb')
    bad = mating(pod, 'J2', p, 'J1', (0.0, I.load('distal_port')['geometry']['adapter_top']))
    print(f'{name} header on pod J2:', 'OK, 24 pads aligned' if not bad else f'MISALIGNED {bad}')
    if bad:
        sys.exit(1)
    if route_it:
        print(route(p, passes=40).splitlines()[-1])
        add_gnd_pours(p)
        print(post_route(p))
        print(drc_summary(drc(p)))


if __name__ == '__main__':
    names = [a for a in sys.argv[1:] if not a.startswith('--')] or sorted(
        f[:-5] for f in os.listdir(SPECS) if f.endswith('.json'))
    for n in names:
        run(n, '--no-route' not in sys.argv)
