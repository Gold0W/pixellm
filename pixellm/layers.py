"""Layer stacks: back-to-front compositing with overlap edges, plus an overlap audit.

A Layer is a named grid (same char format as block()) placed at (x, y) and
drawn in list order - later layers overwrite earlier ones (painter's
algorithm). Each layer carries its own overlap-edge policy:

    line="shade"  1px ring on the pixels UNDERNEATH, one ramp step darker
                  (default; small overlaps - arm over torso, hand over grip,
                  belt over tunic)
    line="ink"    the ring in the ink key (major occlusion: gun over chest,
                  shield over arm)
    line=None     no ring (same fabric / one continuous form)
    cast=(dx, dy) contact shadow: back pixels under the mask shifted by
                  (dx, dy) darken one ramp step (e.g. head (1, 2), arm (1, 1))

The order is the answer to "which one is in front": a held object is drawn
after the body, the gripping hand after the object (fingers wrap the grip),
the support hand after the weapon it cups. If a form is in front in one place
and behind in another, split it into two layers.

    composite(size, layers, palette, ramps)      -> Canvas
    overlap_audit(layers, size, palette, ramps)  -> [issue, ...]

overlap_audit() checks the two things a render cannot tell you:
  * overlap_unseparated (warn): a front layer meets a back layer with no
    ink/shade line, no cast, and less than `contrast` value difference - the
    two shapes read as one merged blob
  * layer_hidden (warn): a layer is completely covered by the layers drawn
    after it - the wrong order (a hand drawn BEFORE the gun it grips)

Full technique + sources: docs/layering.md. Agent quick rules: AGENTS.md.
"""
from __future__ import annotations

from dataclasses import dataclass

from .canvas import Canvas, as_rows
from .errors import SizeError, SpecError
from .style import luminance
from .validate import issue


@dataclass
class Layer:
    """One sprite layer. Later layers in the list are drawn in front."""
    name: str
    rows: str | list[str]
    x: int = 0
    y: int = 0
    line: str | None = "shade"       # "shade" | "ink" | None
    cast: tuple[int, int] | None = None


def _layer_cells(layer: Layer, w: int, h: int) -> dict[tuple[int, int], str]:
    """Painted cells of one layer in canvas coordinates: {(x, y): key}."""
    rows = [r for r in as_rows(layer.rows) if r.strip() != ""]
    out: dict[tuple[int, int], str] = {}
    for j, r in enumerate(rows):
        yy = layer.y + j
        if yy < 0 or yy >= h:
            continue
        for i, ch in enumerate(r):
            if ch == "." or ch == "_":
                continue
            xx = layer.x + i
            if 0 <= xx < w:
                out[(xx, yy)] = ch
    return out


def _size(size) -> tuple[int, int]:
    try:
        w, h = int(size[0]), int(size[1])
    except (TypeError, ValueError, IndexError):
        raise SizeError(f"size wants (w, h), got {size!r}")
    if w < 1 or h < 1:
        raise SizeError(f"canvas size must be >= 1, got {w}x{h}")
    return w, h


def composite(size, layers, palette: dict, ramps: dict | None = None,
              ink: str | None = None) -> Canvas:
    """Compose `layers` (back to front) into a Canvas at `size` = (w, h).

    Each layer is pasted with paste_over(line=layer.line, cast=layer.cast):
    later layers overwrite earlier ones, and the overlap edge is painted on
    the layer underneath. Unknown line policies raise SpecError; unknown
    palette keys raise UnknownKeyError (same as block()).
    """
    w, h = _size(size)
    layers = list(layers)
    for i, layer in enumerate(layers):
        if not isinstance(layer, Layer):
            raise SpecError(f"layer {i} is not a Layer (got {type(layer).__name__})")
        if layer.line not in (None, "ink", "shade"):
            raise SpecError(f"layer {layer.name!r}: line must be 'ink', 'shade' or None, "
                            f"got {layer.line!r}")
    c = Canvas(w, h, palette, ramps, ink=ink)
    for layer in layers:
        c.paste_over(layer.x, layer.y, layer.rows, line=layer.line, cast=layer.cast)
    return c


def overlap_audit(layers, size, palette: dict, ramps: dict | None = None,
                  ink: str | None = None, contrast: float = 0.22) -> list[dict]:
    """Structured overlap findings for a layer stack (same dict shape as issues()).

    Builds the composite twice - naive (no line/cast) and real - then checks,
    for every layer that covers an earlier one:
      * overlap_unseparated (warn): boundary pixels where the final composite
        has neither an ink/shade line, nor a cast step, nor a value step of
        at least `contrast` (luminance 0..1) between the front and back keys.
        One finding per (front layer, back layer) pair, `at` = first pixel,
        `data["pixels"]` = boundary pixel count.
      * layer_hidden (warn): a non-empty layer whose every pixel is covered
        by layers drawn after it (wrong order - draw the hand after the gun).

    Returns [] when every overlap is separated and every layer shows.
    """
    w, h = _size(size)
    layers = list(layers)
    masks = [_layer_cells(layer, w, h) for layer in layers]
    # naive composite: raw keys with no line / cast (what the eye would see)
    naive: list[list[str | None]] = [[None] * w for _ in range(h)]
    for m in masks:
        for (x, y), k in m.items():
            naive[y][x] = k
    canvas = composite((w, h), layers, palette, ramps, ink=ink)
    final = canvas.grid
    ink_key = canvas.ink
    out: list[tuple[tuple[int, int, int], dict]] = []

    for j, mj in enumerate(masks):
        if not mj:
            continue
        later = set()
        for mk in masks[j + 1:]:
            later.update(mk)
        if all(p in later for p in mj):
            p = min(mj, key=lambda q: (q[1], q[0]))
            out.append(((j, p[1], p[0]), issue(
                "layer_hidden", "warn",
                f"layer {layers[j].name!r} is completely hidden behind the layers after it "
                f"- draw it after them (later = in front) or drop it",
                at=p,
                data={"layer": layers[j].name,
                      "covered_by": [l.name for l in layers[j + 1:]]},
                fix="move the layer later in the list (after whatever covers it), "
                    "e.g. hand AFTER the gun it grips")))

    for i, mi in enumerate(masks):
        if not mi:
            continue
        later_cover = set()
        for mk in masks[i + 1:]:
            later_cover.update(mk)
        pairs: dict[int, dict] = {}
        for (fx, fy), kf in mi.items():
            for nx, ny in ((fx + 1, fy), (fx - 1, fy), (fx, fy + 1), (fx, fy - 1)):
                if not (0 <= nx < w and 0 <= ny < h):
                    continue
                if (nx, ny) in mi or (nx, ny) in later_cover:
                    continue
                kb = naive[ny][nx]
                if kb is None or final[ny][nx] == ".":
                    continue  # background underneath, or hidden by a later layer
                back_idx = None
                for j in range(i - 1, -1, -1):
                    if (nx, ny) in masks[j]:
                        back_idx = j
                        break
                if back_idx is None:
                    continue
                if final[ny][nx] != kb:
                    continue  # a line or cast step was painted on this boundary pixel
                if kb == ink_key or kf == ink_key:
                    continue
                if abs(luminance(palette[kb]) - luminance(palette[kf])) >= contrast:
                    continue
                info = pairs.setdefault(back_idx, {"n": 0, "at": (nx, ny),
                                                   "kb": kb, "kf": kf})
                info["n"] += 1
        for j, info in pairs.items():
            out.append(((i, info["at"][1], info["at"][0]), issue(
                "overlap_unseparated", "warn",
                f"layer {layers[i].name!r} meets {layers[j].name!r} with no line or value step "
                f"({info['kf']!r} over {info['kb']!r}, {info['n']} boundary px) - "
                f"the overlap reads as one merged shape",
                at=info["at"],
                data={"front": layers[i].name, "back": layers[j].name,
                      "front_key": info["kf"], "back_key": info["kb"],
                      "pixels": info["n"]},
                fix="set line='shade' or line='ink' on the front layer, add a cast=(dx, dy), "
                    "or give the two forms contrasting values")))
    out.sort(key=lambda t: t[0])
    return [iss for _, iss in out]
