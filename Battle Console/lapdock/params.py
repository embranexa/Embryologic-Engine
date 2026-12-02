"""All dimensions for the modular lapdock v1 (mm, g, N·m).

Values come from "Modular lapdock v1 spec.md". Everything else in the package
derives from this file, so change numbers here, not in the part builders.

World frame (base-relative):
    X  side to side, centred on the base (left side = -X, where the port bay is)
    Y  front edge (0) -> rear hinge edge (BASE_D)
    Z  table (0) -> up
"""
from dataclasses import dataclass, field

# ---------------------------------------------------------------- envelope
BASE_W = 375.0          # closed slab ~375 x 235 x 45
BASE_D = 235.0
BASE_H = 22.0           # base thickness budget (~22)
BASE_CORNER_R = 6.0

RIM = 4.0               # side rims
FRONT_RIM = 8.0
REAR_RIM = 8.0          # hinge knuckles live here
POCKET_DEPTH = 15.5     # THE modularity rule: ~15–16 mm
FLOOR = BASE_H - POCKET_DEPTH   # floor + under-deck electronics space

# ---------------------------------------------------------------- pockets
KB_POCKET_W = 150.0     # left / right keyboard halves (~150 x 110)
KB_POCKET_D = 110.0

TRACKPAD_W = 65.0       # Azoteq TPS65
TRACKPAD_D = 49.0
TRACKPAD_T = 3.0
TRACKPAD_RECESS = 3.5   # pad sits 0.5 below deck
TRACKPAD_Y0 = 20.0      # front edge of the trackpad recess

REAR_BAY_D = 85.0       # rear bay ~350 x 85 (narrowed by the port tower)
PORT_TOWER_W = 45.0     # solid rear-left block: port bay + side ports
REAR_BAY_SLOTS = 2      # dock connectors along the rear bay

MIN_WALL = 3.0          # smallest acceptable web between cut-outs (printed)

# ---------------------------------------------------------------- dock connector
POGO_W, POGO_D, POGO_DEPTH = 22.0, 7.0, 3.0   # 6-pin magnetic pogo, recess
POGO_INSET = 8.0                              # from pocket rear wall
MAGNET_D, MAGNET_H = 6.2, 2.2                 # 6x2 mm neodymium + clearance
MAGNET_INSET = 10.0                           # from module footprint corners
PIN_D, PIN_DEPTH, PIN_SPACING = 3.1, 4.0, 36.0

# ---------------------------------------------------------------- side features
# (name, connector kind, y centre, z centre) — left wall unless noted
SIDE_PORTS = [
    ("usb_a_1", "usb_a", 127.0, 7.0),
    ("usb_a_2", "usb_a", 127.0, 15.0),
    ("usb_c_1", "usb_c", 139.0, 7.0),
    ("usb_c_2", "usb_c", 139.0, 15.0),
    ("audio",   "jack",  147.0, 11.0),
]
PD_INPUT = ("pd_in", "usb_c", 130.0, 11.0)     # right wall
PORT_CUT_DEPTH = 15.0
OPENINGS = {            # (width along wall, height)
    "usb_a": (13.2, 5.8),
    "usb_c": (9.2, 3.6),
    "jack":  (6.2, 6.2),
}

PORT_BAY_Y = (152.0, 228.0)     # recessed umbilical bay, left wall
PORT_BAY_Z = (3.0, 19.0)
PORT_BAY_DEPTH = 35.0
GANG_FLOAT = 0.5                # ±0.5 mm plug float in the shroud
# gang-plug connectors in order along Y: (name, width, height)
GANG_PLUGS = [("dp_a", 19.0, 9.0), ("dp_b", 19.0, 9.0),
              ("usb2", 12.5, 5.0), ("xt30", 11.0, 6.0)]
GANG_WALL = 2.5                 # printed wall between plugs in the shroud
UMBILICAL_D = 16.0              # braided sleeve 13–19 mm

BUMPER_D, BUMPER_H = 8.0, 2.5   # rubber bumpers on the rim
HINGE_KNUCKLE_D, HINGE_KNUCKLE_L = 10.0, 30.0
HINGE_X = 140.0                 # ± from centre

# ---------------------------------------------------------------- screens
SCREEN_A_T = 8.0        # panel + touch glass + backplate
SCREEN_B_T = 7.0        # panel + backplate
FOLD_GAP = 2.5          # gap between A's back and B's face when closed
SPINE_D = SCREEN_A_T + FOLD_GAP + SCREEN_B_T   # barrel gives B its offset
SPINE_INSET = 10.0      # barrel shorter than the screen at each end
SCREEN_W = BASE_W
SCREEN_L = BASE_D - SPINE_D / 2                # hinge edge -> spine axis

ACTIVE_W, ACTIVE_D = 344.6, 215.4   # 16" 16:10 active area
ACTIVE_T = 0.4

DESK_TILT_DEG = 20.0    # A leans back ~15–25° in desk mode
FOOT_FROM_SPINE = 40.0  # fold-out foot hinge point on A's back
VIEW_KICKSTAND_ANGLE_DEG = 20.0
CLOSED_MAX_H = 45.0
DESK_DEPTH_RANGE = (450.0, 500.0)

# ---------------------------------------------------------------- modules
MODULE_CLEARANCE = 0.5  # per side, pocket -> module
KB_MODULE_H = 14.5      # Choc split half (~15 mm)

GRID_COLS, GRID_ROWS, GRID_PITCH = 4, 3, 25.0
GRID_MARGIN = 4.0
GRID_CARRIER_H = 12.0
GRID_KNOB_D, GRID_KNOB_H = 14.0, 12.0

ESP32_STICK = (55.0, 18.0, 8.0)    # outside the port: length, width, height
WEBCAM_PUCK = (40.0, 14.0, 20.0)   # width, depth, height


# ---------------------------------------------------------------- masses (estimates, weigh and replace)
MASS_SCREEN_A_G = 650.0
MASS_SCREEN_B_G = 500.0
MASS_SPINE_G = 150.0           # barrel + two driver boards
HINGES_C_A = 2
HINGE_RATED_NM = 1.0           # ~0.5–1 N·m friction hinges in the parts list


# ---------------------------------------------------------------- derived layout
@dataclass(frozen=True)
class Rect:
    x0: float
    x1: float
    y0: float
    y1: float

    @property
    def w(self): return self.x1 - self.x0
    @property
    def d(self): return self.y1 - self.y0
    @property
    def cx(self): return (self.x0 + self.x1) / 2
    @property
    def cy(self): return (self.y0 + self.y1) / 2

    def shrink(self, m):
        return Rect(self.x0 + m, self.x1 - m, self.y0 + m, self.y1 - m)


@dataclass(frozen=True)
class Pocket:
    name: str
    rect: Rect
    depth: float = POCKET_DEPTH
    docks: list = field(default_factory=list)   # module footprints (Rect) with a dock each


_L = -BASE_W / 2
_R = BASE_W / 2

KB_LEFT = Rect(_L + RIM, _L + RIM + KB_POCKET_W, FRONT_RIM, FRONT_RIM + KB_POCKET_D)
KB_RIGHT = Rect(_R - RIM - KB_POCKET_W, _R - RIM, FRONT_RIM, FRONT_RIM + KB_POCKET_D)
TRACKPAD = Rect(-TRACKPAD_W / 2, TRACKPAD_W / 2, TRACKPAD_Y0, TRACKPAD_Y0 + TRACKPAD_D)
REAR_BAY = Rect(_L + PORT_TOWER_W, _R - RIM, BASE_D - REAR_RIM - REAR_BAY_D, BASE_D - REAR_RIM)


def _rear_slots():
    slot_w = REAR_BAY.w / REAR_BAY_SLOTS
    gw = GRID_COLS * GRID_PITCH + 2 * GRID_MARGIN
    gd = GRID_ROWS * GRID_PITCH + 2 * GRID_MARGIN
    out = []
    for i in range(REAR_BAY_SLOTS):
        cx = REAR_BAY.x0 + slot_w * (i + 0.5)
        out.append(Rect(cx - gw / 2, cx + gw / 2, REAR_BAY.cy - gd / 2, REAR_BAY.cy + gd / 2))
    return out


POCKETS = [
    Pocket("kb_left", KB_LEFT, docks=[KB_LEFT]),
    Pocket("kb_right", KB_RIGHT, docks=[KB_RIGHT]),
    Pocket("rear_bay", REAR_BAY, docks=_rear_slots()),
]
