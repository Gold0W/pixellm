"""Shared palettes + ramp helpers. Start from these, add 3-6 character colors."""
from functools import lru_cache

HERO_PALETTE: dict[str, str] = {
    "o": "#201722",  # ink — dark plum, not black
    "s": "#e8b07a",  # skin base
    "S": "#b0703f",  # skin shadow
    "d": "#7a3b28",  # skin deep / detail (brows, nose underside, mouth)
    "h": "#5e3a1a",  # hair shadow
    "H": "#8a5a2e",  # hair base
    "w": "#fff8ec",  # glint / eye white
    "t": "#3fa34d",  # tunic base (muted green)
    "T": "#2a6e35",  # tunic shadow
    "L": "#8a5a2e",  # leather base
    "l": "#5e3a1a",  # leather deep
    "m": "#cdd6e0",  # metal light
    "M": "#7f8ea3",  # metal shadow
    "R": "#c2304a",  # accent red (small areas only)
    "c": "#2e3b4e",  # cloth dark (trousers)
}

# one-step-darker map for shade-outlines + contact shadows
HERO_RAMPS: dict[str, str] = {
    "s": "S", "S": "d", "H": "h", "h": "o",
    "t": "T", "T": "o", "L": "l", "l": "o",
    "m": "M", "M": "o", "w": "m", "R": "o", "c": "o",
}

# PICO-8 (lexaloffle) mapped to single-char keys. 'o' is black ink.
PICO8: dict[str, str] = {
    "o": "#000000", "d": "#1d2b53", "p": "#7e2553", "m": "#008751",
    "b": "#125359", "n": "#2b2f4e", "u": "#555f72", "w": "#fff1e8",
    "r": "#ff004d", "f": "#ffa300", "y": "#ffec27", "g": "#00e436",
    "c": "#29adff", "s": "#83769c", "P": "#ff77a8", "t": "#ffccaa",
}

# Sweetie-16 (gravegirls) mapped to single-char keys.
SWEETIE16: dict[str, str] = {
    "o": "#1a1c2c", "p": "#5d275d", "r": "#b55088", "f": "#f4f4f4",
    "w": "#f4f4f4", "d": "#3c5e8b", "c": "#5db9c9", "g": "#9fd280",
    "y": "#fee761", "n": "#feae34", "t": "#fa7a32", "m": "#c24d44",
    "s": "#94695d", "u": "#6d6d8a", "b": "#333a4c", "e": "#efdfc2",
}


def parse_palette_line(line: str) -> tuple[str, str]:
    """'X = #rrggbb optional note' -> (key, hex)."""
    from .errors import PaletteError
    if "=" not in line:
        raise PaletteError(f"bad palette line {line!r}, want 'X = #rrggbb note'")
    left, right = line.split("=", 1)
    key = left.strip()
    hexpart = right.strip().split()[0]
    if len(key) != 1:
        raise PaletteError(f"palette key must be 1 char, got {key!r}")
    if not hexpart.startswith("#"):
        raise PaletteError(f"palette color must be #rrggbb, got {hexpart!r}")
    return key, hexpart


@lru_cache(maxsize=4096)
def _rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0


def _hex(r: float, g: float, b: float) -> str:
    clamp = lambda v: max(0, min(255, round(v * 255)))
    return f"#{clamp(r):02x}{clamp(g):02x}{clamp(b):02x}"


def darken(h: str, f: float = 0.6) -> str:
    """Scale a hex color darker (f<1) or lighter (f>1, capped at white)."""
    r, g, b = _rgb(h)
    return _hex(r * f, g * f, b * f)


def lighten(h: str, f: float = 0.35) -> str:
    """Move a hex color toward white by f (0..1)."""
    r, g, b = _rgb(h)
    return _hex(r + (1 - r) * f, g + (1 - g) * f, b + (1 - b) * f)


@lru_cache(maxsize=4096)
def luminance(h: str) -> float:
    """Perceived brightness 0..1 (rec.709)."""
    r, g, b = _rgb(h)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def suggest_shadow(h: str) -> str:
    """A sane one-step-darker hex for a new material color."""
    return darken(h, 0.62)


def mud_check(canvas) -> str | None:
    """Dark-material band across the waist? Returns hint or None.

    Several dark materials landing in one horizontal band reads as mud.
    Ignores ink (outlines are everywhere by design). Counts per key with
    str.count (C speed) instead of walking every pixel.
    """
    y0, y1 = canvas.h // 3, canvas.h * 2 // 3
    grid, pal = canvas.grid, canvas.palette
    ink = canvas.ink
    dark_here: set[str] = set()
    for k, hx in pal.items():
        if k in (".", ink, "_") or luminance(hx) >= 0.18:
            continue
        band = sum(row.count(k) for row in grid[y0:y1 + 1])
        if not band:
            continue
        total = sum(row.count(k) for row in grid)
        if total and band / total > 0.6:
            dark_here.add(k)
    if len(dark_here) >= 4:
        return (f"muddy waistband: dark keys {sorted(dark_here)} all sit in "
                f"rows {y0}-{y1}. Lighten gloves or belt one step.")
    return None


# Endesga 16 (ENDESGA — hexes verified against
# https://lospec.com/palette-list/endesga-16). Warm, saturated, great for
# characters + organic subjects. Darkest color takes 'o' (ink).
ENDESGA16: dict[str, str] = {
    "o": "#3f2832",  # ink — dark plum, not black
    "e": "#e4a672",  # tan skin-ish light
    "c": "#b86f50",  # clay
    "b": "#743f39",  # bark brown-red
    "d": "#9e2835",  # deep red
    "r": "#e53b44",  # red
    "f": "#fb922b",  # fire orange
    "y": "#ffe762",  # yellow
    "g": "#63c64d",  # green
    "G": "#327345",  # deep green
    "n": "#193d3f",  # night teal
    "s": "#4f6781",  # slate
    "P": "#afbfd2",  # pale
    "w": "#ffffff",  # white
    "a": "#2ce8f4",  # aqua
    "u": "#0484d1",  # ultramarine
}


HOUSES: dict[str, dict[str, str]] = {
    "hero": HERO_PALETTE,
    "pico": PICO8,
    "sweetie": SWEETIE16,
    "endesga": ENDESGA16,
}
"""Named house palettes for review/fix/scenery. `house_palette()` resolves."""


def house_palette(house: str | dict[str, str] | None) -> dict[str, str]:
    """Resolve a house reference to a palette dict. Accepts a house name
    (hero/pico/sweetie/endesga), a palette dict (used as-is), or None
    (hero, the default house). Unknown names raise with the valid list."""
    if house is None:
        return HERO_PALETTE
    if isinstance(house, dict):
        return house
    try:
        return HOUSES[house.lower()]
    except KeyError:
        from .errors import UnknownHouseError
        raise UnknownHouseError(f"unknown house {house!r}, pick one of "
                                f"{sorted(HOUSES)} or pass a palette dict")


def derive_ramps(palette: dict[str, str]) -> dict[str, str]:
    """Derive a shade map for any house palette: each key maps to a darker
    key of the same hue family (nearest darker luminance step), else the
    darkest darker key. Greys ignore hue and step down in value. The ink
    (darkest key) maps to itself and is dropped by callers that don't list
    it — selout loners already revert to ink, so a missing entry is safe.

    These are starting tables, not hand-tuned ramps: confirm on your sprite
    (a wrong deep reads as mud — repaint it). HERO_RAMPS stays hand-written;
    the derived tables wire non-hero houses so shade logic isn't guesswork.
    """
    import colorsys

    def hsv(hx: str):
        hx = hx.lstrip("#")
        r, g, b = (int(hx[0:2], 16) / 255, int(hx[2:4], 16) / 255,
                   int(hx[4:6], 16) / 255)
        return colorsys.rgb_to_hsv(r, g, b)

    info = {k: (hsv(hx), luminance(hx)) for k, hx in palette.items()}
    ink = min(info, key=lambda k: info[k][1])
    out: dict[str, str] = {}
    for k in palette:
        if k == ink:
            continue
        (hk, sk, _vk), lk = info[k]
        best, best_key = None, None
        best2, best2_key = None, None
        for j in palette:
            if j == k:
                continue
            (hj, sj, _vj), lj = info[j]
            if not lj < lk - 0.02:
                continue
            dh = 0.0
            same_family = sk >= 0.15 and sj >= 0.15
            if same_family:
                dh = abs(hj - hk)
                dh = min(dh, 1.0 - dh)
                if dh <= 0.125:  # same hue family: nearest darker step
                    score = (round(dh * 100), -lj)
                    if best is None or (score, j) < (best, best_key or ""):
                        best, best_key = score, j
                    continue
            # fallback tier: hue-nearest darker key (sparse palettes like
            # PICO-8 have no same-family darks for most keys)
            score2 = (round(dh * 100) if same_family else 0, -lj)
            if best2 is None or (score2, j) < (best2, best2_key or ""):
                best2, best2_key = score2, j
        if best_key is None and best2_key is None:
            out[k] = ink  # already near-black: shade to ink
        elif best_key is not None:
            out[k] = best_key
        else:
            out[k] = best2_key
    return out


PICO8_RAMPS = derive_ramps(PICO8)
SWEETIE16_RAMPS = derive_ramps(SWEETIE16)
ENDESGA16_RAMPS = derive_ramps(ENDESGA16)
"""Starting shade maps for the non-hero houses (see derive_ramps)."""

HOUSE_RAMPS: dict[str, dict[str, str]] = {
    "hero": HERO_RAMPS,
    "pico": PICO8_RAMPS,
    "sweetie": SWEETIE16_RAMPS,
    "endesga": ENDESGA16_RAMPS,
}
"""Ramp table per house, wired to the active house (ramps follow house)."""


# Measured HERO <-> ENDESGA key remap for remap_window(). Nearest-rgb per
# key, role-pinned where nearest lies (both inks stay "o": ENDESGA o -> HERO
# c wins by 1pt rgb but maps ink to cloth, so ink is pinned to ink).
# Forward dists: s->e 13, S->c 19, d->b 19, T->G 19, c->n 26, w->w 20,
# R->r 37, o->o 39, H/L->b 37, h/l->b 38, m->P 40, t->g 50, M->s 71 (far).
# Reverse dists: e->s 13, c->S 19, b->d 19, G->T 19, n->c 26, w->w 20,
# r->R 37, o->o 39, P->m 40, d->R 42, g->t 50, y->s 64, s->M 71 (far),
# f->S 85 (far), a->M 147 / u->M 132 (no HERO home — cyan collapses to
# metal shadow, repaint by hand). Eyeballed: HUMAN_32 forward-remapped
# reads clean (skin/clay/bark order, ink eyes, no mud).
# Known merges (honest, not fixable — ENDESGA has one brown, HERO has no
# cyan/yellow): forward H/h/L/l all land on b (hair vs leather distinction
# is lost — repaint one side if the sprite needs it); reverse a/u/s all
# land on M, d/r both land on R. No universal HERO->X table ships:
# remap_window() takes these per-cast tables, measure + eyeball each cast.
HERO_TO_ENDESGA: dict[str, str] = {
    "o": "o", "s": "e", "S": "c", "d": "b",
    "H": "b", "h": "b", "w": "w",
    "t": "g", "T": "G", "L": "b", "l": "b",
    "m": "P", "M": "s", "R": "r", "c": "n",
}
"""HERO keys -> ENDESGA keys (measured nearest-rgb, inks pinned)."""

ENDESGA_TO_HERO: dict[str, str] = {
    "o": "o", "e": "s", "c": "S", "b": "d",
    "d": "R", "r": "R", "f": "S", "y": "s",
    "g": "t", "G": "T", "n": "c", "s": "M",
    "P": "m", "w": "w", "a": "M", "u": "M",
}
"""ENDESGA keys -> HERO keys (measured nearest-rgb, inks pinned)."""


def ramp(base_hex: str, steps: int = 4) -> list[str]:
    """Hue-shifted ramp, dark -> light, built from one midtone.

    Shadows drift cool (toward blue, slight saturation up), lights drift warm
    (toward yellow, slight desaturation) — brightness-only ramps go muddy.
    Total hue travel stays in the natural 15-25 deg band. steps=3 ->
    [shadow, base, light]; steps=4 -> [deep, shadow, base, light];
    steps=5 -> [deep, shadow, base, light, hi]. Hue shifting pays off at
    32px+ with 3+ step ramps; at <=16px value contrast dominates (measured:
    hue shift >=8 deg in only ~2% of 16px shadow pairs).
    """
    import colorsys
    if steps not in (3, 4, 5):
        from .errors import SpecError
        raise SpecError(f"ramp steps must be 3, 4 or 5, got {steps}")
    r, g, b = _rgb(base_hex)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    COOL, WARM = 0.63, 0.13  # blue / warm-yellow targets in 0-1 hue

    def toward(hh: float, target: float, amt: float) -> float:
        # shortest-path nudge along the hue wheel
        d = (target - hh + 1.5) % 1.0 - 0.5
        return (hh + max(-0.07, min(0.07, d * amt))) % 1.0

    def pack(hh: float, ss: float, vv: float) -> str:
        rr, gg, bb = colorsys.hsv_to_rgb(hh % 1.0, max(0.0, min(1.0, ss)),
                                         max(0.0, min(1.0, vv)))
        return _hex(rr, gg, bb)

    deep = pack(toward(h, COOL, 0.5), min(1.0, s * 1.12), v * 0.45)
    shadow = pack(toward(h, COOL, 0.35), min(1.0, s * 1.06), v * 0.70)
    light = pack(toward(h, WARM, 0.35), s * 0.90, v + (1.0 - v) * 0.45)
    hi = pack(toward(h, WARM, 0.5), s * 0.75, v + (1.0 - v) * 0.70)
    full = [deep, shadow, base_hex.lower(), light, hi]
    return {"3": full[1:4], "4": full[0:4], "5": full}[str(steps)]


def budget_for_size(w: int, h: int) -> int:
    """Color budget from canvas size (measured medians: 16px assets peak at
    12 colors, 32px characters sit 8-16, 64px can carry ~24, larger canvases
    get 32 — there is no upper size cap)."""
    m = max(w, h)
    if m <= 16:
        return 12
    if m <= 32:
        return 16
    if m <= 64:
        return 24
    return 32


_KEYRING = "oabcdefghijklmnpqrstuvwxyz0123456789"


def _assign_keys(hexes: list[str]) -> dict[str, str]:
    if len(hexes) > len(_KEYRING):
        from .errors import PaletteError
        raise PaletteError(f"too many colors ({len(hexes)}), 1-char keys max out")
    return {k: hx for k, hx in zip(_KEYRING, hexes)}


def load_hex(path: str) -> dict[str, str]:
    """Lospec .hex file (one #rrggbb per line) -> palette. First color takes
    'o' (Lospec files run dark -> light, so ink lands on the darkest)."""
    from pathlib import Path
    hexes = [ln.strip() for ln in Path(path).read_text(encoding="utf-8").splitlines()
             if ln.strip().startswith("#")]
    if not hexes:
        from .errors import PaletteError
        raise PaletteError(f"no #hex colors in {path}")
    return _assign_keys(hexes)


def load_gpl(path: str) -> dict[str, str]:
    """GIMP .gpl palette (Lospec download format) -> palette."""
    from pathlib import Path
    hexes = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        parts = ln.strip().split()
        if len(parts) >= 3 and all(p.isdigit() for p in parts[:3]):
            r, gg, b = (max(0, min(255, int(p))) for p in parts[:3])
            hexes.append(f"#{r:02x}{gg:02x}{b:02x}")
    if not hexes:
        from .errors import PaletteError
        raise PaletteError(f"no colors parsed from {path}")
    return _assign_keys(hexes)
