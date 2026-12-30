"""Export: txt source of truth <-> canvas, 1x PNG, inspection views.

No resampling except NEAREST. Sprite text is the source of truth:
`NAME.txt` (palette + one char per pixel) renders `out/NAME_1x.png` exactly.
"""
from __future__ import annotations

from pathlib import Path


def save_txt(canvas, path: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    from . import __version__ as _version
    with open(p, "w", encoding="utf-8") as f:
        # reproducibility header: which library wrote this file (comment
        # line, ignored by load_txt and by the palette parser)
        f.write(f"# pixellm {_version}\n")
        for k in sorted(canvas.palette):
            f.write(f"{k} = {canvas.palette[k]}\n")
        if getattr(canvas, "ramps", None):
            pairs = " ".join(f"{k}>{v}"
                             for k, v in sorted(canvas.ramps.items()))
            f.write(f"# ramps: {pairs}\n")
        f.write("---\n")
        for r in canvas.rows():
            f.write(r + "\n")


def load_txt(path: str):
    """Parse NAME.txt back into a Canvas. Fails on ragged rows/unknown keys.

    Tolerant of editor artifacts, strict about pixels: a UTF-8 BOM is
    accepted (utf-8-sig), CRLF splits like LF, and trailing whitespace on a
    grid row is stripped (a space is never a palette key). A ragged row's
    error names its real line number and the expected width.
    """
    from .canvas import Canvas
    from .errors import GridError, PaletteError
    from .style import parse_palette_line
    lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    if "---" not in lines:
        raise GridError("missing '---' separator between palette and grid")
    i = lines.index("---")
    pal: dict[str, str] = {}
    ramps: dict[str, str] = {}
    for ln in lines[:i]:
        s = ln.strip()
        if not s:
            continue
        if s.startswith("#"):
            # Persisted shade map from save_txt (backward-compatible:
            # old files simply have no ramps line).
            if s.lower().startswith("# ramps:"):
                for tok in s.split(":", 1)[1].split():
                    if ">" in tok:
                        k, v = tok.split(">", 1)
                        if len(k) == 1 and len(v) == 1:
                            ramps[k.strip()] = v.strip()
            continue
        k, hx = parse_palette_line(s)
        pal[k] = hx
    # keep source line numbers (1-based) so errors point at the real line
    grid: list[tuple[int, str]] = []
    for ln_no, r in enumerate(lines[i + 1:], start=i + 2):
        r = r.rstrip()  # trailing whitespace is an editor artifact, not a pixel
        if r != "":
            grid.append((ln_no, r))
    if not grid:
        raise GridError("no grid rows after '---'")
    w = len(grid[0][1])
    for ln_no, r in grid:
        if len(r) != w:
            raise GridError(
                f"ragged row at line {ln_no}: {len(r)} chars vs the "
                f"expected {w} (width of the first grid row)")
    c = Canvas(w, len(grid), pal, ramps or None)
    allchars = set("".join(r for _, r in grid))
    if (allchars - set(pal)) - {"."}:
        for y, (ln_no, r) in enumerate(grid):
            for x, ch in enumerate(r):
                if ch != "." and ch not in pal:
                    raise PaletteError(f"undefined key {ch!r} at ({x},{y}) "
                                       f"(line {ln_no})")
    c.grid = [list(r) for _, r in grid]
    return c


def load_png(path: str, palette: dict[str, str] | None = None):
    """PNG -> Canvas, exact colors (no resampling, no quantization).

    Alpha < 128 becomes '.' (the same cutoff the text bridge uses).
    Without a palette, keys are assigned dark -> light from the shared
    keyring, so the darkest color takes 'o' (ink) and the rest follow the
    house convention. With a palette, every opaque color must match a
    palette hex exactly (unknown colors raise, naming the hex) and the
    palette's own keys are used.

    Max 36 opaque colors (1-char keys); above that quantize first.
    """
    from PIL import Image
    from .canvas import Canvas
    from .errors import PaletteError
    from .style import _KEYRING, luminance
    img = Image.open(path).convert("RGBA")
    px = img.load()
    w, h = img.size
    colors: list[tuple[int, int, int]] = []
    seen: set[tuple[int, int, int]] = set()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 128:
                continue
            if (r, g, b) not in seen:
                seen.add((r, g, b))
                colors.append((r, g, b))
    if palette is None:
        if len(colors) > len(_KEYRING):
            raise PaletteError(f"{path}: {len(colors)} colors > "
                               f"{len(_KEYRING)} keys; quantize first")
        hexes = [f"#{r:02x}{g:02x}{b:02x}" for r, g, b in colors]
        order = sorted(range(len(hexes)),
                       key=lambda i: (luminance(hexes[i]), hexes[i]))
        pal = {_KEYRING[i]: hexes[i] for i in order}
    else:
        pal = dict(palette)
        inv = {v.lower(): k for k, v in pal.items()}
        for r, g, b in colors:
            hx = f"#{r:02x}{g:02x}{b:02x}"
            if hx not in inv:
                raise PaletteError(f"{path}: color {hx} not in the palette "
                                   f"(exact match only; nearest is a repaint)")
    inv = {tuple(int(v.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)): k
           for k, v in pal.items()}
    c = Canvas(w, h, pal, None)
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 128:
                continue
            c.grid[y][x] = inv[(r, g, b)]
    return c


def _base(canvas) -> "Image.Image":
    """Canvas -> RGBA PIL image (1x). One rgba lookup per palette key, then
    a flat putdata list (no per-pixel hex parsing)."""
    from PIL import Image
    from .canvas import hex_rgba
    pal = canvas.palette
    cache = {".": (0, 0, 0, 0)}
    for k, hx in pal.items():
        cache[k] = hex_rgba(hx)
    data = []
    for row in canvas.grid:
        for k in row:
            try:
                data.append(cache[k])
            except KeyError:
                raise KeyError(f"palette has no key {k!r}")
    img = Image.new("RGBA", (canvas.w, canvas.h))
    img.putdata(data)
    return img


def save_png(canvas, path: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    _base(canvas).save(p)


def sprite_text_with_ruler(canvas, map_palette: dict[str, str] | None = None) -> str:
    """Sprite as text with ruler + palette (study references like refs.py text).

    map_palette remaps keys (e.g. style's shared colors print as same letters).
    """
    rows = canvas.rows()
    w = canvas.w
    head = "   " + "".join(str(i % 10) for i in range(w))
    out = [head]
    table = str.maketrans(map_palette) if map_palette else None
    for y, r in enumerate(rows):
        rr = r.translate(table) if table else r
        out.append(f"{y:2d} {rr} {y}")
    out.append(head)
    out.append("palette:")
    for k in sorted(canvas.palette):
        out.append(f"  {k} = {canvas.palette[k]}")
    return "\n".join(out)


def save_view(canvas, path: str, scale: int = 8) -> None:
    """Inspection sheet: 1x + zoomed detail + ruler grid + silhouette. Judge 1x first.

    No size cap: for canvases larger than 64px the grid and detail zooms
    shrink automatically so the sheet stays a few hundred pixels wide
    (unchanged at <=64px).
    """
    from PIL import Image, ImageDraw
    from .canvas import hex_rgba
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    w, h = canvas.w, canvas.h
    base = _base(canvas)
    m = max(w, h)
    scale = max(1, min(scale, max(1, 768 // m)))    # grid panel <= ~768px
    dz = max(1, min(4, max(1, 384 // m)))           # detail panel <= ~384px
    step = 2 if scale >= 4 else (8 if scale >= 2 else 16)

    def on_bg(img, color: str):
        bg = Image.new("RGBA", img.size, hex_rgba(color))
        bg.alpha_composite(img)
        return bg

    BG = "#c8b98c"
    g1 = on_bg(base, BG)
    gd = on_bg(base, BG).resize((w * dz, h * dz), Image.NEAREST)
    big = on_bg(base, BG).resize((w * scale, h * scale), Image.NEAREST)

    pad = 22
    grid_img = Image.new("RGBA", (big.width + pad, big.height + pad), (29, 26, 34, 255))
    grid_img.alpha_composite(big, (pad, pad))
    d = ImageDraw.Draw(grid_img)
    for gx in range(0, w + 1, step):
        col = (255, 0, 255, 170 if gx % (step * 4) == 0 else 80)
        d.line([(pad + gx * scale, pad), (pad + gx * scale, grid_img.height)], fill=col)
        if gx < w:
            d.text((pad + gx * scale + 1, 4), str(gx), fill=(240, 230, 210, 255))
    for gy in range(0, h + 1, step):
        col = (255, 0, 255, 170 if gy % (step * 4) == 0 else 80)
        d.line([(pad, pad + gy * scale), (grid_img.width, pad + gy * scale)], fill=col)
        if gy < h:
            d.text((2, pad + gy * scale + 1), str(gy), fill=(240, 230, 210, 255))

    alpha = base.getchannel("A").point(lambda a: 255 if a > 200 else 0)
    sil = Image.new("RGBA", (w, h), hex_rgba(BG))
    sil.paste((32, 24, 36, 255), mask=alpha)
    sild = sil.resize((w * dz, h * dz), Image.NEAREST)

    right_w = max(w * dz, 64)
    y1 = 8
    y_d = y1 + h + 32 + 8
    y_s = y_d + h * dz + 32 + 8
    out = Image.new("RGBA", (grid_img.width + 8 + right_w + 8,
                             max(grid_img.height, y_s + h * dz + 32)),
                    (29, 26, 34, 255))
    out.alpha_composite(grid_img, (0, 0))
    rx = grid_img.width + 8
    out.alpha_composite(g1, (rx, y1))
    d2 = ImageDraw.Draw(out)
    d2.text((rx, y1 + h + 2), f"{w}x{h} 1x", fill=(240, 230, 210, 255))
    out.alpha_composite(gd, (rx, y_d))
    d2.text((rx, y_d + h * dz + 2), f"{dz}x", fill=(240, 230, 210, 255))
    out.alpha_composite(sild, (rx, y_s))
    d2.text((rx, y_s + h * dz + 2), "silhouette", fill=(240, 230, 210, 255))
    out.crop(out.getbbox()).save(p)


def _frame_tags(names: list[str]) -> list[dict]:
    """Collapse per-frame labels/tags into Aseprite-style frameTags runs:
    [{name, from, to}]. Single-frame tags become from==to runs."""
    tags: list[dict] = []
    if not names:
        return tags
    start, cur = 0, names[0]
    for i, nm in enumerate(names[1:], 1):
        if nm != cur:
            tags.append({"name": cur, "from": start, "to": i - 1})
            start, cur = i, nm
    tags.append({"name": cur, "from": start, "to": len(names) - 1})
    return tags


def save_sheet(canvases: list, path: str, scale: int = 4,
               labels: list[str] | None = None, bg: str = "#c8b98c",
               padding: int = 0) -> None:
    """One 1x sheet + upscaled labelled sheet + JSON atlas (pixtui-style).

    The JSON sidecar records size, per-frame labels and rectangles so game
    code can slice the sheet without re-measuring it. padding inserts gutters
    between frames (rects offset accordingly, meta.spacing records it) for
    loaders that need separation; 0 (default) keeps the tight pack.
    """
    import json
    from PIL import Image, ImageDraw
    from .canvas import hex_rgba
    if padding < 0:
        raise ValueError(f"padding must be >= 0, got {padding}")
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    w, h = canvases[0].w, canvases[0].h
    cell = w + padding
    sheet = Image.new("RGBA", (w * len(canvases) + padding * max(0, len(canvases) - 1), h), (0, 0, 0, 0))
    for i, c in enumerate(canvases):
        if (c.w, c.h) != (w, h):
            raise ValueError("sheet needs same-size canvases")
        sheet.alpha_composite(_base(c), (i * cell, 0))
    sheet.save(str(p).replace(".png", "_1x.png"))

    def on_bg(img, color: str):
        bg_img = Image.new("RGBA", img.size, hex_rgba(color))
        bg_img.alpha_composite(img)
        return bg_img

    big = on_bg(sheet, bg).resize((sheet.width * scale, sheet.height * scale), Image.NEAREST)
    labels = labels or [f"frame{i}" for i in range(len(canvases))]
    labelled = Image.new("RGBA", (big.width, big.height + 16), (29, 26, 34, 255))
    labelled.alpha_composite(big, (0, 16))
    d = ImageDraw.Draw(labelled)
    atlas = {"size": [w, h], "scale": scale,
             "meta": {"version": "pixellm-atlas-1", "size": [w, h],
                      "scale": scale, "spacing": padding, "margin": 0,
                      "rotated": False, "trimmed": False},
             "frames": []}
    for i, name in enumerate(labels):
        d.text((i * cell * scale + 2, 2), name, fill=(240, 230, 210, 255))
        atlas["frames"].append({"label": name, "index": i,
                               "rect": [i * cell, 0, w, h],
                               "duration": None, "tag": name,
                               "rotated": False, "trimmed": False,
                               "spriteSourceSize": {"x": 0, "y": 0,
                                                    "w": w, "h": h},
                               "sourceSize": {"w": w, "h": h}})
    atlas["frameTags"] = _frame_tags(labels)
    labelled.save(p)
    with open(p.with_suffix(".json"), "w", encoding="utf-8") as f:
        json.dump(atlas, f, indent=1)


def save_gif(canvases: list, path: str, scale: int = 4,
             durations: list[int] | int = 140, bg: str | None = None,
             tags: list[str] | None = None) -> None:
    """Animation GIF (NEAREST upscale, no disposal tricks).

    v0.7 default: bg=None keeps transparency (dark-sprite friendly). Pass a
    matte color (e.g. the old "#c8b98c") only for cream preview sheets.
    Always writes a JSON sidecar (PATH.json) with per-frame durations + tags
    so engines (Roblox/Godot) can slice without re-measuring: tags name the
    beats (anticipation/smear/impact/recover)."""
    import json
    from PIL import Image
    from .canvas import hex_rgba
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)

    if isinstance(durations, int):
        durations = [durations] * len(canvases)
    if tags is not None and len(tags) != len(canvases):
        raise ValueError(f"tags needs {len(canvases)} entries, got {len(tags)}")

    if bg is None:
        frames = [_base(c).resize((c.w * scale, c.h * scale), Image.NEAREST)
                  for c in canvases]
        frames[0].save(p, save_all=True, append_images=frames[1:],
                       duration=durations, loop=0, disposal=2,
                       transparency=0)
    else:
        def on_bg(img):
            bg_img = Image.new("RGBA", img.size, hex_rgba(bg))
            bg_img.alpha_composite(img)
            return bg_img

        frames = [on_bg(_base(c)).resize((c.w * scale, c.h * scale), Image.NEAREST).convert("RGB")
                  for c in canvases]
        frames[0].save(p, save_all=True, append_images=frames[1:],
                       duration=durations, loop=0, disposal=2)
    atlas = {"size": [canvases[0].w, canvases[0].h], "scale": scale,
             "bg": bg,
             "meta": {"version": "pixellm-atlas-1",
                      "size": [canvases[0].w, canvases[0].h], "scale": scale,
                      "bg": bg, "spacing": 0, "margin": 0,
                      "rotated": False, "trimmed": False},
             "frames": []}
    for i, c in enumerate(canvases):
        atlas["frames"].append({"index": i, "rect": [0, 0, c.w, c.h],
                               "duration": durations[i],
                               "tag": tags[i] if tags else None,
                               "rotated": False, "trimmed": False,
                               "spriteSourceSize": {"x": 0, "y": 0,
                                                    "w": c.w, "h": c.h},
                               "sourceSize": {"w": c.w, "h": c.h}})
    atlas["frameTags"] = _frame_tags(tags if tags else
                                     [f"frame{i}"
                                      for i in range(len(canvases))])
    with open(p.with_suffix(".json"), "w", encoding="utf-8") as f:
        json.dump(atlas, f, indent=1)


def critique_sheet(ours: list, refs: list, path: str, scale: int = 4) -> None:
    """Judge like a blind judge: full sprites at 4x, heads at 8x, game size row.

    ours/refs are Canvases. Heads = top 40% band, shown 8x side by side.
    """
    from PIL import Image, ImageDraw
    from .canvas import hex_rgba
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    BG = "#c8b98c"

    def on_bg(img):
        bg = Image.new("RGBA", img.size, hex_rgba(BG))
        bg.alpha_composite(img)
        return bg

    def head_of(c):
        cut = max(4, int(c.h * 0.4))
        sub = c.clone()
        sub.grid = [row[:] for row in c.grid[:cut]]
        sub.h = cut
        return sub

    row_all = ours + refs
    labels = ["OURS"] * len(ours) + ["REF"] * len(refs)
    W = max(c.w for c in row_all) * scale
    H = max(c.h for c in row_all) * scale
    top = Image.new("RGBA", (W * len(row_all), H + 14), (29, 26, 34, 255))
    d = ImageDraw.Draw(top)
    for i, c in enumerate(row_all):
        img = on_bg(_base(c)).resize((c.w * scale, c.h * scale), Image.NEAREST)
        top.alpha_composite(img, (i * W + (W - img.width) // 2, 14))
        d.text((i * W + 2, 1), labels[i], fill=(255, 200, 120, 255))

    heads = [head_of(c) for c in row_all]
    s2 = scale * 2
    HW = max(c.w for c in heads) * s2
    HH = max(c.h for c in heads) * s2
    mid = Image.new("RGBA", (HW * len(heads), HH + 14), (29, 26, 34, 255))
    d = ImageDraw.Draw(mid)
    d.text((2, 1), "heads 8x", fill=(240, 230, 210, 255))
    for i, c in enumerate(heads):
        img = on_bg(_base(c)).resize((c.w * s2, c.h * s2), Image.NEAREST)
        mid.alpha_composite(img, (i * HW + (HW - img.width) // 2, 14))

    tiny = Image.new("RGBA", (sum(c.w for c in row_all) + 8 * (len(row_all) - 1),
                              max(c.h for c in row_all) + 14), (29, 26, 34, 255))
    d = ImageDraw.Draw(tiny)
    d.text((2, 1), "game size", fill=(240, 230, 210, 255))
    x = 0
    for c in row_all:
        tiny.alpha_composite(on_bg(_base(c)), (x, 14))
        x += c.w + 8

    out = Image.new("RGBA", (max(top.width, mid.width, tiny.width),
                             top.height + 8 + mid.height + 8 + tiny.height),
                    (29, 26, 34, 255))
    out.alpha_composite(top, (0, 0))
    out.alpha_composite(mid, (0, top.height + 8))
    out.alpha_composite(tiny, (0, top.height + 8 + mid.height + 8))
    out.save(p)


def paste_into_scene(sprite, scene_path: str, x: int, y: int, out_path: str) -> None:
    """Paste 1x sprite into a real screenshot (judge fit in context)."""
    from PIL import Image
    from PIL import Image
    scene = Image.open(scene_path).convert("RGBA")
    scene.alpha_composite(_base(sprite), (x, y))
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    scene.save(p)


def save_onion(frames: list, path: str, scale: int = 4,
               ghost: float = 0.35, bg: str = "#c8b98c",
               markers: list[list[tuple[int, int, str]]] | None = None) -> None:
    """Onion-skin registration sheet: each frame shown with its neighbours
    ghosted underneath (review artifact for judging pivots and drift —
    game PNGs stay hard-edged, ghosts live only here).
    markers: per-frame [(x, y, color), ...] (weapon tip, planted foot) drawn
    as 2px crosses on top — inspection only, any #hex color allowed.
    Writes PATH plus a PATH_strip 1x reference row."""
    from PIL import Image
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not frames:
        raise ValueError("save_onion needs at least 1 frame")
    w, h = frames[0].w, frames[0].h
    for c in frames:
        if (c.w, c.h) != (w, h):
            raise ValueError("onion needs same-size canvases")
    from .canvas import hex_rgba
    base_bg = hex_rgba(bg)

    def ghosted(img, alpha):
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        layer.alpha_composite(img)
        a = layer.getchannel("A").point(lambda v: int(v * alpha))
        layer.putalpha(a)
        return layer

    cells = []
    n = len(frames)
    if markers is not None and len(markers) != n:
        raise ValueError(f"markers needs {n} per-frame lists, got {len(markers)}")
    for i, c in enumerate(frames):
        sheets_bg = Image.new("RGBA", (w, h), base_bg)
        if n > 1:
            sheets_bg.alpha_composite(
                ghosted(_base(frames[(i - 1) % n]), ghost), (0, 0))
            sheets_bg.alpha_composite(
                ghosted(_base(frames[(i + 1) % n]), ghost), (0, 0))
        sheets_bg.alpha_composite(_base(c), (0, 0))
        if markers:
            from PIL import ImageDraw
            md = ImageDraw.Draw(sheets_bg)
            for mx, my, col in markers[i]:
                try:
                    rgba = hex_rgba(col)
                except ValueError:
                    raise ValueError(f"bad marker color {col!r}, want #rrggbb")
                md.line([(mx - 2, my), (mx + 2, my)], fill=rgba, width=1)
                md.line([(mx, my - 2), (mx, my + 2)], fill=rgba, width=1)
        cells.append(sheets_bg)
    strip = Image.new("RGBA", (w * n, h), (0, 0, 0, 0))
    for i, cell in enumerate(cells):
        strip.alpha_composite(cell, (i * w, 0))
    strip.save(str(p).replace(".png", "_1x.png"))
    big = strip.resize((strip.width * scale, strip.height * scale), Image.NEAREST)
    labelled = Image.new("RGBA", (big.width, big.height + 16), (29, 26, 34, 255))
    labelled.alpha_composite(big, (0, 16))
    from PIL import ImageDraw
    d = ImageDraw.Draw(labelled)
    for i in range(n):
        d.text((i * w * scale + 2, 2), f"f{i} onion", fill=(240, 230, 210, 255))
    labelled.save(p)


def save_silhouette(canvas, path: str, scale: int = 4,
                    fill: str = "#201722") -> None:
    """Solid-fill silhouette at 1x plus an integer zoom (quality-bar check:
    the shape must read with no color). Writes PATH_1x.png and PATH_xN.png."""
    from PIL import Image
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    stem = str(p.with_suffix(""))
    sil = Image.new("RGBA", (canvas.w, canvas.h), (0, 0, 0, 0))
    px = sil.load()
    from .canvas import hex_rgba
    ink = hex_rgba(fill)
    for y in range(canvas.h):
        for x in range(canvas.w):
            if canvas.grid[y][x] != ".":
                px[x, y] = ink
    sil.save(stem + "_1x.png")
    sil.resize((canvas.w * scale, canvas.h * scale), Image.NEAREST).save(
        stem + f"_x{scale}.png")
