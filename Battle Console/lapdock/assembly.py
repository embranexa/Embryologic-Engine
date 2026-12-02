"""Assemble the lapdock in one of its three modes: desk, viewing, closed.

Screen poses are given as slab frames (origin, y_dir, normal) — see
geo.slab_location. The hinge kinematics are idealised: each mode places the
slabs where the spec says they end up, not how a real hinge pivots there.
"""
import math
from dataclasses import dataclass

from build123d import Compound, Location, Part, Vector

from . import base, modules, params as P, screens
from .geo import slab_location, strut, tag

MODES = ("desk", "viewing", "closed")


def _pt(loc, *xyz) -> Vector:
    """Transform a point from a slab frame to world."""
    return (loc * Location(Vector(*xyz))).position


@dataclass
class Build:
    mode: str
    parts: dict[str, Part]            # label -> placed part
    mods: list[modules.Module]        # modules present in this mode
    removed: list[modules.Module]     # modules taken out (closed mode)

    def compound(self) -> Compound:
        return Compound(children=list(self.parts.values()), label=f"lapdock_{self.mode}")


def _pose(mode):
    """Return (A location, B location, extra parts) for a mode."""
    H = Vector(0, P.BASE_D, P.BASE_H)          # C–A hinge line (rear top edge)
    extra = []

    if mode == "desk":
        t = math.radians(P.DESK_TILT_DEG)
        loc_a = slab_location(H, (0, math.cos(t), math.sin(t)), (0, -math.sin(t), math.cos(t)))
        s = _pt(loc_a, *screens.spine_axis_local())
        loc_b = slab_location((0, s.Y + P.SCREEN_B_T / 2, s.Z + P.SPINE_D / 2), (0, 0, 1), (0, -1, 0))
        foot_top = _pt(loc_a, 0, P.SCREEN_L - P.FOOT_FROM_SPINE, 0)
        extra.append(tag(strut((0, foot_top.Y, 0), foot_top, 200, 6), "foot", "#80868b"))

    elif mode == "viewing":
        loc_a = slab_location((0, P.BASE_D + P.SCREEN_A_T, P.BASE_H), (0, 0, 1), (0, -1, 0))
        s = _pt(loc_a, *screens.spine_axis_local())
        loc_b = slab_location((0, P.BASE_D + P.SCREEN_A_T, s.Z + P.SPINE_D / 2), (0, 0, 1), (0, -1, 0))
        top = _pt(loc_a, 0, P.SCREEN_L * 0.6, 0)
        k = math.radians(P.VIEW_KICKSTAND_ANGLE_DEG)
        floor = Vector(0, top.Y + top.Z * math.tan(k), 0)
        extra.append(tag(strut(floor, top, 200, 6), "kickstand", "#80868b"))

    elif mode == "closed":
        za = P.BASE_H + P.BUMPER_H + P.SCREEN_A_T           # A's back, face down
        loc_a = slab_location((0, P.BASE_D, za), (0, -1, 0), (0, 0, -1))
        zb = za + P.FOLD_GAP + P.SCREEN_B_T                 # B's back = outer shell
        loc_b = slab_location((0, P.BASE_D - P.SCREEN_L, zb), (0, 1, 0), (0, 0, -1))
    else:
        raise ValueError(f"mode must be one of {MODES}")
    return loc_a, loc_b, extra


def build(mode: str = "desk") -> Build:
    loc_a, loc_b, extra = _pose(mode)
    parts = {p.label: p for p in base.build()}
    for p in screens.screen_a():
        parts[p.label] = tag(loc_a * p, p.label, p.color)
    for p in screens.screen_b():
        parts[p.label] = tag(loc_b * p, p.label, p.color)
    if mode == "desk":
        cam = modules.webcam_puck_local()
        parts["webcam"] = tag(loc_b * cam, "webcam", cam.color)
    for p in extra:
        parts[p.label] = p

    present, removed = [], []
    for m in modules.docked_set():
        if mode == "closed" and (not m.stays_in_when_closed or m.name in ("gang_plug", "esp32")):
            removed.append(m)        # tall modules + cables come out for packing
            continue
        present.append(m)
        parts[m.name] = m.part
    return Build(mode, parts, present, removed)

