"""Tiny headless renderer: build123d shapes -> shaded PNG (no viewer needed).

    from preview import render_views
    render_views([(part, "#4a90d9"), ...], "out.png",
                 views=[(-35, 25, "iso"), (0, 90, "top")])

az/el are degrees: az rotates the camera around +Z (0 = looking from -Y),
el lifts it above the XY plane. Painter's algorithm, flat shading.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _rgb(c):
    if isinstance(c, str):
        c = c.lstrip("#")
        return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], float)
    return np.array(c[:3], float) * (255 if max(c[:3]) <= 1 else 1)


def _mesh(shape, tol):
    verts, tris = shape.tessellate(tol, 0.35)
    if not tris:
        return np.zeros((0, 3, 3))
    v = np.array([[p.X, p.Y, p.Z] for p in verts])
    return v[np.array(tris)]


def _basis(az, el):
    a, e = math.radians(az), math.radians(el)
    c = np.array([math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e)])
    up = np.array([0, 0, 1.0]) if abs(c[2]) < 0.999 else np.array([0, 1.0, 0])
    r = np.cross(up, c)
    r /= np.linalg.norm(r)
    u = np.cross(c, r)
    return r, u, c


def _render(meshes, az, el, size, ss=2):
    r, u, c = _basis(az, el)
    light = c + np.array([0.35, 0.25, 0.6])
    light /= np.linalg.norm(light)
    polys = []
    allpts = []
    for tri, col in meshes:
        if not len(tri):
            continue
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        nn = np.linalg.norm(n, axis=1, keepdims=True)
        n = n / np.where(nn == 0, 1, nn)
        shade = 0.38 + 0.62 * np.abs(n @ light)
        sx, sy, sz = tri @ r, tri @ u, tri @ c
        allpts.append(np.stack([sx.ravel(), sy.ravel()], 1))
        depth = sz.mean(1)
        for i in range(len(tri)):
            polys.append((depth[i], sx[i], sy[i], np.clip(col * shade[i], 0, 255)))
    pts = np.concatenate(allpts)
    lo, hi = pts.min(0), pts.max(0)
    W = size * ss
    scale = 0.9 * W / max(hi - lo)
    mid = (lo + hi) / 2
    img = Image.new("RGB", (W, W), (246, 246, 243))
    d = ImageDraw.Draw(img)
    polys.sort(key=lambda p: p[0])
    for _, xs, ys, col in polys:
        q = [(W / 2 + (x - mid[0]) * scale, W / 2 - (y - mid[1]) * scale) for x, y in zip(xs, ys)]
        fill = tuple(int(v) for v in col)
        d.polygon(q, fill=fill, outline=fill)
    return img.resize((size, size), Image.LANCZOS), scale / ss


def render_views(items, path, views=((-35, 25, "iso"),), size=700, tol=0.15, title=None):
    """items: [(shape, colour)], views: [(az, el, label)]. Writes one PNG strip."""
    meshes = [(_mesh(s, tol), _rgb(col)) for s, col in items]
    tiles = []
    font = ImageFont.load_default(size=18)
    for az, el, label in views:
        img, _ = _render(meshes, az, el, size)
        ImageDraw.Draw(img).text((12, 10), label, fill=(40, 40, 40), font=font)
        tiles.append(img)
    top = 34 if title else 0
    sheet = Image.new("RGB", (size * len(tiles), size + top), (255, 255, 255))
    for i, t in enumerate(tiles):
        sheet.paste(t, (i * size, top))
    if title:
        ImageDraw.Draw(sheet).text((12, 8), title, fill=(20, 20, 20),
                                   font=ImageFont.load_default(size=20))
    sheet.save(path)
    return path
