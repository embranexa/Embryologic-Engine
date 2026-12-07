"""Minimal KiCad S-expression parser/serializer + symbol library helpers."""
import re, copy, os

TOK = re.compile(r'\s*(?:(\()|(\))|("(?:[^"\\]|\\.)*")|([^\s()"]+))')

class Q(str):
    """A quoted string atom."""

def parse(text):
    stack, cur = [], []
    for m in TOK.finditer(text):
        o, c, s, a = m.groups()
        if o:
            stack.append(cur); cur = []
        elif c:
            done = cur; cur = stack.pop(); cur.append(done)
        elif s is not None:
            cur.append(Q(s[1:-1].replace('\\"', '"').replace('\\\\', '\\')))
        elif a is not None:
            cur.append(a)
    return cur[0]

def dump(x, ind=0):
    if isinstance(x, list):
        simple = all(not isinstance(e, list) for e in x)
        if simple:
            return '(' + ' '.join(dump(e) for e in x) + ')'
        out = '(' + ' '.join(dump(e) for e in x if not isinstance(e, list))
        for e in x:
            if isinstance(e, list):
                out += '\n' + '\t' * (ind + 1) + dump(e, ind + 1)
        return out + '\n' + '\t' * ind + ')'
    if isinstance(x, Q):
        return '"' + x.replace('\\', '\\\\').replace('"', '\\"') + '"'
    return str(x)

def find(node, key):
    return [e for e in node if isinstance(e, list) and e and e[0] == key]

def find1(node, key):
    r = find(node, key)
    return r[0] if r else None

_libcache = {}
LIBDIR = '/usr/share/kicad/symbols'
HWLIB_SYMDIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'symbols'))

def load_lib(lib):
    if lib not in _libcache:
        d = HWLIB_SYMDIR if lib == 'hwlib' else LIBDIR      # project symbols: Hardware/shared/pcb/symbols/hwlib.kicad_sym
        _libcache[lib] = parse(open(os.path.join(d, lib + '.kicad_sym')).read())
    return _libcache[lib]

def get_symbol(lib, name):
    """Return a fully-resolved (extends flattened) symbol node named `lib:name`."""
    L = load_lib(lib)
    syms = {s[1]: s for s in find(L, 'symbol')}
    s = copy.deepcopy(syms[name])
    ext = find1(s, 'extends')
    if ext:
        parent = get_symbol(lib, ext[1])
        pname = ext[1]
        # child props override parent props
        cprops = {p[1]: p for p in find(s, 'property')}
        new = [e for e in parent if not (isinstance(e, list) and e and e[0] == 'property')]
        pprops = [p for p in find(parent, 'property')]
        props = []
        for p in pprops:
            props.append(cprops.pop(p[1], p))
        props += list(cprops.values())
        out = []
        for e in new:
            if isinstance(e, list) and e and e[0] == 'symbol':
                e = copy.deepcopy(e)
                e[1] = Q(name + e[1][len(pname.split(':')[-1]):])
            out.append(e)
        # insert properties after header atoms/flags (before first unit symbol)
        idx = next(i for i, e in enumerate(out) if isinstance(e, list) and e and e[0] == 'symbol')
        out[idx:idx] = props
        s = out
        s[1] = Q(name)
    s[1] = Q(f'{lib}:{name}')
    return s

def pins(sym):
    """List of dicts: number, name, x, y, angle, length, etype, unit."""
    res = []
    base = sym[1].split(':')[-1]
    for u in find(sym, 'symbol'):
        m = re.match(re.escape(base) + r'_(\d+)_(\d+)$', u[1])
        unit, style = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
        if style == 2:
            continue
        for p in find(u, 'pin'):
            at = find1(p, 'at')
            res.append(dict(number=str(find1(p, 'number')[1]), name=str(find1(p, 'name')[1]),
                            x=float(at[1]), y=float(at[2]), angle=float(at[3]) if len(at) > 3 else 0.0,
                            length=float(find1(p, 'length')[1]), etype=p[1], unit=unit,
                            hidden=any(e == 'hide' for e in p) or any(isinstance(e, list) and e[:2] == ['hide', 'yes'] for e in p)))
    return res

def prop(sym, key):
    for p in find(sym, 'property'):
        if p[1] == key:
            return str(p[2])
    return None
