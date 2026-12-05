"""Lapdock level_1 proof-of-concept: polycarbonate plates + PETG functional connectors.

    ~/miniconda3/envs/cad/bin/python build_level1.py            # real-scale checks + 1:4 print set
    ~/miniconda3/envs/cad/bin/python build_level1.py --scale 0.5

Level_1 (plan.md): 15.6" LP156WF6 bare panel, eDP driver board, USB 2 hub,
12->5 V buck, ultra-slim keyboard. Two PC plates (base, screen back) joined by
printed parts:

    hinge_base_leaf  x2   clamps the base plate's rear edge; doubles as the rear foot
    hinge_screen_leaf x2  clamps the screen plate's bottom strip; centre knuckle
    corner_front     x2   front feet + rest posts the closed screen lands on
    retainer_top     x2   hold the panel's top corners (wrap the plate edge)
    retainer_bottom  x2   hold the panel's bottom corners
    cable_guide      x1   eDP cable saddle at the hinge line
    cradle_*              driver board / hub / buck trays
    kb_stop          x4   keyboard corner stops

World frame: X across (centred), Y front (0) -> rear hinge, Z table (0) up.
Screen-local frame: u = X, v = away from the hinge, w = plate back -> panel face.
All sizes are rough estimates — enough to judge kinematics, balance and clearances.

The model is built at real size (mm). The print set rebuilds it with minimum
printable features for the chosen scale (walls, gaps, a 1.75 mm filament axle),
then scales it down, so the mini still folds like the real thing.
"""
import argparse
import math
from dataclasses import dataclass
from pathlib import Path

from build123d import (Box, Color, Compound, Cylinder, Location, Plane, Pos, Rot, Vector,
                       export_step, export_stl, mirror, scale)

from preview import render_views

HERE = Path(__file__).parent
OUT = HERE / "out"

# ------------------------------------------------------------------ estimates (weigh + replace)
MASS_G = {"panel": 330, "keyboard": 300, "driver": 80, "hub": 20, "buck": 20}
PC_DENSITY, PETG_DENSITY, PETG_FILL = 1.20, 1.27, 0.5     # g/cm3, effective infill


@dataclass
class P:
    """Every dimension, derived for a print scale S (S = 1 -> the real build)."""
    S: float = 1.0

    def __post_init__(self):
        S = self.S
        mn = lambda real, printed: max(real, printed / S)       # noqa: E731
        self.PLATE_T = mn(1.5, 1.2)            # polycarbonate (scoring-knife thickness)
        self.PANEL = (359.5, 223.8, mn(3.2, 1.0))   # LP156WF6 outline w, d, t
        self.GAP_B = 16.0                      # panel-free strip at the hinge end (clamp + eDP bend)
        self.TOP_MARGIN = 4.0
        self.KB = (290.0, 118.0, 15.0)         # ultra-slim 78-key
        self.KB_Y0 = 14.0
        self.DRIVER = (125.0, 60.0, 12.0)
        self.HUB = (60.0, 30.0, 10.0)
        self.BUCK = (45.0, 20.0, 12.0)
        self.STANDOFF = 3.0
        self.TALL_CLR = mn(2.0, 0.6)           # tallest base item -> closed screen
        self.WALL = mn(2.5, 1.0)
        self.JAW_T = mn(2.5, 1.0)
        self.CLR = mn(0.2, 0.15)               # plate slot clearance per side
        self.GAP = mn(0.5, 0.3)                # moving-part clearance
        self.AXLE_D = 5.2 if S >= 0.6 else 1.95 / S   # M5 bolt, or 1.75 filament in the mini
        self.KNUCKLE_R = max(6.0, (self.AXLE_D * S / 2 + 1.2) / S)
        self.HINGE_W = 40.0
        self.CENTER_W = 18.0
        self.OUTER_W = (self.HINGE_W - self.CENTER_W - 2 * self.GAP) / 2
        self.JAW_L = 22.0
        self.LIP_T = mn(1.2, 0.8)
        self.LIP_IN = 3.0                      # lip reach over the panel border
        self.RET_L = 16.0
        self.FOOT_H = max(3.0, self.JAW_T + self.CLR)
        self.SCREWS = S >= 0.6                 # mini is glued / press-fit
        self.FRONT_MARGIN = 2.0

        pw, pd, pt = self.PANEL
        self.SP_W = pw + 4
        self.SP_D = self.GAP_B + pd + self.TOP_MARGIN
        self.BASE_W = self.SP_W + 2 * (self.WALL + self.CLR) + 2
        self.HY = self.KNUCKLE_R + self.GAP + self.CLR + self.WALL   # axis behind the plate edge
        self.BASE_D = (self.FRONT_MARGIN + self.SP_D + self.HY + self.KNUCKLE_R
                       - self.CLR - self.WALL)
        self.BT = self.FOOT_H + self.PLATE_T                          # base plate top
        self.TALL_TOP = self.BT + max(self.KB[2], self.STANDOFF + self.DRIVER[2])
        self.LIP_TOP = self.PLATE_T + pt + self.CLR + self.LIP_T      # in w
        self.Z_AXIS = self.TALL_TOP + self.TALL_CLR + self.LIP_TOP - self.PLATE_T / 2
        self.Y_AXIS = self.BASE_D + self.CLR + self.WALL - self.KNUCKLE_R
        self.HINGE_X = self.SP_W / 2 - self.HINGE_W / 2 - 25


# ------------------------------------------------------------------ helpers
def box(x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def cyl_x(x0, x1, y, z, r):
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90, 0) * Cylinder(r, abs(x1 - x0))


def mirror_x(part):
    return mirror(part, Plane.YZ)


# ------------------------------------------------------------------ base side (world frame)
def hinge_base_leaf(p: P, hx: float):
    x0, x1 = hx - p.HINGE_W / 2, hx + p.HINGE_W / 2
    back0, back1 = p.BASE_D + p.CLR, p.BASE_D + p.CLR + p.WALL
    y_front = p.BASE_D - p.JAW_L
    top_fl = p.BT + p.CLR + p.JAW_T
    leaf = box(x0, x1, y_front, back1, 0, p.FOOT_H - p.CLR)            # lower jaw = rear foot
    leaf += box(x0, x1, y_front, back1, p.BT + p.CLR, top_fl)            # upper jaw
    leaf += box(x0, x1, back0, back1, 0, top_fl)                         # edge stop
    for cx0, cx1 in ((x0, x0 + p.OUTER_W), (x1 - p.OUTER_W, x1)):        # cheeks + outer knuckles
        leaf += box(cx0, cx1, p.Y_AXIS, back1, p.BT + p.CLR, p.Z_AXIS)
        leaf += cyl_x(cx0, cx1, p.Y_AXIS, p.Z_AXIS, p.KNUCKLE_R)
    leaf -= cyl_x(x0 - 1, x1 + 1, p.Y_AXIS, p.Z_AXIS, p.AXLE_D / 2)
    if p.SCREWS:
        for sx in (hx - p.HINGE_W / 4, hx + p.HINGE_W / 4):
            leaf -= Pos(sx, y_front + 8, 0) * Cylinder(1.7, 3 * p.Z_AXIS)
    return leaf


def corner_front(p: P):
    """Right-hand front corner: foot under the plate, lip over it, rest post for the closed lid."""
    e = p.BASE_W / 2
    o = p.CLR + p.WALL
    z_lip = p.BT + p.CLR + p.JAW_T
    c = box(e - 25, e + o, -o, 25, 0, p.FOOT_H - p.CLR)
    c += box(e + p.CLR, e + o, -o, 25, 0, z_lip)
    c += box(e - 25, e + o, -o, -p.CLR, 0, z_lip)
    c += box(e - 25, e + o, -o, 25, p.BT + p.CLR, z_lip)
    # post sits under the top retainer when the lid is shut
    rest_z = p.TALL_TOP + p.TALL_CLR - p.GAP
    px1 = p.SP_W / 2
    c += box(px1 - p.RET_L + 3, px1, p.FRONT_MARGIN, p.FRONT_MARGIN + p.RET_L - 3, z_lip, rest_z)
    return c


def cable_guide(p: P):
    z_top = p.Z_AXIS - p.KNUCKLE_R - p.GAP - 4
    g = box(-20, 20, p.BASE_D - 18, p.BASE_D - 6, p.BT, z_top)
    g += cyl_x(-20, 20, p.BASE_D - 12, z_top, 6)
    return g - box(-21, 21, p.BASE_D - 30, p.BASE_D + 10, p.BT - 10, p.BT)


def cradle(p: P, dims, cx, cy):
    w, d, _ = dims
    o = p.CLR + p.WALL
    c = box(cx - w / 2 - o, cx + w / 2 + o, cy - d / 2 - o, cy + d / 2 + o, p.BT, p.BT + p.STANDOFF + 2.5)
    c -= box(cx - w / 2 - p.CLR, cx + w / 2 + p.CLR, cy - d / 2 - p.CLR, cy + d / 2 + p.CLR,
             p.BT + p.STANDOFF, p.BT + 50)
    c -= box(cx - w / 2 + 4, cx + w / 2 - 4, cy - d / 2 + 4, cy + d / 2 - 4, p.BT - 1, p.BT + 50)
    return c


def kb_stop(p: P, x, y, sx, sy):
    """L-shaped stop hugging a keyboard corner; sx/sy point outward."""
    t, h, leg = p.WALL, 6.0, 15.0
    a = box(x + sx * p.CLR, x + sx * (p.CLR + t), y - sy * leg, y + sy * (p.CLR + t), p.BT, p.BT + h)
    b = box(x - sx * leg, x + sx * (p.CLR + t), y + sy * p.CLR, y + sy * (p.CLR + t), p.BT, p.BT + h)
    return a + b


def layout(p: P):
    """Where the boxes sit on the base: (name, dims, cx, cy)."""
    kb = ("keyboard", p.KB, 0.0, p.KB_Y0 + p.KB[1] / 2)
    rear_cy = p.BASE_D - p.JAW_L - 8 - p.DRIVER[1] / 2
    driver = ("driver", p.DRIVER, -60.0, rear_cy)
    hub = ("hub", p.HUB, 75.0, rear_cy + 10)
    buck = ("buck", p.BUCK, 75.0, rear_cy - 22)
    return [kb, driver, hub, buck]


def base_side(p: P):
    parts = {"base_plate": (box(-p.BASE_W / 2, p.BASE_W / 2, 0, p.BASE_D, p.FOOT_H, p.BT), "#d9e6ee")}
    parts["hinge_base_leaf_L"] = (hinge_base_leaf(p, -p.HINGE_X), "#e8743b")
    parts["hinge_base_leaf_R"] = (hinge_base_leaf(p, p.HINGE_X), "#e8743b")
    cf = corner_front(p)
    parts["corner_front_R"], parts["corner_front_L"] = (cf, "#e8743b"), (mirror_x(cf), "#e8743b")
    parts["cable_guide"] = (cable_guide(p), "#e8743b")
    for name, dims, cx, cy in layout(p):
        w, d, h = dims
        z0 = p.BT if name == "keyboard" else p.BT + p.STANDOFF
        parts[name] = (box(cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2, z0, z0 + h),
                       "#3c4043" if name == "keyboard" else "#2e7d32")
        if name == "keyboard":
            for sx in (1, -1):
                for sy, yy in ((-1, cy - d / 2), (1, cy + d / 2)):
                    parts[f"kb_stop_{'R' if sx > 0 else 'L'}{'F' if sy < 0 else 'B'}"] = \
                        (kb_stop(p, cx + sx * w / 2, yy, sx, sy), "#e8743b")
        else:
            parts[f"cradle_{name}"] = (cradle(p, dims, cx, cy), "#e8743b")
    return parts


# ------------------------------------------------------------------ screen side (local u, v, w)
def hinge_screen_leaf(p: P, hu: float):
    u0, u1 = hu - p.HINGE_W / 2, hu + p.HINGE_W / 2
    wb0, wf1 = -p.CLR - p.JAW_T, p.PLATE_T + p.CLR + p.JAW_T
    jaw_v = p.GAP_B - 1
    leaf = box(u0, u1, -p.CLR, jaw_v, wb0, -p.CLR)                          # back jaw
    leaf += box(u0, u1, -p.CLR, jaw_v, p.PLATE_T + p.CLR, wf1)              # front jaw
    leaf += box(u0, u1, -p.CLR - p.WALL, -p.CLR, wb0, wf1)                  # edge stop
    c0, c1 = hu - p.CENTER_W / 2, hu + p.CENTER_W / 2
    leaf += box(c0, c1, -p.HY, -p.CLR, wb0, wf1)                            # web
    leaf += cyl_x(c0, c1, -p.HY, p.PLATE_T / 2, p.KNUCKLE_R)
    leaf -= cyl_x(c0 - 1, c1 + 1, -p.HY, p.PLATE_T / 2, p.AXLE_D / 2)
    if p.SCREWS:
        for su in (hu - p.HINGE_W / 4, hu + p.HINGE_W / 4):
            leaf -= Pos(su, jaw_v / 2, 0) * Cylinder(1.7, 30)
    return leaf


def retainer(p: P, top: bool):
    """Right-hand panel retainer. top=True wraps the plate's free corner."""
    pw, pd, pt = p.PANEL
    e, o = p.SP_W / 2, p.CLR + p.WALL
    u0, u1 = e - p.RET_L, e + o
    if top:
        v0, v1 = p.SP_D - p.RET_L, p.SP_D + o
        panel_v = (-1e3, p.GAP_B + pd + p.CLR)
        window_v = (-1e3, p.GAP_B + pd - p.LIP_IN)
        plate_v = (-1e3, p.SP_D + p.CLR)
    else:
        v0, v1 = p.GAP_B - 6, p.GAP_B - 6 + p.RET_L
        panel_v = (p.GAP_B - p.CLR, 1e3)
        window_v = (p.GAP_B + p.LIP_IN, 1e3)
        plate_v = (-1e3, 1e3)
    r = box(u0, u1, v0, v1, -p.CLR - p.JAW_T, p.LIP_TOP)
    r -= box(-1e3, e + p.CLR, *plate_v, -p.CLR, p.PLATE_T + p.CLR)
    r -= box(-1e3, pw / 2 + p.CLR, *panel_v, p.PLATE_T, p.PLATE_T + pt + p.CLR)
    r -= box(-1e3, pw / 2 - p.LIP_IN, *window_v, p.PLATE_T + pt - 0.1, p.LIP_TOP + 1)
    return r


def screen_side(p: P):
    pw, pd, pt = p.PANEL
    parts = {
        "screen_plate": (box(-p.SP_W / 2, p.SP_W / 2, 0, p.SP_D, 0, p.PLATE_T), "#d9e6ee"),
        "panel": (box(-pw / 2, pw / 2, p.GAP_B, p.GAP_B + pd, p.PLATE_T, p.PLATE_T + pt), "#1f2a44"),
        "hinge_screen_leaf_L": (hinge_screen_leaf(p, -p.HINGE_X), "#f3a712"),
        "hinge_screen_leaf_R": (hinge_screen_leaf(p, p.HINGE_X), "#f3a712"),
    }
    rt, rb = retainer(p, True), retainer(p, False)
    parts["retainer_top_R"], parts["retainer_top_L"] = (rt, "#f3a712"), (mirror_x(rt), "#f3a712")
    parts["retainer_bottom_R"], parts["retainer_bottom_L"] = (rb, "#f3a712"), (mirror_x(rb), "#f3a712")
    return parts


def screen_location(p: P, theta_deg: float) -> Location:
    """theta = 0 closed (face down on the base), 90 upright, 180 flat behind."""
    closed = Location(Plane(origin=(0, p.Y_AXIS - p.HY, p.Z_AXIS + p.PLATE_T / 2),
                            x_dir=(1, 0, 0), z_dir=(0, 0, -1)))
    pivot = Vector(0, p.Y_AXIS, p.Z_AXIS)
    return Pos(pivot) * Rot(-theta_deg, 0, 0) * Pos(-pivot) * closed


def assembly(p: P, theta):
    base = base_side(p)
    loc = screen_location(p, theta)
    scr = {k: (loc * s, c) for k, (s, c) in screen_side(p).items()}
    return base, scr


# ------------------------------------------------------------------ analysis
def mass_of(name, shape, p):
    for k, g in MASS_G.items():
        if name == k:
            return g
    v = shape.volume / 1000
    return v * (PC_DENSITY if "plate" in name else PETG_DENSITY * PETG_FILL)


def cog(parts, p):
    m = sum(mass_of(k, s, p) for k, (s, _) in parts.items())
    c = sum((s.center() * mass_of(k, s, p) for k, (s, _) in parts.items()), Vector()) / m
    return m, c


def collisions(base, scr, eps=1.0):
    hits = []
    for kb, (sb, _) in base.items():
        bb = sb.bounding_box()
        for ks, (ss, _) in scr.items():
            sbx = ss.bounding_box()
            if (bb.min.X > sbx.max.X or sbx.min.X > bb.max.X or bb.min.Y > sbx.max.Y or
                    sbx.min.Y > bb.max.Y or bb.min.Z > sbx.max.Z or sbx.min.Z > bb.max.Z):
                continue
            v = (sb & ss).volume
            if v > eps:
                hits.append(f"{ks}x{kb}")
    return hits


def sweep(p: P, step=10, eps=1.0):
    base = base_side(p)
    screen = screen_side(p)
    free, first_hit, table = [], None, None
    for th in range(0, 181, step):
        loc = screen_location(p, th)
        scr = {k: (loc * s, c) for k, (s, c) in screen.items()}
        h = collisions(base, scr, eps)
        zmin = min(s.bounding_box().min.Z for s, _ in scr.values())
        if zmin < -0.01 and table is None:
            table = th
        if h and first_hit is None and th > 0:
            first_hit = (th, h[:3])
        if not h:
            free.append(th)
    return free, first_hit, table


def report(p: P, s_print: P):
    rows = []

    def row(ok, name, detail):
        rows.append((ok, name, detail))

    base, scr_c = assembly(p, 0)
    allc = {**base, **scr_c}
    bb = Compound(children=[s for s, _ in allc.values()]).bounding_box()
    row(True, "closed slab", f"{bb.size.X:.0f} x {bb.size.Y:.0f} x {bb.size.Z:.1f} mm")
    lip_z = min(s.bounding_box().min.Z for k, (s, _) in scr_c.items() if k.startswith("retainer_top"))
    row(lip_z - p.TALL_TOP >= p.TALL_CLR - 0.01, "closed: lid over tallest item",
        f"{lip_z - p.TALL_TOP:.1f} mm over the {p.TALL_TOP - p.BT:.0f} mm keyboard/driver stack")
    row(None, "hinge axis height", f"{p.Z_AXIS:.1f} mm above the table, {p.BASE_D - p.Y_AXIS:.1f} mm in from the rear edge")
    hits0 = collisions(base, scr_c)
    row(not hits0, "closed: no interference", ", ".join(hits0) or "clear")

    free, first_hit, table = sweep(p)
    row(first_hit is None or first_hit[0] > 135, "hinge sweep 0-180 deg",
        f"clear at {free[0]}..{max(free)} deg" + (f"; first hit {first_hit[0]} deg: {', '.join(first_hit[1])}"
                                                  if first_hit else " (whole range)"))
    row(table is None or table > 135, "screen vs table", f"touches the table at {table} deg" if table else "never touches")

    # balance: rear support = hinge jaws' back face; front = corner feet
    y_rear = p.BASE_D + p.CLR + p.WALL
    m_b, c_b = cog(base, p)
    m_s, _ = cog(screen_side(p), p)
    stable_max, torque_at = None, {}
    for th in range(60, 181, 5):
        _, scr = assembly(p, th) if th % 5 == 0 else (None, None)
        _, c_s = cog(scr, p)
        cy = (m_b * c_b.Y + m_s * c_s.Y) / (m_b + m_s)
        if cy <= y_rear:
            stable_max = th
        torque_at[th] = m_s / 1000 * 9.81 * abs(c_s.Y - p.Y_AXIS) / 1000
    row(None, "mass estimate", f"base side {m_b:.0f} g, screen side {m_s:.0f} g (panel/keyboard guessed)")
    row(stable_max is not None and stable_max >= 120, "tip-over (table)",
        f"stable up to {stable_max} deg open; base CoG {c_b.Y:.0f} mm from the front, rear foot at {y_rear:.0f}")
    t_use = max(torque_at[t] for t in range(90, 131, 5))
    row(None, "hinge holding torque", f"{t_use:.2f} N*m total at 90-130 deg -> {t_use / 2:.2f} per hinge "
        f"(M5 + spring washers in a printed knuckle can manage ~0.2-0.4)")

    # ergonomics at 110 deg
    _, scr = assembly(p, 110)
    pw, pd, pt = p.PANEL
    loc = screen_location(p, 110)
    top_active = (loc * Location(Vector(0, p.GAP_B + pd - 5, p.PLATE_T + pt))).position
    bot_active = (loc * Location(Vector(0, p.GAP_B + 25, p.PLATE_T + pt))).position
    row(None, "display at 110 deg", f"active area {bot_active.Z:.0f}-{top_active.Z:.0f} mm above the table; "
        f"keys {p.KB_Y0:.0f}-{p.KB_Y0 + p.KB[1]:.0f} mm from the front edge")

    # print set
    free_m, hit_m, _ = sweep(s_print, step=15)
    row(hit_m is None or hit_m[0] > 135, f"1:{1 / s_print.S:.0f} print set folds",
        f"clear at {free_m[0]}..{max(free_m)} deg with printable gaps ({s_print.GAP * s_print.S:.2f} mm), "
        f"axle hole {s_print.AXLE_D * s_print.S:.2f} mm for 1.75 filament")

    sym = {True: "PASS", False: "FAIL", None: "INFO"}
    for ok, name, detail in rows:
        print(f"  [{sym[ok]}] {name:32s} {detail}")
    return all(ok is not False for ok, _, _ in rows)


# ------------------------------------------------------------------ export
CONNECTORS = ["hinge_base_leaf_R", "hinge_screen_leaf_R", "corner_front_R", "corner_front_L",
              "retainer_top_R", "retainer_top_L", "retainer_bottom_R", "retainer_bottom_L",
              "cable_guide", "cradle_driver", "cradle_hub", "cradle_buck", "kb_stop_RF"]


def flat_parts(p: P):
    """Every printable part in its own (unplaced) frame."""
    base, scr = base_side(p), screen_side(p)
    return {**base, **scr}


def export(p: P, s_print: P):
    step = OUT / "step"
    step.mkdir(parents=True, exist_ok=True)
    for th, name in ((0, "closed"), (110, "open110")):
        base, scr = assembly(p, th)
        kids = []
        for k, (s, c) in {**base, **scr}.items():
            s.label, s.color = k, Color(int(c.lstrip("#"), 16))
            kids.append(s)
        export_step(Compound(children=kids, label=f"level1_{name}"), str(step / f"level1_{name}.step"))
    parts_dir = step / "connectors_real"
    parts_dir.mkdir(exist_ok=True)
    real = flat_parts(p)
    for k in CONNECTORS:
        export_step(real[k][0], str(parts_dir / f"{k}.step"))

    tag = f"print_1to{round(1 / s_print.S)}"
    pd_ = OUT / tag
    pd_.mkdir(exist_ok=True)
    mini = flat_parts(s_print)
    qty = {"hinge_base_leaf_R": 2, "hinge_screen_leaf_R": 2, "kb_stop_RF": 4}
    lines = []
    total = 0.0
    for k in CONNECTORS + ["base_plate", "screen_plate", "panel", "keyboard", "driver", "hub", "buck"]:
        part = scale(mini[k][0], s_print.S)
        export_stl(part, str(pd_ / f"{k}.stl"))
        n = qty.get(k, 1)
        bb = part.bounding_box()
        total += part.volume * n
        lines.append(f"{k:22s} x{n}  {bb.size.X:6.1f} x {bb.size.Y:6.1f} x {bb.size.Z:5.1f} mm")
    (pd_ / "PARTS.txt").write_text(
        f"Lapdock level_1 kinematic mini, scale 1:{round(1 / s_print.S)} (PETG)\n"
        f"Axle: 1.75 mm filament offcut through both hinges (hole {s_print.AXLE_D * s_print.S:.2f} mm).\n"
        f"Plates/panel/keyboard/boards are stand-in slabs - glue parts on, no screws.\n\n"
        + "\n".join(lines) + f"\n\ntotal solid volume ~{total / 1000:.1f} cm3\n")
    return pd_


def renders(p: P, s_print: P):
    rd = OUT / "render"
    rd.mkdir(parents=True, exist_ok=True)
    flat = lambda d: [(s, c) for s, c in d.values()]   # noqa: E731
    base, scr = assembly(p, 110)
    render_views(flat(base) + flat(scr), rd / "open110.png",
                 views=[(-30, 25, "desk mode, 110 deg"), (90, 0, "side"), (150, 30, "rear: hinges + cable guide")],
                 title="lapdock level_1 - PC plates (blue-grey) + PETG connectors (orange/yellow)")
    base, scr = assembly(p, 0)
    render_views(flat(base) + flat(scr), rd / "closed.png",
                 views=[(-30, 25, "closed"), (90, 0, "side: rest posts carry the lid")],
                 title="lapdock level_1 - closed")
    tiles = []
    for th in (0, 45, 90, 110, 135, 180):
        b, s = assembly(p, th)
        tiles.append((th, flat(b) + flat(s)))
    from PIL import Image
    imgs = []
    for th, items in tiles:
        path = rd / f"_sweep_{th}.png"
        render_views(items, path, views=[(90, 0, f"{th} deg")], size=420)
        imgs.append(Image.open(path))
        path.unlink()
    sheet = Image.new("RGB", (420 * 3, 420 * 2), "white")
    for i, im in enumerate(imgs):
        sheet.paste(im, ((i % 3) * 420, (i // 3) * 420))
    sheet.save(rd / "sweep.png")
    # close-ups of the hinge + retainers at real size
    b, s = assembly(p, 100)
    hx = p.HINGE_X
    near = lambda d: [(sh, c) for k, (sh, c) in d.items()   # noqa: E731
                      if ("hinge" in k and k.endswith("R")) or k in ("base_plate", "screen_plate")]
    clip = box(hx - 40, hx + 40, p.BASE_D - 45, p.BASE_D + 30, -5, p.Z_AXIS + 45)
    items = [(sh & clip, c) for sh, c in near(b) + near(s)]
    render_views(items, rd / "hinge_closeup.png",
                 views=[(-40, 25, "hinge at 100 deg"), (90, 0, "side: knuckles, clamps, rear foot")],
                 title="hinge leaves: base leaf (orange) clamps plate + is the rear foot")
    mini = flat_parts(s_print)
    show = ["hinge_base_leaf_R", "hinge_screen_leaf_R", "corner_front_R", "retainer_top_R",
            "retainer_bottom_R", "cable_guide", "cradle_driver"]
    items, x = [], 0.0
    for k in show:
        part = scale(mini[k][0], s_print.S)
        bb = part.bounding_box()
        part = Pos(x - bb.min.X, -bb.center().Y, -bb.min.Z) * part
        items.append((part, "#e8743b"))
        x += bb.size.X + 4
    render_views(items, rd / f"print_1to{round(1 / s_print.S)}.png",
                 views=[(-25, 35, "connectors, mini print set")], size=1000,
                 title=f"1:{round(1 / s_print.S)} print set - hinge leaves, corner, retainers, guide, cradle")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", type=float, default=0.25, help="print-set scale (default 1:4)")
    ap.add_argument("--no-render", action="store_true")
    a = ap.parse_args()
    p, sp = P(1.0), P(a.scale)
    print("checks (real size unless noted):")
    ok = report(p, sp)
    out = export(p, sp)
    print(f"wrote {OUT.relative_to(HERE)}/step and {out.relative_to(HERE)}")
    if not a.no_render:
        renders(p, sp)
        print(f"wrote {OUT.relative_to(HERE)}/render")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
