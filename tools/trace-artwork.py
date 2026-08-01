#!/usr/bin/env python3
"""Trace the HUD artwork in src/background.png into scalable SVG.

background.png is a flat, vector-style illustration that was flattened to an
8001x4501 raster. Shipping it meant two problems: phones downloaded half a
megabyte to show a crop of it, and stretching it to a non-16:9 window squashed
the artwork (the compass turned into an ellipse). Both go away once the drawing
is vectors again.

The illustration only ever uses five ink colours over a smooth dark backdrop, so
tracing is exact rather than approximate: classify every pixel as the nearest ink
or as backdrop, walk the boundary of each ink mask, simplify the staircase, and
write the result out as SVG paths.

    python3 tools/trace-artwork.py        # needs Pillow + numpy

Writes src/logo.svg, src/panel.svg and src/compass.svg. Their viewBoxes are in
"hud units" - 1 unit = 1% of the artwork's width - which is the same unit the
--u custom property carries in src/style.css, so a box measured here can be
pasted straight into the stylesheet. The generated header of each file records
its own box for exactly that reason.
"""

import os
from collections import defaultdict, deque

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src", "background.png")
OUT = os.path.join(ROOT, "src")

# The five inks, sampled from the artwork.
INKS = [
    ("#0068E8", (0, 104, 232)),   # bright blue - dashes, bars, inner triangles
    ("#3A8BFF", (58, 139, 255)),  # mid blue - "amadeus", map brackets
    ("#0BE9F0", (11, 233, 240)),  # teal - "APAC", panel outline
    ("#4DFFFF", (77, 255, 255)),  # cyan - line art
    ("#BEFFFF", (190, 255, 255)), # pale cyan - cardinal triangles
]

# Regions to trace, as fractions of the artwork. Measured off the flattened PNG;
# see the module docstring for the unit the resulting viewBox is written in.
REGIONS = [
    ("logo.svg", 0.050, 0.085, 0.245, 0.120),
    ("panel.svg", 0.040, 0.144, 0.290, 0.358),
    ("compass.svg", 0.050, 0.538, 0.270, 0.883),
]

EPSILON = 1.0        # Douglas-Peucker tolerance, in source pixels
PERP_TOLERANCE = 46  # how far off an ink's blend line a pixel may still be, 0-441
MIN_AREA = 26        # drop loops enclosing less than this many source pixels
DECIMALS = 2         # 0.01 hud unit is 0.8 source px, and ~0.2 px once rendered


def classify(rgb):
    """Split a region into one boolean mask per ink.

    Nearest-colour alone does not work here: 60% of "amadeus" blue over the dark
    backdrop is numerically closest to a *different* ink, which fringes every
    letter with a halo of the wrong colour. So each pixel is instead projected
    onto the backdrop-to-ink line of every ink. The projection says how far along
    the blend it sits, the leftover perpendicular says which ink it is a blend
    of at all - a pixel is claimed by the ink it lies straightest on, and only
    past the halfway point, which is the 50% coverage line of the original
    anti-aliased edge. The backdrop is re-estimated per row because the artwork
    sits on a vertical gradient.
    """
    h, w, _ = rgb.shape
    dark = rgb.max(axis=2) < 120
    backdrop = np.zeros((h, 3), np.float32)
    fallback = np.median(rgb[dark], axis=0) if dark.any() else np.zeros(3)
    for y in range(h):
        row = rgb[y][dark[y]]
        backdrop[y] = np.median(row, axis=0) if len(row) else fallback

    rel = rgb - backdrop[:, None, :]
    perps, alongs = [], []
    for _, colour in INKS:
        axis = np.array(colour, np.float32) - backdrop[:, None, :]
        length = np.sqrt((axis * axis).sum(2))
        t = (rel * axis).sum(2) / np.maximum(length * length, 1e-6)
        perps.append(np.sqrt(np.maximum(((rel - t[..., None] * axis) ** 2).sum(2), 0)))
        alongs.append(t)
    perps = np.stack(perps)
    alongs = np.stack(alongs)

    winner = perps.argmin(axis=0)
    idx = np.indices(winner.shape)
    claimed = (perps[winner, idx[0], idx[1]] < PERP_TOLERANCE) & (alongs[winner, idx[0], idx[1]] > 0.5)
    return [(name, claimed & (winner == i)) for i, (name, _) in enumerate(INKS)]


def boundary_loops(mask):
    """Walk the outline of a mask, returning closed loops of pixel-corner points.

    Each edge is emitted so the filled side is on its right, which makes outer
    loops run clockwise and holes counter-clockwise - the winding SVG's default
    nonzero fill rule needs to punch the holes out for free.
    """
    h, w = mask.shape
    m = np.zeros((h + 2, w + 2), bool)
    m[1:-1, 1:-1] = mask

    out = defaultdict(list)
    for dy, dx, (sx, sy), (ex, ey) in (
        (-1, 0, (0, 0), (1, 0)),  # top edge    -> rightwards
        (0, 1, (1, 0), (1, 1)),   # right edge  -> downwards
        (1, 0, (1, 1), (0, 1)),   # bottom edge -> leftwards
        (0, -1, (0, 1), (0, 0)),  # left edge   -> upwards
    ):
        exposed = m & ~np.roll(np.roll(m, -dy, 0), -dx, 1)
        for y, x in zip(*np.nonzero(exposed)):
            out[(x + sx, y + sy)].append((x + ex, y + ey))

    loops = []
    for start in list(out):
        while out[start]:
            loop = [start]
            point, direction = start, None
            while True:
                options = out[point]
                if not options:
                    break
                if len(options) == 1 or direction is None:
                    nxt = options[0]
                else:
                    # A vertex shared by two diagonally touching pixels offers two
                    # ways on. Always taking the sharpest right turn keeps the two
                    # shapes as separate closed loops, which fill identically.
                    nxt = min(options, key=lambda p: _turn(direction, (p[0] - point[0], p[1] - point[1])))
                options.remove(nxt)
                direction = (nxt[0] - point[0], nxt[1] - point[1])
                point = nxt
                if point == start:
                    break
                loop.append(point)
            if len(loop) > 3:
                loops.append(loop)
    return loops


def _turn(d, e):
    """Rank a turn from direction d to direction e: right first, left last."""
    cross = d[0] * e[1] - d[1] * e[0]  # >0 is a right turn in screen coords
    return (-cross, -(d[0] * e[0] + d[1] * e[1]))


def simplify(points, eps):
    """Douglas-Peucker on a closed loop, anchored at its two extreme points."""
    if len(points) < 4:
        return points
    pts = np.array(points, np.float64)
    far = int(np.argmax(((pts - pts[0]) ** 2).sum(1)))
    a = _dp(pts[: far + 1], eps)
    b = _dp(pts[far:], eps)
    return [tuple(p) for p in list(a[:-1]) + list(b[:-1])]


def _dp(pts, eps):
    if len(pts) < 3:
        return pts
    keep = np.zeros(len(pts), bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        seg = pts[j] - pts[i]
        norm = np.hypot(*seg)
        rel = pts[i + 1 : j] - pts[i]
        if norm:
            d = np.abs(seg[0] * rel[:, 1] - seg[1] * rel[:, 0]) / norm
        else:
            d = np.hypot(rel[:, 0], rel[:, 1])
        k = int(np.argmax(d))
        if d[k] > eps:
            keep[i + 1 + k] = True
            stack += [(i, i + 1 + k), (i + 1 + k, j)]
    return pts[keep]


def area(points):
    """Signed shoelace area; negative for the holes, which wind the other way."""
    p = np.array(points, np.float64)
    return 0.5 * float(np.dot(p[:, 0], np.roll(p[:, 1], -1)) - np.dot(p[:, 1], np.roll(p[:, 0], -1)))


def to_path(loops, ox, oy, scale):
    """Format loops as SVG path data, in hud units relative to the region."""
    parts = []
    for loop in loops:
        if abs(area(loop)) < MIN_AREA:
            continue  # an anti-aliasing speck, or a pinhole inside a stroke
        pts = simplify(loop, EPSILON)
        if len(pts) < 3:
            continue
        coords = [
            f"{(x + ox) * scale:.{DECIMALS}f} {(y + oy) * scale:.{DECIMALS}f}"
            for x, y in pts
        ]
        parts.append("M" + coords[0] + "L" + "L".join(coords[1:]) + "Z")
    return "".join(parts)


def trace(name, x0, y0, x1, y1, image):
    w, h = image.size
    box = (round(x0 * w), round(y0 * h), round(x1 * w), round(y1 * h))
    rgb = np.asarray(image.crop(box).convert("RGB"), np.float32)

    layers = []
    for colour, mask in classify(rgb):
        if not mask.any():
            continue
        # Trim the region to what the ink actually covers so the viewBox is tight.
        layers.append((colour, mask))

    union = np.zeros(rgb.shape[:2], bool)
    for _, mask in layers:
        union |= mask
    ys, xs = np.nonzero(union)
    pad = 2
    tx0, tx1 = max(0, xs.min() - pad), min(rgb.shape[1], xs.max() + 1 + pad)
    ty0, ty1 = max(0, ys.min() - pad), min(rgb.shape[0], ys.max() + 1 + pad)

    scale = 100.0 / w  # source pixel -> hud unit
    vb_x = (box[0] + tx0) * scale
    vb_y = (box[1] + ty0) * scale
    vb_w = (tx1 - tx0) * scale
    vb_h = (ty1 - ty0) * scale

    paths = []
    for colour, mask in layers:
        loops = boundary_loops(mask[ty0:ty1, tx0:tx1])
        data = to_path(loops, box[0] + tx0, box[1] + ty0, scale)
        if data:
            paths.append(f'<path fill="{colour}" d="{data}"/>')

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="{vb_x:.3f} {vb_y:.3f} {vb_w:.3f} {vb_h:.3f}">'
        + "".join(paths)
        + "</svg>\n"
    )
    dst = os.path.join(OUT, name)
    with open(dst, "w") as fh:
        fh.write(svg)
    print(
        "%-12s viewBox %.3f %.3f %.3f %.3f  aspect %.4f  %d paths  %.0f kB"
        % (name, vb_x, vb_y, vb_w, vb_h, vb_w / vb_h, len(paths), len(svg) / 1024)
    )


def main():
    image = Image.open(SRC)
    for name, x0, y0, x1, y1 in REGIONS:
        trace(name, x0, y0, x1, y1, image)


if __name__ == "__main__":
    main()
