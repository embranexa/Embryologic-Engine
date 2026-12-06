"""Lapdock lower chassis (manual sections 2.1, 3, step 3 + step 6): PETG connectors + panel drill maps.

    ~/miniconda3/envs/cad/bin/python build_lower.py            # checks, STL/STEP, drill maps, renders
    ~/miniconda3/envs/cad/bin/python build_lower.py --no-render

Construction (authoritative spec: DIY_Lapdock_Cyberdeck_Assembly_Manual.pdf):
    base plate 360 x 230 x 2.5 PC; front + rear walls run the full 360 mm width and stand
    on the base plate; side walls fit between them. Every joint is a PETG block screwed from
    outside through the polycarbonate into M3 heat-set inserts.

    corner_block      x4  trihedral node, one M3 insert per face (base, side wall, front/rear wall)
    l_brace           x2  2-way bracket at mid-span of each side seam (kills panel flex)
    front_clip        x2  l_brace + a lip: braces the front seam AND holds the keyboard's front edge
    kb_clip           x2  step-lip clip holding the keyboard's rear edge, screwed from below

The rear seam gets no brace yet: the boards fill the rear bay, and the rear hinge blocks
(bolted through the rear wall) will stiffen it. Hinge blocks, handle bracket and kickstand
pivot wait for the hinge/handle choice.

World frame: X across (centred), Y front outer face (0) -> rear outer face, Z table (0) up.
"""
import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

from build123d import Box, Color, Compound, Cylinder, Pos, Rot, export_step, export_stl

HERE = Path(__file__).parent
OUT = HERE / "out"
MOUNT_JSON = HERE.parent / "KiCAD" / "carrier" / "carrier_mount.json"   # written by gen_carrier_pcb.py
sys.path.insert(0, str(HERE.parent / "legacy" / "level1"))
from preview import render_views  # noqa: E402


# ------------------------------------------------------------------ parameters
@dataclass
class P:
    # polycarbonate
    T: float = 2.36                      # sheet thickness (measured 2.36 mm stock)
    W: float = 360.0                     # outer width (X)
    D: float = 230.0                     # outer depth (Y)
    H_IN: float = 25.0                   # inside height above the base plate (raised 2026-12-05: hub stack 18.7 mm)
    # fasteners
    CLEAR_M3: float = 3.4                # drill in the PC for M3 (manual: 3.2-3.5)
    INSERT_D: float = 4.0                # heat-set pocket diameter (manual: 4.0 mm)
    INSERT_L: float = 5.7                # insert length (manual: 5-6 mm)
    POCKET_EXTRA: float = 0.8            # room under the insert for the screw tip / displaced plastic
    SCREW_L: float = 8.0                 # M3 button-head length
    EDGE_HOLE: float = 10.0              # hole line distance from the joint (manual: edge distance rule)
    # parts
    BLOCK: float = 20.0                  # corner block cube
    INNER_CHAMFER: float = 3.0
    L_SEC: float = 18.0                  # l_brace square section
    L_LEN: float = 34.0
    L_CHAMFER: float = 7.0
    L_STAGGER: float = 8.0               # base pocket and wall pocket offset along the brace
    FRONT_X: tuple = (-75.0, 75.0)       # front_clip centres (quarter points of the keyboard)
    # keyboard + bays (placeholders until the keyboard is chosen)
    KB: tuple = (285.0, 120.0, 20.0)     # keyboard w, d, top-of-keycaps h (measured 2026-12-05, measurements.md)
    KB_FRAME_H: float = 8.0              # height of the keyboard case edge the clip grips
    CLIP_LIP: float = 4.0                # clip reach over the keyboard frame
    CLIP_LIP_T: float = 2.0
    CLIP_LEN: float = 22.0
    CLIP_BODY: float = 10.0              # clip body depth outside the keyboard
    CLR: float = 0.4                     # keyboard-to-clip clearance
    FRONT_BAY: float = 150.0             # manual: 140-150 (rear bay 75: manual 70-80)
    CARRIER: tuple = (150.0, 62.0, 12.0) # fallback if carrier_mount.json is missing (w, d, tallest part)
    STANDOFF: float = 5.0                # M3 brass standoffs under the carrier PCB
    PCB_T: float = 1.6
    DRIVER: tuple = (125.0, 60.0, 14.0)  # eDP driver board
    EDP_SLOT: tuple = (40.0, 15.0)       # manual: 15 x 40 mm oval ribbon conduit, rear wall centre
    QTY: dict = field(default_factory=lambda: {"corner_block": 4, "l_brace": 2, "front_clip": 2, "kb_clip": 2})

    @property
    def POCKET(self):
        return self.INSERT_L + self.POCKET_EXTRA

    @property
    def KB_FRONT(self):                  # keyboard front edge, from the inner front wall
        return self.L_SEC + self.CLR

    @property
    def IN_W(self):
        return self.W - 2 * self.T

    @property
    def IN_D(self):
        return self.D - 2 * self.T


# ------------------------------------------------------------------ helpers
def box(x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def pocket(p: P, at, axis):
    """Insert pocket opening on a face at `at` (on the face plane), drilled along +axis."""
    d = p.POCKET + 0.01
    x, y, z = at
    if axis == "z":
        return Pos(x, y, z + d / 2 - 0.01) * Cylinder(p.INSERT_D / 2, d)
    if axis == "x":
        return Pos(x + d / 2 - 0.01, y, z) * Rot(0, 90, 0) * Cylinder(p.INSERT_D / 2, d)
    return Pos(x, y + d / 2 - 0.01, z) * Rot(90, 0, 0) * Cylinder(p.INSERT_D / 2, d)


def chamfer_z(part, cx, cy, size, h):
    """Cut a 45 deg chamfer of leg `size` off a vertical edge at (cx, cy) on the +x+y side of the part."""
    cut = Pos(cx, cy, h / 2) * Rot(0, 0, 45) * Box(size * math.sqrt(2), size * math.sqrt(2), h + 2)
    return part - cut


def chamfer_x(part, cy, cz, size, length):
    cut = Pos(0, cy, cz) * Rot(45, 0, 0) * Box(length + 2, size * math.sqrt(2), size * math.sqrt(2))
    return part - cut


# ------------------------------------------------------------------ parts (local frames)
# Each part's local frame: the faces that bear on polycarbonate are x=0 (wall A), y=0 (wall B), z=0 (base).
def corner_block(p: P):
    b, e = p.BLOCK, p.EDGE_HOLE
    c = box(0, b, 0, b, 0, b)
    c -= pocket(p, (e, e, 0), "z")          # base plate screw
    c -= pocket(p, (0, e, e), "x")          # wall on the x=0 face
    c -= pocket(p, (e, 0, e), "y")          # wall on the y=0 face
    return chamfer_z(c, b, b, p.INNER_CHAMFER, b)


def l_brace(p: P):
    """Runs along X; wall on the y=0 face, base on z=0."""
    s, L, e = p.L_SEC, p.L_LEN, p.EDGE_HOLE
    c = box(-L / 2, L / 2, 0, s, 0, s)
    c -= pocket(p, (-p.L_STAGGER, e, 0), "z")
    c -= pocket(p, (p.L_STAGGER, 0, e), "y")
    return chamfer_x(c, s, s, p.L_CHAMFER, L)


def front_clip(p: P):
    """l_brace with a lip on its inner face that overhangs the keyboard's front frame edge."""
    s, L, h = p.L_SEC, p.L_LEN, p.KB_FRAME_H + p.CLR
    return l_brace(p) + box(-L / 2, L / 2, s - 0.5, s + p.CLR + p.CLIP_LIP, h, h + p.CLIP_LIP_T)


def kb_clip(p: P):
    """Keyboard edge at y=0 facing -y (keyboard occupies y<0). Lip overhangs the frame by CLIP_LIP."""
    L, body, h = p.CLIP_LEN, p.CLIP_BODY, p.KB_FRAME_H + p.CLR
    c = box(-L / 2, L / 2, p.CLR, p.CLR + body, 0, h + p.CLIP_LIP_T)
    c += box(-L / 2, L / 2, -p.CLIP_LIP, p.CLR + body, h, h + p.CLIP_LIP_T)
    c -= pocket(p, (0, p.CLR + body / 2, 0), "z")
    return c


# ------------------------------------------------------------------ assembly (world frame)
def placements(p: P):
    """(name, local part key, world transform) for every printed part."""
    t, W, D = p.T, p.W, p.D
    xi0, xi1 = -W / 2 + t, W / 2 - t           # inner wall faces
    yi0, yi1 = t, D - t
    z0 = t                                     # top of base plate
    out = []
    # corners: local x=0 face -> side wall, local y=0 face -> front/rear wall
    for name, x, y, rz in (("corner_FL", xi0, yi0, 0), ("corner_FR", xi1, yi0, 90),
                           ("corner_RR", xi1, yi1, 180), ("corner_RL", xi0, yi1, 270)):
        out.append((name, "corner_block", Pos(x, y, z0) * Rot(0, 0, rz)))
    ym = yi0 + p.FRONT_BAY / 2
    out.append(("lbrace_L", "l_brace", Pos(xi0, ym, z0) * Rot(0, 0, -90)))
    out.append(("lbrace_R", "l_brace", Pos(xi1, ym, z0) * Rot(0, 0, 90)))
    kw, kd, _ = p.KB
    ky1 = yi0 + p.KB_FRONT + kd
    for i, x in enumerate(p.FRONT_X):
        out.append((f"frontclip_{i}", "front_clip", Pos(x, yi0, z0)))
        out.append((f"kbclip_{i}", "kb_clip", Pos(x, ky1, z0)))
    return out


def panels(p: P):
    t, W, D, H = p.T, p.W, p.D, p.H_IN
    return {
        "base_plate": box(-W / 2, W / 2, 0, D, 0, t),
        "wall_front": box(-W / 2, W / 2, 0, t, t, t + H),
        "wall_rear": box(-W / 2, W / 2, D - t, D, t, t + H),
        "wall_left": box(-W / 2, -W / 2 + t, t, D - t, t, t + H),
        "wall_right": box(W / 2 - t, W / 2, t, D - t, t, t + H),
    }


def stand_ins(p: P):
    t = p.T
    kw, kd, kh = p.KB
    ky0 = t + p.KB_FRONT
    rear_y1 = p.D - t - 3
    cw, cd, ch = p.CARRIER
    m = carrier_mount()
    dw, dd, dh = p.DRIVER
    li = p.CLIP_LIP + 1                       # keycaps start inside the frame lip
    kb = box(-kw / 2, kw / 2, ky0, ky0 + kd, t, t + p.KB_FRAME_H)
    kb += box(-kw / 2 + li, kw / 2 - li, ky0 + li, ky0 + kd - li, t + p.KB_FRAME_H, t + kh)
    return {
        "keyboard": kb,
        "carrier_pcb": (carrier_board(p, m) if m else
                        box(-p.IN_W / 2 + 25, -p.IN_W / 2 + 25 + cw, rear_y1 - cd, rear_y1, t, t + ch)),
        "edp_driver": box(p.IN_W / 2 - 25 - dw, p.IN_W / 2 - 25, rear_y1 - dd, rear_y1, t, t + dh),
    }


def carrier_mount():
    return json.loads(MOUNT_JSON.read_text()) if MOUNT_JSON.exists() else None


def carrier_rear(p: P, m):
    return p.D - p.T - m["rear_gap"]            # chassis Y of the board's rear edge


# Connector mouth openings in the rear wall: (width, height, mouth-centre height above the PCB top).
# Sized for the PLUG to reach the receptacle: USB-C and barrel plugs need their overmould to pass the wall.
CUTOUT = {"USB-A": (13.5, 6.5, 3.5), "USB-C": (12.0, 7.0, 1.6), "barrel": (10.5, 10.5, 6.5), "switch": (6.0, 4.0, 1.5)}


def cutout_kind(ref):
    return {"SW1": "switch", "J1": "barrel", "J4": "USB-C"}.get(ref, "USB-A")


def rear_cutouts(p: P):
    """(x0, y0, x1, y1, ref) in rear-wall panel coords (viewed from the rear, origin lower-left)."""
    m = carrier_mount()
    if not m:
        return []
    top = p.STANDOFF + p.PCB_T                  # PCB top above the base plate top = wall bottom edge
    out = []
    for c in m["rear_cutouts"]:
        w, h, zc = CUTOUT[cutout_kind(c["ref"])]
        xc = m["chassis_x0"] + c.get("xc", (c["x0"] + c["x1"]) / 2)   # chassis X of the mouth axis
        px = p.W / 2 - xc                                     # rear view mirrors X
        out.append((px - w / 2, top + zc - h / 2, px + w / 2, top + zc + h / 2, c["ref"]))
    return out


def carrier_board(p: P, m):
    """Board slab on its standoffs + an envelope for its tallest parts (barrel jacks, ~11 mm)."""
    x0, y1 = m["chassis_x0"], carrier_rear(p, m)
    z0 = p.T + p.STANDOFF
    b = box(x0, x0 + m["board_w"], y1 - m["board_l"], y1, z0, z0 + p.PCB_T)
    b += box(x0 + 1, x0 + m["board_w"] - 1, y1 - 16, y1, z0 + p.PCB_T, z0 + p.PCB_T + 11)
    return b


def assembly(p: P):
    parts = {"corner_block": corner_block(p), "l_brace": l_brace(p), "front_clip": front_clip(p),
             "kb_clip": kb_clip(p)}
    placed = {name: loc * parts[key] for name, key, loc in placements(p)}
    return parts, placed


# ------------------------------------------------------------------ drill map (panel-local 2D)
def drill_map(p: P):
    """Hole centres per panel, in mm from the panel's lower-left corner as seen from OUTSIDE.

    Derived from the placed parts so the map always matches the model.
    base_plate is seen from below (front edge at the bottom of the drawing, left/right mirrored).
    """
    t, W, D, e = p.T, p.W, p.D, p.EDGE_HOLE
    holes = {k: [] for k in panels(p)}
    for name, key, loc in placements(p):
        def world(lx, ly, lz):
            v = (loc * Pos(lx, ly, lz)).position
            return v.X, v.Y, v.Z
        if key == "corner_block":
            pts = [("base", world(e, e, 0)), ("wallx", world(0, e, e)), ("wally", world(e, 0, e))]
        elif key in ("l_brace", "front_clip"):
            pts = [("base", world(-p.L_STAGGER, e, 0)), ("wally", world(p.L_STAGGER, 0, e))]
        else:
            pts = [("base", world(0, p.CLR + p.CLIP_BODY / 2, 0))]
        for face, (x, y, z) in pts:
            if face == "base":
                holes["base_plate"].append((W / 2 - x, y, name))          # from below: x mirrored
            elif abs(y - t) < 1e-6:
                holes["wall_front"].append((x + W / 2, z - t, name))      # seen from the front
            elif abs(y - (D - t)) < 1e-6:
                holes["wall_rear"].append((W / 2 - x, z - t, name))       # seen from the rear
            elif x < 0:
                holes["wall_left"].append((D - t - y, z - t, name))       # seen from the left
            else:
                holes["wall_right"].append((y - t, z - t, name))          # seen from the right
    m = carrier_mount()
    if m:                                                                  # carrier PCB standoffs
        for i, (hx, hy) in enumerate(m["holes"]):
            x, y = m["chassis_x0"] + hx, carrier_rear(p, m) - hy
            holes["base_plate"].append((W / 2 - x, y, f"carrier_H{i + 1}"))
    return holes


def panel_size(p: P, k):
    return {"base_plate": (p.W, p.D), "wall_front": (p.W, p.H_IN), "wall_rear": (p.W, p.H_IN),
            "wall_left": (p.IN_D, p.H_IN), "wall_right": (p.IN_D, p.H_IN)}[k]


def write_svg(p: P, k, holes, path):
    w, h = panel_size(p, k)
    m = 12
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w + 2 * m}mm" height="{h + 2 * m + 10}mm" '
         f'viewBox="{-m} {-m - 10} {w + 2 * m} {h + 2 * m + 10}" font-family="sans-serif">',
         f'<rect x="0" y="0" width="{w}" height="{h}" fill="none" stroke="black" stroke-width="0.3"/>',
         f'<text x="0" y="-4" font-size="4">{k}  {w:.1f} x {h:.1f} mm, {p.T} mm PC  -  '
         f'viewed from outside; origin = lower-left; 1:1 at 100% print</text>']
    for x, y, _ in holes:
        Y = h - y
        s.append(f'<circle cx="{x:.2f}" cy="{Y:.2f}" r="{p.CLEAR_M3 / 2}" fill="none" stroke="red" stroke-width="0.25"/>')
        s.append(f'<path d="M{x - 3:.2f},{Y:.2f}H{x + 3:.2f}M{x:.2f},{Y - 3:.2f}V{Y + 3:.2f}" stroke="red" stroke-width="0.15"/>')
    for x0, y0, x1, y1, ref in (rear_cutouts(p) if k == "wall_rear" else []):
        s.append(f'<rect x="{x0:.2f}" y="{h - y1:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}" '
                 f'fill="none" stroke="green" stroke-width="0.3"/>')
        s.append(f'<text x="{(x0 + x1) / 2:.2f}" y="{h - y1 - 1:.2f}" font-size="2.2" text-anchor="middle" '
                 f'fill="green">{ref}</text>')
    if k == "wall_rear":
        sw, sh = p.EDP_SLOT
        cx, cy = w / 2, h - p.H_IN / 2
        s.append(f'<rect x="{cx - sw / 2}" y="{cy - sh / 2}" width="{sw}" height="{sh}" rx="{sh / 2}" '
                 f'fill="none" stroke="blue" stroke-width="0.3"/>')
        s.append(f'<text x="{cx}" y="{cy + 1.5}" font-size="3" text-anchor="middle" fill="blue">eDP slot</text>')
    s.append("</svg>")
    path.write_text("\n".join(s))


# ------------------------------------------------------------------ checks
def report(p: P):
    rows = []
    row = lambda ok, n, d: rows.append((ok, n, d))   # noqa: E731
    parts, placed = assembly(p)
    pan, si = panels(p), stand_ins(p)

    row(p.SCREW_L - p.T <= p.POCKET - 0.3 and p.SCREW_L - p.T >= p.INSERT_L * 0.6, "screw engagement",
        f"M3x{p.SCREW_L:.0f} - {p.T} mm PC = {p.SCREW_L - p.T:.1f} mm into a {p.INSERT_L} mm insert "
        f"(pocket {p.POCKET:.1f} deep)")
    gap = p.EDGE_HOLE - p.INSERT_D / 2 - p.POCKET
    row(gap >= 0.8, "corner pockets don't meet", f"{gap:.1f} mm of PETG between the pocket bottoms and the neighbours")
    wall_min = p.EDGE_HOLE - p.INSERT_D / 2
    row(wall_min >= 1.6 * 2, "pocket wall", f"{wall_min:.1f} mm of PETG round each insert")
    ls = p.L_STAGGER * 2 - p.INSERT_D
    row(ls >= 3, "l_brace pockets staggered", f"{ls:.1f} mm apart along the brace")
    # edge distances in the drill map
    dm = drill_map(p)
    worst = min(min(x, y, panel_size(p, k)[0] - x, panel_size(p, k)[1] - y)
                for k, hs in dm.items() for x, y, _ in hs)
    row(worst >= p.EDGE_HOLE - 0.01, "hole edge distance", f"closest hole centre {worst:.1f} mm from a panel edge")
    # rear-wall connector cut-outs (from the carrier PCB)
    cuts = rear_cutouts(p)
    if cuts:
        sw, sh = p.EDP_SLOT
        slot = (p.W / 2 - sw / 2, p.W / 2 + sw / 2)
        cs = sorted(cuts)
        webs = [b[0] - a[2] for a, b in zip(cs, cs[1:])]
        edge = min(min(c[1], p.H_IN - c[3]) for c in cuts)
        slot_gap = min(min(abs(c[0] - slot[1]), abs(slot[0] - c[2])) for c in cuts)
        hole_gap = min(math.hypot(max(c[0] - x, 0, x - c[2]), max(c[1] - y, 0, y - c[3])) - p.CLEAR_M3 / 2
                       for c in cuts for x, y, _ in drill_map(p)["wall_rear"])
        row(min(webs) >= 2.0 and edge >= 1.2 and slot_gap >= 3 and hole_gap >= 3, "rear-wall cut-outs",
            f"{len(cuts)} openings; min web {min(webs):.1f} mm, {edge:.1f} mm to the wall edge, "
            f"{slot_gap:.1f} mm to the eDP slot, {hole_gap:.1f} mm to a screw hole")
    else:
        row(None, "rear-wall cut-outs", "carrier_mount.json not found - run gen_carrier_pcb.py")
    # wall height vs parts
    row(p.BLOCK <= p.H_IN + 1e-6, "corner block height", f"{p.BLOCK:.0f} mm block in a {p.H_IN:.0f} mm wall (" + ("flush top" if abs(p.BLOCK - p.H_IN) < 0.1 else f"top {p.H_IN - p.BLOCK:.0f} mm below the rim") + ")")
    row(p.KB[2] <= p.H_IN, "keyboard below the rim", f"keys {p.KB[2]:.0f} mm vs walls {p.H_IN:.0f} mm (placeholder keyboard)")
    # bay split
    rear_bay = p.IN_D - p.FRONT_BAY
    row(70 <= rear_bay <= 80 + 1e-6, "rear bay depth", f"{rear_bay:.0f} mm (manual 70-80) behind a {p.FRONT_BAY:.0f} mm front well")
    kb_y1 = p.T + p.KB_FRONT + p.KB[1] + p.CLR + p.CLIP_BODY
    row(kb_y1 <= p.T + p.FRONT_BAY, "keyboard + rear clips in the front well",
        f"rear clips end {kb_y1 - p.T:.0f} mm from the front wall (well is {p.FRONT_BAY:.0f})")
    # interference
    hits = []
    solids = {**placed, **pan, **si}
    keys = list(solids)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if a in pan and b in pan:
                continue
            A, B = solids[a], solids[b]
            ba, bb = A.bounding_box(), B.bounding_box()
            if (ba.min.X > bb.max.X or bb.min.X > ba.max.X or ba.min.Y > bb.max.Y or
                    bb.min.Y > ba.max.Y or ba.min.Z > bb.max.Z or bb.min.Z > ba.max.Z):
                continue
            if (A & B).volume > 0.5:
                hits.append(f"{a}x{b}")
    row(not hits, "no interference (parts, panels, boards, keyboard)", ", ".join(hits) or "clear")
    # print time-ish
    vol = sum(parts[k].volume * n for k, n in p.QTY.items()) / 1000
    row(None, "PETG volume", f"{vol:.1f} cm3 solid ({vol * 1.27:.0f} g at 100% - 40% gyroid prints well under that)")

    sym = {True: "PASS", False: "FAIL", None: "INFO"}
    for ok, n, d in rows:
        print(f"  [{sym[ok]}] {n:46s} {d}")
    return all(ok is not False for ok, _, _ in rows)


# ------------------------------------------------------------------ export
COL = {"panel": "#cfe3ee", "part": "#e8743b", "kb": "#3c4043", "board": "#2e7d32"}


def export(p: P):
    parts, placed = assembly(p)
    (OUT / "stl").mkdir(parents=True, exist_ok=True)
    (OUT / "step").mkdir(parents=True, exist_ok=True)
    (OUT / "drill").mkdir(parents=True, exist_ok=True)
    # print orientation
    for k, part in parts.items():
        if k == "kb_clip":                       # lip on the bed
            part = Rot(180, 0, 0) * part
        elif k == "front_clip":                  # wall face on the bed: the lip grows straight up
            part = Rot(-90, 0, 0) * part
        part = Pos(0, 0, -part.bounding_box().min.Z) * part
        export_stl(part, str(OUT / "stl" / f"{k}.stl"))
        export_step(part, str(OUT / "step" / f"{k}.step"))
    kids = []
    for k, s in {**panels(p), **placed, **stand_ins(p)}.items():
        c = COL["panel"] if k in panels(p) else COL["kb"] if k == "keyboard" else \
            COL["board"] if k in ("carrier_pcb", "edp_driver") else COL["part"]
        s.label, s.color = k, Color(int(c.lstrip("#"), 16))
        kids.append(s)
    export_step(Compound(children=kids, label="lower_chassis"), str(OUT / "step" / "lower_chassis_assembly.step"))

    dm = drill_map(p)
    lines = []
    for k, hs in dm.items():
        write_svg(p, k, hs, OUT / "drill" / f"{k}.svg")
        w, h = panel_size(p, k)
        lines.append(f"\n{k}  ({w:.1f} x {h:.1f} mm)  - viewed from outside, origin lower-left")
        for x, y, who in sorted(hs):
            lines.append(f"    x {x:7.1f}   y {y:6.1f}    {who}")
    bb = {k: v.bounding_box() for k, v in parts.items()}
    n_ins = 3 * p.QTY["corner_block"] + 2 * (p.QTY["l_brace"] + p.QTY["front_clip"]) + p.QTY["kb_clip"]
    txt = [
        "Lapdock lower chassis - print + cut list (generated by build_lower.py)",
        "",
        "PRINT (PETG, 4 walls, 40% gyroid, 0.2 mm layers)",
    ]
    for k, n in p.QTY.items():
        b = bb[k]
        txt.append(f"  {k:14s} x{n}   {b.size.X:5.1f} x {b.size.Y:5.1f} x {b.size.Z:5.1f} mm   stl/{k}.stl")
    txt += [
        "  STLs are already in print orientation: kb_clip lip-down, front_clip on its wall face (no lip overhang).",
        "",
        f"CUT ({p.T} mm polycarbonate)",
        f"  base_plate   x1   {p.W:.1f} x {p.D:.1f}",
        f"  wall_front   x1   {p.W:.1f} x {p.H_IN:.1f}",
        f"  wall_rear    x1   {p.W:.1f} x {p.H_IN:.1f}   + {p.EDP_SLOT[0]:.0f} x {p.EDP_SLOT[1]:.0f} eDP slot, centred, "
        f"+ {len(rear_cutouts(p))} connector cut-outs (below)",
        f"  wall_side    x2   {p.IN_D:.1f} x {p.H_IN:.1f}   (fit between front and rear walls)",
        "",
        "HARDWARE",
        f"  M3 heat-set inserts  x{n_ins}  ({p.INSERT_D:.1f} mm pocket, {p.INSERT_L} mm long)",
        f"  M3 x {p.SCREW_L:.0f} button-head   x{n_ins}",
        "  4 stick-on rubber feet (base-plate screw heads stand ~1.7 mm proud underneath)",
        "",
        f"DRILL  {p.CLEAR_M3} mm through every mark below (drill/*.svg are 1:1 drawings of the same).",
    ] + lines
    if rear_cutouts(p):
        txt += ["", "REAR-WALL CONNECTOR CUT-OUTS  (viewed from the rear, origin lower-left; x0..x1, y0..y1)",
                "  sized so plugs reach the carrier PCB's receptacles 3 mm behind the outer face - test-fit one USB-A first"]
        for x0, y0, x1, y1, ref in sorted(rear_cutouts(p)):
            txt.append(f"    {ref:4s} {cutout_kind(ref):7s} x {x0:6.1f}..{x1:6.1f}   y {y0:5.1f}..{y1:5.1f}")
    (OUT / "PARTS.txt").write_text("\n".join(txt) + "\n")


def renders(p: P):
    rd = OUT / "render"
    rd.mkdir(parents=True, exist_ok=True)
    parts, placed = assembly(p)
    pan, si = panels(p), stand_ins(p)
    items = [(s, COL["panel"]) for k, s in pan.items() if k not in ("wall_front", "wall_left")]
    items += [(s, COL["part"]) for s in placed.values()]
    items += [(si["keyboard"], COL["kb"]), (si["carrier_pcb"], COL["board"]), (si["edp_driver"], COL["board"])]
    render_views(items, rd / "assembly.png",
                 views=[(-30, 40, "lower chassis (front + left walls hidden)"), (0, 90, "top")],
                 title="lower chassis - PC panels, PETG connectors (orange), placeholder keyboard + boards")
    # close-up of one front corner with walls ghosted away
    cl = box(-p.W / 2 - 5, -p.W / 2 + 45, -5, 45, -1, 30)
    near = [(pan["base_plate"] & cl, COL["panel"]), (pan["wall_left"] & cl, COL["panel"])]
    near += [(placed["corner_FL"], COL["part"])]
    render_views(near, rd / "corner_closeup.png", views=[(-35, 30, "front-left corner (front wall hidden)")])
    items, x = [], 0.0
    for k, part in parts.items():
        b = part.bounding_box()
        items.append((Pos(x - b.min.X, -b.center().Y, -b.min.Z) * part, COL["part"]))
        x += b.size.X + 8
    render_views(items, rd / "parts.png", views=[(-30, 35, "corner_block, l_brace, front_clip, kb_clip"),
                                                  (150, 35, "back side: insert pockets")], size=800)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-render", action="store_true")
    a = ap.parse_args()
    p = P()
    print("checks:")
    ok = report(p)
    export(p)
    print(f"wrote {OUT.relative_to(HERE)}/stl, step, drill, PARTS.txt")
    if not a.no_render:
        renders(p)
        print(f"wrote {OUT.relative_to(HERE)}/render")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
