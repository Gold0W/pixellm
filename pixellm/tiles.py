"""Tiles + scenery: bitmask autotile, scene assembly, palette gate.

16-tile edge autotiling (N/E/S/W) plus the honest 47-blob set (gated
corners, concave notches included) for ONE terrain per set, hand-drawn
props pasted on top, scenes composited bigger than the 64px Canvas cap
(PIL-side, NEAREST only).

Mask bits: N=1, E=2, S=4, W=8. A bit is SET where the 4-neighbour in that
direction is the same blob ('.' and out-of-bounds both count as air).
Corner bits (NE=16 SE=32 SW=64 NW=128) count only when BOTH adjacent edges
are set — the 256 -> 47 collapse."""
from __future__ import annotations

from .errors import SpecError, UnknownKeyError, UnknownWindowError

N = 1
E = 2
S = 4
W = 8

# corner bits for the 47-blob (gated: a corner only matters when BOTH
# adjacent edges are set — that's the 256 -> 47 collapse). Bit values live
# above the 4 edge bits so edge masks stay 0-15 compatible.
NE = 16
SE = 32
SW = 64
NW = 128


def mask_at(solid, x: int, y: int) -> int:
    """4-bit edge mask at (x, y). solid(x, y) -> bool; out of bounds = air."""
    m = 0
    if solid(x, y - 1):
        m |= N
    if solid(x + 1, y):
        m |= E
    if solid(x, y + 1):
        m |= S
    if solid(x - 1, y):
        m |= W
    return m


def blob_to_masks(rows: list[str]) -> list[list[int]]:
    """Text map -> per-cell edge mask. '.' is air (gets -1); anything else
    is solid ground whose mask is computed against its own blob."""
    h = len(rows)
    w = max(len(r) for r in rows)
    grid = [r.ljust(w, ".") for r in rows]

    out = []
    for y in range(h):
        row = []
        for x in range(w):
            ch = grid[y][x]
            if ch == ".":
                row.append(-1)
                continue
            solid = lambda ax, ay, _ch=ch: (0 <= ax < w and 0 <= ay < h
                                            and grid[ay][ax] == _ch)
            row.append(mask_at(solid, x, y))
        out.append(row)
    return out


def mask47(solid8, x: int, y: int) -> int:
    """8-neighbourhood blob index 0..46. solid8(dx, dy) -> bool over the 8
    offsets around (x, y); out of bounds = air. Corners are gated: NE counts
    only when N and E are both solid (same for SE/SW/NW) — the 256 -> 47
    collapse (RedBlobGames autotile). Index order is canonical edge-major,
    so exporters can map it 1:1 to a 47-tile sheet."""
    e = {'N': solid8(0, -1), 'E': solid8(1, 0),
         'S': solid8(0, 1), 'W': solid8(-1, 0)}
    c = {'NE': solid8(1, -1) and e['N'] and e['E'],
         'SE': solid8(1, 1) and e['S'] and e['E'],
         'SW': solid8(-1, 1) and e['S'] and e['W'],
         'NW': solid8(-1, -1) and e['N'] and e['W']}
    return _BLOB47_INDEX[(e['N'], e['E'], e['S'], e['W'],
                         c['NE'], c['SE'], c['SW'], c['NW'])]


def _blob47_combos() -> list[tuple]:
    """Every valid (edges, gated-corners) combo in canonical edge-major
    order. The single source of truth for blob-47 indices: position in
    this list IS the tile/variant index (0..46)."""
    out = []
    for n in (False, True):
        for e in (False, True):
            for s in (False, True):
                for w in (False, True):
                    corners = []
                    if n and e:
                        corners.append('NE')
                    if s and e:
                        corners.append('SE')
                    if s and w:
                        corners.append('SW')
                    if n and w:
                        corners.append('NW')
                    for bits in range(1 << len(corners)):
                        key = [n, e, s, w, False, False, False, False]
                        for j, cn in enumerate(corners):
                            on = bool(bits & (1 << j))
                            key[4 + ('NESESWNW'.index(cn) // 2)] = on
                        out.append(tuple(key))
    assert len(out) == 47, f"blob set must be 47, got {len(out)}"
    return out


_BLOB47_KEYS = _blob47_combos()
_BLOB47_INDEX = {k: i for i, k in enumerate(_BLOB47_KEYS)}


def _build_blob47_table() -> dict[tuple, int]:
    """Enumerate every valid (edges, gated-corners) combo in fixed order."""
    return dict(_BLOB47_INDEX)


def blob_to_masks47(rows: list[str]) -> list[list[int]]:
    """Text map -> per-cell 47-blob index. '.' is air (gets -1). Mirrors
    blob_to_masks; use for exporters and for the seam test below."""
    h = len(rows)
    w = max(len(r) for r in rows)
    grid = [r.ljust(w, ".") for r in rows]

    out = []
    for y in range(h):
        row = []
        for x in range(w):
            ch = grid[y][x]
            if ch == ".":
                row.append(-1)
                continue
            solid = lambda dx, dy, _ch=ch: (0 <= x + dx < w
                                            and 0 <= y + dy < h
                                            and grid[y + dy][x + dx] == _ch)
            row.append(mask47(solid, x, y))
        out.append(row)
    return out


def seam_test(map_rows: list[str]) -> list[str]:
    """Seam stress test for a char map (Spritefy protocol, automated half):
    long straight boundaries, 1-cell islands, narrow 1-wide corridors, holes
    (air fully enclosed by one blob), inner corners, and diagonal-only
    notches (touching solid only diagonally — needs the full 47, unrenderable
    with a 16-tile set). Returns findings with coords; empty = stress passed.
    Art judgment (repetition frequency, contrast boost pass) stays manual."""
    h = len(map_rows)
    w = max(len(r) for r in map_rows)
    grid = [r.ljust(w, ".") for r in map_rows]
    found: list[str] = []

    def blob_at(x: int, y: int) -> str | None:
        if 0 <= x < w and 0 <= y < h and grid[y][x] != ".":
            return grid[y][x]
        return None

    # 1-cell islands: solid with no solid 4-neighbour of the same blob
    for y in range(h):
        for x in range(w):
            ch = blob_at(x, y)
            if ch is None:
                continue
            if not any(blob_at(nx, ny) == ch
                       for nx, ny in ((x + 1, y), (x - 1, y),
                                     (x, y + 1), (x, y - 1))):
                found.append(f"1-cell island {ch!r} at ({x},{y}) — "
                             "needs a standalone tile, breaks repetition")

    # holes: air whose 4-neighbours are all one solid blob
    for y in range(h):
        for x in range(w):
            if grid[y][x] != ".":
                continue
            nbs = [blob_at(nx, ny) for nx, ny in
                   ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))]
            if (all(n == nbs[0] and n is not None for n in nbs)):
                found.append(f"hole in {nbs[0]!r} at ({x},{y}) — "
                             "needs an inner-corner ring")

    # long straight boundaries: same-blob runs >=6 along one row/col edge
    for y in range(h):
        x = 0
        while x < w:
            ch = blob_at(x, y)
            if ch is None:
                x += 1
                continue
            x0 = x
            while x < w and blob_at(x, y) == ch:
                x += 1
            if x - x0 >= 6:
                found.append(f"straight run {ch!r} x{x0}-{x - 1} at y{y} "
                             f"({x - x0} cells) — repetition will show, "
                             "vary with detail tiles")
    for x in range(w):
        y = 0
        while y < h:
            ch = blob_at(x, y)
            if ch is None:
                y += 1
                continue
            y0 = y
            while y < h and blob_at(x, y) == ch:
                y += 1
            if y - y0 >= 6:
                found.append(f"straight run {ch!r} y{y0}-{y - 1} at x{x} "
                             f"({y - y0} cells) — repetition will show")

    # narrow 1-wide corridors: solid columns/rows 1 cell wide, >=3 long
    masks = blob_to_masks(map_rows)
    for y in range(h):
        for x in range(w):
            if masks[y][x] == -1:
                continue
            m = masks[y][x]
            vertical_open = bool(m & N) and bool(m & S) and not (m & (E | W))
            horizontal_open = bool(m & E) and bool(m & W) and not (m & (N | S))
            run = 1
            if vertical_open:
                yy = y + 1
                while yy < h and masks[yy][x] != -1:
                    mm = masks[yy][x]
                    if not (bool(mm & N) and bool(mm & S)
                             and not (mm & (E | W))):
                        break
                    run += 1
                    yy += 1
                if run >= 3:
                    found.append(f"1-wide vertical corridor at x{x} "
                                 f"y{y}-{yy - 1} — check wall thickness reads")
            if horizontal_open:
                xx = x + 1
                while xx < w and masks[y][xx] != -1:
                    mm = masks[y][xx]
                    if not (bool(mm & E) and bool(mm & W)
                             and not (mm & (N | S))):
                        break
                    run += 1
                    xx += 1
                if run - (1 if vertical_open else 0) >= 3 or (
                        not vertical_open and run >= 3):
                    found.append(f"1-wide horizontal corridor at y{y} "
                                 f"x{x}-{xx - 1} — check wall thickness reads")

    # diagonal-only notches: solid touching same blob only diagonally
    for y in range(h):
        for x in range(w):
            ch = blob_at(x, y)
            if ch is None:
                continue
            orthogonal = any(blob_at(nx, ny) == ch
                             for nx, ny in ((x + 1, y), (x - 1, y),
                                            (x, y + 1), (x, y - 1)))
            diagonal = any(blob_at(nx, ny) == ch
                           for nx, ny in ((x + 1, y - 1), (x + 1, y + 1),
                                         (x - 1, y + 1), (x - 1, y - 1)))
            if diagonal and not orthogonal:
                # only report once per notch (report the higher cell)
                if not any(blob_at(nx, y - 1) == ch and (
                        blob_at(nx + 1, y) == ch or blob_at(nx - 1, y) == ch)
                        for nx in (x,)):
                    found.append(f"diagonal-only notch {ch!r} at ({x},{y}) — "
                                 "needs the full 47-tile set, unrenderable "
                                 "with 16 tiles")
    return found


def grass_set(palette: dict, fill: str = "t", edge: str = "T",
              dark: str = "c", tuft: str | None = "T",
              size: int = 16) -> "dict[int, Canvas]":
    """16-tile ground set. fill = mown base, edge = cut rim, dark = rim's
    outer row (2px rim reads as bank, not outline). tuft = optional 2px
    grass blades at deterministic mask-derived spots (variety without noise).
    Pass tuft=None for trodden variants (paths, clearings).

    Every tile validates clean on its own: rim runs connect, tufts sit fully
    inside fill, ink ring comes from auto_ink and is skipped by the checker.
    """
    from .canvas import Canvas
    for k in (fill, edge, dark):
        if k not in palette:
            raise UnknownKeyError(f"palette has no key {k!r}")
    if tuft is not None and tuft not in palette:
        raise UnknownKeyError(f"palette has no key {tuft!r}")
    ramps = {fill: fill, edge: edge, dark: dark, "o": "o"}
    if tuft is not None:
        ramps[tuft] = tuft
    tiles: dict[int, Canvas] = {}
    for mask in range(16):
        c = Canvas(size, size, palette, ramps)
        c.rect(fill, 0, 0, size, size)
        open_n = not mask & N
        open_e = not mask & E
        open_s = not mask & S
        open_w = not mask & W
        if open_n:
            for x in range(size):
                c.px(dark, x, 0)
                c.px(edge, x, 1)
        if open_s:
            for x in range(size):
                c.px(edge, x, size - 2)
                c.px(dark, x, size - 1)
        if open_w:
            for y in range(size):
                c.px(dark, 0, y)
                c.px(edge, 1, y)
        if open_e:
            for y in range(size):
                c.px(dark, size - 1, y)
                c.px(edge, size - 2, y)
        # mitered corners only where BOTH adjacent sides are open
        if open_n and open_w:
            c.px(edge, 1, 1)
        if open_n and open_e:
            c.px(edge, size - 2, 1)
        if open_s and open_w:
            c.px(edge, 1, size - 2)
        if open_s and open_e:
            c.px(edge, size - 2, size - 2)
        if tuft is not None:
            for sx, sy in (((mask * 5 + 3) % (size - 4) + 2, 4),
                            ((mask * 11 + 7) % (size - 4) + 2, 10)):
                if c.get(sx, sy) == fill and c.get(sx, sy + 1) == fill:
                    c.px(tuft, sx, sy)
                    c.px(tuft, sx, sy + 1)
        c.auto_ink()
        tiles[mask] = c
    return tiles


def _carve_notch(c, corner: str, size: int) -> None:
    """Carve a diagonal bite (transparent stair, x+y<=2) into one corner
    for gated-absent combos: both adjacent edges are solid but the diagonal
    is air, so the blob genuinely does not reach that corner. auto_ink()
    (called after) rings the bite with an inner outline — the concave
    notch a 16-tile set cannot draw and must not fake."""
    for y in range(size):
        for x in range(size):
            if corner == "NW" and x + y <= 2:
                c.px(".", x, y)
            elif corner == "NE" and (size - 1 - x) + y <= 2:
                c.px(".", x, y)
            elif corner == "SW" and x + (size - 1 - y) <= 2:
                c.px(".", x, y)
            elif corner == "SE" and (size - 1 - x) + (size - 1 - y) <= 2:
                c.px(".", x, y)


def grass47_set(palette: dict, fill: str = "t", edge: str = "T",
                dark: str = "c", tuft: str | None = "T",
                size: int = 16) -> "dict[int, Canvas]":
    """47-tile ground set: the honest blob. Same visual language as
    grass_set (2px rims, mitered convex corners, deterministic tufts),
    plus concave inner-corner notches (transparent stair + ink ring) for
    gated-absent combos — diagonal-only notches a 16-tile set cannot draw.
    Keyed by 47-index in _BLOB47_KEYS order; assemble with assemble47().
    Every tile validates clean on its own (notch ink rings are connected
    runs, never lone pixels)."""
    from .canvas import Canvas
    for k in (fill, edge, dark):
        if k not in palette:
            raise UnknownKeyError(f"palette has no key {k!r}")
    if tuft is not None and tuft not in palette:
        raise UnknownKeyError(f"palette has no key {tuft!r}")
    ramps = {fill: fill, edge: edge, dark: dark, "o": "o"}
    if tuft is not None:
        ramps[tuft] = tuft
    tiles: dict[int, Canvas] = {}
    for idx, (n, e, s, w, ne, se, sw, nw) in enumerate(_BLOB47_KEYS):
        c = Canvas(size, size, palette, ramps)
        c.rect(fill, 0, 0, size, size)
        open_n, open_e, open_s, open_w = not n, not e, not s, not w
        if open_n:
            for x in range(size):
                c.px(dark, x, 0)
                c.px(edge, x, 1)
        if open_s:
            for x in range(size):
                c.px(edge, x, size - 2)
                c.px(dark, x, size - 1)
        if open_w:
            for y in range(size):
                c.px(dark, 0, y)
                c.px(edge, 1, y)
        if open_e:
            for y in range(size):
                c.px(dark, size - 1, y)
                c.px(edge, size - 2, y)
        # mitered convex corners only where BOTH adjacent sides are open
        if open_n and open_w:
            c.px(edge, 1, 1)
        if open_n and open_e:
            c.px(edge, size - 2, 1)
        if open_s and open_w:
            c.px(edge, 1, size - 2)
        if open_s and open_e:
            c.px(edge, size - 2, size - 2)
        # concave notches: both edges solid but the diagonal is air.
        # (gated-present corners need nothing: the mass wraps the corner.)
        if n and e and not ne:
            _carve_notch(c, "NE", size)
        if s and e and not se:
            _carve_notch(c, "SE", size)
        if s and w and not sw:
            _carve_notch(c, "SW", size)
        if n and w and not nw:
            _carve_notch(c, "NW", size)
        if tuft is not None:
            for sx, sy in (((idx * 5 + 3) % (size - 4) + 2, 4),
                            ((idx * 11 + 7) % (size - 4) + 2, 10)):
                if c.get(sx, sy) == fill and c.get(sx, sy + 1) == fill:
                    c.px(tuft, sx, sy)
                    c.px(tuft, sx, sy + 1)
        c.auto_ink()
        tiles[idx] = c
    return tiles


def stone_set(palette: dict, fill: str = "m", edge: str = "M",
              dark: str = "c", crack: str | None = "c",
              size: int = 16) -> "dict[int, Canvas]":
    """16-tile cut-stone set. fill = slab face, edge = joint shadow, dark =
    outer mortar row (2px joints read as set stone, not outline). crack =
    optional 2px pocks at deterministic mask-derived spots (variety without
    noise — the stone answer to grass tufts). Pass crack=None for clean
    flagstones. Every tile validates clean on its own."""

    from .canvas import Canvas
    for k in (fill, edge, dark):
        if k not in palette:
            raise UnknownKeyError(f"palette has no key {k!r}")
    if crack is not None and crack not in palette:
        raise UnknownKeyError(f"palette has no key {crack!r}")
    ramps = {fill: fill, edge: edge, dark: dark, "o": "o"}
    if crack is not None:
        ramps[crack] = crack
    tiles: dict[int, Canvas] = {}
    for mask in range(16):
        c = Canvas(size, size, palette, ramps)
        c.rect(fill, 0, 0, size, size)
        open_n = not mask & N
        open_e = not mask & E
        open_s = not mask & S
        open_w = not mask & W
        if open_n:
            for x in range(size):
                c.px(dark, x, 0)
                c.px(edge, x, 1)
        if open_s:
            for x in range(size):
                c.px(edge, x, size - 2)
                c.px(dark, x, size - 1)
        if open_w:
            for y in range(size):
                c.px(dark, 0, y)
                c.px(edge, 1, y)
        if open_e:
            for y in range(size):
                c.px(dark, size - 1, y)
                c.px(edge, size - 2, y)
        if open_n and open_w:
            c.px(edge, 1, 1)
        if open_n and open_e:
            c.px(edge, size - 2, 1)
        if open_s and open_w:
            c.px(edge, 1, size - 2)
        if open_s and open_e:
            c.px(edge, size - 2, size - 2)
        if crack is not None:
            for sx, sy in (((mask * 7 + 5) % (size - 4) + 2, 6),
                            ((mask * 13 + 2) % (size - 4) + 2, 11)):
                if c.get(sx, sy) == fill and c.get(sx + 1, sy) == fill:
                    c.px(crack, sx, sy)
                    c.px(crack, sx + 1, sy)
        c.auto_ink()
        tiles[mask] = c
    return tiles


def stone47_set(palette: dict, fill: str = "m", edge: str = "M",
                dark: str = "c", crack: str | None = "c",
                size: int = 16) -> "dict[int, Canvas]":
    """47-tile cut-stone set: the honest blob. Same visual language as
    stone_set (2px mortar joints, mitered convex corners, deterministic
    cracks), plus concave inner-corner notches (transparent stair +
    ink ring) for gated-absent combos. Keyed by 47-index in _BLOB47_KEYS
    order; assemble with assemble47(). Every tile validates clean on its
    own (notch ink rings are connected runs, never lone pixels)."""
    from .canvas import Canvas
    for k in (fill, edge, dark):
        if k not in palette:
            raise UnknownKeyError(f"palette has no key {k!r}")
    if crack is not None and crack not in palette:
        raise UnknownKeyError(f"palette has no key {crack!r}")
    ramps = {fill: fill, edge: edge, dark: dark, "o": "o"}
    if crack is not None:
        ramps[crack] = crack
    tiles: dict[int, Canvas] = {}
    for idx, (n, e, s, w, ne, se, sw, nw) in enumerate(_BLOB47_KEYS):
        c = Canvas(size, size, palette, ramps)
        c.rect(fill, 0, 0, size, size)
        open_n, open_e, open_s, open_w = not n, not e, not s, not w
        if open_n:
            for x in range(size):
                c.px(dark, x, 0)
                c.px(edge, x, 1)
        if open_s:
            for x in range(size):
                c.px(edge, x, size - 2)
                c.px(dark, x, size - 1)
        if open_w:
            for y in range(size):
                c.px(dark, 0, y)
                c.px(edge, 1, y)
        if open_e:
            for y in range(size):
                c.px(dark, size - 1, y)
                c.px(edge, size - 2, y)
        if open_n and open_w:
            c.px(edge, 1, 1)
        if open_n and open_e:
            c.px(edge, size - 2, 1)
        if open_s and open_w:
            c.px(edge, 1, size - 2)
        if open_s and open_e:
            c.px(edge, size - 2, size - 2)
        if n and e and not ne:
            _carve_notch(c, "NE", size)
        if s and e and not se:
            _carve_notch(c, "SE", size)
        if s and w and not sw:
            _carve_notch(c, "SW", size)
        if n and w and not nw:
            _carve_notch(c, "NW", size)
        if crack is not None:
            for sx, sy in (((idx * 7 + 5) % (size - 4) + 2, 6),
                            ((idx * 13 + 2) % (size - 4) + 2, 11)):
                if c.get(sx, sy) == fill and c.get(sx + 1, sy) == fill:
                    c.px(crack, sx, sy)
                    c.px(crack, sx + 1, sy)
        c.auto_ink()
        tiles[idx] = c
    return tiles


def assemble(map_rows: list[str],
             tilesets: "dict[str, dict[int, Canvas]]"):
    """Blit a char map to a PIL image. Each char names a tileset; each cell
    picks its tile from the per-blob edge mask. Unknown chars (other than
    '.') are hard errors, not silent gaps. Returns (image, used_keys)."""
    from PIL import Image
    from .export import _base
    h = len(map_rows)
    w = max(len(r) for r in map_rows)
    grid = [r.ljust(w, ".") for r in map_rows]
    size = None
    for ts in tilesets.values():
        for t in ts.values():
            size = t.w
            break
        if size is not None:
            break
    if size is None:
        raise SpecError("need at least one tile to learn the tile size")
    out = Image.new("RGBA", (w * size, h * size), (0, 0, 0, 0))
    used: set[str] = set()
    for y in range(h):
        for x in range(w):
            ch = grid[y][x]
            if ch == ".":
                continue
            ts = tilesets.get(ch)
            if ts is None:
                raise SpecError(f"map char {ch!r} at ({x},{y}) has no tileset")
            m = mask_at(lambda ax, ay: (0 <= ax < w and 0 <= ay < h
                                        and grid[ay][ax] == ch), x, y)
            if m not in ts:
                raise UnknownKeyError(f"tileset {ch!r} missing mask {m} (needs 0-15)")
            tile = ts[m]
            out.alpha_composite(_base(tile), (x * size, y * size))
            used.update(k for r in tile.rows() for k in r if k != ".")
    return out, used


def assemble47(map_rows: list[str],
               tilesets: "dict[str, dict[int, Canvas]]"):
    """Blit a char map with 47-blob tilesets (see grass47_set). Each cell
    picks its tile from the per-blob 47-index, so diagonal-only notches get
    real concave tiles instead of faked 16-tile corners. Unknown chars
    (other than '.') are hard errors, not silent gaps. Returns (image,
    used_keys)."""
    from PIL import Image
    from .export import _base
    h = len(map_rows)
    w = max(len(r) for r in map_rows)
    grid = [r.ljust(w, ".") for r in map_rows]
    size = None
    for ts in tilesets.values():
        for t in ts.values():
            size = t.w
            break
        if size is not None:
            break
    if size is None:
        raise SpecError("need at least one tile to learn the tile size")
    out = Image.new("RGBA", (w * size, h * size), (0, 0, 0, 0))
    used: set[str] = set()
    for y in range(h):
        for x in range(w):
            ch = grid[y][x]
            if ch == ".":
                continue
            ts = tilesets.get(ch)
            if ts is None:
                raise SpecError(f"map char {ch!r} at ({x},{y}) has no tileset")
            solid = lambda dx, dy, _ch=ch: (0 <= x + dx < w
                                            and 0 <= y + dy < h
                                            and grid[y + dy][x + dx] == _ch)
            m = mask47(solid, x, y)
            if m not in ts:
                raise UnknownKeyError(f"tileset {ch!r} missing index {m} (needs 0-46)")
            tile = ts[m]
            out.alpha_composite(_base(tile), (x * size, y * size))
            used.update(k for r in tile.rows() for k in r if k != ".")
    return out, used


def place(base_img, sprite, x: int, y: int):
    """Paste a 1x sprite Canvas onto a scene image (clipped). In place."""
    from .export import _base
    base_img.alpha_composite(_base(sprite), (x, y))
    return base_img


def scene_palette_check(used_keys: set[str], palette: dict,
                        budget: int = 16) -> list[str]:
    """Palette-budget gate for assembled scenes. Returns warnings (possibly
    empty); mirrors validator language so one fixer loop covers both."""
    warns = []
    unknown = sorted(k for k in used_keys if k not in palette)
    if unknown:
        warns.append(f"scene uses undefined keys {unknown}")
    if len(used_keys) > budget:
        warns.append(f"scene palette budget: {len(used_keys)} used > {budget} "
                     f"({sorted(used_keys)})")
    return warns
