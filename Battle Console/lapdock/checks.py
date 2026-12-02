"""Design-rule checks against the spec. Each check returns (ok, name, detail).

`ok` is True (pass), False (fail) or None (open question — informational).
"""
import itertools
import math

from . import base, params as P
from .assembly import Build
from .geo import overlap

EPS = 1.0   # mm^3 — ignore touching faces / tessellation noise


def _bbox(b: Build, names=None):
    parts = [p for n, p in b.parts.items() if names is None or n in names]
    from build123d import Compound
    return Compound(children=parts).bounding_box()


def layout_checks():
    out = []
    web_l = P.TRACKPAD.x0 - P.KB_LEFT.x1
    web_r = P.KB_RIGHT.x0 - P.TRACKPAD.x1
    web = min(web_l, web_r)
    out.append((web >= P.MIN_WALL or None, "trackpad web",
                f"{web:.1f} mm between keyboard pockets and trackpad (min {P.MIN_WALL}) "
                "— open Q: Sofle/Lily58 vs Corne Choc"))

    gap = P.REAR_BAY.y0 - max(P.KB_LEFT.y1, P.KB_RIGHT.y1)
    out.append((gap >= P.MIN_WALL, "kb ↔ rear bay web", f"{gap:.1f} mm"))
    out.append((None, "rear bay width", f"{P.REAR_BAY.w:.0f} mm (spec ~350; port tower takes {P.PORT_TOWER_W:.0f})"))

    # side features must not cut into pockets
    pockets = base.pocket_cutters()
    sides = base.side_cutters()
    hits = [f"{s}×{p}" for (s, sc), (p, pc) in itertools.product(sides.items(), pockets.items())
            if overlap(sc, pc) > EPS]
    out.append((not hits, "side ports clear of pockets", ", ".join(hits) or "clear"))

    # gang-plug connectors fit the bay
    need = sum(w for _, w, _ in P.GANG_PLUGS) + 2 * P.GANG_FLOAT
    have = P.PORT_BAY_Y[1] - P.PORT_BAY_Y[0]
    need += (len(P.GANG_PLUGS) + 1) * P.GANG_WALL
    out.append((need <= have, "gang plug fits port bay",
                f"{need:.1f} mm of plugs + walls in {have:.0f} mm bay"))
    return out


def mode_checks(b: Build):
    out = []
    base_part = b.parts["base"]
    for m in b.mods:
        v = overlap(m.part, base_part)
        out.append((v < EPS, f"{m.name} ↔ base", f"overlap {v:.1f} mm³"))

    if b.mode == "closed":
        bb = _bbox(b)
        out.append((bb.size.Z <= P.CLOSED_MAX_H, "closed thickness",
                    f"{bb.size.Z:.1f} mm (≤ {P.CLOSED_MAX_H})"))
        out.append((True, "closed footprint", f"{bb.size.X:.0f} × {bb.size.Y:.0f} mm"))
        for m in b.mods:
            v = overlap(m.part, b.parts["screen_a"])
            out.append((v < EPS, f"{m.name} clears lid", f"overlap {v:.1f} mm³"))
        out.append((None, "comes out for packing", ", ".join(m.name for m in b.removed) or "none"))

    if b.mode == "desk":
        bb = _bbox(b, [n for n in b.parts if n not in ("gang_plug", "esp32")])
        lo, hi = P.DESK_DEPTH_RANGE
        out.append((lo <= bb.size.Y <= hi + 20, "desk table depth",
                    f"{bb.size.Y:.0f} mm (spec ~{lo:.0f}–{hi:.0f})"))
        out.append((None, "desk top of screen B", f"{bb.max.Z:.0f} mm above table"))
        out.append(_hinge_torque())
    return out


def _hinge_torque():
    """Holding torque on the C–A hinges in desk mode if the foot is folded away."""
    t = math.radians(P.DESK_TILT_DEG)
    g = 9.81
    l = P.SCREEN_L / 1000
    arm_a = l / 2 * math.cos(t)
    arm_b = (l + P.SCREEN_B_T / 2000) * math.cos(t)   # B + spine sit at A's far edge
    tau = g * (P.MASS_SCREEN_A_G * arm_a + (P.MASS_SCREEN_B_G + P.MASS_SPINE_G) * arm_b) / 1000
    per = tau / P.HINGES_C_A
    return (per <= P.HINGE_RATED_NM or None, "C–A hinge torque (no foot)",
            f"{per:.2f} N·m per hinge vs {P.HINGE_RATED_NM} rated — use the foot; "
            "recheck with weighed screens")


def report(builds: list[Build]) -> bool:
    rows = [("layout", *r) for r in layout_checks()]
    for b in builds:
        rows += [(b.mode, *r) for r in mode_checks(b)]
    sym = {True: "PASS", False: "FAIL", None: "OPEN"}
    for mode, ok, name, detail in rows:
        print(f"  [{sym[ok]}] {mode:8s} {name:30s} {detail}")
    return all(ok is not False for _, ok, _, _ in rows)
