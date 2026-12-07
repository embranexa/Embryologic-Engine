"""Board-to-board interface contracts (Hardware/shared/pcb/interfaces/<name>.json).

A contract lists every header pin: net (the name on the module), kind (gnd / rail / signal / analog / usb_hs),
direction, voltage, max current, and for rails an optional host_net. The host connector and the module
connector are both emitted from the contract, so the two sides can't drift apart; checks.py re-reads the
generated netlists against it.

    import interfaces as I
    I.host(e, 'hub_module', 'hdr')       # host socket + tier-A jumper / test pads on every rail with a host_net
    I.module(e, 'hub_module', 'hdr')     # module header, nets exactly as the contract names them

Mating: the module header sits on the module's back side; its footprint is flipped to B.Cu in the PCB so pin n
lands on pin n. Both sides keep KiCad's numbering; checks.py verifies the layers when the PCB exists.
A contract with "link": "cable" joins two boards through a 1:1 cable: the same part on both ends, both on F.Cu.

Unconnected pins: a board may leave named contract pins open (nc=('3', '4')), e.g. the carrier's hub socket
without the ESP that used to sit on ESP_DP/DN. List the same pins under "unconnected" in boards.json so
checks.py expects them open. GND pins and rails can't be left open.
A pin's "host_net" renames it on the host (rails through a tier-A jumper; a strap such as IMU_AD0 -> GND).
"""
import json, os

DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'interfaces'))


def load(name):
    with open(os.path.join(DIR, f'{name}.json')) as fh:
        return json.load(fh)


def all_contracts():
    return {f[:-5]: load(f[:-5]) for f in sorted(os.listdir(DIR)) if f.endswith('.json')}


def is_cable(c):
    return c.get('link') == 'cable'


def _open(c, nets, nc):
    nc = {str(n) for n in (nc or ())}
    kinds = {str(p['pin']): p['kind'] for p in c['pins']}
    bad = [n for n in nc if kinds.get(n) in ('gnd', 'rail') or n not in kinds]
    if bad:
        raise ValueError(f'{c["name"]}: pins {sorted(bad)} are ground/rail or not in the contract: cannot be left open')
    return {k: (None if k in nc else v) for k, v in nets.items()}


def host_nets(c, nc=()):
    return _open(c, {str(p['pin']): p.get('host_net', p['net']) for p in c['pins']}, nc)


def module_nets(c, nc=()):
    return _open(c, {str(p['pin']): p['net'] for p in c['pins']}, nc)


def host(e, name, sec, ref=None, value=None, nc=()):
    """Host socket. Each rail with a host_net gets an NC jumper from the host's own rail (the contract net) to
    the header-side net, with test pads on both sides (tier A): cut it to run the module from a bench supply,
    or to bring the host up without the module's load."""
    c = load(name)
    seen = set()
    for p in c['pins']:
        hn = p.get('host_net')
        if p['kind'] == 'rail' and hn and hn not in seen:
            seen.add(hn)
            e.boundary(sec, [(p['net'], hn, 'rail')], name)
    nets = host_nets(c, nc)
    if any(p['kind'] in ('gnd', 'rail') for p in c['pins']) and 'MP' in _pads(c['host_part']):
        nets['MP'] = 'GND'
    return e.part(ref, c['host_part'], nets, f'{name} socket (contract interfaces/{name}.json). {c["doc"]}', sec,
                  value=value)


def module(e, name, sec, ref=None, value=None, nc=()):
    c = load(name)
    nets = module_nets(c, nc)
    if 'MP' in _pads(c['module_part']):
        nets['MP'] = 'GND'
    where = 'cable end, F.Cu like the host' if is_cable(c) else 'on the module BACK side'
    return e.part(ref, c['module_part'], nets, f'{name} {where} (contract interfaces/{name}.json)', sec, value=value)


def _pads(key):
    """'MP' if the part's footprint has mounting pads (JST GH), else empty."""
    import parts
    fp = parts.by_key().get(key, {}).get('footprint', '')
    return {'MP'} if 'MP' in fp.split(':')[-1] else set()
