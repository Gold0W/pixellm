"""Construct route: whole-figure regions -> one canvas -> one light -> lines -> hand edits.

For sprites over 32px: code builds the figure (shapes, one light, clean ink),
then you draw every face/hand/detail as a <=16x16 block at full size.
Planning at half size and scaling up was tested: flat, empty sprites.

Division of labour: code owns consistency (rasterize, one light, clean ink).
You own intent: shape design, where lines go, every face/hand/clump pixel.

Ends in a Canvas, so the same txt/png/view + validator pipeline applies.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageDraw

Point = tuple[float, float]


@dataclass(frozen=True)
class Region:
    name: str
    material: str
    shape: tuple[Point, ...]
    line: str | None = "ink"       # policy where this region overlaps earlier ones
    volume: float = 1.0            # edge roll-off strength (0 = flat panel)
    cast: tuple[int, int] | None = None  # contact shadow onto earlier regions
    ellipse: bool = False          # shape = (top-left, bottom-right) bbox
    groups: tuple[str, ...] = ()   # shared group => no line between them
    tilt: tuple[float, float] = (0.0, 0.0)  # plane normal slope
    line_vs: tuple[tuple[str, str | None], ...] = ()  # per-lower-region overrides


@dataclass(frozen=True)
class Light:
    direction: tuple[float, float, float] = (-0.5, -0.7, 0.9)
    global_weight: float = 0.35
    blur: float = 4.0
    local_weight: float = 0.35     # higher hugs every outline with shade (pillow look)
    bevel: float = 2.5
    hi: float = 0.86
    shade: float = 0.55
    selout: bool = True            # lit top silhouette edges take deep tone, not ink


@dataclass
class Figure:
    """Ramps map material -> (hi, base, shade, deep) palette keys."""
    size: tuple[int, int]
    palette: dict[str, str]
    ramps: dict[str, tuple[str, str, str, str]]
    regions: list[Region]
    light: Light = field(default_factory=Light)
    ops: list[tuple] = field(default_factory=list)
    shadow: tuple[float, float, float, float] | None = None  # (cx, cy, rx, ry)


# -- shape helpers ----------------------------------------------------------
def limb(start: Point, end: Point, w_start: float, w_end: float) -> tuple[Point, ...]:
    """Tapered limb polygon. Real limbs taper; equal widths = tube look."""
    (x0, y0), (x1, y1) = start, end
    dx, dy = x1 - x0, y1 - y0
    length = max((dx * dx + dy * dy) ** 0.5, 1e-6)
    nx, ny = -dy / length, dx / length
    a, b = (w_start - 1) / 2, (w_end - 1) / 2
    return ((x0 + nx * a, y0 + ny * a), (x1 + nx * b, y1 + ny * b),
            (x1 - nx * b, y1 - ny * b), (x0 - nx * a, y0 - ny * a))


def mirror(points: tuple[Point, ...], cx: float) -> tuple[Point, ...]:
    """Same polygon mirrored about x = cx, reversed."""
    return tuple((2 * cx - x, y) for x, y in reversed(points))


def centred(half: tuple[Point, ...], cx: float) -> tuple[Point, ...]:
    """Outline of a shape straddling x = cx, from its screen-left half."""
    return (*half, *mirror(half, cx))


def pair(name: str, material: str, half: tuple[Point, ...], cx: float,
         **kw) -> list[Region]:
    """Screen-left shape + mirror twin as NAME_l / NAME_r (tilt.x mirrored)."""
    twin = {**kw, "tilt": (-kw["tilt"][0], kw["tilt"][1])} if "tilt" in kw else kw
    return [Region(f"{name}_l", material, half, **kw),
            Region(f"{name}_r", material, mirror(half, cx), **twin)]


def block_pair(at: tuple[int, int], rows: str, cx: float) -> list[tuple]:
    """A ("block", ...) op + mirror twin across x = cx."""
    lines = [r.strip() for r in rows.strip().splitlines() if r.strip()]
    x, y = at
    return [("block", at, rows),
            ("block", (round(2 * cx) - x - len(lines[0]) + 1, y),
             "\n".join(r[::-1] for r in lines))]


def arc_pts(x0: float, x1: float, y: float, sag: float) -> tuple[Point, ...]:
    """Front half of a horizontal ring: dips `sag` px toward viewer mid-ring.
    sag ~15% of width (1px for 4-7, 2 for 8-14, 3 for 15+). Flat hems read as
    front view; every hem/belt/cuff/collar/band should arc."""
    n = int(abs(x1 - x0)) or 1
    return tuple((x0 + (x1 - x0) * i / n,
                  y + sag * 4 * (i / n) * (1 - i / n)) for i in range(n + 1))


def band(x0: float, x1: float, y: float, thick: float, sag: float) -> tuple[Point, ...]:
    """Curved band polygon (belt, cuff, collar, hat band)."""
    return arc_pts(x0, x1, y, sag) + arc_pts(x1, x0, y + thick - 1, sag)


# -- raster + light ----------------------------------------------------------
def rasterize(r: Region, size: tuple[int, int]) -> np.ndarray:
    img = Image.new("L", size, 0)
    d = ImageDraw.Draw(img)
    if r.ellipse:
        d.ellipse([r.shape[0], r.shape[1]], fill=1)
    else:
        d.polygon(list(r.shape), fill=1)
    return np.asarray(img, dtype=bool)


def _dilate4(m: np.ndarray) -> np.ndarray:
    from scipy import ndimage
    return ndimage.binary_dilation(m, structure=ndimage.generate_binary_structure(2, 1))


def _despeckle(tone: np.ndarray, owner: np.ndarray) -> np.ndarray:
    out = tone.copy()
    h, w = tone.shape
    for y in range(h):
        for x in range(w):
            if owner[y, x] < 0:
                continue
            nb = [tone[yy, xx] for yy, xx in ((y - 1, x), (y + 1, x),
                                             (y, x - 1), (y, x + 1))
                  if 0 <= yy < h and 0 <= xx < w and owner[yy, xx] == owner[y, x]]
            if nb and tone[y, x] not in nb:
                out[y, x] = max(set(nb), key=nb.count)
    return out


def bresenham(p0: Point, p1: Point) -> list[tuple[int, int]]:
    x0, y0, x1, y1 = map(int, (*p0, *p1))
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err, pts = dx + dy, []
    while True:
        pts.append((x0, y0))
        if (x0, y0) == (x1, y1):
            return pts
        e2 = 2 * err
        if e2 >= dy:
            err, x0 = err + dy, x0 + sx
        if e2 <= dx:
            err, y0 = err + dx, y0 + sy


@dataclass
class Built:
    owner: np.ndarray
    tone: np.ndarray       # 0 hi, 1 base, 2 shade, 3 deep
    keys: np.ndarray       # final palette keys
    ndl: np.ndarray        # light term, for debugging


def build(fig: Figure) -> Built:
    from scipy import ndimage
    w, h = fig.size
    masks = [rasterize(r, (w, h)) for r in fig.regions]
    owner = np.full((h, w), -1)
    for i, m in enumerate(masks):
        owner[m] = i
    union = owner >= 0

    gy, gx = np.gradient(ndimage.gaussian_filter(
        ndimage.distance_transform_edt(union), fig.light.blur))
    nx, ny = -gx * fig.light.global_weight, -gy * fig.light.global_weight
    for i, r in enumerate(fig.regions):
        visible = owner == i
        if not visible.any():
            continue
        ly, lx = np.gradient(np.minimum(
            ndimage.distance_transform_edt(visible), fig.light.bevel))
        k = fig.light.local_weight * r.volume
        nx[visible] += -lx[visible] * k + r.tilt[0]
        ny[visible] += -ly[visible] * k + r.tilt[1]
    n = np.stack([nx, ny, np.ones_like(nx)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    lv = np.array(fig.light.direction) / np.linalg.norm(fig.light.direction)
    ndl = n @ lv
    tone = np.where(ndl > fig.light.hi, 0, np.where(ndl > fig.light.shade, 1, 2))
    tone = _despeckle(tone, owner)

    for i, r in enumerate(fig.regions):
        if not r.cast:
            continue
        shifted = np.roll(np.roll(owner == i, r.cast[1], axis=0), r.cast[0], axis=1)
        under = shifted & union & (owner < i) & (owner >= 0)
        tone[under] = np.minimum(tone[under] + 1, 3)

    tone[~union] = -1
    keys = np.full((h, w), ".", dtype="<U1")
    for i, r in enumerate(fig.regions):
        ramp = fig.ramps[r.material]
        sel = owner == i
        keys[sel] = np.array(ramp)[np.clip(tone[sel], 0, 3)]

    for i, r in enumerate(fig.regions):
        ring = _dilate4(owner == i) & union & (owner < i) & (owner >= 0)
        overrides = dict(r.line_vs)
        for y, x in zip(*np.nonzero(ring)):
            below = fig.regions[owner[y, x]]
            if set(r.groups) & set(below.groups):
                continue
            policy = overrides.get(below.name, r.line)
            if policy == "ink":
                keys[y, x] = "o"
            elif policy == "shade":
                keys[y, x] = fig.ramps[below.material][3]
    ring = _dilate4(union) & ~union
    keys[ring] = "o"
    if fig.light.selout:
        hh, ww = owner.shape
        for y, x in zip(*np.nonzero(ring)):
            for dy, dx, max_tone in ((1, 0, 0),):
                yy, xx = y + dy, x + dx
                if yy < hh and xx < ww and owner[yy, xx] >= 0 and tone[yy, xx] <= max_tone:
                    keys[y, x] = fig.ramps[fig.regions[owner[yy, xx]].material][3]
                    break

    for op in fig.ops:
        apply_op(keys, op)
    return Built(owner, tone, keys, ndl)


def apply_op(keys: np.ndarray, op: tuple) -> None:
    """Hand edits: ("px", key, pts) | ("line", key, pts) | ("poly", key, pts)
    | ("erase", pts) | ("block", (x, y), text): '_' keeps, '.' erases."""
    kind = op[0]
    h, w = keys.shape
    if kind == "block":
        _, (x0, y0), text = op
        for j, row in enumerate(r.strip() for r in text.strip().splitlines() if r.strip()):
            for i, k in enumerate(row):
                if k != "_" and 0 <= y0 + j < h and 0 <= x0 + i < w:
                    keys[y0 + j, x0 + i] = k
        return
    if kind == "erase":
        pts, key = op[1], "."
    elif kind == "poly":
        _, key, pts = op
        m = rasterize(Region("op", "", tuple(pts)), (w, h))
        keys[m] = key
        return
    else:
        _, key, pts = op
    if kind == "line":
        pts = [p for a, b in zip(pts, pts[1:]) for p in bresenham(a, b)]
    for x, y in pts:
        if 0 <= x < w and 0 <= y < h:
            keys[int(y), int(x)] = key


def figure_to_canvas(fig: Figure, ramps: dict[str, str] | None = None) -> "Canvas":
    """Build a Figure and return it as a Canvas (same txt/png/view pipeline).

    ramps maps palette key -> one-step-darker key for later shade work.
    """
    from .canvas import Canvas
    built = build(fig)
    h, w = built.keys.shape
    pal = dict(fig.palette)
    if "o" not in pal:
        pal["o"] = "#201722"
    c = Canvas(w, h, pal, ramps or {})
    for y in range(h):
        for x in range(w):
            c.grid[y][x] = str(built.keys[y, x])
    return c
