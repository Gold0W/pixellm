"""Validator: guardrails that warn in both directions (too noisy AND too flat).

check() never destroys anything; ok=False only for hard breaks
(ragged grid, unknown keys, empty canvas, over budget). Everything else is a
finding with a fix hint. Numbers inside the guardrails don't make a sprite
good — the critique sheet (export.critique_sheet) does that.

Machine-readable findings
-------------------------
Every finding is a dict in ``Validation.issues`` (and ``pixellm.issues``)::

    {"code": "isolated_pixel",     # stable identifier, snake_case
     "severity": "warn",           # "error" | "warn" | "note"
     "message": "...",             # human sentence (same text as warnings)
     "at": [x, y],                 # optional pixel coords
     "data": {...},                # optional measurements
     "fix": "..."}                 # optional suggested action

Severity meaning:
- error: the file cannot be judged (ragged, unknown key, empty, over budget)
- warn:  probable defect in the art (interior strays, holes, banding, clutter)
- note:  informational; may be deliberate (rim-light singles, mirror, unused
         shared-cast keys)
"""
from __future__ import annotations

import colorsys
import json
from dataclasses import dataclass, field

SEVERITIES = ("error", "warn", "note")

#: Every issue code this library emits, with its typical severity and meaning.
#: (A code can carry a different severity per finding: isolated_pixel is
#: "note" on the rim, "warn" in the interior.)
ISSUE_CODES: dict[str, str] = {
    "ragged_row": "error: grid row width differs from the first row",
    "underscore_leak": "error: '_' left in the grid (keep-marker only valid in block() input)",
    "undefined_key": "error: pixel uses a key not in the palette",
    "over_budget": "error: more colors used than the size budget allows",
    "empty_canvas": "error: no painted pixels",
    "unused_palette": "warn: palette key never used in the grid",
    "unused_palette_cast": "note: unused shared-cast house key (expected per sprite)",
    "isolated_pixel": "warn (interior) / note (rim): single pixel with no same-key 4-neighbour",
    "interior_hole": "warn: transparent pixel enclosed by one non-ink key",
    "flat_h": "warn: share of ruler-straight 6px+ horizontal boundaries above 0.38",
    "fragmentation": "warn: one color split into >10 clusters of >=3px",
    "banding": "warn: unbroken diagonal boundary between the same key pair, >=6px",
    "mirror_note": "note: silhouette asymmetry (fine for props/poses)",
    "ink_ratio": "warn: interior ink share above 0.35 (>16px sprites)",
    "dark_ratio": "warn: share of near-black pixels above 0.40 (muddy)",
    "saturation": "warn: pixel-weighted hue saturation above 0.70",
    "mud_band": "warn: several dark materials in the waist band",
    "too_narrow": "warn: figure under 10px wide for its height (>=20px tall)",
    "too_wide": "warn: figure over 26px wide (>=20px tall)",
    "outline_departure": "warn (review): silhouette pixel neither ink nor a ramp deep tone",
    "off_house": "warn (review): used color far from the active house palette",
    "drift": "note (review): ground line or pivot moves across reference frames",
    "overlap_unseparated": "warn (overlap_audit): front layer meets a back layer with no ink/shade line, cast or value step",
    "layer_hidden": "warn (overlap_audit): layer completely covered by the layers drawn after it (wrong order)",
}


def issue(code: str, severity: str, message: str,
          at: tuple[int, int] | None = None,
          data: dict | None = None, fix: str | None = None) -> dict:
    """Build one structured finding dict (JSON-serializable, stable schema)."""
    if severity not in SEVERITIES:
        raise ValueError(f"severity must be one of {SEVERITIES}, got {severity!r}")
    out: dict = {"code": code, "severity": severity, "message": message}
    if at is not None:
        out["at"] = [int(at[0]), int(at[1])]
    if data is not None:
        out["data"] = data
    if fix is not None:
        out["fix"] = fix
    return out


@dataclass
class Validation:
    ok: bool
    warnings: list[str] = field(default_factory=list)
    colors_used: list[str] = field(default_factory=list)
    width: int = 0
    height: int = 0
    bbox: tuple[int, int, int, int] | None = None
    fingerprint: dict = field(default_factory=dict)
    hints: list[str] = field(default_factory=list)
    issues: list[dict] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        """Findings per severity: {'error': n, 'warn': n, 'note': n}."""
        return {s: sum(1 for i in self.issues if i["severity"] == s)
                for s in SEVERITIES}

    def by_code(self, code: str) -> list[dict]:
        """All findings with this code, in report order."""
        return [i for i in self.issues if i["code"] == code]

    def to_json(self) -> str:
        return json.dumps({
            "ok": self.ok,
            "counts": self.counts(),
            "issues": self.issues,
            "warnings": self.warnings,
            "hints": self.hints,
            "colors_used": self.colors_used,
            "size": [self.width, self.height],
            "bbox": self.bbox,
            "fingerprint": self.fingerprint,
        }, indent=1)


def _bitrows(rows: list[str], w: int, chars: set[str]) -> dict[str, list[int]]:
    """Per-char row bitmasks: bit x of out[c][y] is set where rows[y][x] == c.

    One int per row per char (str.translate + int(binary, 2) keep the heavy
    lifting in C); bitwise ops then replace per-pixel Python loops.
    """
    norm = [r if len(r) == w else r[:w].ljust(w, ".") for r in rows]
    out: dict[str, list[int]] = {}
    for c in chars:
        trans = str.maketrans({ch: ("1" if ch == c else "0") for ch in chars})
        out[c] = [int(r.translate(trans)[::-1], 2) for r in norm]
    return out


def _occ_rows(rows: list[str], w: int, chars: set[str]) -> list[int]:
    """Row bitmasks of painted cells (any char except '.')."""
    trans = str.maketrans({ch: ("0" if ch == "." else "1") for ch in chars})
    return [int((r if len(r) == w else r[:w].ljust(w, ".")).translate(trans)[::-1], 2)
            for r in rows]


def _mirror(occ: list[int], bbox: tuple[int, int, int, int]) -> float:
    """Share of silhouette pixels with no mirror partner about the bbox centre.

    occ = per-row silhouette bitmasks; mirroring inside the bbox span is a
    bit-reversal per row, lone pixels are a masked popcount.
    """
    x0, _, x1, _ = bbox
    width = x1 - x0 + 1
    if width <= 0:
        return 0.0
    span = (1 << width) - 1
    total = lone = 0
    for m in occ:
        sub = (m >> x0) & span
        if not sub:
            continue
        total += sub.bit_count()
        rev = int(format(sub, f"0{width}b")[::-1], 2)
        lone += (sub & ~rev).bit_count()
    return (lone / total) if total else 0.0


def _band_widths(occ: list[int], bbox: tuple[int, int, int, int]) -> dict:
    """Width profile: head / shoulders-hands / feet bands (raw px + ratios)."""
    x0, y0, x1, y1 = bbox
    H = y1 - y0 + 1
    span = (1 << (x1 - x0 + 1)) - 1
    widths = [((occ[y] >> x0) & span).bit_count() for y in range(len(occ))]

    def band(f0: float, f1: float) -> int:
        lo = y0 + int(H * f0)
        hi = min(y0 + int(H * f1), y1)
        return max(widths[lo:hi + 1], default=0)

    head = band(0.05, 0.35)
    shoulder = band(0.35, 0.60)
    feet = band(0.85, 1.0)
    mx = max(head, shoulder, feet, 1)
    return {"head_w": head, "shoulder_w": shoulder, "feet_w": feet,
            "head_ratio": round(head / mx, 2),
            "shoulder_ratio": round(shoulder / mx, 2),
            "feet_ratio": round(feet / mx, 2)}


def _cluster_sizes(masks: dict[str, list[int]], keys,
                   h: int) -> dict[str, list[int]]:
    """4-connected same-key cluster sizes: {key: [size, ...]}.

    Bitmask flood fill: a component grows horizontally by run expansion
    (bit shifts within the row's remaining mask) and pushes its frontier to
    the rows above/below. Same clusters as a per-cell BFS, without per-cell
    Python work. Component order matches a row-major seed scan.
    """
    out: dict[str, list[int]] = {}
    for k in keys:
        rem = list(masks[k])
        sizes: list[int] = []
        for y0 in range(h):
            while rem[y0]:
                seed = rem[y0] & -rem[y0]
                rem[y0] &= ~seed
                stack = [(y0, seed)]
                size = 0
                while stack:
                    y, bits = stack.pop()
                    span = bits
                    while True:
                        nxt = ((span << 1) | (span >> 1)) & rem[y] & ~span
                        if not nxt:
                            break
                        span |= nxt
                    rem[y] &= ~span
                    size += span.bit_count()
                    if y > 0:
                        up = span & rem[y - 1]
                        if up:
                            rem[y - 1] &= ~up
                            stack.append((y - 1, up))
                    if y + 1 < h:
                        dn = span & rem[y + 1]
                        if dn:
                            rem[y + 1] &= ~dn
                            stack.append((y + 1, dn))
                sizes.append(size)
        out[k] = sizes
    return out


def _diagonal_banding(rows: list[str], ink: str = "o", masks=None,
                      cand_rows=None) -> list[tuple[str, str, int, tuple[int, int], str]]:
    """Long unbroken diagonal boundaries between the same key pair.

    Two clusters hugging along a shared diagonal form a seam that flattens
    the form (the-pixel.art "banding"). A seam cell is a pixel whose
    orthogonal neighbour (toward the other cluster) holds a different tone;
    consecutive seam cells stepping the same diagonal with the same pair
    trace the shared edge. Runs >= 6 warn. Ink and transparency excluded.

    masks / cand_rows: optional precomputed per-char row bitmasks and
    non-ink painted row bitmasks (check() already has them). A seam can only
    START at a cell whose left/above (or right/above) neighbour is a
    different painted non-ink tone, so the scan visits only those cells.
    """
    h = len(rows)
    w = len(rows[0]) if h else 0
    if masks is None or cand_rows is None:
        chars = (set("".join(rows)) if h else set()) | {ink}
        masks = _bitrows(rows, w, chars)
        occ = _occ_rows(rows, w, chars)
        ink_m = masks.get(ink) or [0] * h
        cand_rows = [occ[y] & ~ink_m[y] for y in range(h)]
    keys = [c for c in masks if c != "." and c != ink]
    se_starts: list[int] = []
    sw_starts: list[int] = []
    for y in range(h):
        cy = cand_rows[y]
        cy_prev = cand_rows[y - 1] if y > 0 else 0
        se = sw = 0
        for c in keys:
            mc = masks[c][y]
            if not mc:
                continue
            if cy:
                se |= mc & ((cy << 1) & ~(mc << 1))
                sw |= mc & ((cy >> 1) & ~(mc >> 1))
            if y > 0:
                up = cy_prev & ~masks[c][y - 1]
                se |= mc & up
                sw |= mc & up
        se_starts.append(se)
        sw_starts.append(sw)
    found = []
    # -- se: step (+1, +1); the other cluster sits left (x-1,y) or above (x,y-1)
    used = [bytearray(w) for _ in range(h)]
    claimed = [bytearray(w) for _ in range(h)]
    for y in range(h):
        row = rows[y]
        used_y = used[y]
        bits = se_starts[y]
        while bits:
            low = bits & -bits
            x = low.bit_length() - 1
            bits ^= low
            if used_y[x]:
                continue
            b = row[x]
            a = None
            if x > 0:
                v = row[x - 1]
                if v != "." and v != ink and v != b:
                    a = v
            if a is None and y > 0:
                v = rows[y - 1][x]
                if v != "." and v != ink and v != b:
                    a = v
            if a is None:
                continue
            length = 0
            cx, cy = x, y
            cells = []
            while cx < w and cy < h and rows[cy][cx] == b:
                r_cy = rows[cy]
                if not ((cx > 0 and r_cy[cx - 1] == a)
                        or (cy > 0 and rows[cy - 1][cx] == a)):
                    break
                used[cy][cx] = 1
                cells.append((cx, cy))
                length += 1
                cx += 1
                cy += 1
            # the far side chains the same seam with the pair flipped —
            # report once (skip if these cells already belong to one).
            if length >= 6 and not any(claimed[cy_][cx_] for cx_, cy_ in cells):
                found.append((a, b, length, (x, y), "se"))
                for cx_, cy_ in cells:
                    claimed[cy_][cx_] = 1
    # -- sw: step (-1, +1); the other cluster sits right (x+1,y) or above (x,y-1)
    used = [bytearray(w) for _ in range(h)]
    claimed = [bytearray(w) for _ in range(h)]
    for y in range(h):
        row = rows[y]
        used_y = used[y]
        bits = sw_starts[y]
        while bits:
            low = bits & -bits
            x = low.bit_length() - 1
            bits ^= low
            if used_y[x]:
                continue
            b = row[x]
            a = None
            if x + 1 < w:
                v = row[x + 1]
                if v != "." and v != ink and v != b:
                    a = v
            if a is None and y > 0:
                v = rows[y - 1][x]
                if v != "." and v != ink and v != b:
                    a = v
            if a is None:
                continue
            length = 0
            cx, cy = x, y
            cells = []
            while cx >= 0 and cy < h and rows[cy][cx] == b:
                r_cy = rows[cy]
                if not ((cx + 1 < w and r_cy[cx + 1] == a)
                        or (cy > 0 and rows[cy - 1][cx] == a)):
                    break
                used[cy][cx] = 1
                cells.append((cx, cy))
                length += 1
                cx -= 1
                cy += 1
            if length >= 6 and not any(claimed[cy_][cx_] for cx_, cy_ in cells):
                found.append((a, b, length, (x, y), "sw"))
                for cx_, cy_ in cells:
                    claimed[cy_][cx_] = 1
    return found


def load_keeps(path: str) -> tuple[str, ...]:
    """Read a keeps file (one palette key per line, `#` comments + blanks
    ignored) into a keeps tuple for check()/review()/fix() and their
    `--keeps-file` flags. Version it next to the generator that needs it.
    Multi-char tokens raise — keeps are single-char palette keys."""
    from pathlib import Path
    out = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        token = s.split()[0]
        if len(token) != 1:
            from .errors import PaletteError
            raise PaletteError(f"keeps file {path}: keys must be 1 char, "
                               f"got {token!r}")
        if token not in out:
            out.append(token)
    return tuple(out)



def check(canvas, max_colors: int | None = None,
          keeps: tuple[str, ...] | list[str] | set[str] | None = None,
          effect: bool = False, house=None,
          complete: bool = False) -> Validation:
    """Validate a canvas -> Validation (warnings + structured issues).

    keeps: palette keys never flagged as isolated/fragmented (eyes, glints,
    runes, embers, sparks — deliberate singles). Default: none (ink is
    always kept). Pass ("o","w","R",...) for cast keeps, or per-sprite keeps
    like {"R","y"} for embers.
    effect: True for smear/impact/burst/flash frames — isolated,
    fragmentation, ink and saturation run hot by design, so they are skipped;
    budget/ragged/undefined/banding/mirror still apply. Use for trail,
    spark, dirt and slab frames instead of Reject-ing every warning.
    house: house name (hero/pico/sweetie/endesga), a palette dict, or None.
    When the canvas palette IS the house palette (shared cast), the unused
    list is expected per sprite — reported as NOTE, never fix-driving.
    complete: True lists every isolated pixel in the warning string instead
    of the first 12. The structured `issues` list is ALWAYS complete.

    Implementation note: pixel geometry (isolated pixels, holes, ink edges,
    mirror, band widths, clusters) runs on per-row bitmasks (one int per row
    per key) instead of per-pixel Python loops — same results, much faster on
    large canvases.
    """
    from .style import luminance, mud_check, budget_for_size, house_palette
    house_pal = house_palette(house)
    keep_set = set(keeps) if keeps is not None else set()
    keep_set.add(canvas.ink)  # ink outlines/eyes are never strays
    if max_colors is None:
        max_colors = budget_for_size(canvas.w, canvas.h)
    w, h = canvas.w, canvas.h
    rows = canvas.rows()
    warns: list[str] = []
    hints: list[str] = []
    issues: list[dict] = []

    def add(code: str, severity: str, message: str, at=None, data=None,
            fix=None) -> None:
        """Record one finding: warning string + structured issue dict."""
        warns.append(message)
        issues.append(issue(code, severity, message, at=at, data=data, fix=fix))

    ragged = False
    for i, r in enumerate(rows):
        if len(r) != w:
            ragged = True
            add("ragged_row", "error", f"ragged row {i}: {len(r)} vs {w}",
                data={"row": i, "width": len(r), "expected": w},
                fix="make every grid row the same width as the first")
    if ragged:
        # normalize for the analysis below (the error is already recorded)
        rows = [r if len(r) == w else r[:w].ljust(w, ".") for r in rows]
    pal = set(canvas.palette) | {"."}
    allchars = set("".join(rows))
    if (allchars - pal) or "_" in allchars:
        # slow path only when there is an actual leak/undefined key
        for y, r in enumerate(rows):
            for x, ch in enumerate(r):
                if ch == "_":
                    add("underscore_leak", "error",
                        f"row {y} col {x}: '_' leaked (only valid inside block() input)",
                        at=(x, y), data={"key": "_"},
                        fix="'_' only means keep inside block() input; use a palette key here")
                elif ch not in pal:
                    add("undefined_key", "error",
                        f"row {y} col {x}: undefined key {ch!r}",
                        at=(x, y), data={"key": ch},
                        fix="add the key to the palette or replace the pixel")

    used = sorted(allchars - {"."})
    if len(used) > max_colors:
        add("over_budget", "error",
            f"color budget: {len(used)} used > {max_colors} (used {used})",
            data={"used": len(used), "max": max_colors, "keys": used},
            fix="merge the two closest tones or drop the least-used key")
        hints.append("merge the two closest tones, or drop the least-used key "
                     "(see unused list). Most game materials use base+shadow only.")
    unused = sorted(set(canvas.palette) - set(used))
    if unused:
        # Shared-cast palettes legitimately go unused per sprite: exact
        # house match OR house subset (same keys, same hexes) reads as NOTE.
        # Custom-mixed palettes keep the plain warning.
        if all(house_pal.get(k) == hx for k, hx in canvas.palette.items()):
            add("unused_palette_cast", "note",
                f"NOTE unused palette keys {unused} — shared cast "
                "palette, legitimately unused per sprite",
                data={"keys": unused})
        else:
            add("unused_palette", "warn",
                f"unused palette keys {unused} — drop them or use them",
                data={"keys": unused},
                fix="drop the key from the palette or use it")

    # -- bitmask geometry: one int per row per char (bit x = column x) -----
    chars = allchars | {canvas.ink}
    masks = _bitrows(rows, w, chars)
    occ = _occ_rows(rows, w, chars)
    full = (1 << w) - 1
    topbit = 1 << (w - 1)
    air = [full ^ m for m in occ]
    filled = sum(m.bit_count() for m in occ)
    if not filled:
        add("empty_canvas", "error", "empty canvas",
            fix="draw at least one pixel")
        return Validation(False, warns, used, w, h, None, {}, hints, issues)

    ys = [y for y in range(h) if occ[y]]
    y0, y1 = ys[0], ys[-1]
    x0 = min((m & -m).bit_length() - 1 for m in occ if m)
    x1 = max(m.bit_length() - 1 for m in occ if m)
    bbox = (x0, y0, x1, y1)

    def nb_air(y: int) -> int:
        """Bitmask of cells with at least one air / out-of-bounds 4-neighbour."""
        a = air[y]
        m = ((a << 1) | 1) | ((a >> 1) | topbit)
        m |= air[y - 1] if y > 0 else full
        m |= air[y + 1] if y + 1 < h else full
        return m

    # isolated pixels: no same-key 4-neighbour. Keep eyes/glints/buttons.
    # keeps (R/y/runes/embers/sparks) are deliberate singles — name them once.
    # Classified by position: a single ON the silhouette (touching air) is
    # usually deliberate rim-light; an INTERIOR single is noise. Report
    # separately with the matching advice instead of one flat list.
    isolated: list[str] = []
    rim_iso: list[str] = []
    core_iso: list[str] = []
    iso_pixels: list[tuple[str, int, int, bool]] = []
    if not effect:
        iso_found: list[tuple[int, int, str, bool]] = []
        for k in sorted(chars - {"."} - keep_set):
            mk = masks[k]
            for y in range(h):
                same = mk[y]
                if not same:
                    continue
                up = mk[y - 1] if y > 0 else 0
                dn = mk[y + 1] if y + 1 < h else 0
                bits = same & ~(up | dn | (same << 1) | (same >> 1))
                if not bits:
                    continue
                rim_mask = nb_air(y)
                while bits:
                    low = bits & -bits
                    iso_found.append((y, low.bit_length() - 1, k,
                                      bool(rim_mask & low)))
                    bits ^= low
        iso_found.sort(key=lambda t: (t[0], t[1]))  # row-major, like a scan
        for y, x, k, on_rim in iso_found:
            isolated.append(f"{k}@({x},{y})")
            (rim_iso if on_rim else core_iso).append(f"{k}@({x},{y})")
            iso_pixels.append((k, x, y, on_rim))
    if isolated:
        def _cap(lst: list[str]) -> str:
            return str(lst if complete else lst[:6])
        bits_s = []
        if core_iso:
            bits_s.append(f"interior {_cap(core_iso)} (noise: merge into a "
                          "neighbour or delete)")
        if rim_iso:
            bits_s.append(f"rim {_cap(rim_iso)} (often deliberate rim-light: "
                          "keep if so)")
        warns.append(f"isolated pixels ({len(isolated)}): " + "; ".join(bits_s)
                     + ("" if complete or len(isolated) <= 12
                        else f" ... [all: {isolated}]"))
        hints.append("an isolated pixel works when it is deliberate (eye, glint, "
                     "button). Pass keeps=(...) for runes/embers/sparks, or "
                     "check(..., effect=True) for smear/impact/burst frames. "
                     "Scattered singles elsewhere read as noise: grow them "
                     "into a 2-3px shape or delete them.")
        # structured per-pixel findings (always complete, never truncated)
        for k, x, y, on_rim in iso_pixels:
            if on_rim:
                issues.append(issue(
                    "isolated_pixel", "note",
                    f"rim single {k} at ({x},{y}) — often deliberate rim-light; keep if so",
                    at=(x, y), data={"key": k, "zone": "rim"},
                    fix="keep if it is deliberate rim-light; otherwise merge or delete"))
            else:
                issues.append(issue(
                    "isolated_pixel", "warn",
                    f"interior single {k} at ({x},{y}) — noise: merge into a neighbour or delete",
                    at=(x, y), data={"key": k, "zone": "interior"},
                    fix="merge into a neighbouring cluster or delete"))

    # 1px interior holes: a '.' whose 4 neighbours are all ONE non-ink key.
    # That is the classic seam artifact fix() already fills; mixed borders
    # (a ring/donut, ink outlines) stay exempt - a donut is a shape, not a
    # defect. Skipped on effect frames (burst rings enclose air by design).
    if not effect and w >= 3 and h >= 3:
        edge_clear = full & ~1 & ~topbit  # x=0 and x=w-1 have OOB neighbours
        hole_found: list[tuple[int, int, str]] = []
        for k in used:
            if k == canvas.ink:
                continue
            mk = masks[k]
            for y in range(1, h - 1):
                same = mk[y]
                if not same:
                    continue
                hb = ((same << 1) & (same >> 1) & mk[y - 1] & mk[y + 1]
                      & air[y] & edge_clear)
                while hb:
                    low = hb & -hb
                    hole_found.append((y, low.bit_length() - 1, k))
                    hb ^= low
        hole_found.sort(key=lambda t: (t[0], t[1]))
        holes = []
        for y, x, k in hole_found:
            holes.append(f"{k}@({x},{y})")
            issues.append(issue(
                "interior_hole", "warn",
                f"interior hole at ({x},{y}) enclosed by {k!r} — fill it or open it to background",
                at=(x, y), data={"key": k},
                fix="fill it (fix() does) or open it to the background"))
        if holes:
            warns.append(f"interior holes ({len(holes)}): {holes[:8]}"
                         + ("" if len(holes) <= 8 else " ...")
                         + " — enclosed by one key; fill them (fix does) or "
                         "open them to the background")

    # flat_h: interior horizontal boundaries straight 6px+ at constant y.
    straight = total_bounds = 0
    for y in range(h - 1):
        x = 0
        while x < w:
            ku, kl = rows[y][x], rows[y + 1][x]
            if ku == "." or kl == "." or ku == kl:
                x += 1
                continue
            pu, pl, x0_ = ku, kl, x
            while x < w and rows[y][x] == pu and rows[y + 1][x] == pl:
                x += 1
            total_bounds += 1
            if x - x0_ >= 6:
                straight += 1
    flat_h = (straight / total_bounds) if total_bounds else 0.0
    if flat_h > 0.38:
        add("flat_h", "warn",
            f"flat_h {flat_h:.2f} > 0.38 — too many ruler-straight bands, "
            "arc hems/belts (hband sag 1-2)",
            data={"value": round(flat_h, 3), "threshold": 0.38},
            fix="arc hems/belts (hband sag 1-2)")
        hints.append("every hem, belt, cuff, collar and band should dip toward "
                     "the viewer (sag ~15% of width). Check flat_h, the share of "
                     "straight 6px+ interior boundaries; refs sit near 0.28.")

    # fingerprint: mirror, widths, ink/dark/saturation, largest flat
    mirror = _mirror(occ, bbox)
    widths = _band_widths(occ, bbox)
    ink_m = masks[canvas.ink]
    ink = sum(m.bit_count() for m in ink_m)
    ink_ratio = ink / filled
    # per-region ink: silhouette ink (edge cell touching air) vs interior ink
    # (detail rings). Hooded figures legitimately run edge-heavy; core-heavy
    # is clutter. Reported as readout; the flat 0.35 gate stays global.
    edge_ink = core_ink = 0
    for y in range(h):
        im = ink_m[y]
        if not im:
            continue
        e = (im & nb_air(y)).bit_count()
        edge_ink += e
        core_ink += im.bit_count() - e
    ink_edge_ratio = round(edge_ink / filled, 3)
    ink_core_ratio = round(core_ink / filled, 3)
    joined = "".join(rows)
    dark = 0
    sat_num = sat_den = 0.0
    for ch in used:
        if ch == canvas.ink or ch not in canvas.palette:
            continue
        hx = canvas.palette[ch].lstrip("#")
        r, g, b = int(hx[0:2], 16) / 255, int(hx[2:4], 16) / 255, int(hx[4:6], 16) / 255
        hh, ss, vv = colorsys.rgb_to_hsv(r, g, b)
        cnt = joined.count(ch)
        sat_num += ss * cnt
        sat_den += cnt
        if luminance(canvas.palette[ch]) < 0.20:
            dark += cnt
    dark_ratio = dark / filled
    saturation = (sat_num / sat_den) if sat_den else 0.0

    # clusters: contiguous same-color groups (the unit of pixel art).
    groups = _cluster_sizes(masks, used, h)
    largest = max((sz for v in groups.values() for sz in v), default=0)
    total_clusters = sum(len(v) for v in groups.values())

    # fragmentation: one color shattered into many pieces reads as noise.
    # (Measured peaks on goldens: 7 fragments; tripwire at >10 + >12px.)
    # Only ≥3px clusters count as forms — 1-2px bits belong to the isolated
    # check (counting them twice punished shared shadows like beard/tails/
    # boots: 23+4+4 + dust read as 11 clusters). effect=True skips this:
    # trails/embers/dirt scatter by design. keeps exempt named particles.
    if not effect:
        for k, v in sorted(groups.items()):
            if k in (canvas.ink, ".") or k in keep_set:
                continue
            big = [sz for sz in v if sz >= 3]
            total_big = sum(big)
            if len(big) > 10 and total_big > 12:
                add("fragmentation", "warn",
                    f"fragmentation: {k!r} scattered into {len(big)} "
                    f"clusters ({total_big}px, {len(v) - len(big)} dust) — "
                    "group into a few chunky clusters",
                    data={"key": k, "clusters": len(big), "pixels": total_big},
                    fix="group into a few chunky clusters")
            hints.append("think in clusters, not pixels: each color wants a few "
                         "deliberate shapes. Absorb strays into a neighbor or "
                         "delete them (keep deliberate sparkles/particles).")

    # diagonal banding: long unbroken diagonal seams between the same pair.
    for a, b, length, (bx, by), direction in _diagonal_banding(
            rows, canvas.ink, masks, [occ[y] & ~ink_m[y] for y in range(h)]):
        add("banding", "warn",
            f"banding: {a}/{b} hug one {direction} diagonal for "
            f"{length}px from ({bx},{by}) — interlock the edge "
            "(toothed, not parallel), compress the transition, or "
            "break the repeating angle",
            at=(bx, by),
            data={"a": a, "b": b, "length": length, "direction": direction},
            fix="interlock the edge, compress the transition, or break the repeating angle")
        hints.append("banding is a defect, dithering is a choice: never smooth "
                     "a seam by scattering pixels — reshape the two clusters so "
                     "no two long edges run the same diagonal.")

    fingerprint = {
        "mirror": round(mirror, 3), "flat_h": round(flat_h, 3), **widths,
        "ink_ratio": round(ink_ratio, 3),
        "ink_edge_ratio": ink_edge_ratio, "ink_core_ratio": ink_core_ratio,
        "dark_ratio": round(dark_ratio, 3),
        "saturation": round(saturation, 3),
        "largest_flat": round(largest / filled, 3),
        "clusters": total_clusters,
        "colors": len(used),
    }

    if mirror > 0.04:
        add("mirror_note", "note",
            f"NOTE mirror {mirror:.2f} > 0.04 — asymmetry is fine when it "
            "is something the character has or does (prop, pose, worn item)",
            data={"value": round(mirror, 3), "threshold": 0.04},
            fix="fine when it is a prop, pose or worn item")
    # On tiny sprites the silhouette ring IS most of the ink (a 16px dome is
    # ~1/3 outline by area), so the clutter rule only applies once there is
    # enough fill for interior ink to exist. Measured: potion/slime ~100px.
    # A one-color sprite is exempt: with a single key there is no fill/ink
    # distinction, so "ratio 1.0" is degenerate, not clutter (corpus: solid
    # CC0 tiles warned before this guard).
    # Size-scoped to >16px: at <=16px the size ladder says silhouette + eyes
    # are the read (RESEARCH 8), and the CC0 corpus (132 professional 16px
    # tiles) fires this at ~30% because its darkest key is a FILL, not an
    # outline - the ratio cannot tell them apart. Keep the readout, don't gate
    # small art on it.
    # Compared on 2dp rounding with a 3dp display: 0.353 reads as borderline,
    # not "0.35 > 0.35". effect=True skips ink+saturation (impact runs hot).
    if (not effect and len(used) >= 2 and max(w, h) > 16 and filled >= 150
            and round(ink_ratio, 2) > 0.35):
        add("ink_ratio", "warn",
            f"ink_ratio {ink_ratio:.3f} > 0.35 (edge {ink_edge_ratio:.3f} / "
            f"core {ink_core_ratio:.3f}) — clutter. Small details want "
            "'shade' rings (darker step), not black; ink is for silhouettes.",
            data={"value": round(ink_ratio, 3), "edge": ink_edge_ratio,
                  "core": ink_core_ratio, "threshold": 0.35},
            fix="use shade rings from the ramp for small details; ink is for silhouettes")
        hints.append("outline='shade' draws small-detail rings from the ramp so "
                     "pouches/straps/folds stop adding black. Edge-heavy ink "
                     "(cloaks, hoods) is silhouette, not clutter — core-heavy "
                     "ink is the real defect.")
    if dark_ratio > 0.40:
        add("dark_ratio", "warn",
            f"dark_ratio {dark_ratio:.2f} > 0.40 — muddy. Lighten one waist "
            "material (gloves or belt) a step.",
            data={"value": round(dark_ratio, 3), "threshold": 0.40},
            fix="lighten one waist material a step")
    if not effect and saturation > 0.70:
        add("saturation", "warn",
            f"saturation {saturation:.2f} > 0.70 — garish. Game cloth is "
            "muted; keep large areas desaturated, accents small.",
            data={"value": round(saturation, 3), "threshold": 0.70},
            fix="keep large areas desaturated; accents small")
    mud = mud_check(canvas)
    if mud:
        add("mud_band", "warn", mud, fix="lighten gloves or belt one step")
    bw = bbox[2] - bbox[0] + 1
    bh = bbox[3] - bbox[1] + 1
    if bh >= 20 and bw < 10:
        add("too_narrow", "warn",
            f"too narrow ({bw}px wide for {bh}px tall) — pole figure, "
            "widen shoulders/hands",
            data={"width": bw, "height": bh}, fix="widen shoulders/hands")
    if bh >= 20 and bw > 26:
        add("too_wide", "warn",
            f"too wide ({bw}px) — barrel figure, pull arms in",
            data={"width": bw, "height": bh}, fix="pull arms in")

    hints = list(dict.fromkeys(hints))  # one hint per kind, not per occurrence
    ok = not any(i["severity"] == "error" for i in issues)
    return Validation(ok, warns, used, w, h, bbox, fingerprint, hints, issues)


def issues(canvas, max_colors: int | None = None, keeps=None,
           effect: bool = False, house=None, complete: bool = True) -> list[dict]:
    """Structured findings only — the recommended entry point for tools/agents.

    Returns check(...).issues: a list of dicts, each
    ``{"code", "severity", "message", "at"?, "data"?, "fix"?}``.
    complete=True by default so every stray pixel is listed (no truncation).
    """
    return check(canvas, max_colors, keeps=keeps, effect=effect, house=house,
                 complete=complete).issues
