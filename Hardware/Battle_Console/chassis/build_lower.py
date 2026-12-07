"""Lapdock lower chassis: polycarbonate base plate + PRINTED PETG walls (rev 2026-12-06).

    ~/miniconda3/envs/cad/bin/python build_lower.py            # checks, STL/STEP, base drill map, renders
    ~/miniconda3/envs/cad/bin/python build_lower.py --no-render

Why printed walls: the 25 mm wall strips are too narrow to score-and-snap from polycarbonate (no leverage), and
a printed wall can carry its own features. The base plate stays the 360 x 230 x 2.36 polycarbonate panel, and
its drill map is unchanged from the all-PC design (every base screw lands where it did), so a base that is
already cut and drilled still fits.

    base plate      PC, 360 x 230, screws from below into M3 heat-set inserts in the walls / clips
    wall_front      PETG, 2 pieces (dovetail at x = +45: 360 mm doesn't fit a 256 bed), integral keyboard lips
    wall_rear       PETG, 2 pieces (same split), plug openings + eDP slot printed in, the openings
                    sized for the plug overmoulds so the plugs reach the carrier's receptacles
    wall_left/right PETG, 1 piece each, integral corner columns (screwed from outside through the front / rear
                    walls) and a mid-span base boss (where the old l_brace was)
    kb_clip x2      PETG, unchanged: holds the keyboard's rear edge, screwed from below

Walls are WALL_T thick. Their inner faces stay where the polycarbonate walls' inner faces were (so the carrier,
keyboard and drill map don't move); the extra thickness goes OUTWARD: the walls stand on the base plate and
overhang its edge by WALL_T - T (outer size 361.3 x 231.3 mm). Every wall prints lying on its outer face: openings
are vertical holes (nothing hangs over the bed face), bosses and lips grow straight up, the dovetail is in the bed plane.
Hinges / handle / kickstand: not yet (hinge location undecided).

World frame: X across (centred), Y front edge of the base plate (0) -> rear edge, Z table (0) up.
"""
import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

from build123d import Box, Color, Compound, Cylinder, Polygon, Pos, Rot, export_step, export_stl, extrude

HERE = Path(__file__).parent
OUT = HERE / "out"
MOUNT_JSON = HERE.parent / "KiCAD" / "carrier" / "carrier_mount.json"   # written by gen_carrier_pcb.py
sys.path.insert(0, str(HERE.parent / "legacy" / "level1"))
from preview import render_views  # noqa: E402


# ------------------------------------------------------------------ parameters
@dataclass
class P:
    # polycarbonate base plate
    T: float = 2.36                      # sheet thickness (measured 2.36 mm stock)
    W: float = 360.0                     # base plate width (X)
    D: float = 230.0                     # base plate depth (Y)
    H_IN: float = 25.0                   # wall height above the base plate (hub stack 18.7 mm)
    # printed walls
    WALL_T: float = 3.0                  # PETG wall thickness (inner face fixed, grows outward)
    RIB: float = 3.0                     # top stiffening rib, square section, on the inner face
    BED: float = 256.0                   # printer bed (square)
    SPLIT_X: float = 45.0                # front/rear wall split (clear of the eDP slot and the rear cut-outs)
    DT_NECK: float = 8.0                 # dovetail tab: neck width, head width, length
    DT_HEAD: float = 12.0
    DT_LEN: float = 6.0
    DT_CLR: float = 0.15                 # dovetail socket clearance per side (glue joint)
    COL: float = 14.0                    # corner column (inside the side walls), square
    BOSS: float = 14.0                   # mid-span base boss, square
    BOSS_H: float = 12.0
    CORNER_Z: tuple = (7.0, 18.0)        # wall-to-wall screw heights above the base plate
    COL_X: float = 7.0                   # wall-to-wall screw line, from the side wall's inner face
    PLUG_M: float = 0.5                  # clearance round each plug overmould opening
    # fasteners
    CLEAR_M3: float = 3.4                # through-hole for M3 (PC drill / printed hole)
    CBORE_D: float = 6.5                 # counterbore for an M3 button head in the printed walls
    CBORE_H: float = 1.2
    INSERT_D: float = 4.0                # heat-set pocket diameter
    INSERT_L: float = 5.7
    POCKET_EXTRA: float = 0.8
    SCREW_L: float = 8.0                 # M3 button-head length (base screws)
    EDGE_HOLE: float = 10.0              # base hole line, from the old inner wall face (drill map unchanged)
    # keyboard + clips (positions identical to the all-PC design)
    L_SEC: float = 18.0                  # front lip block depth (was the l_brace section)
    L_LEN: float = 34.0
    L_STAGGER: float = 8.0               # front lip block: base pocket offset along X (old front_clip)
    FRONT_X: tuple = (-75.0, 75.0)
    KB: tuple = (285.0, 120.0, 20.0)     # keyboard w, d, top-of-keycaps h (measurements.md)
    KB_FRAME_H: float = 8.0
    CLIP_LIP: float = 4.0
    CLIP_LIP_T: float = 2.0
    CLIP_LEN: float = 22.0
    CLIP_BODY: float = 10.0
    CLR: float = 0.4
    FRONT_BAY: float = 150.0
    SIDE_BOSS_Y: tuple = (85.36, 69.36)  # left / right mid-span boss pocket Y (old l_brace base holes)
    # boards
    CARRIER: tuple = (150.0, 62.0, 12.0)
    STANDOFF: float = 5.0
    PCB_T: float = 1.6
    DRIVER: tuple = (125.0, 60.0, 14.0)
    EDP_SLOT: tuple = (40.0, 15.0)       # oval ribbon conduit, rear wall centre

    @property
    def POCKET(self):
        return self.INSERT_L + self.POCKET_EXTRA

    @property
    def OUT_T(self):                     # how far the walls overhang the base plate edge
        return self.WALL_T - self.T

    # inner wall faces (unchanged from the PC walls)
    @property
    def XI(self):
        return self.W / 2 - self.T

    @property
    def YI0(self):
        return self.T

    @property
    def YI1(self):
        return self.D - self.T

    @property
    def IN_W(self):
        return self.W - 2 * self.T

    @property
    def IN_D(self):
        return self.D - 2 * self.T

    @property
    def TOP(self):
        return self.T + self.H_IN

    @property
    def KB_FRONT(self):                  # keyboard front edge, from the inner front wall
        return self.L_SEC + self.CLR


# ------------------------------------------------------------------ helpers
def box(x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def cyl(axis, at, r, length):
    """Cylinder of radius r starting at `at` and running `length` along +axis (negative length: -axis)."""
    x, y, z = at
    h = abs(length)
    s = 1 if length > 0 else -1
    if axis == "z":
        return Pos(x, y, z + s * h / 2) * Cylinder(r, h)
    if axis == "x":
        return Pos(x + s * h / 2, y, z) * Rot(0, 90, 0) * Cylinder(r, h)
    return Pos(x, y + s * h / 2, z) * Rot(90, 0, 0) * Cylinder(r, h)


def pocket(p: P, axis, at, sign=1):
    return cyl(axis, at, p.INSERT_D / 2, sign * (p.POCKET + 0.01))


def counterbored(p: P, axis, at, through, sign):
    """M3 clearance hole of length `through` from the outer face `at` inward (sign), counterbore on the outer face."""
    return cyl(axis, at, p.CLEAR_M3 / 2, sign * through) + cyl(axis, at, p.CBORE_D / 2, sign * p.CBORE_H)


def dovetail_xz(p: P, x0, zc, grow=0.0):
    """Dovetail tab in the XZ plane (neck at x0, head at x0 + DT_LEN), through the whole wall thickness in Y."""
    n, h, L = p.DT_NECK / 2 + grow, p.DT_HEAD / 2 + grow, p.DT_LEN + grow
    face = Polygon((0, -n), (L, -h), (L, h), (0, n), align=None)
    solid = Rot(90, 0, 0) * extrude(face, 1000)           # extrude Z -> world Y, through both walls
    b = solid.bounding_box()
    return Pos(x0, -(b.min.Y + b.max.Y) / 2, zc) * solid


# ------------------------------------------------------------------ the walls (world frame)
def wall_front_rear(p: P, rear):
    """Full-width front or rear wall in world coordinates, with its features (not yet split)."""
    t, X = p.T, p.W / 2 + p.OUT_T
    if not rear:
        y_out, y_in, s = -p.OUT_T, p.YI0, 1           # s: +y points inward
    else:
        y_out, y_in, s = p.D + p.OUT_T, p.YI1, -1
    w = box(-X, X, y_out, y_in, t, p.TOP)
    w += box(-p.XI + p.COL, p.XI - p.COL, y_in, y_in + s * p.RIB, p.TOP - p.RIB, p.TOP)   # top rib, between columns
    # wall-to-wall screws into the side walls' corner columns: from outside, counterbored
    for xs in (-1, 1):
        x = xs * (p.XI - p.COL_X)
        for dz in p.CORNER_Z:
            w -= counterbored(p, "y", (x, y_out, t + dz), p.WALL_T + 0.02, s)
    if not rear:
        # keyboard front lips (old front_clip, now part of the wall): block + lip + base insert
        h = p.KB_FRAME_H + p.CLR
        for xc in p.FRONT_X:
            blk = box(xc - p.L_LEN / 2, xc + p.L_LEN / 2, y_in, y_in + p.L_SEC, t, t + h)
            # lip runs back to the wall face: in print orientation (outer face down) it is a fin standing on
            # the wall, not a plate hanging off the block
            blk += box(xc - p.L_LEN / 2, xc + p.L_LEN / 2, y_in,
                       y_in + p.L_SEC + p.CLR + p.CLIP_LIP, t + h, t + h + p.CLIP_LIP_T)
            blk -= pocket(p, "z", (xc - p.L_STAGGER, y_in + p.EDGE_HOLE, t))
            w += blk
    else:
        # through openings sized for each plug's overmould (no outer-face recess: the wall prints on its outer
        # face, so a recess would leave the material above it floating). Overlapping openings merge.
        for x0, z0, x1, z1, ref in rear_cutouts_world(p):
            w -= box(x0, x1, y_out - s, y_in + s, z0, z1)
        sw, sh = p.EDP_SLOT
        zc = p.T + p.H_IN / 2
        slot = box(-(sw - sh) / 2, (sw - sh) / 2, y_out - s, y_in + s, zc - sh / 2, zc + sh / 2)
        slot += cyl("y", (-(sw - sh) / 2, y_out - s, zc), sh / 2, s * (p.WALL_T + 2))
        slot += cyl("y", ((sw - sh) / 2, y_out - s, zc), sh / 2, s * (p.WALL_T + 2))
        w -= slot
    return w


def split_wall(p: P, w, rear):
    """Left / right pieces of a full-width wall: straight cut at SPLIT_X, with a dovetail tab on the left piece
    in the wall plate only (the rib and lips split straight)."""
    big = 1000
    zc = p.T + (p.H_IN - p.RIB) / 2
    slab = (box(-big, big, p.YI1 - 0.01, p.D + p.OUT_T + 0.01, p.T, p.TOP - p.RIB) if rear else
            box(-big, big, -p.OUT_T - 0.01, p.YI0 + 0.01, p.T, p.TOP - p.RIB))
    tab = dovetail_xz(p, p.SPLIT_X, zc) & slab
    sock = dovetail_xz(p, p.SPLIT_X - p.DT_CLR, zc, grow=p.DT_CLR)
    left = (w & box(-big, p.SPLIT_X, -big, big, -big, big)) + (w & tab)
    right = (w & box(p.SPLIT_X, big, -big, big, -big, big)) - sock
    return left, right


def wall_side(p: P, right):
    """Side wall between the front and rear walls, with corner columns + a mid-span base boss."""
    t, sx = p.T, (1 if right else -1)
    x_out, x_in = sx * (p.W / 2 + p.OUT_T), sx * p.XI
    w = box(x_out, x_in, p.YI0, p.YI1, t, p.TOP)
    w += box(x_in, x_in - sx * p.RIB, p.YI0, p.YI1, p.TOP - p.RIB, p.TOP)                   # top rib
    for y_face, s in ((p.YI0, 1), (p.YI1, -1)):                                         # corner columns
        col = box(x_in, x_in - sx * p.COL, y_face, y_face + s * p.COL, t, p.TOP)
        col -= pocket(p, "z", (x_in - sx * p.EDGE_HOLE, y_face + s * p.EDGE_HOLE, t))   # base screw (old corner hole)
        for dz in p.CORNER_Z:                                                           # from the front / rear wall
            col -= pocket(p, "y", (x_in - sx * p.COL_X, y_face, t + dz), s)
        w += col
    yb = p.SIDE_BOSS_Y[1 if right else 0]
    boss = box(x_in, x_in - sx * p.BOSS, yb - p.BOSS / 2, yb + p.BOSS / 2, t, t + p.BOSS_H)
    boss -= pocket(p, "z", (x_in - sx * p.EDGE_HOLE, yb, t))
    return w + boss


def kb_clip(p: P):
    """Keyboard edge at y=0 facing -y (keyboard occupies y<0). Lip overhangs the frame by CLIP_LIP. Local frame."""
    L, body, h = p.CLIP_LEN, p.CLIP_BODY, p.KB_FRAME_H + p.CLR
    c = box(-L / 2, L / 2, p.CLR, p.CLR + body, 0, h + p.CLIP_LIP_T)
    c += box(-L / 2, L / 2, -p.CLIP_LIP, p.CLR + body, h, h + p.CLIP_LIP_T)
    c -= pocket(p, "z", (0, p.CLR + body / 2, 0))
    return c


def kb_clip_places(p: P):
    ky1 = p.YI0 + p.KB_FRONT + p.KB[1]
    return [(f"kbclip_{i}", Pos(x, ky1, p.T)) for i, x in enumerate(p.FRONT_X)]


def walls(p: P):
    fl, fr = split_wall(p, wall_front_rear(p, rear=False), rear=False)
    rl, rr = split_wall(p, wall_front_rear(p, rear=True), rear=True)
    return {"wall_front_L": fl, "wall_front_R": fr, "wall_rear_L": rl, "wall_rear_R": rr,
            "wall_left": wall_side(p, right=False), "wall_right": wall_side(p, right=True)}


# ------------------------------------------------------------------ boards / keyboard stand-ins
def carrier_mount():
    return json.loads(MOUNT_JSON.read_text()) if MOUNT_JSON.exists() else None


def carrier_rear(p: P, m):
    return p.YI1 - m["rear_gap"]                 # chassis Y of the board's rear edge


# Connector openings: (width, height, mouth-centre height above the PCB top), sized for the PLUG OVERMOULD
# (typical USB-A plug body 16.5 x 8.5, USB-C 13.5 x 8, 5.5/2.1 barrel plug body ~11.5 dia) + PLUG_M each side,
# so the plug seats fully whatever the wall thickness.
CUTOUT = {"USB-A": (16.5, 8.5, 3.5), "USB-C": (13.5, 8.0, 1.6), "barrel": (11.5, 11.5, 6.5), "switch": (6.0, 4.0, 1.5)}


def cutout_kind(ref):
    return {"SW1": "switch", "J1": "barrel", "J4": "USB-C"}.get(ref, "USB-A")


def rear_cutouts_world(p: P):
    """(x0, z0, x1, z1, ref) in world X / Z."""
    m = carrier_mount()
    if not m:
        return []
    top = p.T + p.STANDOFF + p.PCB_T
    out = []
    for c in m["rear_cutouts"]:
        w, h, zc = CUTOUT[cutout_kind(c["ref"])]
        w, h = w + 2 * p.PLUG_M, h + 2 * p.PLUG_M
        xc = m["chassis_x0"] + c.get("xc", (c["x0"] + c["x1"]) / 2)
        out.append((xc - w / 2, top + zc - h / 2, xc + w / 2, top + zc + h / 2, c["ref"]))
    return out


def openings(p: P):
    """Merged rear-wall openings (x0, z0, x1, z1): overlapping plug openings join into one window."""
    out = []
    for x0, z0, x1, z1, _ in sorted(rear_cutouts_world(p)):
        if out and x0 <= out[-1][2]:
            o = out[-1]
            out[-1] = [o[0], min(o[1], z0), max(o[2], x1), max(o[3], z1)]
        else:
            out.append([x0, z0, x1, z1])
    return [tuple(o) for o in out]


def carrier_board(p: P, m):
    x0, y1 = m["chassis_x0"], carrier_rear(p, m)
    z0 = p.T + p.STANDOFF
    b = box(x0, x0 + m["board_w"], y1 - m["board_l"], y1, z0, z0 + p.PCB_T)
    b += box(x0 + 1, x0 + m["board_w"] - 1, y1 - 16, y1, z0 + p.PCB_T, z0 + p.PCB_T + 11)
    return b


def stand_ins(p: P):
    t = p.T
    kw, kd, kh = p.KB
    ky0 = p.YI0 + p.KB_FRONT
    rear_y1 = p.YI1 - 3
    cw, cd, ch = p.CARRIER
    m = carrier_mount()
    dw, dd, dh = p.DRIVER
    li = p.CLIP_LIP + 1
    kb = box(-kw / 2, kw / 2, ky0, ky0 + kd, t, t + p.KB_FRAME_H)
    kb += box(-kw / 2 + li, kw / 2 - li, ky0 + li, ky0 + kd - li, t + p.KB_FRAME_H, t + kh)
    return {
        "keyboard": kb,
        "carrier_pcb": (carrier_board(p, m) if m else
                        box(-p.IN_W / 2 + 25, -p.IN_W / 2 + 25 + cw, rear_y1 - cd, rear_y1, t, t + ch)),
        "edp_driver": box(p.IN_W / 2 - 25 - dw, p.IN_W / 2 - 25, rear_y1 - dd, rear_y1, t, t + dh),
    }


def base_plate(p: P):
    return box(-p.W / 2, p.W / 2, 0, p.D, 0, p.T)


# ------------------------------------------------------------------ base drill map
def base_holes(p: P):
    """(x, y, who) world XY of every base-plate hole: same positions as the all-PC design's drill map."""
    e, xi = p.EDGE_HOLE, p.XI
    h = []
    for sx, nm in ((-1, "L"), (1, "R")):
        h.append((sx * (xi - e), p.YI0 + e, f"wall_{'left' if sx < 0 else 'right'} front column"))
        h.append((sx * (xi - e), p.YI1 - e, f"wall_{'left' if sx < 0 else 'right'} rear column"))
        h.append((sx * (xi - e), p.SIDE_BOSS_Y[0 if sx < 0 else 1], f"wall_{'left' if sx < 0 else 'right'} boss"))
    for xc in p.FRONT_X:
        h.append((xc - p.L_STAGGER, p.YI0 + e, "wall_front lip"))
    for name, loc in kb_clip_places(p):
        v = loc.position
        h.append((v.X, v.Y + p.CLR + p.CLIP_BODY / 2, name))
    m = carrier_mount()
    if m:
        for i, (hx, hy) in enumerate(m["holes"]):
            h.append((m["chassis_x0"] + hx, carrier_rear(p, m) - hy, f"carrier_H{i + 1} standoff"))
    return h


OLD_BASE_HOLES = [(-167.64, 12.36), (167.64, 12.36), (167.64, 217.64), (-167.64, 217.64), (-167.64, 85.36),
                  (167.64, 69.36), (-83.0, 12.36), (67.0, 12.36)]     # all-PC design: corners, l_braces, front clips


def write_base_svg(p: P, holes, path):
    """Base plate seen from BELOW (front edge at the bottom, left/right mirrored), 1:1."""
    w, h, m = p.W, p.D, 12
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w + 2 * m}mm" height="{h + 2 * m + 10}mm" '
         f'viewBox="{-m} {-m - 10} {w + 2 * m} {h + 2 * m + 10}" font-family="sans-serif">',
         f'<rect x="0" y="0" width="{w}" height="{h}" fill="none" stroke="black" stroke-width="0.3"/>',
         f'<text x="0" y="-4" font-size="4">base_plate  {w:.0f} x {h:.0f} mm, {p.T} mm PC - viewed from BELOW, '
         f'front edge at the bottom; 1:1 at 100% print; {p.CLEAR_M3} mm holes</text>']
    for x, y, _ in holes:
        X, Y = w / 2 - x, h - y
        s.append(f'<circle cx="{X:.2f}" cy="{Y:.2f}" r="{p.CLEAR_M3 / 2}" fill="none" stroke="red" stroke-width="0.25"/>')
        s.append(f'<path d="M{X - 3:.2f},{Y:.2f}H{X + 3:.2f}M{X:.2f},{Y - 3:.2f}V{Y + 3:.2f}" stroke="red" stroke-width="0.15"/>')
    s.append("</svg>")
    path.write_text("\n".join(s))


# ------------------------------------------------------------------ print orientation
def print_pose(p: P, name, part):
    """Wall lying on its outer face, long axis along X, moved to the origin. kb_clip lip-down."""
    if name.startswith("wall_front"):
        part = Rot(90, 0, 0) * part                  # outer face (-Y) -> down
    elif name.startswith("wall_rear"):
        part = Rot(-90, 0, 0) * part                 # outer face (+Y) -> down
    elif name == "wall_left":
        part = Rot(0, 0, 90) * Rot(0, -90, 0) * part  # outer face (-X) -> down, length along X
    elif name == "wall_right":
        part = Rot(0, 0, 90) * Rot(0, 90, 0) * part
    elif name == "kb_clip":
        part = Rot(180, 0, 0) * part
    b = part.bounding_box()
    return Pos(-b.min.X, -b.min.Y, -b.min.Z) * part


# ------------------------------------------------------------------ checks
def report(p: P):
    rows = []
    row = lambda ok, n, d: rows.append((ok, n, d))   # noqa: E731
    W_ = walls(p)
    clip = kb_clip(p)
    placed_clips = {n: loc * clip for n, loc in kb_clip_places(p)}
    si = stand_ins(p)
    base = base_plate(p)

    # bed fit (print orientation)
    fits = []
    for k, part in {**W_, "kb_clip": clip}.items():
        b = print_pose(p, k, part).bounding_box()
        fits.append((k, b.size.X, b.size.Y, b.size.Z))
    worst = max(max(x, y) for _, x, y, _ in fits)
    row(all(x <= p.BED - 6 and y <= p.BED - 6 for _, x, y, _ in fits), "every part fits the bed",
        f"largest {worst:.1f} mm on a {p.BED:.0f} bed (3 mm brim margin) - " +
        ", ".join(f"{k} {x:.0f}x{y:.0f}x{z:.0f}" for k, x, y, z in fits))
    # screws
    row(p.SCREW_L - p.T <= p.POCKET - 0.3 and p.SCREW_L - p.T >= p.INSERT_L * 0.6, "base screw engagement",
        f"M3x{p.SCREW_L:.0f} - {p.T} PC = {p.SCREW_L - p.T:.1f} mm into a {p.INSERT_L} insert (pocket {p.POCKET:.1f})")
    cs = p.WALL_T - p.CBORE_H
    row(6.0 - cs <= p.POCKET - 0.3 and 6.0 - cs >= p.INSERT_L * 0.6, "corner screw engagement (M3x6)",
        f"M3x6 through {cs:.1f} mm of wall below the counterbore = {6 - cs:.1f} mm into the column insert")
    row(p.EDGE_HOLE - p.INSERT_D / 2 >= 3.0, "PETG round the base inserts",
        f"{p.EDGE_HOLE - p.INSERT_D / 2:.1f} mm to the wall face")
    gap = (p.EDGE_HOLE - p.INSERT_D / 2) - p.POCKET          # horizontal pocket tip vs the vertical pocket
    row(gap >= 1.0, "column pockets don't meet",
        f"corner-screw pockets end {gap:.1f} mm short of the base-screw pocket")
    # base drill map unchanged
    hs = base_holes(p)
    new = [(round(x, 2), round(y, 2)) for x, y, _ in hs]
    missing = [h for h in OLD_BASE_HOLES if all(math.hypot(h[0] - x, h[1] - y) > 0.01 for x, y in new)]
    row(not missing, "base drill map unchanged", f"{len(hs)} holes, all {len(OLD_BASE_HOLES)} wall/clip holes at the "
        "all-PC positions" if not missing else f"moved: {missing}")
    # cut-outs
    cuts = rear_cutouts_world(p)
    if cuts:
        ops = openings(p)
        low = min(o[1] for o in ops) - p.T
        high = p.TOP - max(o[3] for o in ops)
        slot = (-p.EDP_SLOT[0] / 2, p.EDP_SLOT[0] / 2)
        slot_gap = min(min(abs(o[0] - slot[1]), abs(slot[0] - o[2])) for o in ops)
        split_gap = min(min(abs(o[0] - p.SPLIT_X), abs(o[2] - p.SPLIT_X)) for o in ops)
        row(low >= 3.0 and high >= p.RIB + 2.0 and slot_gap >= 1.5 and split_gap >= p.DT_LEN + 3, "rear-wall openings",
            f"{len(cuts)} plug openings -> {len(ops)} windows ({', '.join(f'{o[2] - o[0]:.0f} x {o[3] - o[1]:.1f}' for o in ops)}); "
            f"{low:.1f} mm of wall below, {high:.1f} mm above (incl. the {p.RIB:.0f} mm rib), "
            f"{slot_gap:.1f} mm to the eDP slot, {split_gap:.1f} mm to the split")
        row(None, "plug reach", "openings pass the plug overmoulds: plugs seat fully, independent of the wall thickness")
    else:
        row(None, "rear-wall cut-outs", "carrier_mount.json not found - run gen_carrier_pcb.py")
    # rear-bay depth / keyboard
    row(70 <= p.IN_D - p.FRONT_BAY <= 80 + 1e-6, "rear bay depth", f"{p.IN_D - p.FRONT_BAY:.0f} mm (manual 70-80)")
    row(p.KB[2] <= p.H_IN, "keyboard below the rim", f"keys {p.KB[2]:.0f} mm vs walls {p.H_IN:.0f} mm")
    # interference
    solids = {**W_, **placed_clips, **si, "base_plate": base}
    keys, hits = list(solids), []
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            A, B = solids[a], solids[b]
            ba, bb = A.bounding_box(), B.bounding_box()
            if (ba.min.X > bb.max.X or bb.min.X > ba.max.X or ba.min.Y > bb.max.Y or
                    bb.min.Y > ba.max.Y or ba.min.Z > bb.max.Z or bb.min.Z > ba.max.Z):
                continue
            if (A & B).volume > 0.5:
                hits.append(f"{a} x {b}")
    row(not hits, "no interference (walls, clips, base, boards, keyboard)", ", ".join(hits) or "clear")
    vol = (sum(v.volume for v in W_.values()) + 2 * clip.volume) / 1000
    row(None, "PETG", f"{vol:.0f} cm3 solid ({vol * 1.27:.0f} g); walls at 4 perimeters + 30% infill print well under that")
    sym = {True: "PASS", False: "FAIL", None: "INFO"}
    for ok, n, d in rows:
        print(f"  [{sym[ok]}] {n:46s} {d}")
    return all(ok is not False for ok, _, _ in rows)


# ------------------------------------------------------------------ export
COL = {"panel": "#cfe3ee", "part": "#e8743b", "kb": "#3c4043", "board": "#2e7d32"}


def export(p: P):
    for d in ("stl", "step", "drill"):
        (OUT / d).mkdir(parents=True, exist_ok=True)
    for old in ("corner_block", "l_brace", "front_clip"):          # superseded by the printed walls
        for f in (OUT / "stl" / f"{old}.stl", OUT / "step" / f"{old}.step"):
            f.unlink(missing_ok=True)
    for old in ("wall_front", "wall_rear", "wall_left", "wall_right"):
        (OUT / "drill" / f"{old}.svg").unlink(missing_ok=True)
    W_ = walls(p)
    parts = {**W_, "kb_clip": kb_clip(p)}
    sizes = {}
    for k, part in parts.items():
        posed = print_pose(p, k, part)
        sizes[k] = posed.bounding_box().size
        export_stl(posed, str(OUT / "stl" / f"{k}.stl"))
        export_step(posed, str(OUT / "step" / f"{k}.step"))
    kids = []
    placed = {**W_, **{n: loc * kb_clip(p) for n, loc in kb_clip_places(p)}}
    for k, s in {"base_plate": base_plate(p), **placed, **stand_ins(p)}.items():
        c = COL["panel"] if k == "base_plate" else COL["kb"] if k == "keyboard" else \
            COL["board"] if k in ("carrier_pcb", "edp_driver") else COL["part"]
        s.label, s.color = k, Color(int(c.lstrip("#"), 16))
        kids.append(s)
    export_step(Compound(children=kids, label="lower_chassis"), str(OUT / "step" / "lower_chassis_assembly.step"))

    hs = base_holes(p)
    write_base_svg(p, hs, OUT / "drill" / "base_plate.svg")
    n_col, n_boss, n_lip, n_clip = 4, 2, 2, 2
    txt = [
        "Lapdock lower chassis - print + cut list (generated by build_lower.py, printed-wall version)",
        "",
        "PRINT (PETG, 0.2 mm layers, 4 perimeters, 30% gyroid, brim or mouse ears on the long walls)",
    ]
    for k, s in sizes.items():
        txt.append(f"  {k:13s} x{2 if k == 'kb_clip' else 1}   {s.X:6.1f} x {s.Y:5.1f} x {s.Z:5.1f} mm   stl/{k}.stl")
    txt += [
        "  STLs are in print orientation: walls on their OUTER face (openings are vertical through-holes,",
        "  bosses and lips grow up); kb_clip lip-down.",
        f"  Front and rear walls are two pieces each, joined by a dovetail at x = +{p.SPLIT_X:.0f} mm (glue it:",
        "  CA or epoxy; slide the tab in from above). Dry-fit first: the socket has 0.15 mm clearance per side.",
        "",
        f"CUT ({p.T} mm polycarbonate)",
        f"  base_plate   x1   {p.W:.0f} x {p.D:.0f}  (unchanged)",
        "",
        "HARDWARE",
        f"  M3 heat-set inserts      x{n_col * (1 + len(p.CORNER_Z)) + n_boss + n_lip + n_clip}"
        f"  ({p.INSERT_D:.1f} mm pockets: {n_col} corner columns x {1 + len(p.CORNER_Z)}, {n_boss} side bosses, "
        f"{n_lip} front lips, {n_clip} kb clips)",
        f"  M3 x {p.SCREW_L:.0f} button-head      x{n_col + n_boss + n_lip + n_clip}  (base, from below)",
        f"  M3 x 6 button-head       x{n_col * len(p.CORNER_Z)}  (corners: through the front / rear walls into the side "
        "walls' columns, heads in the printed counterbores)",
        "  4 stick-on rubber feet",
        "",
        "ASSEMBLY",
        "  1. Glue each front / rear wall's two halves (dovetail). Let it cure flat.",
        "  2. Heat-set every insert (pockets open toward the base or toward the front / rear walls).",
        "  3. Screw the side walls to the front and rear walls (M3 x 6 at each corner), then the frame to the",
        "     base plate from below (M3 x 8). The walls overhang the base edge by "
        f"{p.OUT_T:.2f} mm all round.",
        "",
        f"BASE PLATE DRILL MAP  {p.CLEAR_M3} mm holes, same positions as before (drill/base_plate.svg, seen from below)",
        "  world X (from the centre line, + = right seen from above), Y (from the front edge):",
    ]
    for x, y, who in sorted(hs, key=lambda h: (h[1], h[0])):
        txt.append(f"    x {x:7.2f}   y {y:7.2f}    {who}")
    if rear_cutouts_world(p):
        txt += ["", "REAR-WALL PLUG OPENINGS (printed in, sized for the plug overmoulds; overlapping ones merge into one"
                " window; world X, Z above the table)"]
        for x0, z0, x1, z1, ref in sorted(rear_cutouts_world(p)):
            txt.append(f"    {ref:4s} {cutout_kind(ref):7s} x {x0:7.1f}..{x1:7.1f}   z {z0:5.1f}..{z1:5.1f}")
    (OUT / "PARTS.txt").write_text("\n".join(txt) + "\n")


def renders(p: P):
    rd = OUT / "render"
    rd.mkdir(parents=True, exist_ok=True)
    W_ = walls(p)
    si = stand_ins(p)
    clips = [loc * kb_clip(p) for _, loc in kb_clip_places(p)]
    items = [(base_plate(p), COL["panel"])]
    items += [(s, COL["part"]) for k, s in W_.items() if not k.startswith("wall_front")]
    items += [(c, COL["part"]) for c in clips]
    items += [(si["keyboard"], COL["kb"]), (si["carrier_pcb"], COL["board"]), (si["edp_driver"], COL["board"])]
    render_views(items, rd / "assembly.png",
                 views=[(-30, 40, "lower chassis (front wall hidden)"), (0, 90, "top")],
                 title="lower chassis - PC base, printed PETG walls (orange), placeholder keyboard + boards")
    items = [(base_plate(p), COL["panel"])] + [(s, COL["part"]) for s in W_.values()]
    render_views(items, rd / "rear_view.png", views=[(180, 20, "rear wall: plug openings, eDP slot, dovetail")])
    cl = box(-p.W / 2 - 5, -p.W / 2 + 45, -5, 45, -1, 40)
    near = [(base_plate(p) & cl, COL["panel"]), (W_["wall_left"] & cl, COL["part"]), (W_["wall_front_L"] & cl, COL["part"])]
    render_views(near, rd / "corner_closeup.png", views=[(-35, 30, "front-left corner"), (145, 30, "from inside")])
    items, x = [], 0.0
    for k, part in {**W_, "kb_clip": kb_clip(p)}.items():
        pp = print_pose(p, k, part)
        b = pp.bounding_box()
        items.append((Pos(0, x - b.min.Y, 0) * pp, COL["part"]))
        x += b.size.Y + 10
    render_views(items, rd / "parts.png", views=[(-30, 50, "print layout (each part on its outer face)")], size=900)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-render", action="store_true")
    a = ap.parse_args()
    p = P()
    print("checks:")
    ok = report(p)
    export(p)
    print(f"wrote {OUT.relative_to(HERE)}/stl, step, drill/base_plate.svg, PARTS.txt")
    if not a.no_render:
        renders(p)
        print(f"wrote {OUT.relative_to(HERE)}/render")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
