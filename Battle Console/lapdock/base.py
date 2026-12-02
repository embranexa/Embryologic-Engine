"""Base tray (C): shell, pockets, trackpad recess, dock connectors, port bay, side ports.

TODO (v1 print): under-deck electronics cavity, screw bosses / heat-set inserts,
speaker grilles in the rim, steel weight plate recess at the front, split lines
for the print bed.
"""
from build123d import Axis, Part, fillet

from . import params as P
from .geo import box, cyl_z, cyl_x, tag

_L, _R = -P.BASE_W / 2, P.BASE_W / 2


# ---------------------------------------------------------------- cutters
def pocket_cutters() -> dict[str, Part]:
    out = {p.name: box(p.rect.x0, p.rect.x1, p.rect.y0, p.rect.y1,
                       P.BASE_H - p.depth, P.BASE_H + 1) for p in P.POCKETS}
    t = P.TRACKPAD
    out["trackpad"] = box(t.x0, t.x1, t.y0, t.y1, P.BASE_H - P.TRACKPAD_RECESS, P.BASE_H + 1)
    return out


def dock_cutters() -> dict[str, Part]:
    """Pogo recess + 4 magnets + 2 alignment pins per module footprint."""
    out = {}
    for pocket in P.POCKETS:
        floor = P.BASE_H - pocket.depth
        for i, fp in enumerate(pocket.docks):
            name = f"{pocket.name}_dock{i}"
            py = fp.y1 - P.POGO_INSET - P.POGO_D / 2
            cut = box(fp.cx - P.POGO_W / 2, fp.cx + P.POGO_W / 2,
                      py - P.POGO_D / 2, py + P.POGO_D / 2, floor - P.POGO_DEPTH, floor + 0.1)
            m = fp.shrink(P.MAGNET_INSET)
            for x in (m.x0, m.x1):
                for y in (m.y0, m.y1):
                    cut += cyl_z(x, y, floor - P.MAGNET_H, P.MAGNET_D, P.MAGNET_H + 0.1)
            for dx in (-P.PIN_SPACING / 2, P.PIN_SPACING / 2):
                cut += cyl_z(fp.cx + dx, py, floor - P.PIN_DEPTH, P.PIN_D, P.PIN_DEPTH + 0.1)
            out[name] = cut
    return out


def _opening(kind, y, z, x_wall, inward):
    w, h = P.OPENINGS[kind]
    x0, x1 = sorted((x_wall - inward * 1, x_wall + inward * P.PORT_CUT_DEPTH))
    if kind == "jack":
        return cyl_x((x0 + x1) / 2, y, z, w, x1 - x0)
    return box(x0, x1, y - w / 2, y + w / 2, z - h / 2, z + h / 2)


def side_cutters() -> dict[str, Part]:
    out = {name: _opening(kind, y, z, _L, +1) for name, kind, y, z in P.SIDE_PORTS}
    name, kind, y, z = P.PD_INPUT
    out[name] = _opening(kind, y, z, _R, -1)
    out["port_bay"] = box(_L - 1, _L + P.PORT_BAY_DEPTH, *P.PORT_BAY_Y, *P.PORT_BAY_Z)
    return out


# ---------------------------------------------------------------- solids
def base_tray() -> Part:
    shell = box(_L, _R, 0, P.BASE_D, 0, P.BASE_H)
    shell = fillet(shell.edges().filter_by(Axis.Z), P.BASE_CORNER_R)
    for cutters in (pocket_cutters(), dock_cutters(), side_cutters()):
        for c in cutters.values():
            shell -= c
    return tag(shell, "base", "#3a3d42")


def bumpers() -> Part:
    pts = [(_L + 12, P.FRONT_RIM / 2), (_R - 12, P.FRONT_RIM / 2),
           (_L + P.PORT_TOWER_W / 2, P.BASE_D - P.REAR_RIM / 2),
           (_R - 12, P.BASE_D - P.REAR_RIM / 2)]
    out = None
    for x, y in pts:
        b = cyl_z(x, y, P.BASE_H, P.BUMPER_D, P.BUMPER_H)
        out = b if out is None else out + b
    return tag(out, "bumpers", "#111111")


def hinge_knuckles() -> Part:
    """C–A friction hinge placeholders on the rear edge."""
    out = None
    for x in (-P.HINGE_X, P.HINGE_X):
        k = cyl_x(x, P.BASE_D - P.HINGE_KNUCKLE_D / 2, P.BASE_H, P.HINGE_KNUCKLE_D, P.HINGE_KNUCKLE_L)
        out = k if out is None else out + k
    return tag(out, "hinges_c_a", "#9aa0a6")


def build() -> list[Part]:
    return [base_tray(), bumpers(), hinge_knuckles()]
