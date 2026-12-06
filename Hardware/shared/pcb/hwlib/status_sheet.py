"""Build Hardware/shared/pcb_status.xlsx: production-readiness tracker for every PCB in boards.json.

    python3 shared/pcb/hwlib/status_sheet.py          (needs openpyxl; calls status_collect.py under KiCad's python)

Automated columns (grey headers) are refreshed from the live checks on every run. Manual columns (yellow headers)
and the whole Items sheet are yours: their values are read back from the existing workbook and kept. Rows are only
seeded the first time a board or the Items sheet appears.
"""
import hashlib, json, os, subprocess, sys
from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(HW, 'shared', 'pcb_status.xlsx')
KICAD_PY = '/usr/bin/python3'

FONT = 'Arial'
FILL = {'PASS': 'C6EFCE', 'WARN': 'FFEB9C', 'FAIL': 'FFC7CE', 'TODO': 'FF00CC', 'RERUN': 'F8CBAD', 'N/A': 'FFFFFF'}
EMO = {'PASS': '🟢', 'WARN': '🟡', 'FAIL': '🔴', 'TODO': '⚪', 'RERUN': '🟠', 'N/A': '➖'}
STATUSES = [f'{EMO[s]} {s}' for s in FILL]          # cell values: stoplight + word (formulas search the word)
AUTO_HDR, MAN_HDR, CALC_HDR = 'D9E1F2', 'FFF2CC', 'E2EFDA'


def lab(s):
    return f'{EMO[s]} {s}'


def norm(v):
    """A status in any spelling ('PASS', '🟢 PASS') -> its stoplight label; anything else unchanged."""
    if isinstance(v, str):
        w = v.split()[-1] if v.split() else v
        if w in EMO:
            return lab(w)
    return v


def cnt(rng, word):
    """Cells in rng containing a status word (SUMPRODUCT/SEARCH: same result in Calc and Excel)."""
    return f'SUMPRODUCT(--ISNUMBER(SEARCH("{word}",{rng})))'

# ---------------------------------------------------------------- board metadata (static)
META = {
    'carrier':       ('Battle Console', 'Host backplane', 'USB-A x6, barrels, buck, LDO, ESP32-S3, hub socket'),
    'hub_module':    ('Battle Console', 'Daughterboard (tier C)', '2x USB2514B cascaded on a 2x13 header'),
    'unit_host':     ('Unit Sensor A', 'Host (bench)', 'ESP32-S3, USB-C, battery, dorsal/FMG connectors, module sockets'),
    'unit_power':    ('Unit Sensor A', 'Daughterboard (tier C)', 'MCP73831 charger, power path, AP2112K LDO'),
    'unit_frontend': ('Unit Sensor A', 'Daughterboard (tier C)', 'Distal FPC, CD74HC4067 mux, switched pull-down, buffer'),
    'loopback':      ('Unit Sensor A', 'Bench fixture', 'Known resistors on all 16 channels for the self-test'),
    'dorsal_pod':    ('Unit Sensor A', 'Cable peripheral', 'LSM6DSO32 IMU on GH-6, IR LED (DNP)'),
}

# ---------------------------------------------------------------- columns
AUTO = ['ERC', 'DRC', 'Connectivity', 'checks.py', 'Vias in pads', 'Vias < 0.15 mm', 'SMT overlay', 'BOM audit',
        'JLC files fresh']
MANUAL = ['JLC DFM (PCB)', 'JLC DFM (SMT)', 'JLC assembly preview', 'KiCad review pass', '1:1 paper print',
          'Stock at order qty']
HEAD = (['Board', 'Product', 'Kind', 'Contents', 'Layers', 'Size (mm)', 'Assembled placements', 'Hand-solder parts',
         'JLC extended parts'] + AUTO + MANUAL +
        ['Readiness', 'Open items', 'Open: your actions', 'Blocking open', 'Production ready?', 'Next action',
         'Last PCB commit', 'Notes', 'DFM PCB fingerprint', 'DFM SMT fingerprint'])
FP_COLS = {'JLC DFM (PCB)': 'DFM PCB fingerprint', 'JLC DFM (SMT)': 'DFM SMT fingerprint'}
MANUAL_KEEP = MANUAL + ['Next action', 'Notes'] + list(FP_COLS.values())

SEED_MANUAL = {   # first-time values; afterwards the workbook is the source
    'carrier':       ['TODO', 'TODO', 'TODO', 'TODO', 'TODO', 'TODO', 'KiCad review: USB skew, hub/buck layout; then JLC DFM'],
    'hub_module':    ['TODO', 'TODO', 'TODO', 'TODO', 'TODO', 'TODO', 'KiCad review: decoupling + crystals near the QFNs, USB skew; then JLC DFM'],
    'unit_host':     ['RERUN', 'RERUN', 'TODO', 'TODO', 'TODO', 'TODO', 'Re-export gerbers + jlc/ BOM/CPL, re-run JLC DFM (vias moved since the 20:21 run)'],
    'unit_power':    ['RERUN', 'RERUN', 'TODO', 'TODO', 'TODO', 'TODO', 'Re-run JLC DFM on the regenerated board; check D1 polarity in the preview'],
    'unit_frontend': ['RERUN', 'RERUN', 'TODO', 'TODO', 'TODO', 'TODO', 'Upload the 21:00 jlc/ CPL (U2 now 180 deg) and re-run SMT DFM; nudge the U1 vias'],
    'loopback':      ['TODO', 'TODO', 'TODO', 'TODO', 'N/A', 'TODO', 'First JLC DFM run'],
    'dorsal_pod':    ['TODO', 'TODO', 'TODO', 'TODO', 'TODO', 'TODO', 'First JLC DFM run; check LSM6DSO32 stock (12 in Oct 2026)'],
}
SEED_NOTES = {
    'unit_host':  'JLC DFM 2026-12-05 20:21: PCB flags all understood (USB-C pad overlap/slots, silk); SMT run used a stale CPL',
    'unit_power': 'JLC DFM 2026-12-05 20:33 (old layout): SOT-23-5 quarter-turn and header spacing, both fixed since',
    'unit_frontend': 'JLC DFM 20:56 (current layout): SMT U2 MCP6001 rotated wrong (JLC package is -BR) -> CPL fitted 270->180 at 21:00. PCB: pad spacing / mask-exposing-trace dangers = same-net vias 0.005-0.03 mm from U1 pins, walled in by tracks (hand nudge). J2 0.08 mm to edge and silk-to-hole are accepted.',
    'loopback':   '1:1 print N/A: FPC print waived 2026-12-05; no other hand connector',
}

# Items: (board, item, category, owner, blocking, status, source)
SEED_ITEMS = [
    ('all', 'Re-export gerbers and upload jlc/<board>_bom_jlc.csv + _cpl_jlc.csv (not the plugin production/ files)', 'JLC', 'You', 'Y', 'Open', 'chat 2026-12-05'),
    ('all', 'JLC assembly preview: rotation, polarity and pin 1 of every placed part', 'JLC', 'You', 'Y', 'Open', 'roadmap Phase 4'),
    ('all', 'Live stock at the order quantity; accept the extended-part count', 'Sourcing', 'You', 'Y', 'Open', 'roadmap Phase 4'),
    ('all', 'Fill the footprint cache for NOT CHECKED parts: smt_check.py <pcb> --fetch', 'Verification', 'You', 'N', 'Open', 'smt_check.py'),
    ('all', 'SW_PCM12 still "replace": add an MSK12C02 footprint before switching (carrier SW1, host SW1)', 'Sourcing', 'Claude', 'N', 'Open', 'parts.csv'),
    ('carrier', 'USB skew: Route > Tune Skew on each pair, worst first (8 pairs over 1.25 mm)', 'Layout', 'You', 'Y', 'Open', 'carrier/REMAINING.md #1'),
    ('carrier', 'HOST pair ~80 mm: shorten if anything is re-placed', 'Layout', 'You', 'N', 'Open', 'carrier/REMAINING.md #2'),
    ('carrier', 'Buck: tighten input cap / IC / inductor loop (TPS565208 datasheet section 10.2)', 'Layout', 'You', 'Y', 'Open', 'carrier/REMAINING.md #4'),
    ('carrier', 'ESP antenna: no copper under it on any layer', 'Layout', 'You', 'Y', 'Open', 'carrier/REMAINING.md #5'),
    ('carrier', 'Hole-to-hole warnings and silkscreen tidy', 'Layout', 'You', 'N', 'Open', 'carrier/REMAINING.md #6-7'),
    ('carrier', 'Confirm 90 ohm USB geometry (0.19/0.13 mm) in JLC impedance calculator', 'JLC', 'You', 'Y', 'Open', 'carrier/REMAINING.md'),
    ('carrier', 'Chassis fit: build123d needs the Battle Console .venv recreated', 'Mechanical', 'You', 'N', 'Open', 'roadmap off-path'),
    ('carrier', 'Vias < 0.15 mm from pads: nudge by hand (see VV Detail)', 'Layout', 'You', 'N', 'Open', 'post_route'),
    ('hub_module', 'Move 100 nF decoupling to the VDD pins, crystals within ~5 mm of XTALIN/XTALOUT, re-route', 'Layout', 'You', 'Y', 'Open', 'carrier/REMAINING.md #3'),
    ('hub_module', 'RN strap arrays next to the PRTPWR pins (routing walled in once; re-routed)', 'Layout', 'You', 'N', 'Open', 'chat 2026-12-05'),
    ('hub_module', 'USB skew tuning (8 of 9 pairs over 1.25 mm)', 'Layout', 'You', 'Y', 'Open', 'carrier/REMAINING.md #1'),
    ('hub_module', 'Crystal CL 12 pF unverified: get the Yangxing X322524MSB4SI datasheet', 'Design', 'Claude', 'Y', 'Open', 'datasheet_audit.md'),
    ('hub_module', 'Parts under the module stay below 8 mm (socket 8.5 mm)', 'Mechanical', 'You', 'N', 'Open', 'carrier/REMAINING.md #8'),
    ('unit_host', 'Antenna keep-out: no pour under U1 antenna on either layer', 'Layout', 'You', 'Y', 'Open', 'Unit REMAINING.md #4'),
    ('unit_host', 'Silkscreen: power-switch ON side, battery + at PH pin 1, tidy refs', 'Layout', 'You', 'N', 'Open', 'Unit REMAINING.md #6'),
    ('unit_host', 'Check your LiPo lead polarity against PH pin 1 = +BATT before plugging in', 'Bring-up', 'You', 'N', 'Open', 'verification_gate.md'),
    ('unit_host', 'GH-6 cable to the pod must be 1:1 (many prebuilt GH cables are reversed)', 'Bring-up', 'You', 'N', 'Open', 'Unit REMAINING.md #3'),
    ('unit_host', 'Vias < 0.15 mm from pads: nudge by hand (see VV Detail)', 'Layout', 'You', 'N', 'Open', 'post_route'),
    ('unit_power', 'Assembly preview: D1 (red LED) polarity after the 180 deg fit', 'JLC', 'You', 'Y', 'Open', 'smt_check 2026-12-05'),
    ('unit_frontend', 'Insole tail orientation: which way it enters J2 (double-sided contacts); self-test shows a reversed tail as a permutation', 'Design', 'You', 'N', 'Open', 'Unit REMAINING.md #1'),
    ('unit_frontend', 'Assembly preview: J2 pin 1 on the right (footprint renumbered 2026-12-05)', 'JLC', 'You', 'Y', 'Open', 'chat 2026-12-05'),
    ('unit_frontend', 'Keep the MUX_COM / pull-down / buffer node short', 'Layout', 'You', 'N', 'Open', 'Unit REMAINING.md #5'),
    ('unit_frontend', 'Vias < 0.15 mm from pads around the mux: nudge by hand', 'Layout', 'You', 'N', 'Open', 'post_route'),
    ('loopback', 'FFC must be straight pin n to pin n: meter pin 7 to pin 7 before powering', 'Bring-up', 'You', 'N', 'Open', 'Unit REMAINING.md #2'),
    ('dorsal_pod', 'LSM6DSO32 stock (12 at JLC in Oct 2026); fallback Adafruit breakout on the GH-6', 'Sourcing', 'You', 'Y', 'Open', 'Unit REMAINING.md'),
]


# ---------------------------------------------------------------- automated status words
# Reviewed findings that are not defects: a WARN whose detail is exactly this reads PASS ("ACCEPTED: ...").
# Anything new or different on the same board stays WARN. (board, column): (exact detail, reason, date)
ACCEPTED = {
    ('dorsal_pod', 'ERC'): ("0 errors, 2 warnings ['pin_to_pin']",
                            'SA0 and SDx tied to GND on purpose; KiCad flags any bidirectional pin sharing a net with '
                            'the GND PWR_FLAG', '2026-12-05'),
    ('carrier', 'BOM audit'): ('SW_PCM12', 'SW_PCM12 marked replace for cost only (hand-soldered, not JLC-assembled); '
                               'switch to MSK12C02 at the next revision', '2026-12-05'),
    ('unit_host', 'BOM audit'): ('SW_PCM12', 'SW_PCM12 marked replace for cost only (hand-soldered, not JLC-assembled); '
                                 'switch to MSK12C02 at the next revision', '2026-12-05'),
}


def accept(board, s):
    for (b, col), (match, why, when) in ACCEPTED.items():
        if b == board and col in s and s[col][0] == 'WARN':
            det = s[col][1]
            ok = (det == match) if col == 'ERC' else (match in det and det.upper().count('REPLACE') == 1 and det.count(' | ') == 0)
            if ok:
                s[col] = ('PASS', f'ACCEPTED {when}: {why}. Raw: {det}')
    return s


def auto_status(r):
    """{column: (status, detail)} from one board's collected record."""
    s = {}
    e = r['erc']
    s['ERC'] = (('FAIL' if e.get('errors') else 'WARN' if e.get('warnings') else 'PASS'),
                f"{e.get('errors')} errors, {e.get('warnings')} warnings {e.get('types') or ''}".strip())
    d = r['drc']
    hard_w = {k: v for k, v in d['warnings'].items() if not k.startswith(('silk', 'text'))}
    s['DRC'] = (('FAIL' if d['errors'] else 'WARN' if hard_w else 'PASS'),
                f"errors {d['errors'] or 0}; warnings {d['warnings'] or 'none'}")
    s['Connectivity'] = ('FAIL' if d['unconnected'] or d['parity'] else 'PASS',
                         f"unconnected {d['unconnected']}, schematic parity {d['parity']}")
    c = r['checks']
    s['checks.py'] = (('FAIL' if c['errors'] else 'WARN' if c['warnings'] else 'PASS'),
                      f"{c['errors']} errors, {c['warnings']} warnings" + (f": {'; '.join(c['findings'])}" if c['findings'] else ''))
    v = r['vias']
    s['Vias in pads'] = ('FAIL' if v['in_pad'] else 'PASS', ', '.join(v['in_pad']) or 'none')
    s['Vias < 0.15 mm'] = ('WARN' if v['close'] else 'PASS', ', '.join(v['close']) or 'none')
    m = r['smt']
    if 'error' in m:
        s['SMT overlay'] = ('FAIL', m['error'])
    else:
        s['SMT overlay'] = (('FAIL' if m['errors'] else 'WARN' if m['not_checked'] else 'PASS'),
                            f"{m['ok']} of {m['total']} OK" + (f"; errors {', '.join(m['errors'])}" if m['errors'] else '') +
                            (f"; not cached {', '.join(m['not_checked'])}" if m['not_checked'] else ''))
    bm = r['bom']
    s['BOM audit'] = ('PASS' if bm['clean'] else 'WARN', 'clean' if bm['clean'] else ' | '.join(bm['findings']))
    j = r['jlc']
    s['JLC files fresh'] = ('PASS' if j.get('fresh') else 'FAIL',
                            f"exported {j.get('exported')}, {j.get('placements')} placements" if j.get('present') else 'missing')
    return s


# ---------------------------------------------------------------- workbook
def keep_manual():
    """{board: {column: value}} and the Items rows from an existing workbook."""
    if not os.path.exists(OUT):
        return {}, None
    wb = load_workbook(OUT)
    man = {}
    if 'Boards' in wb.sheetnames:
        ws = wb['Boards']
        hdr = {ws.cell(1, c).value: c for c in range(1, ws.max_column + 1)}
        for row in range(2, ws.max_row + 1):
            name = ws.cell(row, hdr.get('Board', 1)).value
            if name:
                man[name] = {k: ws.cell(row, hdr[k]).value for k in MANUAL_KEEP if k in hdr}
    items = None
    if 'Items' in wb.sheetnames:
        ws = wb['Items']
        items = [tuple(ws.cell(r, c).value for c in range(1, 8)) for r in range(2, ws.max_row + 1)
                 if any(ws.cell(r, c).value for c in range(1, 8))]
    return man, items


def style_header(ws, row, cols, fills):
    thin = Side(style='thin', color='999999')
    for c, f in zip(range(1, cols + 1), fills):
        cell = ws.cell(row, c)
        cell.font = Font(name=FONT, bold=True, size=10)
        cell.fill = PatternFill('solid', fgColor=f)
        cell.alignment = Alignment(wrap_text=True, vertical='center', horizontal='center')
        cell.border = Border(bottom=thin, top=thin, left=thin, right=thin)


def status_rules(ws, rng):
    for st, col in FILL.items():
        if st == 'N/A':
            continue
        tl = rng.split(':')[0].replace('$', '')
        loud = st == 'TODO'                       # not done yet: has to shout
        ws.conditional_formatting.add(rng, FormulaRule(formula=[f'ISNUMBER(SEARCH("{st}",{tl}))'],
                                                       fill=PatternFill('solid', fgColor=col),
                                                       font=Font(name=FONT, bold=True, color='FFFFFF') if loud else None))


SPECTRUM = [(0.0, (0xE5, 0x1F, 0x1F)), (0.25, (0xFF, 0x8C, 0x00)), (0.5, (0xFF, 0xD6, 0x00)),
            (0.75, (0x3C, 0xB0, 0x43)), (1.0, (0x1E, 0x6F, 0xE0))]      # red, orange, yellow, green, blue


def spectrum(x):
    for (a, ca), (b, cb) in zip(SPECTRUM, SPECTRUM[1:]):
        if x <= b:
            t = (x - a) / (b - a)
            return ''.join(f'{round(u + (v - u) * t):02X}' for u, v in zip(ca, cb))
    return ''.join(f'{v:02X}' for v in SPECTRUM[-1][1])


def readiness_rules(ws, rng):
    """Percent cells coloured along red-orange-yellow-green-blue in 5 % bands (Excel scales stop at 3 colours)."""
    tl = rng.split(':')[0]
    for i in range(20):
        lo, hi = i / 20, (i + 1) / 20
        cond = f'AND(ISNUMBER({tl}),{tl}>={lo},{tl}<{hi})' if i < 19 else f'AND(ISNUMBER({tl}),{tl}>={lo})'
        dark = (lo + hi) / 2 < 0.12 or (lo + hi) / 2 > 0.62
        ws.conditional_formatting.add(rng, FormulaRule(formula=[cond], fill=PatternFill('solid', fgColor=spectrum((lo + hi) / 2)),
                                                       font=Font(name=FONT, bold=True, color='FFFFFF' if dark else '000000')))


# ---------------------------------------------------------------- verification gate (checklist x boards)
B = ['carrier', 'hub_module', 'unit_host', 'unit_power', 'unit_frontend', 'loopback', 'dorsal_pod']
ESP, MODS = {'carrier', 'unit_host'}, {'carrier', 'hub_module', 'unit_host', 'unit_power', 'unit_frontend'}


def only(boards, st='PASS'):
    return {b: (st if b in boards else 'N/A') for b in B}


ALL_TODO = {b: 'TODO' for b in B}
# (section, check, how it is checked, source): source is a Boards column name (live formula) or a seed dict (yours)
GATE = [
    ('Automated (live from Boards)', 'ERC', 'kicad-cli schematic rules', 'ERC'),
    ('Automated (live from Boards)', 'DRC', 'kicad-cli design rules', 'DRC'),
    ('Automated (live from Boards)', 'Connectivity (unconnected + parity)', 'DRC', 'Connectivity'),
    ('Automated (live from Boards)', 'checks.py: ESP rules, interface contracts, jumpers, LCSC', 'hwlib/checks.py', 'checks.py'),
    ('Automated (live from Boards)', 'No vias in SMD pads', 'status_collect', 'Vias in pads'),
    ('Automated (live from Boards)', 'Vias >= 0.15 mm from SMD pads', 'status_collect', 'Vias < 0.15 mm'),
    ('Automated (live from Boards)', 'CPL vs JLC footprints (rotation, pin 1, centre)', 'hwlib/smt_check.py', 'SMT overlay'),
    ('Automated (live from Boards)', 'BOM audit', 'hwlib/bom.py --audit', 'BOM audit'),
    ('Automated (live from Boards)', 'JLC BOM/CPL newer than the PCB', 'jlc/ timestamps', 'JLC files fresh'),
    ('Design', 'VERIFY tags resolved', 'datasheet_audit.md', {**only(B), 'hub_module': 'TODO'}),
    ('Power-on state', 'ESP EN RC; GPIO0 pull-up + BOOT; GPIO3/45/46 unloaded', 'netlist + checks.py', only(ESP)),
    ('Power-on state', 'SNS_EN 100k gate pull-up: 3V3_SNS off through boot', 'netlist', only({'unit_frontend'})),
    ('Power-on state', 'LDO_EN driven by the power switch, never floating', 'netlist', only({'unit_power', 'unit_host'})),
    ('Power-on state', 'IMU_INT 10k pull-down (no I3C latch)', 'netlist', only({'dorsal_pod'})),
    ('Power-on state', 'IR_GATE gate pull-down (driver DNP)', 'netlist', only({'dorsal_pod'})),
    ('Power-on state', 'Hub RESET_N RC on module + header pin from backplane', 'netlist', only({'carrier', 'hub_module'})),
    ('Polarity', 'Barrel pin 1 (centre) = +12V, SMBJ12A cathode on +12V', 'netlist', only({'carrier'})),
    ('Polarity', 'PH-2 pin 1 = +BATT', 'netlist', only({'unit_host'})),
    ('Polarity', 'Your LiPo lead checked against PH pin 1 before plugging in', 'meter', only({'unit_host'}, 'TODO')),
    ('Polarity', 'Silkscreen + marks on battery and barrel connectors', 'KiCad', only({'carrier', 'unit_host'}, 'TODO')),
    ('Polarity', 'Polarised parts (LEDs, diodes) correct in the JLC preview', 'JLC preview', only({'carrier', 'unit_host', 'unit_power', 'dorsal_pod'}, 'TODO')),
    ('Connectors', 'Module headers mate pin by pin (B.Cu module over F.Cu socket)', 'pcbgen mating()', only(MODS)),
    ('Connectors', 'FPC contact side and pin 1 vs datasheet section A-A', 'datasheet + JLC preview', only({'unit_frontend', 'loopback'}, 'TODO')),
    ('Connectors', 'FFC straight pin n to pin n (meter pin 7 to 7)', 'meter', only({'unit_frontend', 'loopback'}, 'TODO')),
    ('Connectors', 'GH-6 cable 1:1 (prebuilt GH cables are often reversed)', 'meter', only({'unit_host', 'dorsal_pod'}, 'TODO')),
    ('Connectors', '1:1 paper print vs real parts', 'print', '1:1 paper print'),
    ('Layout review', 'KiCad review list done (REMAINING.md)', 'KiCad', 'KiCad review pass'),
    ('JLC', 'JLC DFM: PCB', 'JLC upload', 'JLC DFM (PCB)'),
    ('JLC', 'JLC DFM: SMT', 'JLC upload', 'JLC DFM (SMT)'),
    ('JLC', 'Assembly preview: rotation, polarity, pin 1 of every part', 'JLC preview', 'JLC assembly preview'),
    ('JLC', 'Stock at the order quantity', 'JLC / LCSC', 'Stock at order qty'),
    ('JLC', 'Extended-part count accepted (feeder fees)', 'JLC quote', ALL_TODO),
]


def keep_gate():
    """{check: {board: value}} of the manual cells of an existing Verification Gate sheet."""
    if not os.path.exists(OUT):
        return {}
    wb = load_workbook(OUT)
    if 'Verification Gate' not in wb.sheetnames:
        return {}
    ws = wb['Verification Gate']
    hdr = {ws.cell(1, c).value: c for c in range(1, ws.max_column + 1)}
    out = {}
    for r in range(2, ws.max_row + 1):
        chk = ws.cell(r, hdr.get('Check', 2)).value
        if chk:
            out[chk] = {b: ws.cell(r, hdr[b]).value for b in B if b in hdr
                        and not str(ws.cell(r, hdr[b]).value or '').startswith('=')}
    return out


def build_gate(wb, names, col, prev):
    wg = wb.create_sheet('Verification Gate', 1)
    boards = [b for b in B if b in names]
    head = ['Section', 'Check', 'How'] + boards + ['Notes']
    for c, h in enumerate(head, 1):
        wg.cell(1, c, h)
    style_header(wg, 1, len(head), [CALC_HDR] * 3 + [MAN_HDR] * len(boards) + [MAN_HDR])
    brow = {n: i + 2 for i, n in enumerate(names)}
    thin = Side(style='thin', color='BFBFBF')
    r = 2
    last_sec = None
    for sec, chk, how, src in GATE:
        wg.cell(r, 1, sec if sec != last_sec else None)
        last_sec = sec
        wg.cell(r, 2, chk)
        wg.cell(r, 3, how)
        live = isinstance(src, str)
        for j, b in enumerate(boards):
            cell = wg.cell(r, 4 + j)
            if live:
                cell.value = f'=Boards!{get_column_letter(col[src])}{brow[b]}'
                cell.fill = PatternFill('solid', fgColor='F2F2F2')
                cell.font = Font(name=FONT, size=10, italic=True)
            else:
                v = (prev.get(chk) or {}).get(b)
                cell.value = norm(v if v not in (None, '') else src.get(b, 'TODO'))
                cell.font = Font(name=FONT, size=10)
            cell.alignment = Alignment(horizontal='center', vertical='top')
            cell.border = Border(bottom=thin)
        for c in (1, 2, 3):
            wg.cell(r, c).font = Font(name=FONT, size=10, bold=(c == 1), italic=(c == 3 or live) and c != 1)
            wg.cell(r, c).alignment = Alignment(vertical='top', wrap_text=True)
            wg.cell(r, c).border = Border(bottom=thin)
        r += 1
    last = r - 1
    first_b, last_b = get_column_letter(4), get_column_letter(3 + len(boards))
    wg.cell(r, 2, 'GATE RESULT').font = Font(name=FONT, size=10, bold=True)
    wg.cell(r + 1, 2, 'Checks passed').font = Font(name=FONT, size=10, italic=True)
    for j in range(len(boards)):
        L = get_column_letter(4 + j)
        rng = f'{L}2:{L}{last}'
        c = wg.cell(r, 4 + j, f'=IF({cnt(rng, "FAIL")}+{cnt(rng, "TODO")}+{cnt(rng, "RERUN")}=0,"🟢 PASSED",'
                              f'IF({cnt(rng, "FAIL")}>0,"🔴 FAILED","⚪ OPEN"))')
        c.font = Font(name=FONT, size=10, bold=True)
        c.alignment = Alignment(horizontal='center')
        c2 = wg.cell(r + 1, 4 + j, f'={cnt(rng, "PASS")}&" of "&(ROWS({rng})-{cnt(rng, "N/A")})')
        c2.font = Font(name=FONT, size=10)
        c2.alignment = Alignment(horizontal='center')
    status_rules(wg, f'{first_b}2:{last_b}{last}')
    res = f'{first_b}{r}:{last_b}{r}'
    for word, f in (('PASSED', 'PASS'), ('FAILED', 'FAIL'), ('OPEN', 'TODO')):
        wg.conditional_formatting.add(res, FormulaRule(formula=[f'ISNUMBER(SEARCH("{word}",{first_b}{r}))'],
                                                       fill=PatternFill('solid', fgColor=FILL[f])))
    dv = DataValidation(type='list', formula1='"' + ','.join(STATUSES) + '"', allow_blank=True)
    wg.add_data_validation(dv)
    dv.add(f'{first_b}2:{last_b}{last}')
    for c, w in zip(range(1, len(head) + 1), [17, 50, 20] + [13] * len(boards) + [40]):
        wg.column_dimensions[get_column_letter(c)].width = w
    wg.row_dimensions[1].height = 30
    wg.freeze_panes = 'D2'
    wg.cell(r + 3, 2, 'Grey italic cells are live from the Boards sheet (change them there). Yellow-header cells are '
                      'yours: pick a status from the dropdown. Kept when the workbook is regenerated.').font = \
        Font(name=FONT, size=9, italic=True)


def fingerprints(rec):
    """Short hashes of what a JLC DFM run sees: the .kicad_pcb (gerbers) and the jlc/ BOM + CPL."""
    pcb = os.path.join(HW, rec['pcb'])
    d, n = os.path.join(os.path.dirname(pcb), 'jlc'), os.path.splitext(os.path.basename(pcb))[0]
    h = lambda fs: hashlib.sha1(b''.join(open(f, 'rb').read() for f in fs if os.path.exists(f))).hexdigest()[:10]
    return {'DFM PCB fingerprint': h([pcb]),
            'DFM SMT fingerprint': h([os.path.join(d, f'{n}_bom_jlc.csv'), os.path.join(d, f'{n}_cpl_jlc.csv')])}


def build(data, man, items, gate_prev=None):
    gate_prev = gate_prev or {}
    wb = Workbook()
    ws = wb.active
    ws.title = 'Boards'
    names = [n for n in META if n in data['boards']] + [n for n in data['boards'] if n not in META]
    n_items = 300                                   # Items rows referenced by the formulas
    col = {h: i + 1 for i, h in enumerate(HEAD)}
    L = lambda h: get_column_letter(col[h])
    first_vv, last_vv = L(AUTO[0]), L(MANUAL[-1])

    fills = ([CALC_HDR] * 9 + [AUTO_HDR] * len(AUTO) + [MAN_HDR] * len(MANUAL) +
             [CALC_HDR] * 5 + [MAN_HDR, CALC_HDR, MAN_HDR, AUTO_HDR, AUTO_HDR])
    for h, c in col.items():
        ws.cell(1, c, h)
    style_header(ws, 1, len(HEAD), fills)

    for i, n in enumerate(names):
        r, rec = i + 2, data['boards'][n]
        meta = META.get(n, ('', '', ''))
        a = accept(n, auto_status(rec))
        seed = SEED_MANUAL.get(n, ['TODO'] * len(MANUAL) + [''])
        prev = man.get(n, {})
        vals = {'Board': n, 'Product': meta[0], 'Kind': meta[1], 'Contents': meta[2], 'Layers': rec['layers'],
                'Size (mm)': f"{rec['w']:g} x {rec['h']:g}", 'Assembled placements': rec['jlc'].get('placements'),
                'Hand-solder parts': len(rec['checks']['hand']), 'JLC extended parts': rec['checks']['extended'],
                'Last PCB commit': rec['commit']['last'] + (' (uncommitted edits)' if rec['commit']['dirty'] else '')}
        for k, v in zip(MANUAL + ['Next action'], seed):
            vals[k] = norm(prev.get(k) if prev.get(k) not in (None, '') else v)
        # DFM results are pinned to the files they ran on: the first regenerate after a PASS/WARN records a
        # fingerprint; if the board (PCB) or the BOM/CPL (SMT) changes afterwards the result reads RERUN
        fp = fingerprints(rec)
        for dcol, fcol in FP_COLS.items():
            st = str(vals[dcol] or '').split()[-1:] or ['']
            old = prev.get(fcol)
            if st[0] in ('PASS', 'WARN'):
                if not old:
                    vals[fcol] = fp[fcol]
                elif old != fp[fcol]:
                    vals[dcol], vals[fcol] = lab('RERUN'), None
                    cm = Comment(f'Set to RERUN automatically: the files changed since the recorded {st[0]} '
                                 f'(fingerprint {old} -> {fp[fcol]}).', 'status_sheet')
                    cm.width, cm.height = 300, 90
                    ws.cell(r, col[dcol]).comment = cm
                else:
                    vals[fcol] = old
            else:
                vals[fcol] = None
        # parts the overlay has no footprint for are covered by a JLC SMT DFM that ran on these exact files
        if (a['SMT overlay'][0] == 'WARN' and not rec['smt'].get('errors')
                and str(vals['JLC DFM (SMT)']).split()[-1:] in (['PASS'], ['WARN'])):
            a['SMT overlay'] = ('PASS', 'Uncached parts covered by JLC DFM (SMT) on these exact BOM/CPL files '
                                        f'(fingerprint {vals["DFM SMT fingerprint"]}). Raw: {a["SMT overlay"][1]}')
        for k, (st, det) in a.items():
            vals[k] = lab(st)
            cm = Comment(det[:1500], 'status_collect')
            cm.width, cm.height = 420, 160
            ws.cell(r, col[k]).comment = cm
        vals['Notes'] = prev.get('Notes') if prev.get('Notes') else SEED_NOTES.get(n, '')
        for k, v in vals.items():
            ws.cell(r, col[k], v)
        rng = f'{first_vv}{r}:{last_vv}{r}'
        ws.cell(r, col['Readiness'],
                f'=({cnt(rng, "PASS")}+0.5*{cnt(rng, "WARN")})/MAX(1,COLUMNS({rng})-{cnt(rng, "N/A")})')
        ws.cell(r, col['Readiness']).number_format = '0%'
        board = f'$A{r}'
        it = f'Items!$A$2:$A${n_items}'
        st_ = f'Items!$F$2:$F${n_items}'
        ws.cell(r, col['Open items'], f'=COUNTIFS({it},{board},{st_},"Open")+COUNTIFS({it},"all",{st_},"Open")')
        ws.cell(r, col['Open: your actions'],
                f'=COUNTIFS({it},{board},{st_},"Open",Items!$D$2:$D${n_items},"You")'
                f'+COUNTIFS({it},"all",{st_},"Open",Items!$D$2:$D${n_items},"You")')
        ws.cell(r, col['Blocking open'],
                f'=COUNTIFS({it},{board},{st_},"Open",Items!$E$2:$E${n_items},"Y")'
                f'+COUNTIFS({it},"all",{st_},"Open",Items!$E$2:$E${n_items},"Y")')
        ws.cell(r, col['Production ready?'],
                f'=IF(AND({cnt(rng, "FAIL")}+{cnt(rng, "TODO")}+{cnt(rng, "RERUN")}=0,'
                f'{L("Blocking open")}{r}=0),"🟢 READY","🔴 NOT READY")')

    last = len(names) + 1
    status_rules(ws, f'{first_vv}2:{last_vv}{last}')
    readiness_rules(ws, f'{L("Readiness")}2:{L("Readiness")}{last}')
    pr = f'{L("Production ready?")}2:{L("Production ready?")}{last}'
    ws.conditional_formatting.add(pr, CellIsRule(operator='equal', formula=['"🟢 READY"'], fill=PatternFill('solid', fgColor=FILL['PASS'])))
    ws.conditional_formatting.add(pr, CellIsRule(operator='equal', formula=['"🔴 NOT READY"'], fill=PatternFill('solid', fgColor=FILL['FAIL'])))
    dv = DataValidation(type='list', formula1='"' + ','.join(STATUSES) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f'{L(MANUAL[0])}2:{L(MANUAL[-1])}{last}')

    widths = {'Board': 15, 'Product': 14, 'Kind': 20, 'Contents': 38, 'Layers': 7, 'Size (mm)': 11,
              'Next action': 48, 'Notes': 48, 'Last PCB commit': 20, 'Production ready?': 13}
    for h, c in col.items():
        ws.column_dimensions[get_column_letter(c)].width = widths.get(h, 11)
    ws.row_dimensions[1].height = 45
    for row in ws.iter_rows(min_row=2, max_row=last):
        for cell in row:
            cell.font = Font(name=FONT, size=10)
            cell.alignment = Alignment(vertical='top', wrap_text=cell.column in (col['Contents'], col['Next action'], col['Notes']),
                                       horizontal='center' if col[AUTO[0]] <= cell.column <= col['Production ready?'] else 'left')
    ws.freeze_panes = 'B2'
    ws.cell(last + 2, 1, f"Automated columns refreshed {data['generated']} by status_sheet.py. Hover an automated "
                         f"cell for its detail; full numbers on the VV Detail sheet.").font = Font(name=FONT, italic=True, size=9)

    # ---------------- Items
    wi = wb.create_sheet('Items')
    ih = ['Board', 'Item', 'Category', 'Owner', 'Blocking', 'Status', 'Source']
    for c, h in enumerate(ih, 1):
        wi.cell(1, c, h)
    style_header(wi, 1, len(ih), [MAN_HDR] * len(ih))
    rows = items if items else SEED_ITEMS
    for r, row in enumerate(rows, 2):
        for c, v in enumerate(row, 1):
            cell = wi.cell(r, c, v)
            cell.font = Font(name=FONT, size=10)
            cell.alignment = Alignment(vertical='top', wrap_text=(c == 2))
    for c, w in zip(range(1, 8), (14, 80, 13, 9, 9, 9, 26)):
        wi.column_dimensions[get_column_letter(c)].width = w
    for formula1, colL in (('"' + ','.join(['all'] + names) + '"', 'A'), ('"You,Claude"', 'D'), ('"Y,N"', 'E'),
                           ('"Open,Done"', 'F'), ('"Layout,JLC,Sourcing,Design,Verification,Mechanical,Bring-up"', 'C')):
        v = DataValidation(type='list', formula1=formula1, allow_blank=True)
        wi.add_data_validation(v)
        v.add(f'{colL}2:{colL}{n_items}')
    wi.auto_filter.ref = f'A1:G{max(len(rows) + 1, 2)}'
    wi.freeze_panes = 'A2'
    wi.conditional_formatting.add(f'A2:G{n_items}', FormulaRule(formula=['$F2="Done"'], font=Font(name=FONT, color='999999', strike=True)))
    wi.conditional_formatting.add(f'A2:G{n_items}', FormulaRule(formula=['AND($F2="Open",$E2="Y")'], fill=PatternFill('solid', fgColor='FCE4D6')))

    # ---------------- VV Detail (automated)
    wd = wb.create_sheet('VV Detail')
    dh = ['Board', 'ERC', 'DRC errors', 'DRC warnings', 'Unconnected', 'Schematic parity', 'checks.py',
          'Vias in pads', 'Vias < 0.15 mm from pad', 'SMT overlay', 'SMT not cached', 'BOM audit', 'JLC export',
          'USB pairs (worst skew mm; > 1.25 listed)', 'Footprints', 'Hand-solder parts']
    for c, h in enumerate(dh, 1):
        wd.cell(1, c, h)
    style_header(wd, 1, len(dh), [AUTO_HDR] * len(dh))
    for i, n in enumerate(names):
        rec, a = data["boards"][n], accept(n, auto_status(data["boards"][n]))
        u = rec['usb']
        row = [n, a['ERC'][1], json.dumps(rec['drc']['errors']) if rec['drc']['errors'] else '0',
               ', '.join(f'{k} {v}' for k, v in rec['drc']['warnings'].items()) or 'none', rec['drc']['unconnected'],
               rec['drc']['parity'], a['checks.py'][1], a['Vias in pads'][1], a['Vias < 0.15 mm'][1],
               f"{rec['smt'].get('ok')} of {rec['smt'].get('total')} OK" + (f"; ERRORS {', '.join(rec['smt']['errors'])}" if rec['smt'].get('errors') else ''),
               ', '.join(rec['smt'].get('not_checked', [])) or 'none', a['BOM audit'][1], a['JLC files fresh'][1],
               (f"{u['pairs']} pairs, worst {u['worst']:.1f}; over: {', '.join(u['over_1p25']) or 'none'}" if u['pairs'] else 'no USB pairs'),
               rec['footprints'], ', '.join(rec['checks']['hand']) or 'none']
        for c, v in enumerate(row, 1):
            cell = wd.cell(i + 2, c, v)
            cell.font = Font(name=FONT, size=10)
            cell.alignment = Alignment(vertical='top', wrap_text=True)
    for c, w in zip(range(1, len(dh) + 1), (15, 22, 10, 30, 10, 9, 30, 14, 34, 22, 30, 40, 24, 30, 10, 40)):
        wd.column_dimensions[get_column_letter(c)].width = w
    wd.freeze_panes = 'B2'
    wd.cell(len(names) + 3, 1, f"Collected {data['generated']}. Unit-board USB is full speed: skew is informational there.").font = Font(name=FONT, italic=True, size=9)

    # ---------------- Legend
    wl = wb.create_sheet('Legend')
    lines = [
        ('How to use', ''),
        ('Regenerate', 'python3 shared/pcb/hwlib/status_sheet.py   (from Hardware/; needs KiCad installed). Close the file first.'),
        ('Grey-blue headers', 'Automated: overwritten on every run from the live checks. Hover a cell for its detail.'),
        ('Yellow headers', 'Yours: Boards manual columns, Next action, Notes, and the whole Items sheet are kept on regenerate.'),
        ('Green headers', 'Formulas: Readiness, open/blocking item counts, Production ready?'),
        ('Status values', '🟢 PASS / 🟡 WARN (passes with known, accepted findings) / 🔴 FAIL / ⚪ TODO (not run yet) / 🟠 RERUN (ran on an older layout) / ➖ N/A. Pick from the cell dropdown; typing the bare word also works.'),
        ('Accepted findings', 'A reviewed WARN that is not a defect reads PASS, hover text "ACCEPTED <date>: reason" (ACCEPTED in status_sheet.py). Only that exact finding: anything new on the board shows WARN again.'),
        ('DFM fingerprints', 'When a JLC DFM column is PASS/WARN, the next regenerate records a hash of the files it covers (.kicad_pcb for PCB, jlc/ BOM+CPL for SMT). If those files change later, that DFM column turns RERUN by itself. So: record the result, then regenerate before changing the board.'),
        ('SMT overlay + JLC', 'Parts the overlay has no cached footprint for count as checked when JLC DFM (SMT) is PASS/WARN on the same BOM/CPL files.'),
        ('Readiness', '(PASS + 0.5 x WARN) / applicable checks, over every VV column (automated + manual). Colour runs red (0 %) - orange - yellow - green - blue (100 %).'),
        ('Verification Gate', 'Checklist rows x boards. Grey rows are live formulas from the Boards sheet; yellow cells are yours. Bottom row: 🟢 PASSED when no cell is FAIL, TODO or RERUN.'),
        ('Production ready?', 'READY only when no VV column is FAIL, TODO or RERUN and the board has no open blocking item (board rows + "all" rows).'),
        ('', ''),
        ('Automated checks', ''),
        ('ERC', 'kicad-cli schematic electrical rules.'),
        ('DRC', 'kicad-cli design rules. WARN = non-cosmetic warnings (e.g. hole-to-hole); silkscreen-only warnings count as PASS.'),
        ('Connectivity', 'DRC unconnected items + schematic/PCB parity. Must be 0.'),
        ('checks.py', 'hwlib/checks.py: ESP32 pin rules, interface contracts, tier-A jumpers, JLC LCSC presence.'),
        ('Vias in pads', 'Unlocked vias touching an SMD pad (solder wicking; JLC DFM "via in pad"). Locked thermal grids allowed.'),
        ('Vias < 0.15 mm', 'Vias closer than 0.15 mm to an SMD pad, same net included (JLC DFM "pad spacing", "mask opening exposing trace").'),
        ('SMT overlay', 'hwlib/smt_check.py: JLC\'s own footprints (EasyEDA by LCSC, cached) placed per the CPL and checked pin by pin. WARN = parts not cached yet.'),
        ('BOM audit', 'hwlib/bom.py --audit: no generic parts, status of every part in parts.csv. WARN = a part marked replace.'),
        ('JLC files fresh', 'jlc/<board>_bom_jlc.csv and _cpl_jlc.csv exist and are newer than the .kicad_pcb.'),
        ('', ''),
        ('Manual checks', ''),
        ('JLC DFM (PCB/SMT)', 'Upload gerbers + jlc/ BOM and CPL at JLC; record the outcome. PASS = only understood flags left.'),
        ('JLC assembly preview', 'Rotation, polarity and pin 1 of every placed part in JLC\'s preview.'),
        ('KiCad review pass', 'The review list in carrier/REMAINING.md or Unit_Sensor/KiCAD/REMAINING.md.'),
        ('1:1 paper print', 'Connectors and modules against real parts (FPC waived 2026-12-05).'),
        ('Stock at order qty', 'Live JLC/LCSC stock for every part at the order quantity.'),
    ]
    for r, (k, v) in enumerate(lines, 1):
        a_, b_ = wl.cell(r, 1, k), wl.cell(r, 2, v)
        a_.font = Font(name=FONT, size=10, bold=(v == '' and k != ''))
        b_.font = Font(name=FONT, size=10)
        b_.alignment = Alignment(wrap_text=True, vertical='top')
    for i, (st, f) in enumerate(FILL.items()):
        c = wl.cell(len(lines) + 2 + i, 1, st)
        c.fill = PatternFill('solid', fgColor=f)
        c.font = Font(name=FONT, size=10)
    wl.column_dimensions['A'].width = 22
    wl.column_dimensions['B'].width = 110
    build_gate(wb, names, col, gate_prev)
    wb.save(OUT)


def main():
    p = subprocess.run([KICAD_PY, os.path.join(HERE, 'status_collect.py')], cwd=HW, capture_output=True, text=True)
    if p.returncode:
        sys.exit(p.stderr[-3000:])
    data = json.loads(p.stdout)
    man, items = keep_manual()
    build(data, man, items, keep_gate())
    print(f'wrote {OUT}: {len(data["boards"])} boards')


if __name__ == '__main__':
    main()
