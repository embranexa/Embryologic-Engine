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
"""
import json, os

DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'interfaces'))


def load(name):
    with open(os.path.join(DIR, f'{name}.json')) as fh:
        return json.load(fh)


def all_contracts():
    return {f[:-5]: load(f[:-5]) for f in sorted(os.listdir(DIR)) if f.endswith('.json')}


def host_nets(c):
    return {str(p['pin']): p.get('host_net', p['net']) for p in c['pins']}


def module_nets(c):
    return {str(p['pin']): p['net'] for p in c['pins']}


def host(e, name, sec, ref=None, value=None):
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
    nets = host_nets(c)
    return e.part(ref, c['host_part'], nets, f'{name} socket (contract interfaces/{name}.json). {c["doc"]}', sec,
                  value=value)


def module(e, name, sec, ref=None, value=None):
    c = load(name)
    return e.part(ref, c['module_part'], module_nets(c),
                  f'{name} header, on the module BACK side (contract interfaces/{name}.json)', sec, value=value)
