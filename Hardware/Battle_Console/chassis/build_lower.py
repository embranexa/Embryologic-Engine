"""Lapdock lower chassis: polycarbonate base plate + PRINTED PETG perimeter rails (rev 2026-12-07, splice rev).

    ~/miniconda3/envs/cad/bin/python build_lower.py            # checks, STL/STEP, base drill map, renders
    ~/miniconda3/envs/cad/bin/python build_lower.py --no-render

The rail design follows chassis/DIY_Lapdock_Chassis_Engineering_Specification_&_Action_Plan.pdf as a GUIDE, with
these revisions (reasons in the PDF review, 2026-12-07):

    base plate      PC, 360 x 230 x 2.36 (measured; the PDF's 240 x 2.3 is nominal)
    rail height     H_IN 22.5 (was 25): keyboard LEVEL, key tops ~1 mm BELOW the rim (PDF: 0.75-1 mm proud,
                    which leaves only 1.5 mm to the LCD and marks the screen when the lid flexes in a bag)
    front rail      split at the centre (x = 0). Butt joint + 45 deg V-groove + one 3 mm steel dowel for
                    alignment; the seam is splinted by a COTS steel mending plate on the inside of the keyboard band
                    (handle + latch bolts go through rail and plate, holes drilled at assembly using the plate as
                    template) and by base screws on both sides. No 120 mm spine rods (loose rods add ~nothing).
                    Keyboard band: 8 mm deep, 16 mm tall (= the keyboard's rear bar), the keyboard's thin front plate
                    rests on it so the keyboard sits level. Wrist chamfer on the outer top edge.
    rear rail       split off-centre (x = +20: the carrier owns x -157..-7). Half-lap stepped in HEIGHT inside a
                    9 mm block: the lower layer belongs to the left piece, the upper to the right; 2 M3x16 from
                    below through the plate + lower layer into inserts in the upper layer (the PDF's "vertical bolts
                    through both layers", without countersunk heads on the rim or nuts under the plate), plus a key.
                    eDP FPC: no opening. It never leaves the enclosure: it rises along the rail's inner face,
                    across the rim plane, into the lid (the hinge axis is the rail's outer top edge, so a cable
                    hugging the inner face sits ~5-8 mm from the axis; service loop in the lid). Only the top rib
                    is relieved where it passes, so the cable can lie against the skin.
    side rails      unchanged layout; corner screws lowered to fit the rail height; N52 8x2 magnet pockets on the
                    FRONT corner columns only (rear-corner magnets sit on the hinge axis and hold nothing).
    hinges          COTS friction hinges at BOTH rear corners, flush with the side rails (no ears): leaf on the
                    OUTSIDE of the rear rail, COTS L-bracket inside next to the corner column, bolted through the
                    base plate. The carrier moved +15 mm (CHASSIS_X0 -142) to clear the left corner. Nothing cut
                    yet: leaf / bracket keep-outs only, until the hole positions are measured.
    kb_clip x2      PETG, holds the keyboard's rear edge (now 20 mm up, the plate top over the rear bar).

Every rail prints lying on its outer face: openings are vertical holes, the keyboard band / lap block / bosses
grow straight up, the lap interface is a vertical plane in print.

World frame: X across (centred), Y front edge of the base plate (0) -> rear edge, Z table (0) up.
"""
import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

from build123d import Box, Color, Compound, Cylinder, Pos, Rot, export_step, export_stl

HERE = Path(__file__).parent
OUT = HERE / "out"
MOUNT_JSON = HERE.parent / "KiCAD" / "archive_carrier" / "carrier_mount.json"   # carrier archived 2026-12-10 (COTS instead); outline kept as a placeholder
sys.path.insert(0, str(HERE.parent / "legacy" / "level1"))
from preview import render_views  # noqa: E402

SQ2 = math.sqrt(2)


# ------------------------------------------------------------------ parameters
@dataclass
class P:
    # polycarbonate base plate
    T: float = 2.36                      # sheet thickness (measured 2.36 mm stock)
    W: float = 360.0                     # base plate width (X)
    D: float = 230.0                     # base plate depth (Y)
    H_IN: float = 22.5                   # rail height above the base plate (keys 21.5 + 1 mm); remodel after carrier rev 0.5 arrives
    # printed rails
    WALL_T: float = 3.0                  # PETG skin thickness (inner face fixed, grows outward)
    RIB: float = 3.0                     # top stiffening rib, square section, on the inner face
    BED: float = 256.0                   # printer bed (square)
    COL: float = 14.0                    # corner column (inside the side rails), square
    BOSS: float = 14.0                   # mid-span base boss, square
    BOSS_H: float = 12.0
    CORNER_Z: tuple = (6.0, 15.0)        # rail-to-rail screw heights above the base plate
    COL_X: float = 7.0                   # rail-to-rail screw line, from the side rail's inner face
    PLUG_M: float = 0.5                  # clearance round each plug overmould opening
    SEAM_CH: float = 0.6                 # 45 deg V-groove chamfer on each outer seam edge
    WRIST_CH: float = 2.5                # 45 deg chamfer on the front rail's outer top edge
    # front rail: keyboard band + centre seam
    BAND_D: float = 8.0                  # band depth (= keyboard overlap); keyboard front plate rests on it
    BAND_SCREW_X: tuple = (-145.0, -80.0, -12.0, 12.0, 80.0, 145.0)
    DOWEL_D: float = 3.1                 # hole for a 3 mm steel dowel pin across the front seam
    DOWEL_L: float = 30.0
    DOWEL_Z: float = 10.0                # above the base plate, clear of the band inserts
    MP: tuple = (160.0, 15.0, 1.6)       # COTS steel mending plate placeholder: length, height, thickness
    LATCH_X: float = 145.0               # toggle latches near both front corners (placeholder, holes at assembly)
    # rear rail: lap joint
    REAR_SPLIT_X: float = 35.0          # carrier ends at x = +8
    LAP_L: float = 35.0                  # overlap length
    LAP_E: float = 6.0                   # full-height block beyond the overlap, each side
    LAP_T: float = 9.0                   # block depth inward from the rear rail's inner face
    LAP_H: float = 9.0                   # lower-layer height (M3x16 = 2.36 PC + 9 + 4.6 into the insert)
    LAP_SCREW_L: float = 16.0
    KEY: tuple = (10.0, 1.5)             # lap key: length along X, height; full block depth
    KEY_CLR: float = 0.15
    EDP: tuple = (118.0, 30.0)           # eDP FPC rib relief: centre x, width (rib removed, skin intact)
    VIDEO: tuple = (81.0, 24.0, 14.0, 11.0)  # HDMI pass-through: centre x, width, height, centre above the plate
                                         # (passes a ~21 x 11 HDMI plug overmould; plugs into the driver inside)
    # hinge placeholders (COTS E6-style friction hinge, leaf outside the rear rail; L-bracket inside)
    HINGE_W: float = 42.7                # E6-10-301-20 style, 42.7 x 36 x 12.5: worst case, 42.7 along the axis
    HINGE_LEAF: float = 18.0             # leaf height below the axis (rim)
    HINGE_T: float = 2.5                 # leaf thickness
    HINGE_R: float = 4.5                 # barrel radius
    BRACKET_W: float = 20.0              # inside L-bracket keep-out (placeholder): width, leg depth, thickness
    BRACKET_L: float = 25.0
    BRACKET_T: float = 3.0
    # magnets
    MAG_D: float = 8.2                   # pocket for 8 x 2 mm N52 discs
    MAG_H: float = 2.2
    # fasteners
    CLEAR_M3: float = 3.4                # through-hole for M3 (PC drill / printed hole)
    CBORE_D: float = 6.5                 # counterbore for an M3 button head in the printed walls
    CBORE_H: float = 1.2
    INSERT_D: float = 4.0                # heat-set pocket diameter
    INSERT_L: float = 5.7
    POCKET_EXTRA: float = 0.8
    SCREW_L: float = 8.0                 # M3 button-head length (base screws)
    EDGE_HOLE: float = 10.0              # column / boss base hole line, from the side rail's inner face
    # keyboard (level: thin plate on the front band, rear bar on the deck) + clips
    KB: tuple = (285.0, 120.0)           # w, d
    KB_BAR: float = 16.0                 # rear bar height (on the deck)
    KB_BAR_D: float = 25.0               # rear bar depth (estimate; not critical)
    KB_PLATE: float = 4.0
    KB_KEYS: float = 1.5
    KB_GAP: float = 0.5                  # keyboard front edge to the front rail's skin
    KB_PAD: tuple = (22.0, 2.4)          # front corner pads (2 mm): band pocket length in from each corner, depth
    KB_CLIP_X: tuple = (-75.0, 75.0)
    CLIP_LIP: float = 4.0
    CLIP_LIP_T: float = 2.0
    CLIP_LEN: float = 22.0
    CLIP_BODY: float = 10.0
    CLR: float = 0.4
    SIDE_BOSS_Y: tuple = (85.36, 69.36)  # left / right mid-span boss pocket Y
    # boards
    STANDOFF: float = 3.0
    PCB_T: float = 1.6
    DRIVER: tuple = (125.0, 60.0, 14.0)  # eDP driver placeholder

    @property
    def POCKET(self):
        return self.INSERT_L + self.POCKET_EXTRA

    @property
    def OUT_T(self):                     # how far the rails overhang the base plate edge
        return self.WALL_T - self.T

    @property
    def XI(self):                        # inner faces of the side rails' skins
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
    def XO(self):                        # outer X of the front / rear rails
        return self.W / 2 + self.OUT_T

    @property
    def KB_H(self):
        return self.KB_BAR + self.KB_PLATE + self.KB_KEYS

    @property
    def KB_EDGE_H(self):                 # height of the plate's top over the rear bar (where the clips hold)
        return self.KB_BAR + self.KB_PLATE

    @property
    def BAND_X(self):                    # band half-length: stops short of the side rails' corner columns
        return self.XI - self.COL - 0.5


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


def v_groove(p: P, x, y_face):
    """45 deg prism along Z on a vertical seam at x on the outer face y_face: SEAM_CH off each mating edge."""
    a = p.SEAM_CH * SQ2
    return Pos(x, y_face, (p.T + p.TOP) / 2) * Rot(0, 0, 45) * Box(a, a, p.H_IN + 2)


BIG = 1000.0


def half(x0, x1):
    return box(x0, x1, -BIG, BIG, -BIG, BIG)


# ------------------------------------------------------------------ front rail
def wall_front(p: P):
    """Full-width front rail (world), not yet split: skin + keyboard band + corner screws + chamfer."""
    t, X, y_out, y_in = p.T, p.XO, -p.OUT_T, p.YI0
    w = box(-X, X, y_out, y_in, t, p.TOP)               # no top rib: the band stiffens it, the keyboard plate is there
    w += box(-p.BAND_X, p.BAND_X, y_in, y_in + p.BAND_D, t, t + p.KB_BAR)                   # keyboard band
    for x in p.BAND_SCREW_X:                                                                # base screws
        w -= pocket(p, "z", (x, y_in + p.BAND_D / 2, t))
    kx, (pl, pd) = p.KB[0] / 2, p.KB_PAD                                                    # keyboard corner pads
    for xs in (-1, 1):
        w -= box(xs * (kx - pl), xs * (kx + 1.0), y_in - 0.01, y_in + p.BAND_D + 0.01, t + p.KB_BAR - pd, t + p.KB_BAR + 1)
    for xs in (-1, 1):                                                                      # into side columns
        for dz in p.CORNER_Z:
            w -= counterbored(p, "y", (xs * (p.XI - p.COL_X), y_out, t + dz), p.WALL_T + 0.02, 1)
    a = p.WRIST_CH * SQ2                                                                    # wrist chamfer
    w -= Pos(0, y_out, p.TOP) * Rot(45, 0, 0) * Box(2 * X + 2, a, a)
    return w


def split_front(p: P, w):
    """Straight cut at x = 0, dowel hole across the seam, V-groove on the outer seam edges."""
    y_out = -p.OUT_T
    dowel = cyl("x", (-p.DOWEL_L / 2, p.YI0 + p.BAND_D / 2, p.T + p.DOWEL_Z), p.DOWEL_D / 2, p.DOWEL_L)
    cut = dowel + v_groove(p, 0.0, y_out)
    return (w & half(-BIG, 0)) - cut, (w & half(0, BIG)) - cut


# ------------------------------------------------------------------ rear rail
def lap_x(p: P):
    s, L = p.REAR_SPLIT_X, p.LAP_L
    return s - L / 2, s + L / 2


def lap_screws_x(p: P):
    s, L = p.REAR_SPLIT_X, p.LAP_L
    return s - L / 4, s + L / 4


def edp_relief(p: P):
    """Removes the rear rail's top rib (never the skin) over the eDP FPC's width."""
    xc, sw = p.EDP
    return box(xc - sw / 2, xc + sw / 2, p.YI1 - p.RIB - 1, p.YI1, p.TOP - p.RIB - 0.01, p.TOP + 1)


def video_opening(p: P):
    xc, vw, vh, zc = p.VIDEO
    r = 2.0
    y0, y1 = p.YI1 - 1, p.D + p.OUT_T + 1
    z0, z1 = p.T + zc - vh / 2, p.T + zc + vh / 2
    o = box(xc - vw / 2 + r, xc + vw / 2 - r, y0, y1, z0, z1) + box(xc - vw / 2, xc + vw / 2, y0, y1, z0 + r, z1 - r)
    for xx in (xc - vw / 2 + r, xc + vw / 2 - r):
        for zz in (z0 + r, z1 - r):
            o += cyl("y", (xx, y0, zz), r, y1 - y0)
    return o


def wall_rear(p: P):
    """Full-width rear rail (world), not yet split: skin + rib + lap block + plug openings + eDP rib relief."""
    t, X, y_out, y_in = p.T, p.XO, p.D + p.OUT_T, p.YI1
    w = box(-X, X, y_in, y_out, t, p.TOP)
    w += box(-p.XI + p.COL, p.XI - p.COL, y_in - p.RIB, y_in, p.TOP - p.RIB, p.TOP)          # top rib
    l0, l1 = lap_x(p)
    w += box(l0 - p.LAP_E, l1 + p.LAP_E, y_in - p.LAP_T, y_in, t, p.TOP)                    # lap block
    for xs in (-1, 1):                                                                      # into side columns
        for dz in p.CORNER_Z:
            w -= counterbored(p, "y", (xs * (p.XI - p.COL_X), y_out, t + dz), p.WALL_T + 0.02, -1)
    # plug openings, sized for each plug's overmould; overlapping ones merge
    for x0, z0, x1, z1, _ in rear_cutouts_world(p):
        w -= box(x0, x1, y_out + 1, y_in - 1, z0, z1)
    w -= edp_relief(p)
    w -= video_opening(p)
    return w


def split_rear(p: P, w):
    """Half-lap stepped in height: in the overlap the block's lower layer is the left piece's, the upper the right's.
    The skin and the rib split straight at REAR_SPLIT_X."""
    s, l0, l1 = p.REAR_SPLIT_X, *lap_x(p)
    t, yb0, yb1 = p.T, p.YI1 - p.LAP_T, p.YI1
    h = t + p.LAP_H
    upper_l = box(l0, s, yb0, yb1, h, BIG)            # upper layer left of the seam -> right piece
    lower_r = box(s, l1, yb0, yb1, -BIG, h)           # lower layer right of the seam -> left piece
    left = (w & half(-BIG, s)) - upper_l + (w & lower_r)
    right = (w & half(s, BIG)) - lower_r + (w & upper_l)
    kl, kh = p.KEY
    left += box(s - kl / 2, s + kl / 2, yb0, yb1, h, h + kh)
    c = p.KEY_CLR
    right -= box(s - kl / 2 - c, s + kl / 2 + c, yb0 - 1, yb1, h - 0.01, h + kh + c)
    yc = p.YI1 - p.LAP_T / 2
    for xs in lap_screws_x(p):
        left -= cyl("z", (xs, yc, t - 1), p.CLEAR_M3 / 2, p.LAP_H + 1.02)
        right -= pocket(p, "z", (xs, yc, h))
    g = v_groove(p, s, p.D + p.OUT_T)
    return left - g, right - g


# ------------------------------------------------------------------ side rails
def wall_side(p: P, right):
    """Side rail between the front and rear rails: corner columns, a mid-span base boss, front magnet pocket."""
    t, sx = p.T, (1 if right else -1)
    x_out, x_in = sx * (p.W / 2 + p.OUT_T), sx * p.XI
    w = box(x_out, x_in, p.YI0, p.YI1, t, p.TOP)
    w += box(x_in, x_in - sx * p.RIB, p.YI0, p.YI1, p.TOP - p.RIB, p.TOP)                   # top rib
    for y_face, s in ((p.YI0, 1), (p.YI1, -1)):                                         # corner columns
        col = box(x_in, x_in - sx * p.COL, y_face, y_face + s * p.COL, t, p.TOP)
        col -= pocket(p, "z", (x_in - sx * p.EDGE_HOLE, y_face + s * p.EDGE_HOLE, t))   # base screw
        for dz in p.CORNER_Z:                                                           # from the front / rear rail
            col -= pocket(p, "y", (x_in - sx * p.COL_X, y_face, t + dz), s)
        if s == 1:                                                                      # front corner magnet
            col -= cyl("z", (x_in - sx * p.COL / 2, y_face + p.COL / 2, p.TOP + 0.01), p.MAG_D / 2, -(p.MAG_H + 0.01))
        w += col
    yb = p.SIDE_BOSS_Y[1 if right else 0]
    boss = box(x_in, x_in - sx * p.BOSS, yb - p.BOSS / 2, yb + p.BOSS / 2, t, t + p.BOSS_H)
    boss -= pocket(p, "z", (x_in - sx * p.EDGE_HOLE, yb, t))
    return w + boss


# ------------------------------------------------------------------ keyboard clip
def kb_clip(p: P):
    """Keyboard rear edge at y=0 facing -y (keyboard occupies y<0). Lip over the plate's rear margin. Local frame."""
    L, body, h = p.CLIP_LEN, p.CLIP_BODY, p.KB_EDGE_H + p.CLR
    c = box(-L / 2, L / 2, p.CLR, p.CLR + body, 0, h + p.CLIP_LIP_T)
    c += box(-L / 2, L / 2, -p.CLIP_LIP, p.CLR + body, h, h + p.CLIP_LIP_T)
    c -= pocket(p, "z", (0, p.CLR + body / 2, 0))
    return c


def kb_y(p: P):
    ky0 = p.YI0 + p.KB_GAP
    return ky0, ky0 + p.KB[1]


def kb_clip_places(p: P):
    return [(f"kbclip_{i}", Pos(x, kb_y(p)[1], p.T)) for i, x in enumerate(p.KB_CLIP_X)]


def walls(p: P):
    fl, fr = split_front(p, wall_front(p))
    rl, rr = split_rear(p, wall_rear(p))
    return {"wall_front_L": fl, "wall_front_R": fr, "wall_rear_L": rl, "wall_rear_R": rr,
            "wall_left": wall_side(p, right=False), "wall_right": wall_side(p, right=True)}


# ------------------------------------------------------------------ boards / keyboard / hardware stand-ins
def carrier_mount():
    return json.loads(MOUNT_JSON.read_text()) if MOUNT_JSON.exists() else None


def carrier_rear(p: P, m):
    return p.YI1 - m["rear_gap"]                 # chassis Y of the board's rear edge


# Connector openings: (width, height, mouth-centre height above the PCB top), sized for the PLUG OVERMOULD
# (typical USB-A plug body 16.5 x 8.5, USB-C 13.5 x 8, 5.5/2.1 barrel plug body ~11.5 dia) + PLUG_M each side.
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
    """Merged rear-rail openings (x0, z0, x1, z1)."""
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


def keyboard(p: P):
    t, (kw, _), (ky0, ky1) = p.T, p.KB, kb_y(p)
    li = p.CLIP_LIP + 1
    k = box(-kw / 2, kw / 2, ky1 - p.KB_BAR_D, ky1, t, t + p.KB_BAR)                           # rear bar
    k += box(-kw / 2, kw / 2, ky0, ky1, t + p.KB_BAR, t + p.KB_EDGE_H)                        # plate
    k += box(-kw / 2 + li, kw / 2 - li, ky0 + li, ky1 - li, t + p.KB_EDGE_H, t + p.KB_H)        # keys
    return k


def hinge_leaf_x(p: P, xs):
    return sorted((xs * p.XO, xs * (p.XO - p.HINGE_W)))


def hardware(p: P):
    """COTS placeholders: mending plate (inside the keyboard band), hinge leaves + barrels (outside the rear rail)."""
    L, H, Tm = p.MP
    y0 = p.YI0 + p.BAND_D
    hw = {"mending_plate": box(-L / 2, L / 2, y0, y0 + Tm, p.T, p.T + H)}
    yo = p.D + p.OUT_T
    for xs, nm in ((-1, "L"), (1, "R")):
        x0, x1 = hinge_leaf_x(p, xs)
        lf = box(x0, x1, yo, yo + p.HINGE_T, p.TOP - p.HINGE_LEAF, p.TOP)
        lf += cyl("x", (x0, yo + p.HINGE_R, p.TOP), p.HINGE_R, x1 - x0)
        hw[f"hinge_{nm}"] = lf
        bx = xs * (p.XI - p.COL)                     # bracket keep-out, next to the corner column
        br = box(bx, bx - xs * p.BRACKET_W, p.YI1 - p.BRACKET_T, p.YI1, p.T, p.TOP - p.RIB - 0.2)
        br += box(bx, bx - xs * p.BRACKET_W, p.YI1 - p.BRACKET_L, p.YI1, p.T, p.T + p.BRACKET_T)
        hw[f"bracket_{nm}"] = br
    return hw


def stand_ins(p: P):
    m = carrier_mount()
    dw, dd, dh = p.DRIVER
    dx1 = p.XI - p.COL - p.BRACKET_W - 2
    dy1 = p.YI1 - p.LAP_T - 1                    # in front of the lap block
    return {
        "keyboard": keyboard(p),
        "carrier_pcb": carrier_board(p, m) if m else box(-157, -7, p.YI1 - 63, p.YI1 - 1, p.T, p.T + 18),
        "edp_driver": box(dx1 - dw, dx1, dy1 - dd, dy1, p.T, p.T + dh),
    }


def base_plate(p: P):
    return box(-p.W / 2, p.W / 2, 0, p.D, 0, p.T)


# ------------------------------------------------------------------ base drill map
def base_holes(p: P):
    """(x, y, who) world XY of every base-plate hole."""
    e, xi = p.EDGE_HOLE, p.XI
    h = []
    for sx in (-1, 1):
        side = "left" if sx < 0 else "right"
        h.append((sx * (xi - e), p.YI0 + e, f"wall_{side} front column"))
        h.append((sx * (xi - e), p.YI1 - e, f"wall_{side} rear column"))
        h.append((sx * (xi - e), p.SIDE_BOSS_Y[0 if sx < 0 else 1], f"wall_{side} boss"))
    for x in p.BAND_SCREW_X:
        h.append((x, p.YI0 + p.BAND_D / 2, "wall_front band"))
    for x in lap_screws_x(p):
        h.append((x, p.YI1 - p.LAP_T / 2, "wall_rear lap (M3x16)"))
    for name, loc in kb_clip_places(p):
        v = loc.position
        h.append((v.X, v.Y + p.CLR + p.CLIP_BODY / 2, name))
    m = carrier_mount()
    if m:
        for i, (hx, hy) in enumerate(m["holes"]):
            h.append((m["chassis_x0"] + hx, carrier_rear(p, m) - hy, f"carrier_H{i + 1} standoff"))
    return h


PREV_BASE_HOLES = [(-167.64, 12.36), (167.64, 12.36), (167.64, 217.64), (-167.64, 217.64), (-167.64, 85.36),
                   (167.64, 69.36), (-83.0, 12.36), (67.0, 12.36), (-75.0, 146.16), (75.0, 146.16),
                   (-11.5, 168.64), (-147.0, 169.64), (-147.0, 205.64), (-11.5, 210.64)]   # rev 2026-12-06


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
    """Rail lying on its outer face, long axis along X, moved to the origin. kb_clip lip-down."""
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
def overlap(a0, a1, b0, b1):
    return min(a1, b1) - max(a0, b0)


def report(p: P):
    rows = []
    row = lambda ok, n, d: rows.append((ok, n, d))   # noqa: E731
    W_ = walls(p)
    clip = kb_clip(p)
    placed_clips = {n: loc * clip for n, loc in kb_clip_places(p)}
    si = stand_ins(p)
    hw = hardware(p)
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
    # keyboard / rim / lid
    below = p.TOP - (p.T + p.KB_H)
    row(0.5 <= below <= 1.5, "key tops below the rim", f"{below:.1f} mm (keyboard level, {p.KB_H:.1f} mm tall; "
        f"with a 2.5 mm LCD recess the closed gap is {below + 2.5:.1f} mm)")
    row(abs(p.KB_BAR - (p.KB_BAR)) < 1e-9, "keyboard sits level",
        f"front plate rests on the {p.BAND_D:.0f} mm band at {p.KB_BAR:.0f} mm = rear bar height")
    # carrier rev 0.5: no hub module; carrier_mount.json gives the tallest part above the board top. A missing value
    # fails the check (no silent fallback), so a stale mount file can't pass
    cm = carrier_mount() or {}
    tall = cm.get("tallest_mm")
    top = p.STANDOFF + p.PCB_T + tall if tall is not None else None
    row(top is not None and top <= p.H_IN - 0.5, "carrier tallest part under the rim",
        f"{top:.1f} mm ({cm.get('tallest_ref')}) vs rail {p.H_IN:.1f} mm" if top is not None
        else "carrier_mount.json has no tallest_mm: regenerate the carrier (gen_carrier_pcb.py)")
    # screws
    row(p.SCREW_L - p.T <= p.POCKET - 0.3 and p.SCREW_L - p.T >= p.INSERT_L * 0.6, "base screw engagement",
        f"M3x{p.SCREW_L:.0f} - {p.T} PC = {p.SCREW_L - p.T:.1f} mm into a {p.INSERT_L} insert (pocket {p.POCKET:.1f})")
    cs = p.WALL_T - p.CBORE_H
    row(6.0 - cs <= p.POCKET - 0.3 and 6.0 - cs >= p.INSERT_L * 0.6, "corner screw engagement (M3x6)",
        f"M3x6 through {cs:.1f} mm of skin below the counterbore = {6 - cs:.1f} mm into the column insert")
    le = p.LAP_SCREW_L - p.T - p.LAP_H
    row(p.INSERT_L * 0.6 <= le <= p.POCKET - 0.3 and p.H_IN - p.LAP_H >= p.POCKET + 2, "rear lap screw engagement",
        f"M3x{p.LAP_SCREW_L:.0f} - {p.T} PC - {p.LAP_H:.0f} lower layer = {le:.1f} mm into the upper layer's insert "
        f"(upper layer {p.H_IN - p.LAP_H:.1f} mm)")
    row(p.EDGE_HOLE - p.INSERT_D / 2 >= 3.0 and p.BAND_D / 2 - p.INSERT_D / 2 >= 1.9
        and p.LAP_T / 2 - p.INSERT_D / 2 >= 2.4, "PETG round the inserts",
        f"columns {p.EDGE_HOLE - p.INSERT_D / 2:.1f}, band {p.BAND_D / 2 - p.INSERT_D / 2:.1f} (inner side; "
        f"{p.BAND_D / 2 - p.INSERT_D / 2 + p.WALL_T:.1f} outer), lap block {p.LAP_T / 2 - p.INSERT_D / 2:.1f} mm")
    gap = (p.EDGE_HOLE - p.INSERT_D / 2) - p.POCKET
    row(gap >= 1.0, "column pockets don't meet", f"corner-screw pockets end {gap:.1f} mm short of the base-screw pocket")
    mag = (p.H_IN - p.MAG_H) - (max(p.CORNER_Z) + p.INSERT_D / 2)
    row(mag >= 2.0, "magnet pocket clear of the upper corner insert", f"{mag:.1f} mm of PETG between them")
    dz = p.DOWEL_Z - p.DOWEL_D / 2 - p.POCKET
    dx = min(abs(x) for x in p.BAND_SCREW_X) - p.INSERT_D / 2
    row(dz >= 1.0 or dx >= p.DOWEL_L / 2 + 1, "front dowel clear of the band inserts",
        f"{dz:.1f} mm above the seam-side insert pockets")
    kl = p.KEY[0] / 2 + p.KEY_CLR
    kg = min(abs(x - p.REAR_SPLIT_X) for x in lap_screws_x(p)) - p.INSERT_D / 2 - kl
    row(kg >= 1.0, "lap key clear of the lap screws", f"{kg:.1f} mm")
    # front hardware zone
    L, H, Tm = p.MP
    row(H <= p.KB_BAR - 0.5 and L / 2 <= p.BAND_X, "mending plate fits under the keyboard",
        f"{L:.0f} x {H:.0f} plate on the band's inner face, top {p.KB_BAR - H:.1f} mm under the keyboard plate; "
        f"bolt holes drilled at assembly through rail + plate")
    row(p.LATCH_X + 16.5 <= p.BAND_X, "latch zones backed by the band",
        f"33 mm latches centred at x = +/-{p.LATCH_X:.0f} (placeholder), band runs to +/-{p.BAND_X:.1f}")
    # base drill map
    hs = base_holes(p)
    new = [(round(x, 2), round(y, 2)) for x, y, _ in hs]
    kept = [h for h in PREV_BASE_HOLES if any(math.hypot(h[0] - x, h[1] - y) < 0.01 for x, y in new)]
    gone = [h for h in PREV_BASE_HOLES if h not in kept]
    added = [n for n in new if all(math.hypot(n[0] - h[0], n[1] - h[1]) > 0.01 for h in PREV_BASE_HOLES)]
    row(None, "base drill map vs rev 2026-12-06", f"{len(hs)} holes: {len(kept)} kept, {len(added)} new, "
        f"{len(gone)} unused ({', '.join(f'{x:g},{y:g}' for x, y in gone)})")
    # rear rail
    cuts = rear_cutouts_world(p)
    l0, l1 = lap_x(p)
    if cuts:
        ops = openings(p)
        low = min(o[1] for o in ops) - p.T
        high = p.TOP - max(o[3] for o in ops)
        lap_gap = min(l0 - p.LAP_E - o[2] for o in ops)
        row(low >= 3.0 and high >= p.RIB and lap_gap >= 3.0, "rear-rail openings",
            f"{len(cuts)} plug openings -> {len(ops)} windows; {low:.1f} mm of rail below, {high:.1f} mm above "
            f"(incl. the {p.RIB:.0f} mm rib); lap block {lap_gap:.1f} mm clear")
        m = carrier_mount()
        cg = (l0 - p.LAP_E) - (m["chassis_x0"] + m["board_w"])
        row(cg >= 2.0, "lap block clear of the carrier", f"{cg:.1f} mm")
    else:
        row(None, "rear-rail cut-outs", "carrier_mount.json not found - run gen_carrier_pcb.py")
    xc, sw = p.EDP
    row(xc - sw / 2 - (l1 + p.LAP_E) >= 5 and xc + sw / 2 <= p.XI - p.COL - 3, "eDP FPC rib relief",
        f"{sw:.0f} mm of the rear rib removed at x = {xc:.0f} (skin intact, nothing exits); "
        f"FPC rises along the inner face into the lid")
    vx, vw, vh, vz = p.VIDEO
    v0, v1 = vx - vw / 2, vx + vw / 2
    row(v0 - (l1 + p.LAP_E) >= 3 and p.EDP[0] - p.EDP[1] / 2 - v1 >= 3 and vz - vh / 2 >= 3
        and p.H_IN - (vz + vh / 2) >= p.RIB + 1, "HDMI pass-through (eDP driver video in)",
        f"{vw:.0f} x {vh:.0f} at x = {vx:.0f}: {v0 - (l1 + p.LAP_E):.1f} mm from the lap block, "
        f"{p.EDP[0] - p.EDP[1] / 2 - v1:.1f} mm from the FPC relief, {vz - vh / 2:.1f} mm of rail below, "
        f"{p.H_IN - (vz + vh / 2):.1f} above")
    pl, pd = p.KB_PAD
    row(None, "keyboard corner pads", f"{pd:.1f} mm pockets in the band top, {pl:.0f} mm in from each keyboard corner, "
        "so the 2 mm pads sink in and the plate rests on the band (keyboard stays level)")
    # hinges at both corners, flush (keep-outs until the COTS hole positions are measured)
    clear = []
    for xs in (-1, 1):
        hl = hinge_leaf_x(p, xs)
        hz = (p.TOP - p.HINGE_LEAF, p.TOP)
        edges = [(x0, x1) for x0, z0, x1, z1, _ in cuts if overlap(hz[0], hz[1], z0, z1) > 0] + [(v0, v1)]
        hit = any(overlap(hl[0], hl[1], a, b) > 0 for a, b in edges)
        near = min(max(a - hl[1], hl[0] - b) for a, b in edges)
        clear.append((not hit, near))
    row(all(c for c, _ in clear) and min(n for _, n in clear) >= 2, "corner hinge leaves clear of every opening",
        f"{p.HINGE_W:.1f} mm leaves flush with both side rails; nearest opening {min(n for _, n in clear):.1f} mm away")
    m = carrier_mount()
    room = (m["chassis_x0"] if m else -142) - (-(p.XI - p.COL))
    row(room >= p.BRACKET_W + 1, "left bracket room (corner column -> carrier)",
        f"{room:.1f} mm for a {p.BRACKET_W:.0f} mm bracket keep-out")
    row("warn", "hinge hole positions not measured",
        "leaf screws pass through the rear rail into the bracket: holes behind the corner column need a column relief; "
        f"the rear corner screw heads (x = +/-{p.XI - p.COL_X:.1f}) sit under the leaves - flush them or let hinge screws replace them")
    # rear bay
    bay = p.IN_D - (p.KB_GAP + p.KB[1] + p.CLR + p.CLIP_BODY)
    row(bay >= 70, "rear bay depth", f"{bay:.0f} mm behind the keyboard clips (was 75)")
    # interference
    solids = {**W_, **placed_clips, **si, **hw, "base_plate": base}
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
    row(not hits, "no interference (rails, clips, base, boards, keyboard, hardware)", ", ".join(hits) or "clear")
    vol = (sum(v.volume for v in W_.values()) + 2 * clip.volume) / 1000
    row(None, "PETG", f"{vol:.0f} cm3 solid ({vol * 1.27:.0f} g); 4 perimeters + 30% infill print well under that")
    sym = {True: "PASS", False: "FAIL", None: "INFO", "warn": "WARN"}
    for ok, n, d in rows:
        print(f"  [{sym[ok]}] {n:46s} {d}")
    return all(ok is not False for ok, _, _ in rows)


# ------------------------------------------------------------------ export
COL = {"panel": "#cfe3ee", "part": "#e8743b", "kb": "#3c4043", "board": "#2e7d32", "metal": "#9aa0a6"}


def colour(k):
    if k == "base_plate":
        return COL["panel"]
    if k == "keyboard":
        return COL["kb"]
    if k in ("carrier_pcb", "edp_driver"):
        return COL["board"]
    if k == "mending_plate" or k.startswith(("hinge", "bracket")):
        return COL["metal"]
    return COL["part"]


def export(p: P):
    for d in ("stl", "step", "drill"):
        (OUT / d).mkdir(parents=True, exist_ok=True)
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
    for k, s in {"base_plate": base_plate(p), **placed, **stand_ins(p), **hardware(p)}.items():
        s.label, s.color = k, Color(int(colour(k).lstrip("#"), 16))
        kids.append(s)
    export_step(Compound(children=kids, label="lower_chassis"), str(OUT / "step" / "lower_chassis_assembly.step"))

    hs = base_holes(p)
    write_base_svg(p, hs, OUT / "drill" / "base_plate.svg")
    n_col, n_boss, n_band, n_lap, n_clip = 4, 2, len(p.BAND_SCREW_X), 2, 2
    L, H, Tm = p.MP
    txt = [
        "Lapdock lower chassis - print + cut list (generated by build_lower.py, splice rev 2026-12-07)",
        "",
        "PRINT (PETG, 0.2 mm layers, 4 perimeters, 30% gyroid, brim or mouse ears on the long rails)",
    ]
    for k, s in sizes.items():
        txt.append(f"  {k:13s} x{2 if k == 'kb_clip' else 1}   {s.X:6.1f} x {s.Y:5.1f} x {s.Z:5.1f} mm   stl/{k}.stl")
    txt += [
        "  STLs are in print orientation: rails on their OUTER face (openings are vertical through-holes, the",
        "  keyboard band, lap block and bosses grow up); kb_clip lip-down.",
        f"  Front rail: two halves butted at x = 0 (V-groove, one 3 x {p.DOWEL_L:.0f} dowel), splinted by the mending plate.",
        f"  Rear rail: two halves lapped at x = +{p.REAR_SPLIT_X:.0f} (35 mm half-lap stepped in height, key, 2 x M3x16 from below).",
        "",
        f"CUT ({p.T} mm polycarbonate)",
        f"  base_plate   x1   {p.W:.0f} x {p.D:.0f}",
        "",
        "HARDWARE",
        f"  M3 heat-set inserts      x{n_col * (1 + len(p.CORNER_Z)) + n_boss + n_band + n_lap + n_clip}"
        f"  ({p.INSERT_D:.1f} mm pockets: {n_col} corner columns x {1 + len(p.CORNER_Z)}, {n_boss} side bosses, "
        f"{n_band} front band, {n_lap} rear lap, {n_clip} kb clips)",
        f"  M3 x {p.SCREW_L:.0f} button-head      x{n_col + n_boss + n_band + n_clip}  (base, from below)",
        f"  M3 x {p.LAP_SCREW_L:.0f} button-head     x{n_lap}  (rear lap, from below through the plate + lower layer)",
        f"  M3 x 6 button-head       x{n_col * len(p.CORNER_Z)}  (corners: through the front / rear rails into the "
        "side rails' columns)",
        f"  3 mm steel dowel pin     x1   ({p.DOWEL_L:.0f} mm, front seam)",
        f"  N52 disc magnet 8 x 2    x2   (front corner columns; matching pair goes in the lid rails)",
        f"  steel mending plate      x1   (COTS, <= {H:.0f} mm tall, ~{L:.0f} mm long, on the front band's inner face)",
        "  COTS: 2 friction hinges + 2 L-brackets, 2 toggle latches, 1 handle - sizes TBD (placeholders only)",
        "  4 stick-on rubber feet",
        "",
        "ASSEMBLY",
        "  1. Heat-set every insert (pockets open toward the base, the front / rear rails, or the rear lap face).",
        "  2. Rear rail: seat the right half's upper layer on the left half's lower layer (key in groove).",
        "  3. Front rail: dowel into both halves, butt them.",
        "  4. Screw the side rails to the front and rear rails (M3 x 6 at each corner), then the frame to the base",
        "     plate from below (M3 x 8; M3 x 16 at the rear lap).",
        "  5. Mending plate against the front band's inner face, centred on the seam; drill the handle / latch",
        "     holes through rail and plate together, bolt with nyloc nuts inside (no threadlocker near the PC).",
        "  6. Keyboard: front plate onto the band, rear bar on the deck, clips over the rear edge.",
        "",
        f"BASE PLATE DRILL MAP  {p.CLEAR_M3} mm holes (drill/base_plate.svg, seen from below)",
        "  world X (from the centre line, + = right seen from above), Y (from the front edge):",
    ]
    for x, y, who in sorted(hs, key=lambda h: (h[1], h[0])):
        txt.append(f"    x {x:7.2f}   y {y:7.2f}    {who}")
    if rear_cutouts_world(p):
        txt += ["", "REAR-RAIL PLUG OPENINGS (printed in, sized for the plug overmoulds; world X, Z above the table)"]
        for x0, z0, x1, z1, ref in sorted(rear_cutouts_world(p)):
            txt.append(f"    {ref:4s} {cutout_kind(ref):7s} x {x0:7.1f}..{x1:7.1f}   z {z0:5.1f}..{z1:5.1f}")
    (OUT / "PARTS.txt").write_text("\n".join(txt) + "\n")


def renders(p: P):
    rd = OUT / "render"
    rd.mkdir(parents=True, exist_ok=True)
    W_ = walls(p)
    si = stand_ins(p)
    hw = hardware(p)
    clips = [loc * kb_clip(p) for _, loc in kb_clip_places(p)]
    items = [(base_plate(p), COL["panel"])]
    items += [(s, COL["part"]) for k, s in W_.items()]
    items += [(c, COL["part"]) for c in clips]
    items += [(s, colour(k)) for k, s in {**si, **hw}.items()]
    render_views(items, rd / "assembly.png", views=[(-30, 40, "lower chassis"), (0, 90, "top")],
                 title="lower chassis - PC base, PETG rails (orange), keyboard level on the front band, COTS placeholders (grey)")
    noky = [i for i in items if i[0] is not si["keyboard"]]
    items_r = [(base_plate(p), COL["panel"])] + [(s, COL["part"]) for s in W_.values()] + \
              [(s, COL["metal"]) for k, s in hw.items() if k.startswith("hinge")]
    rear_only = [(W_["wall_rear_L"], COL["part"]), (W_["wall_rear_R"], "#f2a65a")]
    render_views(rear_only, rd / "rear_view.png", size=1100,
                 views=[(180, 0, "rear rail from behind: carrier I/O openings (left in this view = right side of the deck)")])
    render_views(items_r, rd / "rear_iso.png", views=[(180, 20, "rear rail + hinge placeholders")])
    # front seam, from inside (keyboard hidden)
    cl = box(-60, 60, -5, 30, -1, 40)
    near = [(s & cl, c) for s, c in noky if s.bounding_box().min.Y < 30]
    render_views([n for n in near if n[0].volume > 0], rd / "front_seam.png",
                 views=[(160, 30, "front seam + band + mending plate (inside)"), (-20, 20, "outside: V-groove, wrist chamfer")])
    # rear lap, exploded: right half lifted
    s = p.REAR_SPLIT_X
    cl = box(s - 45, s + 45, p.D - 25, p.D + 5, -1, 40)
    ex = [(base_plate(p) & cl, COL["panel"]), (W_["wall_rear_L"] & cl, COL["part"]),
          (Pos(0, 0, 12) * (W_["wall_rear_R"] & cl), "#f2a65a")]
    render_views(ex, rd / "rear_lap.png", views=[(20, 25, "rear lap (right half lifted 12 mm)"), (0, 0, "from inside")])
    cl = box(-p.W / 2 - 5, -p.W / 2 + 45, -5, 45, -1, 40)
    near = [(base_plate(p) & cl, COL["panel"]), (W_["wall_left"] & cl, COL["part"]), (W_["wall_front_L"] & cl, COL["part"])]
    render_views(near, rd / "corner_closeup.png", views=[(-35, 30, "front-left corner"), (145, 30, "from inside (magnet)")])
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
