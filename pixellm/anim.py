"""Animation: frames are Canvases (redrawn poses, not slid parts).

Guidance: rebuild key poses from joint coordinates (write regions as a
function of a pose dict), reuse face/hand blocks where unchanged.
- idle: contact -> passing (body -1px) -> mirrored contact -> passing.
- hair/cloth lag one frame. actions: anticipation -> smear (<=70ms) ->
  impact (1-2px squash) -> recover.
- TIMINGS holds per-action frame durations in ms; smear() builds the
  single in-between smear frame; take_hit() chains blink+flash for hits;
  save_onion() renders registration ghosts for review.
"""
from __future__ import annotations

# `from __future__ import` binds the feature name in the module namespace;
# drop it so dir(anim) lists only the real API (wishlist hygiene item).
del annotations


#: Frame durations in ms, per action. 6-8fps reads sneaky/tired, 60ms brisk.

#: Frame durations in ms, per action. 6-8fps reads sneaky/tired, 60ms brisk.
TIMINGS = {
    "idle": [220, 180],          # 2-frame bob: contact, passing
    "walk": [120, 100, 120, 100],  # 4-frame: contact, passing, mirror, passing
    "blink": [1200, 90],         # long hold, quick shut
    "attack": [140, 70, 160, 200],  # anticipation, smear, impact, recover
    "heavy": [300, 100, 70, 120, 140, 120, 170, 230],  # 8-beat slam/spin/combo:
    # windup, anticipation, smear, impact, burst, debris, recover, settle
    "hurt": [90, 220],           # flash, hold
    "cast": [280, 120, 80, 200],  # gather, channel, release, dissipate:
    # blessed by the mage32 golden (examples/mage32.py ships these beats).
}


def clone(canvas):
    return canvas.clone()


def shifted(canvas, dx: int, dy: int):
    """Copy moved by (dx, dy), clipped. For anticipation/squash tests."""
    c = canvas.clone()
    c.grid = [["." for _ in range(c.w)] for _ in range(c.h)]
    for y in range(canvas.h):
        for x in range(canvas.w):
            k = canvas.grid[y][x]
            if k != "." and c.in_bounds(x + dx, y + dy):
                c.grid[y + dy][x + dx] = k
    return c


def idle_bob(base, amp: int = 1):
    """2-frame idle: contact + passing (body -amp). Honest loop, no fake limbs."""
    return [base.clone(), shifted(base, 0, -amp)]


IDLE_DURATIONS = tuple(TIMINGS["idle"])   # 2-frame bob: 220ms contact, 180ms passing
WALK_DURATIONS = tuple(TIMINGS["walk"])  # 4-frame walk at 7-10fps; brisk: 100s
# (Aliases, not second sources of truth — TIMINGS owns the numbers.)


def walk_cycle(contact, passing):
    """4-frame walk: contact -> passing (body -1) -> mirrored contact ->
    mirrored passing. Arms oppose legs with 1px swing (drawn, not slid).

    WARNING: mirroring flips light response — after mirroring, repaint the
    shadow/highlight bands (light direction is fixed, it does not mirror).
    Timings suit 16-32px; 6-8fps reads sneaky/tired, 60ms brisk run.
    """
    mc = contact.clone()
    mc.flip_h()
    mp = passing.clone()
    mp.flip_h()
    return [contact.clone(), passing.clone(), mc, mp]


def blink(base, eye_rows: list[tuple[int, int, str]]):
    """2-frame blink: base + closed-lid variant. eye_rows = (x, y, lid_key)
    cells to repaint with the lid (socket-band) color for the closed frame."""
    shut = base.clone()
    for x, y, lid in eye_rows:
        shut.px(lid, x, y)
    return [base.clone(), shut]


def hurt_flash(base, flash: str = "w", dx: int = -1):
    """Hurt frame: every non-outline pixel flashes to one light tone and the
    body is knocked back dx (enemy standard: flash + 1px knockback).
    flash must be a palette key (usually the near-white glint)."""
    if flash not in base.palette:
        from .errors import UnknownKeyError
        raise UnknownKeyError(f"flash key {flash!r} not in palette")
    hurt = base.clone()
    for y in range(hurt.h):
        for x in range(hurt.w):
            k = hurt.grid[y][x]
            if k not in (".", "o"):
                hurt.grid[y][x] = flash
    return shifted(hurt, dx, 0)


def smear(base, dx: int, dy: int):
    """One smear frame for fast motion (<=70ms slot in attack timings).

    Union of base and its (dx,dy) shift, blended with a checkerboard pick
    so edges stay hard (no blur, no new colors — only keys already present).
    Redraw the real key poses; use smear frames only between them.
    """
    if dx == 0 and dy == 0:
        from .errors import SpecError
        raise SpecError("smear needs a nonzero (dx, dy) motion step")
    moved = shifted(base, dx, dy)
    out = base.clone()
    for y in range(out.h):
        for x in range(out.w):
            a, b = base.grid[y][x], moved.grid[y][x]
            if a == b:
                continue
            if a == ".":
                out.grid[y][x] = b
            elif b == ".":
                out.grid[y][x] = a
            else:
                out.grid[y][x] = a if (x + y) % 2 == 0 else b
    return out


def take_hit(base, eye_rows: list[tuple[int, int, str]],
             flash: str = "w", dx: int = -1):
    """Hit reaction chain: blink-shut -> flash+knockback -> base.
    Durations: TIMINGS["hurt"]. Returns [shut, hurt, base]."""
    shut = blink(base, eye_rows)[1]
    hurt = hurt_flash(base, flash=flash, dx=dx)
    return [shut, hurt, base.clone()]


def registration(frames: list) -> dict:
    """Scored registration check on top of save_onion.

    Per-frame ground line (max painted y) + pivot (bbox centre x). Planted
    feet must not jitter: ground drift must be 0 (1px bob is a deliberate
    loop — pass ground_tol=1 to allow it). Pivot drift >1px asks for a
    repaint or a confirmed lunge (brute_v2 lunges 4.5px by design).
    Returns {"grounds", "pivots", "ground_drift", "pivot_drift", "ok",
    "notes"}. Never destroys pixels — numbers for review(), not a gate.
    """
    grounds, pivots = [], []
    for c in frames:
        rows = c.rows()
        cells = [(x, y) for y in range(c.h) for x in range(c.w)
                 if rows[y][x] != "."]
        if not cells:
            grounds.append(None)
            pivots.append(None)
            continue
        xs = [x for x, _ in cells]
        ys = [y for _, y in cells]
        grounds.append(max(ys))
        pivots.append(round((min(xs) + max(xs)) / 2, 1))
    g = [x for x in grounds if x is not None]
    p = [x for x in pivots if x is not None]
    ground_drift = (max(g) - min(g)) if g else 0
    pivot_drift = round(max(p) - min(p), 1) if p else 0.0
    notes = []
    if ground_drift > 0:
        notes.append(f"ground moves {sorted(set(g))} (drift {ground_drift}px) — "
                     "planted feet must not jitter; 1px bob is a deliberate loop")
    if pivot_drift > 1:
        notes.append(f"pivot drifts {sorted(set(p))} (drift {pivot_drift}px) — "
                     "repaint centred or confirm the lunge")
    return {"grounds": grounds, "pivots": pivots,
            "ground_drift": ground_drift, "pivot_drift": pivot_drift,
            "ok": ground_drift == 0 and pivot_drift <= 1, "notes": notes}


def arc_trail(base, pts: list[tuple[int, int]], trail_key: str,
              underlay_key: str | None = None, width: int = 2,
              dotted: bool = True) -> "Canvas":
    """Arc-trail painter for weapon swings (smear() shifts whole cels; this
    paints the trail). Underlay first (dirt/night, width+1), then the trail
    (spark/glint) as a hard-edged thick_line. dotted=True skips every other
    spine cell so the trail reads as motion dots, not a rope — no blur, no
    new colors, only palette keys. Redraw the real key poses; trails live
    only on in-between frames (<=70ms slot)."""
    out = base.clone()
    out._check_key(trail_key)
    if underlay_key is not None:
        out._check_key(underlay_key)
        out.thick_line(underlay_key, pts, width + 1)
    if dotted and len(pts) >= 2:
        from .canvas import _bresenham
        spine: list[tuple[int, int]] = []
        for a, b in zip(pts, pts[1:]):
            spine.extend(_bresenham(int(a[0]), int(a[1]),
                                     int(b[0]), int(b[1])))
        for i, (x, y) in enumerate(spine):
            if i % 2 == 0:
                out.thick_line(trail_key, [(x, y)], width)
    else:
        out.thick_line(trail_key, pts, width)
    return out


def lagged(base, mask_keys: set[str] | list[str] | tuple[str, ...],
           dx: int, dy: int) -> "Canvas":
    """Secondary motion: shift only mask_keys (cloth/hair) by (dx,dy), one
    frame behind the body. Paint the body first, then lag the scarf/hair
    tails 1px opposite the motion. Light does not move — repaint shade
    bands after. dx/dy are ints, clipped."""
    mask = set(mask_keys)
    out = base.clone()
    moved: dict[tuple[int, int], str] = {}
    for y in range(base.h):
        for x in range(base.w):
            k = base.grid[y][x]
            if k in mask:
                out.grid[y][x] = "."
                if out.in_bounds(x + dx, y + dy):
                    moved[(x + dx, y + dy)] = k
    for (x, y), k in moved.items():
        if out.grid[y][x] == ".":
            out.grid[y][x] = k
    return out


def save_gif(frames: list, path: str, scale: int = 6,
             durations: list[int] | int = 140, bg: str | None = None,
             tags: list[str] | None = None) -> None:
    from .export import save_gif as _save
    _save(frames, path, scale, durations, bg, tags)


def motion_report(frames: list,
                  tips: list[tuple[int, int] | None] | None = None) -> dict:
    """Scored motion readout for animation frames. All numbers, no verdict —
    pair with registration() and human eyes, never gate on this.

    diffs: painted-pixel changes vs previous frame (impact = max).
    holds: indices identical to their predecessor (loop holds, deliberate).
    loop_seam: last-vs-first diff count + closed flag.
    tips: optional per-frame tracked point (weapon tip); spacing = step
    distances, easing per step (accelerating/decelerating/even vs previous
    step), anticipation = slow frame right before the fastest step.
    """
    import math
    n = len(frames)
    rows = [c.rows() for c in frames]
    diffs = []
    for i in range(1, n):
        a, b = rows[i - 1], rows[i]
        diffs.append(sum(1 for ra, rb in zip(a, b)
                         for x, y in zip(ra, rb) if x != y))
    holds = [i for i, d in enumerate(diffs, 1) if d == 0]
    seam = (sum(1 for ra, rb in zip(rows[0], rows[-1])
                for x, y in zip(ra, rb) if x != y) if n > 1 else 0)
    rep: dict = {"diffs": diffs, "holds": holds,
                 "loop_seam": {"diff": seam, "closed": seam == 0}}
    if tips is not None:
        if len(tips) != n:
            from .errors import SpecError
            raise SpecError(f"tips needs {n} entries, got {len(tips)}")
        pts = [t for t in tips if t is not None]
        dists: list[float | None] = [None]
        for a, b in zip(pts, pts[1:]):
            dists.append(round(math.dist(a, b), 2))
        rep["spacing"] = dists
        # easing[i] compares step i against step i-1; frames 0-1 have no
        # previous step to compare against.
        easing: list[str] = ["n/a", "n/a"]
        for prev, cur in zip(dists[1:], dists[2:]):
            if prev is None or cur is None or prev == 0:
                easing.append("n/a")
            elif cur > prev * 1.2:
                easing.append("accelerating")
            elif cur < prev * 0.8:
                easing.append("decelerating")
            else:
                easing.append("even")
        rep["easing"] = easing[:n]
        if diffs:
            mi = max(range(len(diffs)), key=lambda i: diffs[i])
            pre = diffs[mi - 1] if mi > 0 else None
            rep["anticipation"] = {
                "impact_frame": mi + 1,
                "pre_diff": pre,
                "present": pre is not None and pre * 2 <= diffs[mi],
            }
        else:
            rep["anticipation"] = {"impact_frame": None, "pre_diff": None,
                                   "present": False}
    return rep


def projectile(base, pts: list[tuple[int, int]], shaft_key: str,
               head_key: str, trail_key: str | None = None,
               width: int = 1, dotted: bool = True) -> "Canvas":
    """Straight projectile: dotted trail underlay, shaft, diamond head.
    Any angle/length, palette-parametric, hard edges only. Paint the shaft
    first (trail), then shaft over it, head last. Pair with effect=True
    review (shaft pixels are deliberate singles at small widths)."""
    out = base.clone()
    for k in (shaft_key, head_key, *( [trail_key] if trail_key else [])):
        out._check_key(k)
    if trail_key is not None:
        out = arc_trail(out, pts, trail_key, None, width + 1, dotted)
    out.thick_line(shaft_key, pts, width)
    ex, ey = pts[-1]
    out.diamond(head_key, int(ex), int(ey), width)
    return out


def burst(base, cx: int, cy: int, r: int, ring_key: str, shard_key: str,
          flash_key: str, shards: int = 8) -> "Canvas":
    """Radial burst: ring + deterministic shards + flash core. Angles are
    fixed fractions of the circle (no RNG): same inputs, same burst.
    Shards run from r//2 to r+2; the core is a flash diamond of r//3."""
    import math
    out = base.clone()
    for k in (ring_key, shard_key, flash_key):
        out._check_key(k)
    out.circle(ring_key, int(cx), int(cy), int(r), fill=False)
    for i in range(max(1, shards)):
        a = 2 * math.pi * i / max(1, shards)
        x0 = int(round(cx + math.cos(a) * (r // 2)))
        y0 = int(round(cy + math.sin(a) * (r // 2)))
        x1 = int(round(cx + math.cos(a) * (r + 2)))
        y1 = int(round(cy + math.sin(a) * (r + 2)))
        out.line(shard_key, [(x0, y0), (x1, y1)])
    out.diamond(flash_key, int(cx), int(cy), max(1, r // 3))
    return out


def mote_field(base, key: str, n: int, cx: int, cy: int,
               r0: float, r1: float, t: float, seed: int = 0) -> "Canvas":
    """Seeded particle ring that interpolates r0 -> r1 by t (0..1).
    t=0 inner ring, t=1 outer ring: call twice for a converge/diverge pair.
    Deterministic per seed (no hidden RNG): same args, same motes.
    Motes are 1px by design — review with keeps=[key] or effect=True."""
    import math
    import random
    out = base.clone()
    out._check_key(key)
    rng = random.Random(seed)
    angs = [rng.random() * 2 * math.pi for _ in range(max(0, n))]
    for a in angs:
        rr = r0 + (r1 - r0) * max(0.0, min(1.0, t))
        x = int(round(cx + math.cos(a) * rr))
        y = int(round(cy + math.sin(a) * rr))
        out.px(key, x, y)
    return out


def ground_shadow(w: int, h: int, palette: dict, key: str, cx: int,
                  ground_y: int, width: int, squash: float = 1.0,
                  ramps: dict | None = None) -> "Canvas":
    """Detached squash-reactive ground shadow: centered ellipse, height =
    width*0.18*squash (min 1px). Jump high (squash<1) shrinks it; landing
    (squash>1) spreads it. Transparent everywhere else — place() it under
    the feet each frame."""
    from .canvas import Canvas
    c = Canvas(w, h, palette, ramps)
    if key not in palette:
        from .errors import UnknownKeyError
        raise UnknownKeyError(f"palette has no key {key!r}")
    sh = max(1, round(width * 0.18 * squash))
    c.ellipse(key, int(cx - width // 2), int(ground_y - sh // 2),
              int(width), sh, fill=True)
    return c


def flash_slab(base, key: str = "w", pad: int = 1) -> "Canvas":
    """Hit-stop card: bbox inflated by pad, filled with key. This is the
    deliberate fullscreen-ish beat (brute f4), NOT hurt_flash (flash in
    place + knockback). Name which one you mean before you paint it."""
    out = base.clone()
    out._check_key(key)
    bb = out.bbox()
    if bb is None:
        return out
    x0, y0, x1, y1 = bb
    out.rect(key, x0 - pad, y0 - pad,
             (x1 - x0 + 1) + 2 * pad, (y1 - y0 + 1) + 2 * pad)
    return out


def flip_figure(canvas) -> "Canvas":
    """Mirror + deterministic light-repaint first pass: flip_h, then swap
    each key with its ramp partner (base<->deep via ramps + inverse map,
    applied simultaneously; keys without a partner stay put, unknown keys
    never invented). Light response does NOT mirror on its own, so inspect
    the result and repaint bands by hand — same warning as walk_cycle(),
    mechanized halfway, not magic."""
    from .canvas import Canvas
    out = canvas.clone()
    out.flip_h()
    fwd = dict(canvas.ramps)
    inv: dict[str, str] = {}
    for k, v in fwd.items():
        inv.setdefault(v, k)
    pal = set(canvas.palette)
    swap = {}
    for k in pal:
        if k in inv and inv[k] in pal:
            swap[k] = inv[k]
        elif k in fwd and fwd[k] in pal:
            swap[k] = fwd[k]
        else:
            swap[k] = k
    for y in range(out.h):
        for x in range(out.w):
            k = out.grid[y][x]
            if k != ".":
                out.grid[y][x] = swap.get(k, k)
    return out


def save_sheet(frames: list, path: str, scale: int = 4,
               labels: list[str] | None = None,
               padding: int = 0) -> None:
    from .export import save_sheet as _save
    _save(frames, path, scale, labels, padding=padding)


def save_onion(frames: list, path: str, scale: int = 4,
               ghost: float = 0.35, markers=None) -> None:
    from .export import save_onion as _save
    _save(frames, path, scale, ghost, markers=markers)
