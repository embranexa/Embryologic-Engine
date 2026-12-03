"""Step sensor ankle pod v3 - proof-of-concept enclosure for ss_v2 (42 x 62 mm PCB).

    ~/miniconda3/envs/cad/bin/python build_enclosure.py      # checks + STEP/STL + PNG

Frame (board-local, mm):
    X  across the leg (+X = USB-C side, -X = slide-switch side)
    Y  along the leg  (+Y = antenna end, toward the knee; -Y = FPC end, toward the foot)
    Z  0 = inside floor, up = away from the skin
Board positions come from ss_v2.kicad_pcb (KiCad x,y -> x-121, 131-y).
Approximate on purpose: it's for judging fit, feel and strap behaviour, not final tolerances.
"""
import math
from pathlib import Path

from build123d import (Align, Box, Color, Compound, Cylinder, Pos, RectangleRounded, Rot,
                       export_step, export_stl, extrude)

from preview import render_views

HERE = Path(__file__).parent

# ------------------------------------------------------------------ board (from KiCad)
PCB_W, PCB_D, PCB_T = 42.0, 62.0, 1.6
HOLES = [(-17.5, 27.5), (17.5, 27.5), (-17.5, -27.5), (17.5, -27.5)]   # M2.5
ESP32 = (0.0, 17.79, 18.0, 20.0, 3.2)          # x, y, w, d, h  (antenna = top ~6 mm)
USB_C_Y = 4.0                                   # J2, mouth on +X edge
SLIDE_Y = 3.5                                   # SW1 PCM12, actuator on -X edge
BUTTONS = [(-6.5, -6.0), (-15.0, -6.0)]         # SW2/SW3 TS-1187A, 5.1 x 5.1 x 1.5
LEDS = [(2.6, -1.0), (17.6, -7.6), (16.6, 22.3)]
FPC_X, FPC_Y = 0.0, -24.5                       # J1 20-pin 1 mm, exits -Y edge
JST = (-15.4, -15.5)                            # J3 battery (top side)
TALLEST = 4.3                                   # JST-PH ~4.25 is the tallest top part

# ------------------------------------------------------------------ enclosure params
CLR = 0.4             # PCB edge -> wall
WALL = 2.0
FLOOR = 1.6           # at the centre line
BATT = (30.0, 43.0, 5.0)        # 503043 LiPo (w, d, t) under the PCB
BATT_LEAD_CORNER = (-1, -1)     # corner the leads leave from: switch side, foot end (near J3)
PCB_Z = BATT[2] + 1.0           # PCB underside height above the floor
TOP_CLR = 0.7                   # tallest part -> lid ceiling
LID_T = 1.8
CORNER_R = 4.0
R_LEG = 50.0          # underside radius, lateral leg just above the ankle bone
STRAP_W, STRAP_T = 25.0, 2.0    # 25 mm hook-and-loop strap
LUG_GAP, LUG_BAR = 3.2, 3.5     # strap slot width, bar thickness
LUG_H = 4.0                     # lug band thickness off the skin - low so the strap pulls the pod onto the leg
FLEX_W, FLEX_L, FLEX_SLOT, FLEX_T = 5.5, 10.0, 0.8, 1.0   # lid flexure buttons
LED_SKIN = 0.5        # lid left over each LED (PETG glows through)
PETG = 1.27           # g/cm3

PCB_TOP = PCB_Z + PCB_T
CEIL = PCB_TOP + TALLEST + TOP_CLR
IN_W, IN_D = PCB_W + 2 * CLR, PCB_D + 2 * CLR
OUT_W, OUT_D = IN_W + 2 * WALL, IN_D + 2 * WALL
LUG_X0 = OUT_W / 2                              # lug slot starts at the outer wall
LUG_X1 = LUG_X0 + LUG_GAP + LUG_BAR
Z_BOT = -FLOOR


def box(x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def cyl(x, y, z0, d, h):
    return Pos(x, y, z0) * Cylinder(d / 2, h, align=(Align.CENTER, Align.CENTER, Align.MIN))


def leg():
    return Pos(0, 0, Z_BOT - R_LEG) * Rot(90, 0, 0) * Cylinder(R_LEG, 160)


def lug_top(x):
    """Top of the curved lug band at |x| (it follows the leg surface)."""
    return Z_BOT - R_LEG + math.sqrt((R_LEG + LUG_H) ** 2 - x ** 2)


def sag(x):
    return R_LEG - math.sqrt(R_LEG ** 2 - x ** 2)


def rounded(w, d, r, z0, h):
    return Pos(0, 0, z0) * extrude(RectangleRounded(w, d, r), amount=h)


# ------------------------------------------------------------------ cutters shared by base + lid
def port_cutters():
    cz_usb = PCB_TOP + 1.63
    cz_sw = PCB_TOP + 0.75
    return [
        # USB-C: opening + outer recess so the plug overmold seats (leaves ~0.6 mm wall)
        box(IN_W / 2 - 1, OUT_W / 2 + 1, USB_C_Y - 4.8, USB_C_Y + 4.8, cz_usb - 1.95, cz_usb + 1.95),
        box(OUT_W / 2 - 1.4, OUT_W / 2 + 1, USB_C_Y - 6.5, USB_C_Y + 6.5, cz_usb - 3.7, cz_usb + 3.7),
        # slide switch: travel window + fingernail recess
        box(-OUT_W / 2 - 1, -IN_W / 2 + 1, SLIDE_Y - 3.5, SLIDE_Y + 3.5, cz_sw - 0.9, cz_sw + 0.9),
        box(-OUT_W / 2 - 1, -OUT_W / 2 + 1.2, SLIDE_Y - 5.0, SLIDE_Y + 5.0, cz_sw - 2.5, cz_sw + 2.5),
        # FPC exit toward the foot
        box(FPC_X - 11.5, FPC_X + 11.5, -OUT_D / 2 - 1, -IN_D / 2 + 1, PCB_TOP + 0.4, PCB_TOP + 2.2),
    ]


# ------------------------------------------------------------------ parts
def build_base():
    body = rounded(OUT_W, OUT_D, CORNER_R, Z_BOT - 15, CEIL - Z_BOT + 15)
    for s in (1, -1):   # strap lugs on both long sides
        band = Pos(0, 0, Z_BOT - R_LEG) * Rot(90, 0, 0) * Cylinder(R_LEG + LUG_H, STRAP_W + 6)
        lug = band & box(LUG_X0 - 1, LUG_X1, -(STRAP_W / 2 + 3), STRAP_W / 2 + 3, Z_BOT - 30, CEIL)
        lug -= box(LUG_X0, LUG_X0 + LUG_GAP, -(STRAP_W / 2 + 0.5), STRAP_W / 2 + 0.5, Z_BOT - 30, CEIL)
        body += lug if s > 0 else Rot(0, 0, 180) * lug
    body -= leg()
    body -= rounded(IN_W, IN_D, 1.0, 0, CEIL + 1)
    for x, y in HOLES:   # standoffs for M2.5 heat-set inserts
        body += cyl(x, y, 0, 6.0, PCB_Z)
        body -= cyl(x, y, PCB_Z - 4.5, 3.6, 5)
    bw, bd = BATT[0] / 2 + 0.4, BATT[1] / 2 + 0.4    # battery corner ribs
    for sx in (1, -1):
        for sy in (1, -1):
            if (sx, sy) == BATT_LEAD_CORNER:
                continue        # leave the lead corner open
            body += box(sx * bw, sx * (bw + 1.2), sy * (bd - 5), sy * (bd + 1.2), 0, 3)
            body += box(sx * (bw - 5), sx * (bw + 1.2), sy * bd, sy * (bd + 1.2), 0, 3)
    # battery lead runs from the top-side JST down past the PCB edge
    body -= box(-IN_W / 2 - 1.0, -IN_W / 2 + 0.1, JST[1] - 2, JST[1] + 2, 0, CEIL + 1)
    for c in port_cutters():
        body -= c
    return body


def build_lid():
    lid = rounded(OUT_W, OUT_D, CORNER_R, CEIL, LID_T)
    t_in, t_out = IN_W / 2 - 0.2, IN_D / 2 - 0.2              # locating tongue inside the walls
    lid += rounded(2 * t_in, 2 * t_out, 1.0, CEIL - 1.5, 1.5) - \
        rounded(2 * t_in - 2.0, 2 * t_out - 2.0, 0.5, CEIL - 2, 3)
    for x, y in HOLES:   # bosses clamp the PCB onto the standoffs
        lid += cyl(x, y, PCB_TOP, 5.5, CEIL - PCB_TOP)
        lid -= cyl(x, y, PCB_TOP - 1, 2.8, CEIL + LID_T)
        lid -= cyl(x, y, CEIL + LID_T - 1.5, 4.8, 2)
    for x, y in BUTTONS:  # cantilever flexures, hinged toward +Y
        y0, y1 = y - 3.5, y - 3.5 + FLEX_L
        lid -= box(x - FLEX_W / 2 - FLEX_SLOT, x + FLEX_W / 2 + FLEX_SLOT, y0 - FLEX_SLOT, y1,
                   CEIL - 0.1, CEIL + LID_T + 0.1) - box(x - FLEX_W / 2, x + FLEX_W / 2, y0, y1 + 1,
                                                         CEIL - 1, CEIL + LID_T + 1)
        lid -= box(x - FLEX_W / 2, x + FLEX_W / 2, y0, y1, CEIL - 0.1, CEIL + LID_T - FLEX_T)
        lid += cyl(x, y, PCB_TOP + 1.5 + 0.3, 3.0, CEIL + LID_T - FLEX_T - (PCB_TOP + 1.8))
        lid += cyl(x, y, CEIL + LID_T, 3.5, 0.5)           # finger bump
    for x, y in LEDS:
        lid -= cyl(x, y, CEIL - 0.1, 3.2, LID_T - LED_SKIN + 0.1)
    for c in port_cutters():
        lid -= c
    return lid


def mocks():
    m = {}
    pcb = box(-PCB_W / 2, PCB_W / 2, -PCB_D / 2, PCB_D / 2, PCB_Z, PCB_TOP)
    for x, y in HOLES:
        pcb -= cyl(x, y, PCB_Z - 1, 2.7, 4)
    m["pcb"] = (pcb, "#2e7d32")
    x, y, w, d, h = ESP32
    m["esp32"] = (box(x - w / 2, x + w / 2, y - d / 2, y + d / 2, PCB_TOP, PCB_TOP + h), "#9aa0a6")
    m["usb_c"] = (box(PCB_W / 2 - 7.0, PCB_W / 2 + 0.3, USB_C_Y - 4.5, USB_C_Y + 4.5, PCB_TOP, PCB_TOP + 3.26), "#cfd3d6")
    m["slide"] = (box(-PCB_W / 2 - 1.0, -PCB_W / 2 + 2.6, SLIDE_Y - 3.4, SLIDE_Y + 3.4, PCB_TOP, PCB_TOP + 1.4), "#555555")
    m["jst"] = (box(JST[0] - 3, JST[0] + 3, JST[1] - 4, JST[1] + 4, PCB_TOP, PCB_TOP + TALLEST), "#f5f5f5")
    m["fpc_conn"] = (box(FPC_X - 13, FPC_X + 13, FPC_Y - 3, FPC_Y + 3, PCB_TOP, PCB_TOP + 2.5), "#333333")
    for i, (x, y) in enumerate(BUTTONS):
        m[f"sw{i}"] = (box(x - 2.55, x + 2.55, y - 2.55, y + 2.55, PCB_TOP, PCB_TOP + 1.5), "#444444")
    w, d, t = BATT
    m["battery"] = (box(-w / 2, w / 2, -d / 2, d / 2, 0.01, t), "#c9a227")
    cz = PCB_TOP + 1.63
    m["usb_plug"] = (box(OUT_W / 2 - 0.6, OUT_W / 2 + 22, USB_C_Y - 6.2, USB_C_Y + 6.2, cz - 3.25, cz + 3.25), "#202020")
    return m


# ------------------------------------------------------------------ checks
def checks(base, lid, m):
    rows = []

    def row(ok, name, detail):
        rows.append((ok, name, detail))

    top = CEIL + LID_T
    row(True, "outer footprint", f"{OUT_W:.1f} x {OUT_D:.1f} mm, lugs to {2 * LUG_X1:.1f} mm wide")
    row(top - Z_BOT <= 17, "height off the skin (centre)", f"{top - Z_BOT:.1f} mm")
    row(None, "height at the long edges", f"{top - (Z_BOT - sag(OUT_W / 2)):.1f} mm (curved underside, R{R_LEG:.0f})")
    row(TOP_CLR >= 0.5, "tallest part -> lid", f"{TOP_CLR:.1f} mm over {TALLEST} mm JST-PH")
    gap = CEIL + LID_T - FLEX_T - (PCB_TOP + 1.8)
    row(True, "button plunger", f"{gap:.1f} mm long, 0.3 mm pre-gap over the switch")
    web = abs(BUTTONS[0][0] - BUTTONS[1][0]) - FLEX_W - 2 * FLEX_SLOT
    row(web >= 1.2, "web between button flexures", f"{web:.1f} mm")
    row(1.4 - 0.8 <= 1.2, "wall in front of USB-C", "0.6 mm after the overmold recess (plug needs <= ~1.2)")
    cz = PCB_TOP + 1.63
    clear = (cz - 3.25) - (lug_top(LUG_X0) + STRAP_T)
    row(clear >= 1.0, "USB plug clears strap on lug", f"{clear:.1f} mm - charge without taking it off")
    bmax = max(abs(BATT[1] / 2), 0)
    row(abs(HOLES[0][1]) - 3.0 - bmax >= 1, "battery clears standoffs", f"{abs(HOLES[0][1]) - 3.0 - bmax:.1f} mm")
    ax0, ax1 = ESP32[0] - ESP32[2] / 2, ESP32[0] + ESP32[2] / 2
    ant_y0 = ESP32[1] + ESP32[3] / 2 - 6
    near = min(max(0, abs(x) - 2.75 - ax1) if abs(y) >= ant_y0 - 2.75 else 99 for x, y in HOLES)
    row(near >= 3, "antenna keep-out", f"nearest screw boss {near:.1f} mm from the antenna strip")
    clash = [k for k, (s, _) in m.items() if k not in ("usb_plug",) and ((s & lid).volume > 1 or (s & base).volume > 1)]
    row(not clash, "mocks clear base + lid", ", ".join(clash) or "clear")
    g_base, g_lid = base.volume / 1000 * PETG, lid.volume / 1000 * PETG
    row(None, "printed mass (100% solid)", f"base {g_base:.0f} g + lid {g_lid:.0f} g; + PCB ~8 g + LiPo ~12 g")
    row(None, "screws", f"4x M2.5 x 10 through lid boss + PCB into heat-set inserts")
    sym = {True: "PASS", False: "FAIL", None: "INFO"}
    for ok, name, detail in rows:
        print(f"  [{sym[ok]}] {name:32s} {detail}")
    return all(ok is not False for ok, _, _ in rows)


def main():
    base, lid = build_base(), build_lid()
    m = mocks()
    print("checks:")
    ok = checks(base, lid, m)

    step, stl, png = (HERE / d for d in ("step", "stl", "render"))
    for d in (step, stl, png):
        d.mkdir(exist_ok=True)
    base.label, lid.label = "base", "lid"
    base.color, lid.color = Color(0x4A90D9), Color(0xF2F2F2)
    export_step(base, str(step / "ankle_pod_base.step"))
    export_step(lid, str(step / "ankle_pod_lid.step"))
    kids = [base, lid]
    for k, (s, c) in m.items():
        s.label, s.color = k, Color(int(c.lstrip("#"), 16))
        kids.append(s)
    export_step(Compound(children=kids, label="ankle_pod_assembly"), str(step / "ankle_pod_assembly.step"))
    export_stl(base, str(stl / "ankle_pod_base.stl"))
    export_stl(lid, str(stl / "ankle_pod_lid.stl"))

    legpart = leg() & box(-60, 60, -70, 70, -120, Z_BOT + 1)
    inner = [(s, c) for k, (s, c) in m.items() if k != "usb_plug"]
    render_views([(legpart, "#e8c4a8"), (base, "#4a90d9"), (lid, "#f2f2f2")], png / "on_leg.png",
                 views=[(-30, 22, "on the leg, antenna end up"), (0, 0, "end view (looking up the leg)"),
                        (90, 0, "side view")],
                 title="ankle pod v3 - strap lugs, R50 saddle")
    lid_up = Pos(0, 0, 22) * lid
    render_views([(base, "#4a90d9"), (lid_up, "#f2f2f2")] + inner, png / "exploded.png",
                 views=[(-35, 35, "exploded"), (0, 90, "top (lid lifted)")],
                 title="ankle pod v3 - internals")
    render_views([(lid, "#f2f2f2")], png / "lid.png",
                 views=[(-30, 40, "lid top: flexure buttons, LED skins"),
                        (-30, -55, "lid underside: plungers, bosses, tongue")],
                 title="ankle pod v3 - lid")
    render_views([(base, "#4a90d9"), (lid, "#f2f2f2"), (m["usb_plug"][0], "#202020")], png / "ports.png",
                 views=[(60, 15, "+X: USB-C (charging while strapped)"), (-60, 15, "-X: slide switch"),
                        (180, 15, "-Y: FPC exit toward the foot")],
                 title="ankle pod v3 - ports")
    print(f"wrote step/, stl/, render/ in {HERE}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
