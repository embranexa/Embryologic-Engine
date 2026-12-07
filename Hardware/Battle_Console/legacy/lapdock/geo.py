"""Small geometry helpers shared by the part builders."""
from build123d import Align, Box, Color, Cylinder, Location, Part, Plane, Pos, Rot, Vector


def box(x0, x1, y0, y1, z0, z1) -> Part:
    """Axis-aligned box from min/max coordinates."""
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def cyl_z(x, y, z0, d, h) -> Part:
    """Vertical cylinder standing on z0."""
    return Pos(x, y, z0) * Cylinder(d / 2, h, align=(Align.CENTER, Align.CENTER, Align.MIN))


def cyl_x(x, y, z, d, length) -> Part:
    """Cylinder along X, centred on (x, y, z)."""
    return Pos(x, y, z) * Rot(0, 90, 0) * Cylinder(d / 2, length)


def slab_location(origin, y_dir, normal) -> Location:
    """Location for a slab whose local frame is
    x = width, y = away from its hinge edge, z = back -> face."""
    y_dir, normal = Vector(*y_dir).normalized(), Vector(*normal).normalized()
    x_dir = y_dir.cross(normal)
    return Location(Plane(origin=Vector(*origin), x_dir=x_dir, z_dir=normal))


def strut(p0, p1, width, thick) -> Part:
    """Flat bar from p0 to p1 (width along world X)."""
    p0, p1 = Vector(*p0), Vector(*p1)
    axis = p1 - p0
    plane = Plane(origin=p0, x_dir=(1, 0, 0), z_dir=axis.normalized())
    return Location(plane) * Box(width, thick, axis.length,
                                 align=(Align.CENTER, Align.CENTER, Align.MIN))


def tag(part: Part, label: str, color) -> Part:
    part.label = label
    part.color = color if isinstance(color, Color) else Color(color)
    return part


def overlap(a: Part, b: Part) -> float:
    """Intersection volume (mm^3); 0 when the shapes don't overlap."""
    try:
        r = a & b
        return 0.0 if r is None else float(r.volume)
    except Exception:
        return 0.0
