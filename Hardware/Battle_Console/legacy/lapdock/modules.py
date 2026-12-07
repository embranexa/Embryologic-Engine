"""Dock modules and plug-in parts, placed in base (world) coordinates.

Every module is a placeholder envelope: replace the body with the real
PCB + case once the hardware is chosen. `height` is measured from the pocket
floor and drives the "stays in when closed" rule.

TODO: Ploopy trackball (detached, not on the base), low-profile grid
cartridges, front-facing webcam dock / gooseneck.
"""
from dataclasses import dataclass

from build123d import Part

from . import params as P
from .geo import box, cyl_x, cyl_z, tag

_L = -P.BASE_W / 2


@dataclass
class Module:
    name: str
    part: Part
    height: float | None = None     # above pocket floor; None = not a pocket module
    pocket: str | None = None

    @property
    def stays_in_when_closed(self) -> bool:
        return self.height is None or self.height <= P.POCKET_DEPTH


def _pocket(name):
    return next(p for p in P.POCKETS if p.name == name)


def keyboard_half(side: str) -> Module:
    pocket = _pocket(f"kb_{side}")
    r = pocket.rect.shrink(P.MODULE_CLEARANCE)
    floor = P.BASE_H - pocket.depth
    body = box(r.x0, r.x1, r.y0, r.y1, floor, floor + P.KB_MODULE_H)
    return Module(f"kb_{side}", tag(body, f"kb_{side}", "#e8eaed"), P.KB_MODULE_H, pocket.name)


def trackpad() -> Module:
    t = P.TRACKPAD.shrink(0.3)
    z0 = P.BASE_H - P.TRACKPAD_RECESS
    return Module("trackpad", tag(box(t.x0, t.x1, t.y0, t.y1, z0, z0 + P.TRACKPAD_T),
                                  "trackpad", "#bdc1c6"))


def grid_module(slot: int = 0) -> Module:
    """Control grid: carrier + one knob per cell (4x3 @ 25 mm to start)."""
    pocket = _pocket("rear_bay")
    fp = pocket.docks[slot]
    floor = P.BASE_H - pocket.depth
    top = floor + P.GRID_CARRIER_H
    body = box(fp.x0, fp.x1, fp.y0, fp.y1, floor, top)
    for c in range(P.GRID_COLS):
        for r in range(P.GRID_ROWS):
            x = fp.x0 + P.GRID_MARGIN + P.GRID_PITCH * (c + 0.5)
            y = fp.y0 + P.GRID_MARGIN + P.GRID_PITCH * (r + 0.5)
            body += cyl_z(x, y, top, P.GRID_KNOB_D, P.GRID_KNOB_H)
    return Module(f"grid_{slot}", tag(body, f"grid_{slot}", "#f29900"),
                  P.GRID_CARRIER_H + P.GRID_KNOB_H, pocket.name)


def gang_plug() -> Module:
    """Printed shroud holding DP, DP, USB, XT30 + the umbilical stub."""
    f = P.GANG_FLOAT
    y0, y1 = P.PORT_BAY_Y
    z0, z1 = P.PORT_BAY_Z
    shroud = box(_L - 12, _L + P.PORT_BAY_DEPTH - f, y0 + f, y1 - f, z0 + f, z1 - f)
    # plug bodies spaced evenly along Y (visual + clearance check only)
    total = sum(w for _, w, _ in P.GANG_PLUGS)
    gap = ((y1 - y0) - 2 * f - total) / (len(P.GANG_PLUGS) + 1)
    y, zc = y0 + f + gap, (z0 + z1) / 2
    for _, w, h in P.GANG_PLUGS:
        shroud += box(_L - 30, _L - 12, y, y + w, zc - h / 2, zc + h / 2)
        y += w + gap
    shroud += cyl_x(_L - 30 - 75, (y0 + y1) / 2, zc, P.UMBILICAL_D, 150)
    return Module("gang_plug", tag(shroud, "gang_plug", "#1a73e8"))


def esp32_stick(port: str = "usb_a_1") -> Module:
    _, kind, y, z = next(p for p in P.SIDE_PORTS if p[0] == port)
    w, h = P.OPENINGS[kind]
    ln, sw, sh = P.ESP32_STICK
    body = box(_L - ln, _L, y - sw / 2, y + sw / 2, z - sh / 2, z + sh / 2)
    body += box(_L, _L + 12, y - w / 2 + 0.3, y + w / 2 - 0.3, z - h / 2 + 0.3, z + h / 2 - 0.3)
    return Module("esp32", tag(body, "esp32", "#34a853"))


def webcam_puck_local() -> Part:
    """Webcam puck in screen B's slab frame, docked on B's top edge."""
    w, d, h = P.WEBCAM_PUCK
    return tag(box(-w / 2, w / 2, P.SCREEN_L, P.SCREEN_L + h, P.SCREEN_B_T - d, P.SCREEN_B_T),
               "webcam", "#ea4335")


def docked_set() -> list[Module]:
    return [keyboard_half("left"), keyboard_half("right"), trackpad(),
            grid_module(0), gang_plug(), esp32_stick()]
