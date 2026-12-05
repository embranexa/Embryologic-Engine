"""Screens A (lower, touch) and B (upper), the A–B spine barrel, foot and kickstand.

Each screen is built in its own slab frame (see geo.slab_location):
    x = width (centred), y = hinge edge (0) -> far edge (SCREEN_L), z = back (0) -> face.
The assembly places these frames per mode.

TODO: real panel module outline (match the chosen part number), bezel/backplate
split, driver-board pockets inside the spine, flex-cable channels through the
C–A hinge, kickstand hinge hardware.
"""
from build123d import Part

from . import params as P
from .geo import box, cyl_x, tag


def _slab(label, thick, color):
    w, l = P.SCREEN_W, P.SCREEN_L
    housing = box(-w / 2, w / 2, 0, l, 0, thick)
    ay0 = (l - P.ACTIVE_D) / 2
    recess = box(-P.ACTIVE_W / 2, P.ACTIVE_W / 2, ay0, ay0 + P.ACTIVE_D,
                 thick - P.ACTIVE_T, thick + 1)
    panel = box(-P.ACTIVE_W / 2, P.ACTIVE_W / 2, ay0, ay0 + P.ACTIVE_D,
                thick - P.ACTIVE_T, thick)
    return [tag(housing - recess, label, color),
            tag(panel, f"{label}_active", "#1c3b5a")]


def screen_a() -> list[Part]:
    """Lower screen: touch. Carries the spine barrel at its far edge."""
    parts = _slab("screen_a", P.SCREEN_A_T, "#202124")
    # barrel axis sits midway between A's face and B's face when closed
    zc = (P.SCREEN_A_T - P.FOLD_GAP - P.SCREEN_B_T) / 2
    parts.append(tag(cyl_x(0, P.SCREEN_L, zc, P.SPINE_D, P.SCREEN_W - 2 * P.SPINE_INSET),
                     "spine", "#5f6368"))
    return parts


def spine_axis_local():
    """Spine axis in screen A's frame (x=0)."""
    return (0, P.SCREEN_L, (P.SCREEN_A_T - P.FOLD_GAP - P.SCREEN_B_T) / 2)


def screen_b() -> list[Part]:
    return _slab("screen_b", P.SCREEN_B_T, "#202124")
