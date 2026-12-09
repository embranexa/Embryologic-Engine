"""Prototype friction hinge, hybrid: PETG knuckles + M3 hardware only (2026-12-08; first pass, COTS hinges later).

    ~/miniconda3/envs/cad/bin/python build_hinge.py            # checks + STL/STEP in out/hinge/

Per hinge: 2 printed parts + M3x25 socket head screw, 2 M3 washers, 1 M3 nylock nut.

    [head][washer][ BASE knuckle ][washer][ LID knuckle  [nylock in hex trap] ]
                   base leaf                lid leaf

Two knuckles, one per leaf. The screw clamps them against each other through the middle washer: the nut is
trapped in the lid knuckle, so screw + nut turn with the lid and the head turns against the base knuckle. That gives
two steel-on-PETG friction faces (head washer / base, middle washer). A three-knuckle stack (B-L-B) gives the same two
faces but puts two knuckles on one rigid leaf, so the clamp would fight the PETG instead of loading the faces.

Torque: T = mu * F * r_eff * faces. M3 washer (7 OD / 3.2 ID): r_eff ~2.7 mm; mu ~0.3 steel on PETG. The lid needs
~0.8 N*m held at any angle (~0.75 kg, CoM ~11 cm from the axis), so ~0.4 N*m per hinge -> ~250 N clamp. That is a
light screwdriver snug on an M3 (~0.15 N*m plus the nylock's drag). Fender washers (9-12 OD) raise r_eff.
Re-tighten after the first days: PETG relaxes under the washer.

Chassis fit (build_lower.py hinge placeholders): axis on the rear rail's outer top edge, base leaf hanging down
OUTSIDE the rear rail, lid leaf along the lid. Both leaves are tangent to their knuckle, so in the chassis the base
leaf sits on the barrel's inner tangent and the lid leaf, when closed, on its top tangent: lid range 0-135 deg never
brings the leaves together (they only meet ~90 deg past the lid lying flat). No built-in stop: the chassis limits
the opening.

Part frame: axis = X, the screw head at x = 0. Leaf extends +Y from the axis, bottom face on z = -R (print bed).
Print: leaf face down, no supports. PETG, 0.2 mm layers, 6 walls (knuckles near solid), 40 % infill.
LEFT hinge = as modelled, head toward +X world (case centre); RIGHT hinge = mirror (files *_R).
"""
import math
from pathlib import Path

from build123d import (Align, Box, Compound, Cylinder, Plane, Pos, RegularPolygon, Rot, export_step, export_stl,
                       extrude, mirror)

OUT = Path(__file__).parent / "out" / "hinge"

# hardware (M3)
SCREW_L = 25.0           # under-head length (M3x25 SHCS; M3x30: raise LB / LL by 5 total)
HEAD_D = 5.5
WASHER_T, WASHER_OD = 0.5, 7.0
NUT_AF, NUT_T = 5.5, 4.0  # DIN 985 nylock
BORE = 3.4               # M3 clearance (screw is the pin; lid knuckle turns on it)
TRAP_AF, TRAP_D = 5.7, 4.4  # hex trap: +0.2 across flats for PETG, 0.4 deeper than the nut
TIP_OUT = 1.0            # screw tip past the nut's outer face (nylon ring fully engaged)

# geometry
R = 6.0                  # knuckle radius (12 OD: carries up to a 12 mm fender washer)
T = 4.0                  # leaf thickness
LEAF_H = 22.0            # leaf reach from the axis (placeholder leaf: 18 below the rim)
HOLE_Y = 15.0            # leaf mounting holes: distance from the axis
HOLE_D = 3.4             # M3 clearance
RELIEF = 0.6             # radial clearance where the other part's knuckle turns
GAP = WASHER_T + 0.1     # base <-> lid knuckle gap in print (the middle washer + 0.1 to assemble)
LB = 11.0                # base knuckle length
LL = SCREW_L - WASHER_T - LB - GAP - NUT_T - TIP_OUT + TRAP_D   # lid knuckle: puts the tip TIP_OUT past the nut
L_TOT = LB + GAP + LL    # printed stack length along the axis


def cyl_x(r, x0, length):
    return Pos(x0, 0, 0) * Rot(0, 90, 0) * Cylinder(r, length, align=(Align.CENTER, Align.CENTER, Align.MIN))


def leaf():
    """Full-length leaf, tangent to the knuckle on the bed side, with two mounting holes."""
    lf = Pos(0, 0, -R) * Box(L_TOT, LEAF_H, T, align=(Align.MIN, Align.MIN, Align.MIN))
    for x in (5.0, L_TOT - 5.0):
        lf -= Pos(x, HOLE_Y, -R) * Cylinder(HOLE_D / 2, T, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return lf


def part(x0, length, other):
    """Leaf + its knuckle at [x0, x0 + length], relieved over the other knuckle's span, pin bore through."""
    p = leaf() + cyl_x(R, x0, length)
    p -= cyl_x(R + RELIEF, other[0], other[1] - other[0])
    p -= cyl_x(BORE / 2, -1, L_TOT + 2)
    return p


def base_part():
    return part(0.0, LB, (LB, L_TOT + 1))


def lid_part():
    p = part(LB + GAP, LL, (-1, LB + GAP))
    # nylock trap at the outer end, a vertex up (60 deg roof: prints without support)
    hexa = Plane.YZ.offset(L_TOT - TRAP_D) * RegularPolygon(TRAP_AF / math.sqrt(3), 6, rotation=90)
    return p - extrude(hexa, amount=TRAP_D + 1)


def checks():
    under_head = WASHER_T + LB + GAP + (LL - TRAP_D)        # head face -> nut's inner face
    tip = SCREW_L - under_head - NUT_T
    rows = [
        (LL >= TRAP_D + 5.0, "lid knuckle bearing length", f"LL {LL:.1f} mm, {LL - TRAP_D:.1f} mm before the nut trap"),
        (0.5 <= tip <= 2.5, f"M3x{SCREW_L:.0f} reaches through the nylock", f"tip {tip:.1f} mm past the nut"),
        (WASHER_OD <= 2 * R, "washer fits the knuckle face", f"{WASHER_OD:.0f} OD on a {2 * R:.0f} mm face"),
        (HOLE_Y - HOLE_D / 2 >= R + RELIEF + 1.5, "leaf holes clear the relief", f"hole edge {HOLE_Y - HOLE_D / 2:.1f} mm from the axis"),
        (L_TOT + WASHER_T + 3.0 <= 42.7, "fits the chassis hinge zone (42.7 mm)",
         f"{L_TOT + WASHER_T + 3.0:.1f} mm incl. washer + head"),
    ]
    ok = True
    for good, what, note in rows:
        ok &= good
        print(f"  {'OK  ' if good else 'FAIL'}  {what}: {note}")
    return ok


def main():
    print(f"hinge: base knuckle {LB:.1f}, gap {GAP:.1f}, lid knuckle {LL:.2f}, stack {L_TOT:.2f} mm, R {R}")
    if not checks():
        raise SystemExit("checks failed")
    OUT.mkdir(parents=True, exist_ok=True)
    parts = {"hinge_base": base_part(), "hinge_lid": lid_part()}
    for name, solid in parts.items():
        for side, s in (("L", solid), ("R", mirror(solid, Plane.YZ))):
            on_bed = Pos(0, 0, R) * s                       # leaf face on z = 0
            export_stl(on_bed, str(OUT / f"{name}_{side}.stl"))
            export_step(on_bed, str(OUT / f"{name}_{side}.step"))
            bb = on_bed.bounding_box()
            print(f"  {name}_{side}: {bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f} mm, "
                  f"{on_bed.volume / 1000:.1f} cm3, valid={on_bed.is_valid}")
    # assembled check at the closed (-90) and open-135 (-225) lid angles: no overlap between the parts
    b = base_part()
    for ang in (-90, -180, -225):
        lid = Rot(ang, 0, 0) * lid_part()
        v = (b & lid).volume
        print(f"  assembled, lid part at {ang:+d} deg: overlap {v:.3f} mm3 {'OK' if v < 1e-3 else 'COLLISION'}")
    export_step(Compound(children=[b, Rot(-180, 0, 0) * lid_part()]), str(OUT / "hinge_assembly_open90.step"))


if __name__ == "__main__":
    main()
