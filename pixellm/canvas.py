"""Canvas: integer-only pixel grid. Every op clips, snaps, never anti-aliases.

v2 adds: history (snapshot/undo), circle/diamond/thick_line/dither,
flip/copy/paste regions, text windows with rulers, clone/diff/bbox,
and a safe despeckle. All v1 methods keep their behavior.
"""
from __future__ import annotations

import math

from .errors import (GridError, HistoryError, PaletteError, SizeError,
                     SpecError, UnknownKeyError)


def hex_rgba(h: str) -> tuple[int, int, int, int]:
    h = h.strip().lstrip("#")
    if len(h) == 6:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return (r, g, b, 255)
    if len(h) == 8:
        r, g, b, a = (int(h[0:2], 16), int(h[2:4], 16),
                      int(h[4:6], 16), int(h[6:8], 16))
        return (r, g, b, a)
    raise PaletteError(f"bad hex color {h!r}, want #rrggbb")


def mirror_pts(pts: list[tuple[float, float]], cx: float) -> list[tuple[float, float]]:
    return [(2 * cx - x, y) for x, y in reversed(pts)]


def as_rows(text: str | list[str] | tuple[str, ...]) -> list[str]:
    """Coerce a window to a row list for block(). Accepts a newline string
    or a list/tuple of rows (both validated for raggedness by block()).

    The classic shred: `for r in AXE_16` iterates CHARACTERS, and
    `"\\n".join(chars)` draws a 1px-wide streak with no error. Always
    normalize first — `block(x, y, as_rows(thing))` — never iterate a
    window directly."""
    if isinstance(text, (list, tuple)):
        return [r.rstrip("\n") for r in text]
    return [r for r in text.strip("\n").splitlines()]


def _bresenham(x0: int, y0: int, x1: int, y1: int) -> list[tuple[int, int]]:
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err, out = dx + dy, []
    while True:
        out.append((x0, y0))
        if (x0, y0) == (x1, y1):
            return out
        e2 = 2 * err
        if e2 >= dy:
            err, x0 = err + dy, x0 + sx
        if e2 <= dx:
            err, y0 = err + dx, y0 + sy


_BAYER4 = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


class Canvas:
    """W x H grid of single-char palette keys. '.' is always transparent."""

    def __init__(self, w: int, h: int, palette: dict[str, str],
                 ramps: dict[str, str] | None = None, ink: str | None = None):
        if w < 1 or h < 1:
            raise SizeError(f"canvas size must be >= 1, got {w}x{h}")
        if "." in palette:
            raise PaletteError("'.' is reserved for transparent, remove from palette")
        for k in list(palette):
            if len(k) != 1:
                raise PaletteError(f"palette keys must be 1 char, got {k!r}")
        if ink is not None and ink not in palette:
            raise PaletteError(f"ink key {ink!r} not in palette")
        self.w, self.h = w, h
        self.palette = dict(palette)
        self.ramps: dict[str, str] = dict(ramps or {})
        # Ink is a ROLE, not a fixed key: explicit > the conventional 'o' >
        # the darkest color. Foreign exporters name keys by brightness, so a
        # palette without 'o' is legal; auto_ink/selout/check all read this.
        if ink is None:
            if "o" in self.palette:
                ink = "o"
            elif self.palette:
                from .style import luminance
                ink = min(self.palette, key=lambda k: luminance(self.palette[k]))
            else:
                ink = "o"
        self.ink = ink
        self.grid: list[list[str]] = [["."] * w for _ in range(h)]
        self._history: list[tuple[str, list[list[str]]]] = []

    # -- history -------------------------------------------------------
    def snapshot(self, label: str = "") -> None:
        """Push current grid. Call before risky edits; undo() restores."""
        # rows are lists of 1-char strings (immutable), so a row copy is a
        # full deep copy — far faster than copy.deepcopy on big grids.
        self._history.append((label, [row[:] for row in self.grid]))
        if len(self._history) > 50:
            self._history.pop(0)

    def undo(self) -> str:
        """Restore last snapshot. Returns its label. Raises if empty."""
        if not self._history:
            raise HistoryError("undo stack empty: call snapshot() first")
        label, grid = self._history.pop()
        self.grid = grid
        return label

    def history_depth(self) -> int:
        return len(self._history)

    def clone(self) -> "Canvas":
        """Deep copy (same palette/ramps/size/ink). For animation frames."""
        c = Canvas(self.w, self.h, self.palette, self.ramps, ink=self.ink)
        c.grid = [row[:] for row in self.grid]
        return c

    def diff(self, other: "Canvas") -> list[tuple[int, int, str, str]]:
        """Changed cells vs another same-size canvas: (x, y, old, new)."""
        if (self.w, self.h) != (other.w, other.h):
            raise SizeError("diff needs same-size canvases")
        out = []
        for y in range(self.h):
            for x in range(self.w):
                a, b = self.grid[y][x], other.grid[y][x]
                if a != b:
                    out.append((x, y, a, b))
        return out

    def recolor(self, mapping: dict[str, str],
                palette: dict[str, str] | None = None,
                ramps: dict[str, str] | None = None) -> "Canvas":
        """Colorway swap: re-key every cell through mapping (old -> new),
        keeping the value steps. Returns a new Canvas (this one is unchanged).

        New keys need hexes: pass palette={new_key: "#hex", ...} unless the
        target key already exists in this canvas's palette. Ramps are
        re-keyed through the same mapping; ramps= adds/overrides entries.
        Unknown source keys raise (a typo'd mapping silently recolors
        nothing, which is worse than loud).
        """
        pal = dict(self.palette)
        if palette:
            pal.update(palette)
        for old, new in mapping.items():
            if old not in self.palette:
                raise UnknownKeyError(f"cannot recolor unknown key {old!r} "
                                      f"(have {sorted(self.palette)})")
            if new not in pal:
                raise UnknownKeyError(f"target key {new!r} has no hex; "
                                      f"pass palette={{{new!r}: '#rrggbb'}}")
        out = self.clone()
        out.palette = pal
        out.ink = mapping.get(self.ink, self.ink)
        for y in range(out.h):
            for x in range(out.w):
                k = out.grid[y][x]
                if k in mapping:
                    out.grid[y][x] = mapping[k]
        rp = {mapping.get(k, k): mapping.get(v, v)
              for k, v in out.ramps.items()}
        if ramps:
            rp.update(ramps)
        out.ramps = rp
        return out

    # -- low level -----------------------------------------------------
    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.w and 0 <= y < self.h

    def _check_key(self, key: str) -> None:
        if key == "." or key == "_":
            return
        if key not in self.palette:
            same_case = [k for k in self.palette if k.lower() == key.lower()
                         and k != key]
            if same_case:
                raise UnknownKeyError(f"palette has no key {key!r}. Did you mean "
                                      f"{sorted(same_case)[0]!r}? Have: "
                                      f"{sorted(self.palette)}")
            import difflib
            near = difflib.get_close_matches(key, sorted(self.palette), n=1,
                                             cutoff=0.6)
            hint = f" Did you mean {near[0]!r}?" if near else ""
            raise UnknownKeyError(f"palette has no key {key!r}.{hint} Have: "
                                  f"{sorted(self.palette)}")

    def px(self, key: str, x: int, y: int) -> None:
        """Single pixel. Clips outside canvas. '.' erases."""
        if key != "." and key != "_" and key not in self.palette:
            self._check_key(key)
        if 0 <= x < self.w and 0 <= y < self.h:
            self.grid[y][x] = key

    def get(self, x: int, y: int) -> str:
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.grid[y][x]
        return "."

    def count(self, key: str) -> int:
        return sum(row.count(key) for row in self.grid)

    def filled(self) -> int:
        return sum(len(row) - row.count(".") for row in self.grid)

    def bbox(self) -> tuple[int, int, int, int] | None:
        """(x0, y0, x1, y1) of painted cells, or None on an empty canvas."""
        grid, w = self.grid, self.w
        y0 = y1 = -1
        x0, x1 = w, -1
        for y, row in enumerate(grid):
            if "." in row and row.count(".") == w:
                continue
            first = next((x for x in range(w) if row[x] != "."), None)
            if first is None:
                continue
            last = next(x for x in range(w - 1, -1, -1) if row[x] != ".")
            if y0 < 0:
                y0 = y
            y1 = y
            if first < x0:
                x0 = first
            if last > x1:
                x1 = last
        if y0 < 0:
            return None
        return (x0, y0, x1, y1)

    # -- lines / shapes --------------------------------------------------
    def line(self, key: str, pts: list[tuple[int, int]]) -> None:
        """Polyline through pts (bresenham, 1px, no AA)."""
        self._check_key(key)
        w, h, grid = self.w, self.h, self.grid
        if len(pts) == 1:
            x, y = int(pts[0][0]), int(pts[0][1])
            if 0 <= x < w and 0 <= y < h:
                grid[y][x] = key
            return
        for a, b in zip(pts, pts[1:]):
            for x, y in _bresenham(int(a[0]), int(a[1]), int(b[0]), int(b[1])):
                if 0 <= x < w and 0 <= y < h:
                    grid[y][x] = key

    def thick_line(self, key: str, pts: list[tuple[int, int]], width: int = 2) -> None:
        """Polyline stamped with discs (ropes, straps, blur-free). Width in px.

        Semantics: width N stamps an N*N ellipse at each spine cell,
        top-left at (x - width//2, y - width//2). Odd widths centre exactly;
        even widths bias 1px toward top-left (integer grid, no half-pixels).
        width=1 is exactly line(). All stamps clip, never anti-alias."""
        self._check_key(key)
        if width < 1:
            raise SizeError("width must be >= 1")
        if width == 1:
            self.line(key, pts)
            return
        thin: list[tuple[int, int]] = []
        if len(pts) == 1:
            thin = [(int(pts[0][0]), int(pts[0][1]))]
        else:
            for a, b in zip(pts, pts[1:]):
                thin.extend(_bresenham(int(a[0]), int(a[1]), int(b[0]), int(b[1])))
        r = width // 2
        for x, y in thin:
            self.ellipse(key, x - r, y - r, width, width, fill=True)

    def rect(self, key: str, x: int, y: int, w: int, h: int, fill: bool = True) -> None:
        """Filled or outline rectangle (clipped)."""
        self._check_key(key)
        if w <= 0 or h <= 0:
            return
        if fill:
            x0, x1 = (x, x + w) if x >= 0 else (0, x + w)
            if x1 > self.w:
                x1 = self.w
            if x1 <= x0:
                return
            span = [key] * (x1 - x0)
            y0, y1 = (y, y + h) if y >= 0 else (0, y + h)
            if y1 > self.h:
                y1 = self.h
            for yy in range(y0, y1):
                self.grid[yy][x0:x1] = span
        else:
            self.line(key, [(x, y), (x + w - 1, y), (x + w - 1, y + h - 1),
                            (x, y + h - 1), (x, y)])

    def ellipse(self, key: str, x: int, y: int, w: int, h: int, fill: bool = True) -> None:
        """Hard-edged ellipse in bbox x,y,w,h. Fill or 1px ring. Clips to canvas
        (out-of-bounds rects paint only the visible part, never IndexError).

        Row-span rasterizer: each row is one [lo, hi] run (an ellipse is
        convex), so fill is slice assignment and the ring is the run edges
        plus the pixels not covered by the rows above/below. Same pixel test
        as the naive per-pixel form: ((x+.5-cx)/rx)^2 + ((y+.5-cy)/ry)^2 <= 1.
        """
        self._check_key(key)
        if w <= 0 or h <= 0:
            return
        cx, cy = x + w / 2.0, y + h / 2.0
        rx, ry = w / 2.0, h / 2.0
        spans: dict[int, tuple[int, int]] = {}
        y_lo = max(0, y)
        y_hi = min(self.h - 1, y + h - 1)
        for yy in range(y_lo, y_hi + 1):
            ny = (yy + 0.5 - cy) / ry
            t = 1.0 - ny * ny
            if t < 0.0:
                continue
            dx = rx * math.sqrt(t)
            lo = math.ceil(cx - 0.5 - dx)
            hi = math.floor(cx - 0.5 + dx)
            # float-boundary correction against the exact pixel test
            while lo <= hi:
                nx = (lo + 0.5 - cx) / rx
                if nx * nx + ny * ny <= 1.0:
                    break
                lo += 1
            while hi >= lo:
                nx = (hi + 0.5 - cx) / rx
                if nx * nx + ny * ny <= 1.0:
                    break
                hi -= 1
            while lo > 0:
                nx = (lo - 0.5 - cx) / rx
                if nx * nx + ny * ny <= 1.0:
                    lo -= 1
                else:
                    break
            while hi < self.w - 1:
                nx = (hi + 1.5 - cx) / rx
                if nx * nx + ny * ny <= 1.0:
                    hi += 1
                else:
                    break
            if lo < 0:
                lo = 0
            if hi > self.w - 1:
                hi = self.w - 1
            if lo <= hi:
                spans[yy] = (lo, hi)
        if fill:
            for yy, (lo, hi) in spans.items():
                self.grid[yy][lo:hi + 1] = [key] * (hi - lo + 1)
            return
        # ring: inside pixels with an outside (or out-of-bounds) 4-neighbour
        for yy, (lo, hi) in spans.items():
            row = self.grid[yy]
            above = spans.get(yy - 1)
            below = spans.get(yy + 1)
            if above is None or below is None:
                row[lo:hi + 1] = [key] * (hi - lo + 1)
                continue
            row[lo] = key
            row[hi] = key
            for olo, ohi in (above, below):
                if lo < olo:
                    end = min(olo, hi + 1)
                    row[lo:end] = [key] * (end - lo)
                if hi > ohi:
                    start = max(ohi + 1, lo)
                    row[start:hi + 1] = [key] * (hi - start + 1)

    def circle(self, key: str, cx: int, cy: int, r: int, fill: bool = True) -> None:
        """Pixel circle radius r around (cx, cy). Buckets rims are ellipses."""
        self.ellipse(key, cx - r, cy - r, 2 * r + 1, 2 * r + 1, fill=fill)

    def diamond(self, key: str, cx: int, cy: int, r: int, fill: bool = True) -> None:
        """Manhattan diamond (gems, sparkles, eyes at tiny sizes)."""
        self._check_key(key)
        if r < 0:
            return
        w, h, grid = self.w, self.h, self.grid
        for yy in range(cy - r, cy + r + 1):
            if yy < 0 or yy >= h:
                continue
            k = r - abs(yy - cy)
            lo, hi = cx - k, cx + k
            if fill:
                a = lo if lo > 0 else 0
                b = hi if hi < w - 1 else w - 1
                if a <= b:
                    grid[yy][a:b + 1] = [key] * (b - a + 1)
            else:
                if 0 <= lo < w:
                    grid[yy][lo] = key
                if hi != lo and 0 <= hi < w:
                    grid[yy][hi] = key

    def poly(self, key: str, pts: list[tuple[float, float]]) -> None:
        """Filled polygon (vertices inclusive). Rasterized via PIL, no AA.

        PIL only rasterizes the polygon's own bounding box (clipped to the
        canvas); runs of filled pixels are written as row slices.
        """
        self._check_key(key)
        from PIL import Image, ImageDraw
        xs = [float(p[0]) for p in pts]
        ys = [float(p[1]) for p in pts]
        x0 = max(0, int(math.floor(min(xs))))
        y0 = max(0, int(math.floor(min(ys))))
        x1 = min(self.w, int(math.ceil(max(xs))) + 1)
        y1 = min(self.h, int(math.ceil(max(ys))) + 1)
        bw, bh = x1 - x0, y1 - y0
        if bw <= 0 or bh <= 0:
            return
        img = Image.new("L", (bw, bh), 0)
        ImageDraw.Draw(img).polygon([(px - x0, py - y0) for px, py in
                                     zip(xs, ys)], fill=1)
        data = img.tobytes()
        for j in range(bh):
            row = data[j * bw:(j + 1) * bw]
            if 1 not in row:
                continue
            target = self.grid[y0 + j]
            start = row.find(b"\x01")
            while start != -1:
                end = row.find(b"\x00", start)
                if end == -1:
                    end = bw
                target[x0 + start:x0 + end] = [key] * (end - start)
                start = row.find(b"\x01", end)

    def limb(self, key: str, x0: float, y0: float, x1: float, y1: float,
             w0: float, w1: float) -> None:
        """Tapered limb quad from joint (x0,y0) to (x1,y1). Widths include pixels.
        Real limbs taper: arms 3->2, legs 4->3 at 32px. Equal widths = tube look."""
        dx, dy = x1 - x0, y1 - y0
        import math
        length = max(math.hypot(dx, dy), 1e-6)
        nx, ny = -dy / length, dx / length
        a, b = (w0 - 1) / 2.0, (w1 - 1) / 2.0
        quad = [(x0 + nx * a, y0 + ny * a), (x1 + nx * b, y1 + ny * b),
                (x1 - nx * b, y1 - ny * b), (x0 - nx * a, y0 - ny * a)]
        self.poly(key, quad)

    def hband(self, key: str, x0: int, x1: int, y: int, thick: int, sag: int = 1) -> None:
        """Curved horizontal band (belt, waistband, cuff, collar, hat band).
        Sags toward viewer. sag ~15% of width (1px for 4-7px, 2 for 8-14).
        Flat ruler bands read as front-view."""
        self._check_key(key)
        lo, hi = (x0, x1) if x0 <= x1 else (x1, x0)
        n = max(abs(hi - lo), 1)

        def arc(yy: int) -> list[tuple[float, float]]:
            return [(lo + (hi - lo) * i / n,
                     yy + sag * 4 * (i / n) * (1 - i / n)) for i in range(n + 1)]
        top = arc(y)
        bot = arc(y + thick - 1)[::-1]
        self.poly(key, top + bot)

    def robe(self, key: str, x0: int, x1: int, y: int, hem: int,
             folds: int = 2, shade: str | None = None, sag: int = 1) -> None:
        """A-line robe/skirt drape: waist x0..x1 at y flaring to a hem `hem`
        rows below, hem band arcing toward the viewer, `folds` tapered fold
        lines from waist to hem. shade defaults to the ramp-deep of key.
        Robes are layered masses, not tubes: wide hem, narrow waist, no
        parallel sides (exhibit: Vex's tube)."""
        self._check_key(key)
        if hem < 2:
            raise SizeError(f"robe hem must be >= 2 rows, got {hem}")
        if x1 < x0:
            x0, x1 = x1, x0
        sh = shade or self.ramp_shade(key)
        self._check_key(sh)
        flare = max(1, hem // 3)
        hx0, hx1 = x0 - flare, x1 + flare
        self.poly(key, [(x0, y), (x1, y), (hx1, y + hem), (hx0, y + hem)])
        self.hband(sh, hx0, hx1, y + hem - 1, 1, sag)
        for i in range(1, max(0, folds) + 1):
            f = i / (folds + 1)
            xt = x0 + (x1 - x0) * f
            xb = hx0 + (hx1 - hx0) * f
            self.line(sh, [(round(xt), y + 1),
                           (round(xb), y + hem - 2)])

    def dither(self, key_a: str, key_b: str, x: int, y: int, w: int, h: int,
               mode: str = "checker") -> None:
        """Structured two-tone texture (sheen, cloth weave). One shape, not noise.
        modes: checker (2x2), bayer (4x4 ordered). Scattered dots read as rash."""
        self._check_key(key_a)
        self._check_key(key_b)
        if mode not in ("checker", "bayer"):
            raise SpecError(f"mode must be checker|bayer, got {mode!r}")
        x0, x1 = max(x, 0), min(x + w, self.w)
        y0, y1 = max(y, 0), min(y + h, self.h)
        if x1 <= x0 or y1 <= y0:
            return
        grid = self.grid
        for yy in range(y0, y1):
            if mode == "checker":
                grid[yy][x0:x1] = [key_a if (xx + yy) % 2 == 0 else key_b
                                   for xx in range(x0, x1)]
            else:
                brow = _BAYER4[yy % 4]
                grid[yy][x0:x1] = [key_a if brow[xx % 4] < 8 else key_b
                                   for xx in range(x0, x1)]

    def flood(self, key: str, x: int, y: int) -> None:
        """Fill connected '.' region starting at x,y."""
        self._check_key(key)
        w, h, grid = self.w, self.h, self.grid
        if not (0 <= x < w and 0 <= y < h) or grid[y][x] != ".":
            return
        stack = [(x, y)]
        while stack:
            cx_, cy_ = stack.pop()
            row = grid[cy_]
            if row[cx_] != ".":
                continue
            row[cx_] = key
            if cx_ + 1 < w and row[cx_ + 1] == ".":
                stack.append((cx_ + 1, cy_))
            if cx_ > 0 and row[cx_ - 1] == ".":
                stack.append((cx_ - 1, cy_))
            if cy_ + 1 < h and grid[cy_ + 1][cx_] == ".":
                stack.append((cx_, cy_ + 1))
            if cy_ > 0 and grid[cy_ - 1][cx_] == ".":
                stack.append((cx_, cy_ - 1))

    # -- flips / regions -------------------------------------------------
    def flip_h(self) -> None:
        """Mirror left-right in place."""
        self.grid = [row[::-1] for row in self.grid]

    def flip_v(self) -> None:
        """Mirror top-bottom in place."""
        self.grid = self.grid[::-1]

    def copy_region(self, x: int, y: int, w: int, h: int) -> list[str]:
        """Copy a rectangle as text rows (clipped). For reuse across frames."""
        out: list[str] = []
        grid, gw, gh = self.grid, self.w, self.h
        left = max(0, -x)
        right = min(w, gw - x)
        for yy in range(y, y + h):
            if yy < 0 or yy >= gh or right <= left:
                out.append("." * w)
                continue
            row = grid[yy]
            out.append("." * left + "".join(row[x + left:x + right])
                       + "." * (w - right))
        return out

    def paste_region(self, x: int, y: int, rows: list[str], mirror: bool = False) -> None:
        """Paste text rows. mirror flips them horizontally first."""
        if mirror:
            rows = [r[::-1] for r in rows]
        w, h, grid, pal = self.w, self.h, self.grid, self.palette
        for j, row in enumerate(rows):
            yy = y + j
            in_y = 0 <= yy < h
            for i, ch in enumerate(row):
                if ch == "_":
                    continue
                if ch != "." and ch not in pal:
                    self._check_key(ch)
                if in_y:
                    xx = x + i
                    if 0 <= xx < w:
                        grid[yy][xx] = ch

    # -- text windows (LLM detail pass) -----------------------------------
    def block(self, x: int, y: int, text: str | list[str]) -> None:
        """Paste ASCII rows at x,y. '_' keeps underlying pixel, '.' erases to
        transparent (never confuse them: '_' preserves the haft behind an axe
        head, '.' punches holes through it). Full-size detail.
        Keep blocks <=16x16, one feature area at a time (face, hand, clump).
        Accepts a newline string or a list of rows — normalize ambiguous
        input with as_rows() first (iterating a window yields characters,
        not rows). Connectivity rule (see check()): 4-neighbourhood,
        same-key — diagonal touch does not join clusters."""
        if isinstance(text, list):
            rows = [r.rstrip("\n") for r in text]
        else:
            rows = [r.rstrip("\n") for r in text.strip("\n").splitlines()]
        rows = [r for r in rows if r.strip() != ""]
        if not rows:
            return
        w0 = len(rows[0])
        for i, r in enumerate(rows):
            if len(r) != w0:
                raise GridError(f"ragged block row {i}: {len(r)} vs {w0} ({r!r})")
        pal = self.palette
        for r in rows:
            for ch in r:
                if ch != "_" and ch != "." and ch not in pal:
                    self._check_key(ch)
        w, h, grid = self.w, self.h, self.grid
        for i, r in enumerate(rows):
            yy = y + i
            if yy < 0 or yy >= h:
                continue
            row = grid[yy]
            for j, ch in enumerate(r):
                if ch == "_":
                    continue
                xx = x + j
                if 0 <= xx < w:
                    row[xx] = ch

    def paste_over(self, x: int, y: int, text: str | list[str], *,
                   line: str | None = "shade",
                   cast: tuple[int, int] | None = None) -> dict:
        """Paste a FRONT object over what is already drawn, with a clean overlap edge.

        Layering rule (see docs/layering.md): draw back-to-front; the front
        form owns the overlap edge - its contour runs through, the back
        form's outline stops against it. `block()` overwrites, `.` erases,
        `_` keeps; paste_over() is the overlap-aware paste:

        rows: same row format as block() - palette keys paint over the back
        object; '.' and '_' are BOTH transparent (the pixel underneath stays,
        nothing is erased).

        line: the internal outline painted on the *back* pixels that touch
        the pasted silhouette (a 1px ring outside the mask):
          "shade" - one step darker via self.ramps (else ink, like ramp_shade)
          "ink"   - the canvas ink key (major occlusion: gun over chest)
          None    - no ring (same fabric / one continuous form)
        cast=(dx, dy): contact shadow - back pixels under the mask shifted by
        (dx, dy) darken one ramp step (no ramp entry = no change).

        Order: cast, then the line ring, then the front pixels. Returns
        {"painted": n, "line": n, "cast": n}.

        Example - a hand wrapping a gun grip (hand drawn AFTER the gun):
            c.paste_over(16, 12, GUN_ROWS, line="shade", cast=(1, 1))
            c.paste_over(16, 12, HAND_ROWS, line="ink")
        """
        if line not in (None, "ink", "shade"):
            raise SpecError(f"line must be 'ink', 'shade' or None, got {line!r}")
        if cast is not None:
            if len(cast) != 2:
                raise SpecError("cast wants (dx, dy)")
            cast = (int(cast[0]), int(cast[1]))
        if isinstance(text, list):
            rows = [r.rstrip("\n") for r in text]
        else:
            rows = [r.rstrip("\n") for r in text.strip("\n").splitlines()]
        rows = [r for r in rows if r.strip() != ""]
        if not rows:
            return {"painted": 0, "line": 0, "cast": 0}
        w0 = len(rows[0])
        for i, r in enumerate(rows):
            if len(r) != w0:
                raise GridError(f"ragged paste_over row {i}: {len(r)} vs {w0} ({r!r})")
        pal = self.palette
        for r in rows:
            for ch in r:
                if ch not in "._" and ch not in pal:
                    self._check_key(ch)
        w, h, grid, ramps = self.w, self.h, self.grid, self.ramps
        cells: list[tuple[int, int, str]] = []
        mask: set[tuple[int, int]] = set()
        for j, r in enumerate(rows):
            yy = y + j
            if yy < 0 or yy >= h:
                continue
            for i, ch in enumerate(r):
                if ch == "." or ch == "_":
                    continue
                xx = x + i
                if 0 <= xx < w:
                    cells.append((xx, yy, ch))
                    mask.add((xx, yy))
        if not cells:
            return {"painted": 0, "line": 0, "cast": 0}
        # the 1px ring around the mask (in bounds, outside the mask)
        ring: set[tuple[int, int]] = set()
        for px, py in mask:
            for nx, ny in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)):
                if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in mask:
                    ring.add((nx, ny))
        n_cast = 0
        if cast is not None and (cast[0] or cast[1]):
            dx, dy = cast
            # the line ring wins over the cast (one ramp step, never two)
            skip = ring if line is not None else ()
            for px, py in mask:
                tx, ty = px + dx, py + dy
                if 0 <= tx < w and 0 <= ty < h and (tx, ty) not in mask and (tx, ty) not in skip:
                    k = grid[ty][tx]
                    if k != ".":
                        k2 = ramps.get(k, k)
                        if k2 != k:
                            grid[ty][tx] = k2
                            n_cast += 1
        n_line = 0
        if line is not None:
            for nx, ny in ring:
                k = grid[ny][nx]
                if k == ".":
                    continue
                k2 = self.ink if line == "ink" else self.ramp_shade(k)
                if k2 != k:
                    grid[ny][nx] = k2
                    n_line += 1
        for px, py, ch in cells:
            grid[py][px] = ch
        return {"painted": len(cells), "line": n_line, "cast": n_cast}

    def block_mirror(self, cx: float, x: int, y: int, text: str | list[str]) -> None:
        """Block + its mirror twin across x=cx (rows flipped so design mirrors)."""
        if isinstance(text, list):
            rows = [r for r in text if r.strip() != ""]
        else:
            rows = [r for r in text.strip("\n").splitlines() if r.strip() != ""]
        w0 = len(rows[0])
        self.block(x, y, text)
        x2 = round(2 * cx) - x - w0
        flipped = "\n".join(r[::-1] for r in rows)
        self.block(x2, y, flipped)

    def window(self, x: int, y: int, w: int, h: int) -> list[str]:
        """Read a rectangle as text rows (the unit you edit in)."""
        return self.copy_region(x, y, w, h)

    def print_window(self, x: int, y: int, w: int, h: int) -> str:
        """Window with ruler, ready to copy into block(). Like --window tools."""
        if w < 1 or h < 1:
            raise SizeError(f"window size must be >= 1, got {w}x{h}")
        rows = self.window(x, y, w, h)
        head = "   " + "".join(str((x + i) % 10) for i in range(w))
        out = [f"win {x},{y} {w}x{h}", head]
        for j, r in enumerate(rows):
            out.append(f"{(y + j):2d} {r} {(y + j)}")
        out.append(head)
        return "\n".join(out)

    # -- shading helpers ---------------------------------------------------
    def ramp_shade(self, key: str) -> str:
        """One step darker via ramps, else ink. For shade-outlines + shadows."""
        return self.ramps.get(key, self.ink)

    def despeckle(self, keep: tuple[str, ...] = ("o", "w")) -> int:
        """Replace tone pixels matching none of their same-key 4-neighbours
        with the majority neighbour key. Eyes (o) and glints (w) are kept,
        and so is this canvas's ink role. Returns pixels changed. Fixes
        'noise and plastic' cheaply."""
        keep = set(keep) | {self.ink}
        w, h, grid = self.w, self.h, self.grid
        changed = 0
        for y in range(h):
            row = grid[y]
            for x in range(w):
                k = row[x]
                if k == "." or k in keep:
                    continue
                nbs = []
                if x + 1 < w and row[x + 1] != ".":
                    nbs.append(row[x + 1])
                if x > 0 and row[x - 1] != ".":
                    nbs.append(row[x - 1])
                if y + 1 < h and grid[y + 1][x] != ".":
                    nbs.append(grid[y + 1][x])
                if y > 0 and grid[y - 1][x] != ".":
                    nbs.append(grid[y - 1][x])
                if not nbs:
                    continue
                if k not in nbs and len(set(nbs)) == 1:
                    row[x] = nbs[0]
                    changed += 1
        return changed

    # -- ink (call once, at end) -------------------------------------------
    def auto_ink(self) -> None:
        """1px ink ring around silhouette. Call ONCE at end, not per part.
        Per-part outlining = balloons-glued-together seams.

        Bitmask rasterizer: one int per row (bit x = column x); the ring is
        every empty cell orthogonally adjacent to a painted cell — computed
        with shifts instead of a per-pixel loop."""
        w, h, grid = self.w, self.h, self.grid
        rows = ["".join(r) for r in grid]
        chars = set("".join(rows))
        trans = str.maketrans({c: ("0" if c == "." else "1") for c in chars})
        masks = [int(r.translate(trans)[::-1], 2) for r in rows]
        full = (1 << w) - 1
        ink = self.ink
        for y in range(h):
            same = masks[y]
            nb = masks[y - 1] if y > 0 else 0
            if y + 1 < h:
                nb |= masks[y + 1]
            nb |= (same << 1) | (same >> 1)
            bits = nb & ~same & full
            if not bits:
                continue
            row = grid[y]
            while bits:
                low = bits & -bits
                row[low.bit_length() - 1] = ink
                bits ^= low

    def selout(self, sides: tuple[str, ...] = ("top", "left")) -> int:
        """Selective outline: recolor lit-side silhouette ink to each
        neighbor's deep tone (ramps). Hard dark outline reads best on any
        background; sel-out sits softer in-scene. Apply AFTER auto_ink,
        only where the light hits — default top+left for upper-left light.

        Extend-only: candidates that would strand a new lone pixel revert to
        ink (orphans read as dirt; the keep-list is eyes/glints, not edges).
        A recolored run survives only where it joins a same-tone cluster.
        Returns pixels changed."""
        dirs = {"top": (0, -1), "left": (-1, 0),
                "bottom": (0, 1), "right": (1, 0)}
        try:
            want = [dirs[s] for s in sides]
        except KeyError as e:
            raise SpecError(f"sides must be top/left/bottom/right, got {e}")
        w, h, grid = self.w, self.h, self.grid
        ink, ramps, pal = self.ink, self.ramps, self.palette
        cands: list[tuple[int, int, str]] = []
        for y in range(h):
            row = grid[y]
            if ink not in row:
                continue
            for x in range(w):
                if row[x] != ink:
                    continue
                face = None
                for dx, dy in want:
                    nx, ny = x + dx, y + dy
                    if (nx < 0 or nx >= w or ny < 0 or ny >= h
                            or grid[ny][nx] == "."):
                        face = (dx, dy)
                        break
                if face is None:
                    continue
                nx, ny = x - face[0], y - face[1]
                if nx < 0 or nx >= w or ny < 0 or ny >= h:
                    continue
                k = grid[ny][nx]
                if k == "." or k == ink or k == "_" or k not in ramps:
                    continue
                deep = ramps[k]
                if deep in pal:
                    cands.append((x, y, deep))
        for x, y, deep in cands:
            grid[y][x] = deep
        kept = 0
        for x, y, deep in cands:
            if ((x + 1 < w and grid[y][x + 1] == deep)
                    or (x > 0 and grid[y][x - 1] == deep)
                    or (y + 1 < h and grid[y + 1][x] == deep)
                    or (y > 0 and grid[y - 1][x] == deep)):
                kept += 1
            else:
                grid[y][x] = ink  # would strand a lone pixel — keep ink
        return kept

    # -- io -----------------------------------------------------------------
    def rows(self) -> list[str]:
        return ["".join(r) for r in self.grid]

    def validate(self, max_colors: int | None = None, keeps=None,
                   effect: bool = False, house=None):
        from .validate import check
        return check(self, max_colors, keeps=keeps, effect=effect,
                     house=house).warnings

    def fingerprint(self) -> dict:
        from .validate import check
        return check(self).fingerprint

    def save_txt(self, path: str) -> None:
        from .export import save_txt
        save_txt(self, path)

    def save_png(self, path: str) -> None:
        from .export import save_png
        save_png(self, path)

    def save_view(self, path: str) -> None:
        from .export import save_view
        save_view(self, path)

    def silhouette(self, path: str, scale: int = 4) -> None:
        from .export import save_silhouette
        save_silhouette(self, path, scale)
