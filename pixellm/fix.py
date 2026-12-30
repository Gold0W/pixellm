"""Autofix: safe, reviewable repairs for validator warnings.

check() never mutates anything. fix() applies ONLY repairs that cannot
change intent, and reports everything it did:

- despeckle strays (Canvas.despeckle: a pixel matching none of its
  same-key 4-neighbours becomes the majority neighbour; eyes/glints kept)
- fill 1px interior holes ('.' fully enclosed by one non-ink key)
- aggressive=True ALSO absorbs isolated pixels into the majority neighbour
  (ties broken deterministically), except a documented keep-list:
  'o' (ink outlines/eyes), 'w' (glints), 'R' (accent marks: goblin eyes,
  berries, gems). Those always need a human.

Never touched: palette budget (only suggested via suggest_merges),
symmetry, bands, widths, saturation — those are design decisions.
fix() snapshots first, so every run is one undo() away from the original.
Returns {"fixed": {kind: count}, "remaining": [warnings],
         "suggested_merges": [(from_key, to_key, rgb_dist), ...]}.
"""
from __future__ import annotations

from .style import budget_for_size


KEEP = ("o", "w", "R")


MERGE_FLOOR = 50.0
"""Default rgb-distance ceiling for merge suggestions. Measured on goldens:
legit near-dupes sit <50 (HERO duplicate hexes at 0.0, closest distinct
pairs ~31); the absurd f→y suggestion sat at 82.8. Pairs at or above the
floor are never suggested — drop a key instead."""


def suggest_merges(canvas, over_by: int = 1,
                   min_dist: float = MERGE_FLOOR) -> list[tuple[str, str, float]]:
    """Pair the least-used colors with their nearest RGB neighbour.
    Pure suggestion — nothing is rewired. Human picks, then repaints.
    min_dist ceiling: neighbours at/above it are never suggested."""
    import math
    joined = "".join(canvas.rows())
    counts: dict[str, int] = {ch: joined.count(ch) for ch in set(joined)
                              if ch != "."}
    cands = sorted((k for k in counts if k != canvas.ink),
                   key=lambda k: (counts[k], k))
    pal = canvas.palette

    def rgb(k: str) -> tuple[float, float, float]:
        h = pal[k].lstrip("#")
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)

    out = []
    for k in cands[:max(0, over_by)]:
        best, best_d = None, float("inf")
        krgb = rgb(k)
        for j in counts:
            if j == k or j == canvas.ink or j not in pal:
                continue
            d = math.dist(krgb, rgb(j))
            if (d, j) < (best_d, best or ""):
                best, best_d = j, d
        if best is not None and best_d < min_dist:
            out.append((k, best, round(best_d, 1)))
    return out


def _majority_neighbour(rows, w: int, h: int, x: int, y: int,
                        keep: tuple[str, ...]) -> str | None:
    """Most common non-transparent 4-neighbour (deterministic tiebreak).
    Returns None when there is no painted neighbour to join."""
    from collections import Counter
    nbs = [rows[ny][nx] for nx, ny in ((x + 1, y), (x - 1, y),
                                       (x, y + 1), (x, y - 1))
           if 0 <= nx < w and 0 <= ny < h and rows[ny][nx] not in (".", *keep)]
    if not nbs:
        return None
    counts = Counter(nbs)
    top = max(counts.values())
    return sorted(k for k, v in counts.items() if v == top)[0]


def fix(canvas, aggressive: bool = False, keeps=None, house=None,
        dry_run: bool = False) -> dict:
    """Apply safe repairs in place (snapshot first for one-undo revert).

    keeps: keys never absorbed/erased (default KEEP = o/w/R). Pass extra
    keeps for runes/embers/sparks so --aggressive stops eating effects.
    house: house name/dict/None, passed to the final check() so shared-cast
    unused lists read as NOTE.
    dry_run: preview only — compute the report, then revert the grid AND the
    history entry, so the canvas is bit-identical (nothing applied, nothing
    saved by callers that respect the flag)."""
    from .validate import check, _bitrows, _occ_rows
    keep_set = tuple(set(keeps if keeps is not None else KEEP) | {canvas.ink})
    canvas.snapshot("autofix")
    fixed: dict[str, int] = {}

    n = canvas.despeckle(keep=keep_set)
    if n:
        fixed["despeckled"] = n

    # fill 1px interior holes: '.' fully enclosed by one non-ink key
    # (row bitmasks: same rule as check()'s interior_hole finding)
    holes = 0
    w_, h_ = canvas.w, canvas.h
    if w_ >= 3 and h_ >= 3:
        rows = canvas.rows()
        chars = set("".join(rows)) | {canvas.ink}
        masks = _bitrows(rows, w_, chars)
        occ = _occ_rows(rows, w_, chars)
        full = (1 << w_) - 1
        air = [full ^ m for m in occ]
        edge_clear = full & ~1 & ~(1 << (w_ - 1))
        for k in sorted(chars - {".", canvas.ink}):
            mk = masks[k]
            for y in range(1, h_ - 1):
                same = mk[y]
                if not same:
                    continue
                hb = ((same << 1) & (same >> 1) & mk[y - 1] & mk[y + 1]
                      & air[y] & edge_clear)
                if not hb:
                    continue
                row = canvas.grid[y]
                while hb:
                    low = hb & -hb
                    row[low.bit_length() - 1] = k
                    holes += 1
                    hb ^= low
    if holes:
        fixed["holes_filled"] = holes

    absorbed = erased = 0
    if aggressive:
        rows = canvas.rows()
        for y in range(canvas.h):
            for x in range(canvas.w):
                k = rows[y][x]
                if k in (".", *keep_set):
                    continue
                same = any(0 <= nx < canvas.w and 0 <= ny < canvas.h
                           and rows[ny][nx] == k
                           for nx, ny in ((x + 1, y), (x - 1, y),
                                          (x, y + 1), (x, y - 1)))
                if same:
                    continue
                target = _majority_neighbour(rows, canvas.w, canvas.h, x, y, keep_set)
                if target is None:
                    canvas.grid[y][x] = "."
                    erased += 1
                else:
                    canvas.grid[y][x] = target
                    absorbed += 1
    if absorbed:
        fixed["absorbed_strays"] = absorbed
    if erased:
        fixed["erased_floaters"] = erased

    v = check(canvas, house=house)
    suggested = []
    over = len(v.colors_used) - budget_for_size(canvas.w, canvas.h)
    if over > 0:
        suggested = suggest_merges(canvas, over)
    report = {"fixed": fixed, "remaining": v.warnings,
              "suggested_merges": suggested}
    if dry_run:
        canvas.undo()  # revert grid AND pop the snapshot: zero trace
    return report
