"""Canvas: integer-only pixel grid. Every op clips, snaps, never anti-aliases.

v2 adds: history (snapshot/undo), circle/diamond/thick_line/dither,
flip/copy/paste regions, text windows with rulers, clone/diff/bbox,
and a safe despeckle. All v1 methods keep their behavior.
"""
from __future__ import annotations

import copy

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
        if not (1 <= w <= 64 and 1 <= h <= 64):
            raise SizeError(f"pixellm supports 1..64px, got {w}x{h}")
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
        self.grid: list[list[str]] = [["." for _ in range(w)] for _ in range(h)]
        self._history: list[tuple[str, list[list[str]]]] = []

    # -- history -------------------------------------------------------
    def snapshot(self, label: str = "") -> None:
        """Push current grid. Call before risky edits; undo() restores."""
        self._history.append((label, copy.deepcopy(self.grid)))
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
        c.grid = copy.deepcopy(self.grid)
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
        self._check_key(key)
        if self.in_bounds(x, y):
            self.grid[y][x] = key

    def get(self, x: int, y: int) -> str:
        if self.in_bounds(x, y):
            return self.grid[y][x]
        return "."

    def count(self, key: str) -> int:
        return sum(row.count(key) for row in self.grid)

    def filled(self) -> int:
        return sum(1 for row in self.grid for c in row if c != ".")

    def bbox(self) -> tuple[int, int, int, int] | None:
        cells = [(x, y) for y in range(self.h) for x in range(self.w)
                 if self.grid[y][x] != "."]
        if not cells:
            return None
        xs, ys = [x for x, _ in cells], [y for _, y in cells]
        return (min(xs), min(ys), max(xs), max(ys))

    # -- lines / shapes --------------------------------------------------
    def line(self, key: str, pts: list[tuple[int, int]]) -> None:
        """Polyline through pts (bresenham, 1px, no AA)."""
        self._check_key(key)
        if len(pts) == 1:
            self.px(key, pts[0][0], pts[0][1])
            return
        cells: list[tuple[int, int]] = []
        for a, b in zip(pts, pts[1:]):
            cells.extend(_bresenham(int(a[0]), int(a[1]), int(b[0]), int(b[1])))
        for x, y in cells:
            self.px(key, x, y)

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
        self._check_key(key)
        if fill:
            for yy in range(y, y + h):
                for xx in range(x, x + w):
                    self.px(key, xx, yy)
        else:
            self.line(key, [(x, y), (x + w - 1, y), (x + w - 1, y + h - 1),
                            (x, y + h - 1), (x, y)])

    def ellipse(self, key: str, x: int, y: int, w: int, h: int, fill: bool = True) -> None:
        """Hard-edged ellipse in bbox x,y,w,h. Fill or 1px ring. Clips to canvas
        (out-of-bounds rects paint only the visible part, never IndexError)."""
        self._check_key(key)
        if w <= 0 or h <= 0:
            return
        cx, cy = x + w / 2.0, y + h / 2.0
        rx, ry = w / 2.0, h / 2.0
        inside = [[False] * self.w for _ in range(self.h)]
        for yy in range(y, y + h):
            if not 0 <= yy < self.h:
                continue
            for xx in range(x, x + w):
                if not 0 <= xx < self.w:
                    continue
                nx = (xx + 0.5 - cx) / rx if rx else 2.0
                ny = (yy + 0.5 - cy) / ry if ry else 2.0
                if nx * nx + ny * ny <= 1.0:
                    inside[yy][xx] = True
        if fill:
            for yy in range(y, y + h):
                if not 0 <= yy < self.h:
                    continue
                for xx in range(x, x + w):
                    if not 0 <= xx < self.w:
                        continue
                    if inside[yy][xx]:
                        self.px(key, xx, yy)
        else:
            for yy in range(y, y + h):
                if not 0 <= yy < self.h:
                    continue
                for xx in range(x, x + w):
                    if not 0 <= xx < self.w:
                        continue
                    if not inside[yy][xx]:
                        continue
                    edge = False
                    for nx_, ny_ in ((xx + 1, yy), (xx - 1, yy),
                                     (xx, yy + 1), (xx, yy - 1)):
                        if not self.in_bounds(nx_, ny_):
                            edge = True
                            break
                        nnx = (nx_ + 0.5 - cx) / rx if rx else 2.0
                        nny = (ny_ + 0.5 - cy) / ry if ry else 2.0
                        if nnx * nnx + nny * nny > 1.0:
                            edge = True
                            break
                    if edge:
                        self.px(key, xx, yy)

    def circle(self, key: str, cx: int, cy: int, r: int, fill: bool = True) -> None:
        """Pixel circle radius r around (cx, cy). Buckets rims are ellipses."""
        self.ellipse(key, cx - r, cy - r, 2 * r + 1, 2 * r + 1, fill=fill)

    def diamond(self, key: str, cx: int, cy: int, r: int, fill: bool = True) -> None:
        """Manhattan diamond (gems, sparkles, eyes at tiny sizes)."""
        self._check_key(key)
        if r < 0:
            return
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                if abs(xx - cx) + abs(yy - cy) <= r:
                    if fill:
                        self.px(key, xx, yy)
                    elif abs(xx - cx) + abs(yy - cy) == r:
                        self.px(key, xx, yy)

    def poly(self, key: str, pts: list[tuple[float, float]]) -> None:
        """Filled polygon (vertices inclusive). Rasterized via PIL, no AA."""
        self._check_key(key)
        from PIL import Image, ImageDraw
        img = Image.new("L", (self.w, self.h), 0)
        ImageDraw.Draw(img).polygon([(float(x), float(y)) for x, y in pts], fill=1)
        px = img.load()
        for yy in range(self.h):
            for xx in range(self.w):
                if px[xx, yy]:
                    self.px(key, xx, yy)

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
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if mode == "checker":
                    pick = key_a if (xx + yy) % 2 == 0 else key_b
                else:
                    pick = (key_a if _BAYER4[yy % 4][xx % 4] < 8 else key_b)
                self.px(pick, xx, yy)

    def flood(self, key: str, x: int, y: int) -> None:
        """Fill connected '.' region starting at x,y."""
        self._check_key(key)
        if self.get(x, y) != ".":
            return
        stack = [(x, y)]
        seen = set()
        while stack:
            cx_, cy_ = stack.pop()
            if (cx_, cy_) in seen or not self.in_bounds(cx_, cy_):
                continue
            seen.add((cx_, cy_))
            if self.grid[cy_][cx_] != ".":
                continue
            self.grid[cy_][cx_] = key
            stack.extend([(cx_ + 1, cy_), (cx_ - 1, cy_),
                          (cx_, cy_ + 1), (cx_, cy_ - 1)])

    # -- flips / regions -------------------------------------------------
    def flip_h(self) -> None:
        """Mirror left-right in place."""
        self.grid = [row[::-1] for row in self.grid]

    def flip_v(self) -> None:
        """Mirror top-bottom in place."""
        self.grid = self.grid[::-1]

    def copy_region(self, x: int, y: int, w: int, h: int) -> list[str]:
        """Copy a rectangle as text rows (clipped). For reuse across frames."""
        rows = []
        for yy in range(y, y + h):
            rows.append("".join(self.get(xx, yy) for xx in range(x, x + w)))
        return rows

    def paste_region(self, x: int, y: int, rows: list[str], mirror: bool = False) -> None:
        """Paste text rows. mirror flips them horizontally first."""
        if mirror:
            rows = [r[::-1] for r in rows]
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch == "_":
                    continue
                self._check_key(ch)
                self.px(ch, x + j * 0 + i, y + j)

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
            for j, ch in enumerate(r):
                if ch == "_":
                    continue
                self._check_key(ch)
                self.px(ch, x + j, y + i)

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
        if w > 16 or h > 16:
            raise SizeError(f"windows are <=16x16 (one feature), got {w}x{h}")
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
        keep = tuple(set(keep) | {self.ink})
        changed = 0
        for y in range(self.h):
            for x in range(self.w):
                k = self.grid[y][x]
                if k in (".",) or k in keep:
                    continue
                nbs = [self.grid[ny][nx] for nx, ny in
                       ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
                       if self.in_bounds(nx, ny) and self.grid[ny][nx] not in (".",)]
                if not nbs:
                    continue
                if k not in nbs and len(set(nbs)) == 1:
                    self.grid[y][x] = nbs[0]
                    changed += 1
        return changed

    # -- ink (call once, at end) -------------------------------------------
    def auto_ink(self) -> None:
        """1px ink ring around silhouette. Call ONCE at end, not per part.
        Per-part outlining = balloons-glued-together seams."""
        union = [[c != "." for c in row] for row in self.grid]
        for yy in range(self.h):
            for xx in range(self.w):
                if union[yy][xx]:
                    continue
                touch = False
                for nx_, ny_ in ((xx + 1, yy), (xx - 1, yy),
                                 (xx, yy + 1), (xx, yy - 1)):
                    if 0 <= nx_ < self.w and 0 <= ny_ < self.h and union[ny_][nx_]:
                        touch = True
                        break
                if touch:
                    self.grid[yy][xx] = self.ink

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
        cands: list[tuple[int, int, str]] = []
        for y in range(self.h):
            for x in range(self.w):
                if self.grid[y][x] != self.ink:
                    continue
                face = None
                for dx, dy in want:
                    if self.get(x + dx, y + dy) == ".":
                        face = (dx, dy)
                        break
                if face is None:
                    continue
                k = self.get(x - face[0], y - face[1])
                if k in (".", self.ink, "_") or k not in self.ramps:
                    continue
                deep = self.ramps[k]
                if deep in self.palette:
                    cands.append((x, y, deep))
        for x, y, deep in cands:
            self.grid[y][x] = deep
        kept = 0
        for x, y, deep in cands:
            if any(self.get(x + dx, y + dy) == deep
                   for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                kept += 1
            else:
                self.grid[y][x] = self.ink  # would strand a lone pixel — keep ink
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
