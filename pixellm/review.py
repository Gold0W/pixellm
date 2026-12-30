"""Structured art review: the keep / fix-with-list / redo verdict as code.

Sections mirror a human art director's pass:
1. silhouette — bbox, density, disconnected pieces (1x readability proxies)
2. palette   — budget, palette-to-house-set map, merge suggestions
3. house     — outline audit (ink or selout deeps only), shade-side check,
               hard-edge guarantee (specs can't carry AA by construction)
4. technical — exact canvas size, alpha N/A note, per-frame ground line +
               pivot + drift notes across frames (multi-spec mode)
5. game fit  — measured overlap vs refs, plus explicit human questions
6. verdict   — keep | fix with a specific list | redo (hard breaks only:
   ragged grid, unknown keys, empty canvas, over budget)

Rules: reuses check(), suggest_merges() and the fingerprint wherever they
already exist — review adds judgment structure, not duplicate metrics.
"NOTE mirror ..." and "unused palette ..." warnings are informational;
everything else that fires is actionable, including drift notes (they ask
the reviewer to confirm intent). Only hard breaks force a redo
(ragged grid, undefined keys, empty canvas, over budget) — the file can't
be judged. Anything actionable -> fix with the specific instruction.
"""
from __future__ import annotations


HOUSE_SET = "HERO_PALETTE"
OFF_HOUSE_DIST = 60.0  # rgb euclid: clearly outside the house hue family


def _silhouette_components(rows: list[str], w: int, h: int):
    """4-connected components of painted cells: [(size, bbox)] (bitmask flood)."""
    from .validate import _occ_rows
    occ = _occ_rows(rows, w, set("".join(rows)))
    rem = list(occ)
    out = []
    for y0 in range(h):
        while rem[y0]:
            seed = rem[y0] & -rem[y0]
            rem[y0] &= ~seed
            stack = [(y0, seed)]
            size = 0
            minx, maxx, miny, maxy = w, -1, h, -1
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
                lo = (span & -span).bit_length() - 1
                hi = span.bit_length() - 1
                if lo < minx:
                    minx = lo
                if hi > maxx:
                    maxx = hi
                if y < miny:
                    miny = y
                if y > maxy:
                    maxy = y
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
            out.append((size, (minx, miny, maxx, maxy)))
    return sorted(out, key=lambda t: -t[0])


def _outline_departures(canvas, rows) -> list:
    """Silhouette-edge pixels that are neither ink nor a selout deep tone.
    Returns [(x, y, key)] — each one names its own fix (ink it, or shade it).

    For each air cell (row-major) the first painted 4-neighbour in the order
    right, left, down, up is audited — computed with row bitmasks so only
    boundary cells are visited."""
    from .validate import _occ_rows
    allowed = {canvas.ink} | set(canvas.ramps.values())
    w, h = canvas.w, canvas.h
    occ = _occ_rows(rows, w, set("".join(rows)) | {canvas.ink})
    full = (1 << w) - 1
    out = []
    seen = set()
    for y in range(h):
        air_y = full ^ occ[y]
        if not air_y:
            continue
        right = air_y & (occ[y] >> 1)
        left = air_y & (occ[y] << 1) & ~right
        rest = air_y & ~right & ~left
        down = rest & (occ[y + 1] if y + 1 < h else 0)
        up = rest & ~down & (occ[y - 1] if y > 0 else 0)
        bits = right | left | down | up
        while bits:
            low = bits & -bits
            x = low.bit_length() - 1
            bits ^= low
            if right & low:
                px_, py_ = x + 1, y
            elif left & low:
                px_, py_ = x - 1, y
            elif down & low:
                px_, py_ = x, y + 1
            else:
                px_, py_ = x, y - 1
            if (px_, py_) in seen:
                continue
            seen.add((px_, py_))
            k = rows[py_][px_]
            if k not in allowed:
                out.append((px_, py_, k))
    return out


def _house_map(canvas, used: list, house_pal: dict) -> tuple[list, list]:
    """Map each used color onto the house set. Returns (mapped, off_house)
    where mapped = [(key, house_key, dist)] and off_house = [key, ...]
    past OFF_HOUSE_DIST. Custom colors are allowed — off-house just means
    'name it or merge it', never an auto-rewrite."""
    import math

    def rgb(hx):
        hx = hx.lstrip("#")
        return int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)

    house_rgb = {hk: rgb(hx) for hk, hx in house_pal.items()}
    mapped, off = [], []
    for k in sorted(used):
        if k not in canvas.palette:
            continue
        # Identity fast-path: identical hex in the house set maps to itself.
        hx = canvas.palette[k]
        if house_pal.get(k) == hx:
            mapped.append((k, k, 0.0))
            continue
        krgb = rgb(hx)
        best, best_d = None, float("inf")
        for hk, hrgb in house_rgb.items():
            d = math.dist(krgb, hrgb)
            if d < best_d:
                best, best_d = hk, d
        mapped.append((k, best, round(best_d, 1)))
        if best_d > OFF_HOUSE_DIST and k != canvas.ink:
            off.append(k)
    return mapped, off


def _shade_side_note(canvas, rows) -> str | None:
    """Upper-left light wants the shadow on the right: compare mean
    brightness (HSV value) of painted pixels left vs right of centre.
    Informational only — symmetric sprites legitimately read even."""
    w, h = canvas.w, canvas.h
    cut = (w + 1) // 2  # x < w/2 lands in the left half
    pal = canvas.palette
    ln = rn = 0
    lsum = rsum = 0.0
    for k in sorted(set("".join(rows)) - {"."}):
        if k not in pal:
            continue
        hx = pal[k].lstrip("#")
        r, g, b = (int(hx[0:2], 16) / 255, int(hx[2:4], 16) / 255,
                   int(hx[4:6], 16) / 255)
        v = max(r, g, b)  # colorsys.rgb_to_hsv(r, g, b)[2]
        lc = rc = 0
        for row in rows:
            lc += row.count(k, 0, cut)
            rc += row.count(k, cut)
        lsum += lc * v
        rsum += rc * v
        ln += lc
        rn += rc
    if not ln or not rn:
        return None
    if rsum / rn >= lsum / ln:
        return ("shade check: right side is as light or lighter than the left "
                "— upper-left light wants the shadow mass on the right; "
                "verify, or repaint the shade bands")
    return None


def review(canvas, refs: list | None = None, keeps=None,
           effect: bool = False, house=None) -> dict:
    """Full six-section verdict. refs = other canvases: same animation
    (pivot/ground drift check) or roster neighbours (palette/size fit).
    keeps passes to check() (named singles: runes/embers/sparks).
    effect=True passes to check() (smear/impact/burst/slab frames).
    house = house name (hero/pico/sweetie/endesga), a palette dict, or
    None (hero): the set `used` maps onto and `off_house` is measured
    against. Pass your working house so natives stop flagging."""
    from .validate import check, issue
    from .fix import suggest_merges
    from .style import budget_for_size, house_palette
    house_pal = house_palette(house)
    refs = refs or []
    v = check(canvas, keeps=keeps, effect=effect, house=house, complete=True)
    rows = canvas.rows()
    w, h = canvas.w, canvas.h
    sections: dict = {}

    # 1. silhouette: bbox, density, disconnected pieces.
    comps = _silhouette_components(rows, w, h)
    filled = sum(1 for r in rows for ch in r if ch != ".")
    bbox = v.bbox
    bw = bbox[2] - bbox[0] + 1 if bbox else 0
    bh = bbox[3] - bbox[1] + 1 if bbox else 0
    sections["silhouette"] = {
        "bbox": list(bbox) if bbox else None,
        "density": round(filled / (bw * bh), 3) if bbox else 0.0,
        "pieces": [{"pixels": n, "bbox": list(b)} for n, b in comps],
        "note": ("reads as one form at 1x" if len(comps) == 1
                 else f"{len(comps)} disconnected pieces — intentional gaps "
                        "(legs, held prop) read fine; floaters do not"),
    }

    # 2. palette: budget, house map, merge suggestions.
    max_colors = budget_for_size(w, h)
    over = len(v.colors_used) - max_colors
    house_map, off_house = _house_map(canvas, v.colors_used, house_pal)
    sections["palette"] = {
        "used": v.colors_used,
        "budget": max_colors,
        "over_by": max(0, over),
        "house_map": [{"key": k, "house": hk, "dist": d}
                      for k, hk, d in house_map],
        "off_house": off_house,
        "suggested_merges": ([{"from": a, "to": b, "dist": d}
                              for a, b, d in suggest_merges(canvas, over)]
                             if over > 0 else []),
    }

    # 3. house style: outline audit + shade side + hard-edge guarantee.
    departures = _outline_departures(canvas, rows)
    shade_note = _shade_side_note(canvas, rows)
    sections["house_style"] = {
        "outline_departures": [{"x": x, "y": y, "key": k,
                                "fix": f"ink ({x},{y}) or shade it one step"}
                               for x, y, k in departures[:12]],
        "outline_departures_total": len(departures),
        "shade_note": shade_note,
        "hard_edges": True,
        "hard_edges_why": "spec grids carry no alpha channel — every pixel "
                          "is fully opaque or transparent by construction",
    }

    # 4. technical: exact size, no-alpha note, per-frame ground/pivot.
    gy = bbox[3] if bbox else None
    gcx = round((bbox[0] + bbox[2]) / 2, 1) if bbox else None
    frames = [{"ground_y": gy, "pivot_x": gcx}]
    drift_notes = []
    if refs:
        for i, r in enumerate(refs):
            rr = r.rows()
            cells = [(x, y) for y in range(r.h) for x in range(r.w)
                     if rr[y][x] != "."]
            if not cells:
                frames.append({"ground_y": None, "pivot_x": None})
                continue
            xs = [x for x, _ in cells]
            ys = [y for _, y in cells]
            frames.append({"ground_y": max(ys),
                           "pivot_x": round((min(xs) + max(xs)) / 2, 1)})
        grounds = {f["ground_y"] for f in frames if f["ground_y"] is not None}
        pivots = {f["pivot_x"] for f in frames if f["pivot_x"] is not None}
        if len(grounds) > 1:
            drift_notes.append(
                f"NOTE ground line moves {sorted(grounds)} across frames — "
                "planted feet must not jitter; confirm alignment "
                "(1px bob is a deliberate loop for animation frames, "
                "shared ground line for roster neighbours)")
        if pivots and max(pivots) - min(pivots) > 1:
            drift_notes.append(
                f"NOTE pivot drifts {sorted(pivots)} across frames — "
                "repaint centred or confirm the motion needs it")
    sections["technical"] = {
        "canvas": [w, h],
        "frames": frames,
        "drift_notes": drift_notes,
        "editable_source": True,
        "editable_why": ".txt/.pix specs redraw deterministically; flat "
                        "PNGs can be judged but barely fixed",
    }

    # 5. game fit: measured overlap vs refs + explicit human questions.
    fit = {"palette_overlap": [], "same_size_as_refs": [],
           "human_questions": [
               "does it read as its element/role in under a second at 1x?",
               "does the silhouette survive next to the roster without "
               "looking like a different game?",
               "is the weapon/effect readable against dark backgrounds?",
           ]}
    if refs:
        ours = {k for r in rows for k in r if k != "."}
        for i, r in enumerate(refs):
            theirs = {k for r2 in r.rows() for k in r2 if k != "."}
            fit["palette_overlap"].append(
                {"ref": i, "shared": sorted(ours & theirs),
                 "shared_count": len(ours & theirs)})
            fit["same_size_as_refs"].append((r.w, r.h) == (w, h))
    sections["game_fit"] = fit

    # 6. verdict: hard file breaks -> redo, actionable items -> fix list,
    # clean (modulo informational NOTEs) -> keep.
    # Informational only (never fix-driving): mirror notes, and unused
    # palette keys (shared cast palettes legitimately go unused per sprite).
    # Everything else names a specific, fixable defect — including flat_h
    # and banding, whose warnings already carry the fix recipe.
    significant = [m for m in v.warnings
                   if not m.startswith(("NOTE ", "unused palette keys"))]
    structural = [m for m in significant
                  if m.startswith(("ragged", "row ", "empty", "color budget"))]
    fix_items = []
    for m in significant:
        if m.startswith("isolated pixels"):
            # Re-emit each stray in (x, y) form so the fix list names
            # exact pixels instead of quoting the validator wholesale.
            # check() runs complete=True here, so every stray is present —
            # the JSON fix_list is never truncated (CLI display caps it).
            import re as _re
            found = _re.findall(r"([A-Za-z0-9])@\((\d+),(\d+)\)", m)
            for k, x, y in found:
                fix_items.append(
                    f"stray {k} at ({x}, {y}): merge into a neighbour "
                    "or delete it (keep if deliberate eye/glint/button)")
        else:
            fix_items.append(m)
    fix_items += [f"outline ({x},{y}) is {k!r}: ink it or shade one step"
                  for x, y, k in departures]
    fix_items += drift_notes
    # Off-house colors force a fix (name it or merge it) and must appear in
    # the fix list — otherwise the CLI would print "FIX WITH LIST" empty.
    _dist_by_key = {k: d for k, _, d in house_map}
    for k in off_house:
        d = _dist_by_key.get(k)
        fix_items.append(
            f"off-house {k!r} (rgb dist "
            f"{d if d is not None else '?'} from house): "
            "name it as an intentional accent or merge it one step")
    verdict = {
        "verdict": "keep" if (v.ok and not structural and not fix_items
                              and not off_house) else
                   "redo" if (structural or not v.ok) else "fix",
        "structural": structural,
        "fix_list": [],
        "off_house": off_house,
    }
    if verdict["verdict"] == "fix":
        verdict["fix_list"] = fix_items
    sections["verdict"] = verdict
    # Structured findings: validator issues + review-level ones (outline
    # departures, off-house colors, drift notes) in one coded list.
    all_issues = list(v.issues)
    for x, y, k in departures:
        all_issues.append(issue(
            "outline_departure", "warn",
            f"outline ({x},{y}) is {k!r}: ink it or shade one step",
            at=(x, y), data={"key": k}, fix="ink it or shade it one step"))
    for k in off_house:
        d = _dist_by_key.get(k)
        all_issues.append(issue(
            "off_house", "warn",
            f"off-house {k!r} (rgb dist {d if d is not None else '?'} from "
            "house): name it as an intentional accent or merge it one step",
            data={"key": k, "dist": d},
            fix="name it as an intentional accent or merge it one step"))
    for note in drift_notes:
        all_issues.append(issue("drift", "note", note))
    return {"ok": v.ok, "verdict": verdict, "sections": sections,
            "warnings": v.warnings, "hints": v.hints,
            "issues": all_issues}


def review_folder(path: str, keeps=None, effect: bool = False,
                  house=None) -> dict:
    """Folder-mode review: one call over an animation frames folder.

    Loads every top-level `*.txt` (sorted), reviews each frame on its own
    (no cross-refs — drift would false-positive on every lunge), then scores
    the set once: `registration()` (planted feet, pivot drift), motion
    readouts (per-step diffs, holds, loop seam via `motion_report`), and a
    timing check against `timings.json` when present
    (`{"durations": [...]}` or `{"preset": "heavy"}` — compared to
    `anim.TIMINGS`; without the file only counts are checked).
    Returns a JSON-serializable rollup; overall verdict = worst frame
    (redo > fix > keep). Use for `review <dir> --json` in CI/gates."""
    import json as _json
    import os as _os
    from .export import load_txt as _load
    from . import anim as _anim
    names = sorted(f for f in _os.listdir(path)
                   if f.endswith(".txt")
                   and _os.path.isfile(_os.path.join(path, f)))
    if not names:
        from .errors import SpecError
        raise SpecError(f"no .txt frames in {path}")
    canvases = [_load(_os.path.join(path, f)) for f in names]
    reps = [review(c, None, keeps=keeps, effect=effect, house=house)
            for c in canvases]
    order = {"keep": 0, "fix": 1, "redo": 2}
    worst = "keep"
    frames = []
    for f, c, r in zip(names, canvases, reps):
        v = r["verdict"]["verdict"]
        if order[v] > order[worst]:
            worst = v
        frames.append({"file": f, "verdict": v,
                       "fix_list": r["verdict"]["fix_list"],
                       "structural": r["verdict"]["structural"],
                       "ok": r["ok"],
                       "colors": r["sections"]["palette"]["used"]})
    reg = _anim.registration(canvases)
    motion = _anim.motion_report(canvases)
    timing: dict = {"source": None, "preset": None, "length_ok": True,
                    "matches_preset": None,
                    "note": "no timings.json — checked counts only; add one "
                            '({"durations": [...]} or {"preset": name})'}
    tj = _os.path.join(path, "timings.json")
    if _os.path.exists(tj):
        with open(tj, encoding="utf-8") as fh:
            spec = _json.load(fh)
        timing["source"] = "timings.json"
        if isinstance(spec, dict) and "preset" in spec:
            preset = spec["preset"]
            timing["preset"] = preset
            want = _anim.TIMINGS.get(preset)
            if want is None:
                timing.update(length_ok=False, matches_preset=False,
                              note=f"unknown preset {preset!r}, pick from "
                                   f"{sorted(_anim.TIMINGS)}")
            else:
                timing.update(length_ok=len(want) == len(canvases),
                              matches_preset=(len(want) == len(canvases)),
                              beats=want,
                              note=("frame count matches preset "
                                     f"{preset!r}" if len(want) == len(canvases)
                                     else f"{len(canvases)} frames vs "
                                          f"{len(want)} beats in {preset!r}"))
        elif isinstance(spec, dict) and "durations" in spec:
            durs = spec["durations"]
            timing.update(durations=durs,
                          length_ok=len(durs) == len(canvases),
                          note=("durations match frame count"
                                if len(durs) == len(canvases)
                                else f"{len(durs)} durations vs "
                                     f"{len(canvases)} frames"))
        else:
            timing.update(length_ok=False,
                          note="timings.json must be {\"preset\": name} or "
                               "{\"durations\": [...]}")
    return {"dir": path, "frames": frames, "verdict": worst,
            "registration": reg,
            "motion": {"diffs": motion["diffs"], "holds": motion["holds"],
                       "loop_seam": motion["loop_seam"]},
            "timing": timing,
            "attention": [f["file"] for f in frames
                          if f["verdict"] != "keep"]}
